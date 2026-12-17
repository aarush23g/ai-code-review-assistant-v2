"""Deterministic head-revision retrieval. Repository text is never imported."""

import re
from pathlib import PurePosixPath
from typing import Any

from app.review.context import DECLARATION, IMPORT, language
from app.review.diff_parser import _matches_custom_ignored_path
from app.review.rules import should_ignore_file

CONTEXT_VERSION = "lexical-1"


def references(path: str, source: str) -> list[str]:
    file = PurePosixPath(path)
    result = []
    for line in source.splitlines()[:150]:
        python = re.match(r"^\s*(?:from|import)\s+(\.?[\w.]+)", line)
        js = re.search(r"""(?:from\s+|require\(\s*)['"]\./([\w/-]+)""", line)
        if python and file.suffix in {".py", ".java"}:
            name = python[1]
            if ".." in name:
                continue
            base = file.parent if name.startswith(".") else PurePosixPath()
            result.append(
                str(base / (name.lstrip(".").replace(".", "/") + file.suffix))
            )
        if js:
            result.append(str(file.parent / (js[1] + file.suffix)))
    return result


def candidates(sources: dict[str, str], ignored: list[str], limit: int) -> list[str]:
    paths = []
    for path, source in sources.items():
        file = PurePosixPath(path)
        if language(path) == "Text":
            continue
        test = {
            "Python": f"tests/test_{file.name}",
            "Java": f"{file.stem}Test.java",
        }.get(language(path), str(file.with_suffix(".test" + file.suffix)))
        paths.extend(
            [*references(path, source)[:2], test, f"docs/{file.stem}.md", "README.md"]
        )
    return [
        p
        for p in dict.fromkeys(paths)
        if p not in sources
        and re.fullmatch(r"[\w./-]+", p)
        and not p.startswith("/")
        and ".." not in p
        and not should_ignore_file(p)
        and not _matches_custom_ignored_path(p, ignored)
    ][:limit]


def blocks(source: str):
    lines = source.splitlines()
    start = 0
    for i, line in enumerate(lines):
        if i > start and (
            i - start >= 32 or DECLARATION.search(line[:400]) or line.startswith("# ")
        ):
            yield start + 1, i, "\n".join(lines[start:i])[:1200]
            start = i
    if start < len(lines):
        yield start + 1, len(lines), "\n".join(lines[start:])[:1200]


def terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z_]\w{2,}", text.lower())) - {
        "return",
        "def",
        "class",
        "function",
        "import",
        "from",
        "public",
        "const",
        "this",
        "var",
        "new",
        "true",
        "false",
        "none",
    }


def rank(
    chunk: dict[str, Any], sources: dict[str, str], top_k: int
) -> list[dict[str, Any]]:
    if not top_k:
        return []
    path = chunk["filename"]
    lines = set(chunk["changed_lines"])
    query = terms(chunk["patch"]) | {PurePosixPath(path).stem.lower()}
    imports = set(references(path, sources.get(path, "")))
    hits = []
    for name, source in sources.items():
        kind = (
            "docs"
            if name.endswith(".md")
            else "test" if "test" in name.lower() else "definition"
        )
        for start, end, text in blocks(source):
            # Imports already appear in the file context and inform ranking.
            if name == path and all(
                IMPORT.match(row) for row in text.splitlines() if row.strip()
            ):
                continue
            overlap = len(query & terms(text))
            direct = name == path and any(start <= n <= end for n in lines)
            if not direct and not overlap:
                continue
            score = (
                100 * int(direct)
                + min(20, overlap) * 3
                + 5 * int(name in imports)
                + 2 * int(kind == "test")
            )
            hits.append(
                dict(
                    path=name,
                    start=start,
                    end=end,
                    kind=kind,
                    language=language(name),
                    score=score,
                    text=text,
                )
            )
    result = []
    seen = set()
    for item in sorted(hits, key=lambda x: (-x["score"], x["path"], x["start"])):
        key = " ".join(item["text"].split())
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) == top_k:
            break
    return result
