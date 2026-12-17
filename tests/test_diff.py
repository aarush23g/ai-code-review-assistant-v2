import pytest

from app.review.chunker import build_review_chunks
from app.review.context import extract_context
from app.review.diff_parser import filter_reviewable_files
from app.review.line_mapper import extract_added_lines_from_patch
from app.schemas.github import PullRequestFile


@pytest.mark.parametrize(
    "file,lang,source,symbol",
    [
        (
            "a.py",
            "Python",
            "from math import sqrt\nclass Tax:\n    def total(self):\n        return 1",
            "def total",
        ),
        (
            "a.js",
            "JavaScript",
            "import x from 'x';\nfunction total() {\n return 1;",
            "function total",
        ),
        (
            "a.ts",
            "TypeScript",
            "import { T } from './t';\ninterface Price {}\nconst total = () => 1;",
            "interface Price",
        ),
        (
            "A.java",
            "Java",
            "package demo;\nclass Price {\n public int total() {\n return 1;",
            "class Price",
        ),
    ],
)
def test_context(file, lang, source, symbol):
    n = len(source.splitlines())
    hints = extract_context(file, source, [n])
    assert hints["language"] == lang and hints["imports"]
    assert any(symbol in s for s in hints["declarations"])
    assert hints["nearby"][str(n)] == source.splitlines()[-1]
    assert hints["conventions"]["indentation"]


def test_patch():
    patch = "@@ -4,2 +4,2 @@\n same\n-old\n+new\n\\ No newline at end of file\n@@ -9,0 +10 @@\n+++index"
    assert extract_added_lines_from_patch(patch) == {5, 10}
    f = PullRequestFile(
        filename="new.py", previous_filename="old.py", status="renamed", patch=patch
    )
    files = filter_reviewable_files([f])
    assert files[0].previous_filename == "old.py"
    assert [n for c in build_review_chunks(files, 12) for n in c.changed_lines] == [
        5,
        10,
    ]
    assert not filter_reviewable_files([f], max_patch_chars=10)
    assert not filter_reviewable_files([f], ignored_paths=["*.py"])


@pytest.mark.parametrize(
    "name,patch,status",
    [
        ("a.py", None, "modified"),
        ("a.py", "", "added"),
        ("a.py", "@@ -0,0 +1,2 @@\n+x", "added"),
        ("a.py", "@@ -0,0 +1 @@\n+x", "removed"),
        ("a.bin", "@@ -0,0 +1 @@\n+x", "added"),
        ("generated/a.ts", "@@ -0,0 +1 @@\n+x", "added"),
        ("a.py", "Binary files differ", "modified"),
    ],
)
def test_skip(name, patch, status):
    assert not filter_reviewable_files(
        [PullRequestFile(filename=name, patch=patch, status=status)]
    )


def test_omitted_whole_hunk():
    file = PullRequestFile(
        filename="a.py",
        status="modified",
        patch="@@ -0,0 +1 @@\n+x",
        additions=1,
        deletions=2,
    )
    assert not filter_reviewable_files([file])


def test_related_helper():
    code = "def run():\n    return total()\n\ndef total():\n    return 1"
    assert "def total():" in extract_context("a.py", code, [2])["declarations"]
