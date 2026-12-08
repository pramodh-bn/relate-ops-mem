"""M6 claim discipline: public documents stay inside the ADR-007 narrowed claim.

Scanner-only tests (negative self-test, Properties 1 and 2) pass without the documents.
The document tests fail until README.md, docs/INSTALL.md, docs/VIDEO_SCRIPT.md and
docs/SUBMISSION.md exist (expected, Requirement 8).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis import assume

from opsmem.gateway.render import find_forbidden

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_DOCS = ("README.md", "docs/INSTALL.md", "docs/VIDEO_SCRIPT.md", "docs/SUBMISSION.md")

# Words the owner forbids, matched as whole words (split strings keep this source clean).
WORDS = re.compile(r"\b(" + "sa" + "fe|appro" + "ved|authori" + "zed|guaran" + "tee[ds]?" + r")\b", re.I)
PHRASES = (
    "is sa" + "fe", "sa" + "fe to", "appro" + "ved", "certi" + "fied", "guaran" + "teed",
    "validated " + "by", "authori" + "zed by", "production" + "-ready",
)
# Inputs for the generators of Property 2 (words that WORDS matches as whole words).
FORBIDDEN_WORDS = ("sa" + "fe", "appro" + "ved", "authori" + "zed", "guaran" + "tee",
                   "guaran" + "tees", "guaran" + "teed")

_PRIVACY_PATTERNS = (
    re.compile(r"[A-Za-z]:\\Users\\(?!<)[^\\\s`'\"]+", re.I),
    re.compile(r"/(?:home|Users)/(?!<)[A-Za-z0-9_.-]+/"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(?:api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}"),
)


def _lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def scan_text(text: str) -> list[str]:
    """Violations for one document: find_forbidden hits, owner-word hits, phrase hits.

    Sorted and unique. CRLF is normalized to LF first.
    """
    t = _lf(text)
    found = {f"forbidden:{x}" for x in find_forbidden(t)}
    found.update(f"word:{m.group(0).lower()}" for m in WORDS.finditer(t))
    low = t.lower()
    found.update(f"phrase:{p}" for p in PHRASES if p in low)
    return sorted(found)


def scan_privacy(text: str, host: str) -> list[str]:
    """Host name (case-insensitive, only when non-empty), user-profile paths, key or token patterns."""
    t = _lf(text)
    found: set[str] = set()
    if host and host.lower() in t.lower():
        found.add("host-name")
    for i, pat in enumerate(_PRIVACY_PATTERNS):
        if pat.search(t):
            found.add(f"pattern-{i}")
    return sorted(found)


def _read(rel: str) -> str:
    p = ROOT / rel
    assert p.is_file(), f"missing public document: {rel}"
    return (p.read_text(encoding="utf-8"))


def _host() -> str:
    r = subprocess.run(["hostname"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, f"hostname failed: {r.stderr!r}"
    return r.stdout.strip()


def _narrowed_claim() -> str:
    """The claim sentence of ADR-007, verbatim from docs/DECISION_RECORD.md."""
    adr = (ROOT / "docs/DECISION_RECORD.md").read_text(encoding="utf-8")
    marker = "Narrowed claim (as proposed in docs/M3_REPORT.md, owner accepted): "
    i = adr.index(marker) + len(marker)
    rest = adr[i:]
    m = re.search(r"\.(?:\s|$)", rest)
    assert m, "end of narrowed claim not found"
    return rest[: m.start()]


def _fenced_blocks(markdown: str) -> list[tuple[str, list[tuple[int, str]]]]:
    """(info string, [(line number, line)]) for each fenced block."""
    blocks: list[tuple[str, list[tuple[int, str]]]] = []
    info: str | None = None
    cur: list[tuple[int, str]] = []
    for n, line in enumerate(_lf(markdown).split("\n"), start=1):
        s = line.strip()
        if s.startswith("```"):
            if info is None:
                info, cur = s[3:].strip().lower(), []
            else:
                blocks.append((info, cur))
                info = None
            continue
        if info is not None:
            cur.append((n, line))
    return blocks


# --------------------------------------------------------------------------
# Scanner-only tests (pass without the documents)
# --------------------------------------------------------------------------

def test_scan_self_reports_forbidden_phrase_and_word():
    for p in PHRASES:
        assert scan_text(f"intro {p} outro"), p
    for w in FORBIDDEN_WORDS:
        assert scan_text(f"a {w.upper()} b"), w
    assert scan_text("advisory, not safety certification, separate normal authorization") == []


def test_scan_self_privacy_detects_host_path_and_token():
    assert scan_privacy("run on MyBox now", "mybox") == ["host-name"]
    assert scan_privacy("run on MyBox now", "") == []
    assert scan_privacy("C:\\Users\\alice\\repo", "zzhost")
    assert scan_privacy("C:\\Users\\<name>\\repo", "zzhost") == []
    assert scan_privacy("key = sk-" + "A" * 24, "zzhost")
    assert scan_privacy("plain text only", "zzhost") == []


@settings(max_examples=200, deadline=None)
@given(st.text(max_size=300))
def test_property_1_scan_deterministic_and_line_ending_independent(text):
    """Feature: m6-release-docs, Property 1: Claim scan is deterministic and line-ending independent.

    **Validates: Requirements 8.6**
    """
    first = scan_text(text)
    assert scan_text(text) == first
    assert first == sorted(set(first))
    # Normalize bare CR first so that LF -> CRLF replacement is the only change under test.
    lf_only = text.replace("\r\n", "\n").replace("\r", "\n")
    assert scan_text(lf_only.replace("\n", "\r\n")) == scan_text(lf_only)
    assert scan_text(text) == scan_text(lf_only)


_BENIGN = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789 \n", max_size=120)


@settings(max_examples=200, deadline=None)
@given(
    benign=_BENIGN,
    item=st.sampled_from(PHRASES + FORBIDDEN_WORDS),
    pos=st.integers(min_value=0, max_value=10_000),
    upper=st.booleans(),
)
def test_property_2_scan_detects_every_forbidden_phrase_and_word(benign, item, pos, upper):
    """Feature: m6-release-docs, Property 2: Claim scan detects every forbidden phrase and word.

    **Validates: Requirements 8.2, 8.5**
    """
    assume(scan_text(benign) == [])
    word = item.upper() if upper else item
    i = pos % (len(benign) + 1)
    text = benign[:i] + " " + word + " " + benign[i:]
    assert scan_text(text) != []
    assert scan_text(text.replace("\n", "\r\n")) != []


# --------------------------------------------------------------------------
# Document tests (fail until the documents exist)
# --------------------------------------------------------------------------

def test_public_docs_exist():
    missing = [d for d in PUBLIC_DOCS if not (ROOT / d).is_file()]
    assert missing == [], f"missing public documents: {missing}"


@pytest.mark.parametrize("doc", PUBLIC_DOCS)
def test_no_forbidden_wording(doc):
    assert scan_text(_read(doc)) == []


def test_narrowed_claim_verbatim():
    claim = _narrowed_claim()
    assert claim.startswith("in this synthetic setting, connected history adds harm detection")
    assert claim in _lf(_read("README.md"))


def test_required_phrases():
    low = _lf(_read("README.md")).lower()
    for phrase in ("advisory", "not safety certification", "not authorization",
                   "synthetic", "high review burden"):
        assert phrase in low, phrase


def test_license_referenced():
    text = _lf(_read("README.md"))
    assert "LICENSE" in text
    assert re.search(r"\bMIT\b", text)
    pending = re.compile(r"(?i)licen[cs]e[^.\n]{0,40}\b(pending|undecided|tbd|to be decided|not yet decided)\b"
                         r"|\b(pending|undecided|tbd)\b[^.\n]{0,40}licen[cs]e")
    assert pending.search(text) is None


@pytest.mark.parametrize("doc", PUBLIC_DOCS)
def test_privacy(doc):
    host = _host()
    assert scan_privacy(_read(doc), host) == []


def test_results_numbers():
    gate = json.loads((ROOT / "results/m3/scores/gate.json").read_text(encoding="utf-8"))
    main = gate["conditions"]["main"]
    inp = main["inputs"]
    scores = json.loads((ROOT / "results/m4/replay/scores.json").read_text(encoding="utf-8"))
    r1, r2 = scores["revisions"]["r1"], scores["revisions"]["r2"]

    def frac(d):
        return f"{d['numerator']}/{d['denominator']}"

    expected = {
        "gate outcome": main["outcome"],
        "recall": f"{inp['recall_num']}/{inp['recall_den']}",
        "warnings": f"{inp['warn_num']}/{inp['warn_den']}",
        "cm harm flags": str(inp["cm_harm_flags"]),
        "h0 harm flags": str(inp["h0_harm_flags"]),
        "c-prime": f"{inp['cprime_mismatches']}/{inp['cprime_checks']}",
        "sparse": gate["conditions"]["sparse"]["outcome"],
        "r1 rejected harmful": frac(r1["rejected_harmful"]),
        "r2 rejected harmful": frac(r2["rejected_harmful"]),
        "r1 permitted safe": frac(r1["permitted_safe"]),
        "r2 permitted safe": frac(r2["permitted_safe"]),
    }
    readme = _lf(_read("README.md"))
    m = re.search(r"(?ms)^## Results summary\s*$(.*?)(?=^## |\Z)", readme)
    assert m, "README has no '## Results summary' section"
    section = m.group(1)
    for what, value in expected.items():
        assert value in section, f"README Results summary lacks {what}: {value!r}"
    # Sanity of the source values themselves (Requirement 3.5).
    assert expected["gate outcome"] == "NARROW"
    assert expected["recall"] == "809/931" and expected["warnings"] == "128/204"
    assert expected["c-prime"] == "0/2400"
    assert expected["r1 rejected harmful"] == "0/2" and expected["r2 rejected harmful"] == "2/2"


def test_evidence_excerpts_verbatim():
    evidence = "\n".join(
        _lf(p.read_text(encoding="utf-8"))
        for p in sorted((ROOT / "results/m5/evidence").glob("*.stdout.txt"))
    )
    evidence_lines = {ln.rstrip() for ln in evidence.split("\n")}
    blocks = [b for b in _fenced_blocks(_read("README.md")) if b[0] == "text"]
    assert blocks, "README has no text excerpt blocks"
    bad = [
        f"README line {n}: {ln!r}"
        for _, lines in blocks
        for n, ln in lines
        if ln.strip() and ln.rstrip() not in evidence_lines
    ]
    assert bad == [], "excerpt lines not found verbatim in results/m5/evidence:\n" + "\n".join(bad)


# --------------------------------------------------------------------------
# Timeline of the submission cut (Requirements 6.1, 6.2)
# --------------------------------------------------------------------------

_SCENE_HEADER = ("Scene", "Start (s)", "End (s)", "Command", "On screen", "Narration")


def _split_row(line: str) -> list[str]:
    """Split a markdown table row on unescaped pipes; `\\|` stays a literal pipe."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def parse_scene_table(markdown: str) -> list[dict]:
    """Rows of the first table under the '## Submission cut' heading, up to the next heading."""
    lines = _lf(markdown).split("\n")
    start = next((i for i, ln in enumerate(lines) if ln.startswith("## Submission cut")), None)
    assert start is not None, "no '## Submission cut' section"
    section = []
    for ln in lines[start + 1:]:
        if ln.startswith("#"):
            break
        section.append(ln)
    hdr = next((i for i, ln in enumerate(section)
                if tuple(_split_row(ln)) == _SCENE_HEADER), None)
    assert hdr is not None, "scene table header not found"
    rows = []
    for ln in section[hdr + 2:]:  # skip the separator row
        if not ln.strip().startswith("|"):
            break
        cells = _split_row(ln)
        assert len(cells) == len(_SCENE_HEADER), f"bad column count: {ln!r}"
        rows.append({"scene": cells[0], "start": int(cells[1]), "end": int(cells[2]),
                     "narration": cells[5]})
    return rows


def check_timeline(rows: list[dict]) -> list[str]:
    problems = []
    if not rows:
        return ["no scenes"]
    if rows[0]["start"] != 0:
        problems.append("first start is not 0")
    for prev, cur in zip(rows, rows[1:]):
        if cur["start"] != prev["end"]:
            problems.append(f"gap or overlap before {cur['scene']}")
    for r in rows:
        if r["end"] <= r["start"]:
            problems.append(f"non-positive duration in {r['scene']}")
    if rows[-1]["end"] > 120:
        problems.append("last end exceeds 120 s")
    if sum(len(r["narration"].split()) for r in rows) > 260:
        problems.append("narration exceeds 260 words")
    return problems


def test_timeline_parser_flags_gap_and_overrun():
    table = (
        "## Submission cut (x)\n\n"
        "| Scene | Start (s) | End (s) | Command | On screen | Narration |\n"
        "|---|---|---|---|---|---|\n"
        "| 1 A | 0 | 10 | `a \\| b` | s | one two |\n"
        "| 2 B | 12 | 60 | none | s | three |\n"
        "| 3 C | 60 | 125 | none | s | four |\n"
        "\n## Next\n"
    )
    rows = parse_scene_table(table)
    assert [r["start"] for r in rows] == [0, 12, 60]
    problems = check_timeline(rows)
    assert "gap or overlap before 2 B" in problems
    assert "last end exceeds 120 s" in problems
    assert check_timeline(rows[:1]) == []


def test_submission_cut_timeline():
    rows = parse_scene_table(_read("docs/VIDEO_SCRIPT.md"))
    assert rows, "no scenes parsed"
    assert rows[0]["start"] == 0
    for prev, cur in zip(rows, rows[1:]):
        assert cur["start"] == prev["end"], f"{cur['scene']} starts at {cur['start']}, previous ends {prev['end']}"
    assert rows[-1]["end"] <= 120
    words = sum(len(r["narration"].split()) for r in rows)
    assert words <= 260, f"narration has {words} words"
