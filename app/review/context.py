"""Bounded textual hints from the changed file. No parsing or code execution."""

import re
from pathlib import PurePosixPath
from typing import Any

LANGUAGES = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
}
DECLARATION = re.compile(
    r"\b(class|interface|def|function|enum|record)\s+\w+|(?:const|let)\s+\w+\s*=.*=>|(?:public|protected|private|static)\s+.*\("
)
IMPORT = re.compile(r"^\s*(?:import |from .* import |package |.*?=\s*require\()")


def language(path: str) -> str:
    return LANGUAGES.get(PurePosixPath(path).suffix.lower(), "Text")


def extract_context(path: str, source: str, lines: list[int]) -> dict[str, Any]:
    code = source.split("\n")
    anchors = lines[:8]
    nearby = {
        i for n in anchors for i in range(max(1, n - 2), min(len(code), n + 2) + 1)
    }
    declarations = [
        (i, s.strip()[:200])
        for i, s in enumerate(code, 1)
        if DECLARATION.search(s[:500])
    ]
    primary = anchors[0] if anchors else 1
    before = [s for i, s in declarations if i <= primary]
    referenced = set(
        re.findall(r"\w+", " ".join(code[i - 1][:250] for i in sorted(nearby)))
    )
    related = [
        s
        for _, s in declarations
        if any(
            name in referenced
            for name in re.findall(
                r"\b(?:class|interface|def|function|const)\s+(\w+)", s
            )
        )
    ]
    return {
        "language": language(path),
        "imports": [s.strip()[:180] for s in code if IMPORT.match(s[:300])][:8],
        "declarations": list(
            dict.fromkeys(
                before[-4:]
                + related[:4]
                + [s for _, s in declarations if "interface " in s][:2]
            )
        ),
        "nearby": {str(i): code[i - 1][:240] for i in sorted(nearby)},
        "conventions": {
            "indentation": (
                "tabs"
                if any(s.startswith("\t") for s in code)
                else "spaces or unindented"
            ),
            "semicolon_examples": sum(s.rstrip().endswith(";") for s in code),
        },
    }
