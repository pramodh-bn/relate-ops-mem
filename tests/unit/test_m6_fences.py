"""M6 fence check: code fences in the public documents are well formed.

A fence line is alone on its line (an opening fence may carry an info string, a closing
fence is bare), fences are balanced, and no fence marker shares a line with other text.
Born from the Codex review of PR #17: a closing fence glued to the next list item
(```` ```2. **Rebuild...** ````) left the rest of the section rendering as code.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_DOCS = (
    "README.md",
    "docs/INSTALL.md",
    "docs/HOW_TO_VALIDATE.md",
    "docs/VIDEO_SCRIPT.md",
    "docs/SUBMISSION.md",
)
_MARKER = re.compile(r"```|~~~")
_FENCE = re.compile(r"^\s*(```|~~~)([\w+-]*)\s*$")


def check_fences(markdown: str) -> list[str]:
    """Return problems (empty means well formed). Line numbers are 1-based."""
    problems: list[str] = []
    open_marker: str | None = None
    open_line = 0
    for n, line in enumerate(markdown.replace("\r\n", "\n").split("\n"), 1):
        if not _MARKER.search(line):
            continue
        m = _FENCE.match(line)
        if m is None:
            problems.append(f"line {n}: fence marker shares the line with other text: {line.strip()[:60]!r}")
            continue
        marker, info = m.group(1), m.group(2)
        if open_marker is None:
            open_marker, open_line = marker, n
        elif marker != open_marker:
            continue  # a different marker inside a block is plain content
        elif info:
            problems.append(f"line {n}: closing fence has an info string {info!r}")
        else:
            open_marker = None
    if open_marker is not None:
        problems.append(f"line {open_line}: fence opened and never closed")
    return problems


def test_fence_checker_flags_review_pattern():
    # The exact pattern from the review of e40dbe7: closing fence glued to the next step.
    broken = (
        "1. Step\n"
        "   ```powershell\n"
        "   run one\n"
        "   ```2. **Rebuild the test world and check it is identical.**\n"
        "   ```powershell\n"
        "   run two\n"
        "   ```\n"
    )
    problems = check_fences(broken)
    assert any("shares the line" in p and "line 4" in p for p in problems), problems
    assert check_fences(broken.replace("```2.", "```\n2.")) == []


def test_fence_checker_flags_unclosed_fence_at_end_of_file():
    problems = check_fences("text\n```powershell\nrun\n")
    assert problems == ["line 2: fence opened and never closed"]


def test_fence_checker_flags_closing_fence_with_info_string():
    assert check_fences("```powershell\nx\n```powershell\n") != []


def test_fence_checker_accepts_well_formed_blocks():
    assert check_fences("```powershell\na\n```\n\n   ~~~\nb\n   ~~~\n") == []


def test_committed_how_to_validate_at_review_head_is_flagged():
    """Records that the checker catches the reviewed document (content of e40dbe7, line 69)."""
    reviewed_line = "   ```2. **Rebuild the test world and check it is identical.**"
    assert check_fences("```powershell\nx\n" + reviewed_line + "\n") != []


@pytest.mark.parametrize("doc", PUBLIC_DOCS)
def test_public_doc_fences_are_well_formed(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    assert check_fences(text) == []
