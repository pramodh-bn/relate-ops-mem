"""M6 Command_Scan: every OpsMem or pip command shown in the public documents must exist.

Scanner functions (pure, built from the real parser):
  extract_commands(markdown) -> normalized command lines from command blocks (design D5)
  validate_command(line)     -> list of problems (empty means valid)
  OPTION_TABLE               -> subcommand -> option strings, read from build_parser()

Validates: Requirements 9.1 to 9.8 of .kiro/specs/m6-release-docs.
"""

from __future__ import annotations

import argparse
import io
import re
import shlex
import tomllib
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.cli.common import UsageError
from opsmem.cli.main import _HelpExit, build_parser

ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Option table, derived from the real parser (never hand-written)
# ---------------------------------------------------------------------------

_PARSER = build_parser(io.StringIO())


def _subparsers() -> dict[str, argparse.ArgumentParser]:
    for action in _PARSER._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    raise AssertionError("build_parser() has no subcommands")


def _build_specs() -> dict[str, list[dict]]:
    specs: dict[str, list[dict]] = {}
    for name, sub in _subparsers().items():
        items = []
        for a in sub._actions:
            if isinstance(a, argparse._HelpAction) or not a.option_strings:
                continue
            items.append(
                {
                    "opt": max(a.option_strings, key=len),
                    "flag": a.nargs == 0,
                    "is_int": a.type is int,
                    "required": bool(a.required),
                }
            )
        specs[name] = items
    return specs


SPECS = _build_specs()
OPTION_TABLE: dict[str, set[str]] = {
    name: {s for a in sub._actions for s in a.option_strings}
    for name, sub in _subparsers().items()
}

# ---------------------------------------------------------------------------
# Scanner
# ---------------------------------------------------------------------------

COMMAND_LANGS = {"powershell", "bash", "sh", "console"}
UNTESTED_MARK = "<!-- untested -->"
PLACEHOLDER_VALUE = "1"  # valid for both str and int options

_INTERP = r"(?:py(?:\s+-3(?:\.\d+)?)?|(?:[^\s\"']*[\\/])?python[\d.]*(?:\.exe)?)"
_PATH = r"(?:[^\s\"']*[\\/])?"
_OPSMEM_RE = re.compile(
    rf"^(?:&\s+)?(?:{_INTERP}\s+-m\s+opsmem|{_PATH}opsmem(?:\.exe)?)(?=\s|$)"
)
_PIP_RE = re.compile(
    rf"^(?:&\s+)?(?:{_INTERP}\s+-m\s+pip|{_PATH}pip(?:\.exe)?)\s+install(?=\s|$)"
)
_PROMPT_RE = re.compile(r"^(?:\$ |PS> )")


def _strip_prompt(line: str) -> str:
    line = line.strip()
    return _PROMPT_RE.sub("", line, count=1).lstrip()


def _trim_pipe(text: str) -> str:
    """Drop everything from the first unquoted pipe onward."""
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch == "|":
            return text[:i].rstrip()
    return text.rstrip()


def _classify(line: str) -> tuple[str, str] | None:
    """Return ('opsmem'|'pip', argument text) for a command line, else None."""
    text = _trim_pipe(_strip_prompt(line))
    for kind, rx in (("opsmem", _OPSMEM_RE), ("pip", _PIP_RE)):
        m = rx.match(text)
        if m:
            return kind, text[m.end():].strip()
    return None


def _normalize(line: str) -> str | None:
    hit = _classify(line)
    if hit is None:
        return None
    kind, rest = hit
    head = "opsmem" if kind == "opsmem" else "pip install"
    return f"{head} {rest}".rstrip()


_FENCE_RE = re.compile(r"^\s*(```+|~~~+)\s*([^\s`]*)")


def extract_commands(markdown: str) -> list[str]:
    """Normalized command lines of the command blocks of a markdown document."""
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    found: list[str] = []
    pending_untested = False
    in_fence = False
    scan_block = False
    fence_char = ""
    block: list[str] = []

    def flush() -> None:
        joined: list[str] = []
        carry = ""
        for raw in block:
            piece = raw.rstrip()
            if piece.endswith("`") or piece.endswith("\\"):
                carry += piece[:-1].rstrip() + " "
                continue
            joined.append((carry + piece.lstrip() if carry else piece))
            carry = ""
        if carry:
            joined.append(carry.rstrip())
        for item in joined:
            norm = _normalize(item)
            if norm is not None:
                found.append(norm)

    for line in lines:
        m = _FENCE_RE.match(line)
        if not in_fence:
            if m:
                lang = m.group(2).lower()
                in_fence = True
                fence_char = m.group(1)[0]
                scan_block = lang in COMMAND_LANGS and not pending_untested
                pending_untested = False
                block = []
            elif line.strip() == UNTESTED_MARK:
                pending_untested = True
            elif line.strip():
                pending_untested = False
        else:
            if m and m.group(1)[0] == fence_char and not m.group(2):
                if scan_block:
                    flush()
                in_fence = False
                scan_block = False
            elif scan_block:
                block.append(line)
    return found


def _pip_extras() -> set[str]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return set(data.get("project", {}).get("optional-dependencies", {}))


def _tokens(rest: str) -> list[str]:
    out = []
    for tok in shlex.split(rest, posix=False):
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "'\"":
            tok = tok[1:-1]
        if re.search(r"<[^<>]*>", tok) or tok.startswith("$"):
            tok = PLACEHOLDER_VALUE
        out.append(tok)
    return out


def _validate_pip(tokens: list[str]) -> list[str]:
    if tokens == ["-r", "requirements-dev.txt"] or tokens == ["-e", "."]:
        return []
    if len(tokens) == 2 and tokens[0] == "-e":
        m = re.fullmatch(r"\.\[([^\]]*)\]", tokens[1])
        if m:
            wanted = {e.strip() for e in m.group(1).split(",") if e.strip()}
            missing = sorted(wanted - _pip_extras())
            if missing:
                return [f"pip extra not in pyproject.toml: {', '.join(missing)}"]
            return [] if wanted else ["pip install names an empty extra"]
    return [f"pip install target not allowed: {' '.join(tokens)}"]


def validate_command(line: str) -> list[str]:
    """Problems for one 'opsmem ...' or 'pip install ...' line (empty list: valid)."""
    hit = _classify(line)
    if hit is None:
        return [f"not an opsmem or pip install command: {line!r}"]
    kind, rest = hit
    try:
        tokens = _tokens(rest)
    except ValueError as exc:
        return [f"cannot tokenize {line!r}: {exc}"]
    if kind == "pip":
        return _validate_pip(tokens)
    if not tokens:
        return ["missing subcommand"]
    if tokens[0] in ("-h", "--help"):
        return []
    sub = tokens[0]
    if sub not in OPTION_TABLE:
        return [f"unknown subcommand: {sub}"]
    problems = []
    for tok in tokens[1:]:
        if tok.startswith("-") and not re.fullmatch(r"-\d+", tok):
            name = tok.split("=", 1)[0]
            if name not in OPTION_TABLE[sub]:
                problems.append(f"unknown option for {sub}: {name}")
    if problems:
        return problems
    try:
        _PARSER.parse_args(tokens)
    except _HelpExit:
        pass
    except UsageError as exc:
        problems.append(f"usage error: {exc}")
    return problems


# ---------------------------------------------------------------------------
# Scanner-only example tests
# ---------------------------------------------------------------------------


def test_option_table_comes_from_parser() -> None:
    assert set(OPTION_TABLE) == {"seed", "inspect", "check", "evaluate", "demo"}
    assert "--scenario" in OPTION_TABLE["demo"]
    assert "--contract-revision" in OPTION_TABLE["check"]
    assert "--scenario" not in OPTION_TABLE["check"]


def test_extract_conventions() -> None:
    doc = "\r\n".join(
        [
            "```powershell",
            "PS> python -m opsmem demo --scenario familiar_harm | Select-Object -Last 25",
            "$ opsmem evaluate",
            "python -m opsmem.fixtures verify --out fixtures/m1",
            "pip install -e .",
            "```",
            "```text",
            "opsmem demo --nope",
            "```",
            "<!-- untested -->",
            "```bash",
            "opsmem inspect --bogus",
            "```",
            "```powershell",
            "python -m opsmem seed `",
            "  --out <dir>",
            "```",
        ]
    )
    assert extract_commands(doc) == [
        "opsmem demo --scenario familiar_harm",
        "opsmem evaluate",
        "pip install -e .",
        "opsmem seed --out <dir>",
    ]


def test_validate_positive_examples() -> None:
    assert validate_command("python -m opsmem demo --scenario familiar_harm --json") == []
    assert validate_command(
        r"opsmem seed --out $env:TEMP\store"
    ) == []
    assert validate_command(
        "opsmem check --store <dir> --state s.json --procedure-version v --contract-revision 2"
    ) == []
    assert validate_command("pip install -r requirements-dev.txt") == []


def test_negative_self_test() -> None:
    assert validate_command("python -m opsmem frobnicate")
    assert validate_command("python -m opsmem demo --nope")
    assert validate_command("opsmem check --store <dir>")  # required options missing
    assert validate_command("pip install requests")
    assert validate_command("pip install -e .[no_such_extra]")


# ---------------------------------------------------------------------------
# Document tests (fail until the documents exist)
# ---------------------------------------------------------------------------

DOCS = ["README.md", "docs/INSTALL.md", "docs/HOW_TO_VALIDATE.md", "docs/VIDEO_SCRIPT.md"]


def _read(rel: str) -> str:
    path = ROOT / rel
    assert path.is_file(), f"missing document: {rel}"
    return path.read_bytes().decode("utf-8")


@pytest.mark.parametrize("rel", DOCS)
def test_commands_exist_in_cli(rel: str) -> None:
    failures = []
    for cmd in extract_commands(_read(rel)):
        for problem in validate_command(cmd):
            failures.append(f"{rel}: {cmd!r}: {problem}")
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("rel", DOCS)
def test_every_scanned_document_yields_commands(rel: str) -> None:
    """Non-vacuous scan: a document with no extracted command (for example, untagged fences) fails."""
    assert extract_commands(_read(rel)), f"{rel}: the scan extracted no opsmem or pip install command"


def test_readme_and_script_have_commands() -> None:
    readme = extract_commands(_read("README.md"))
    script = extract_commands(_read("docs/VIDEO_SCRIPT.md"))
    assert readme, "README.md has no scanned command line"
    assert script, "docs/VIDEO_SCRIPT.md has no scanned command line"
    shown = {c.split()[1] for c in readme if c.startswith("opsmem ") and len(c.split()) > 1}
    missing = {"demo", "evaluate", "seed", "inspect", "check"} - shown
    assert not missing, f"README does not show commands: {sorted(missing)}"


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

_VALUE = st.from_regex(r"[A-Za-z][A-Za-z0-9_.]{0,11}", fullmatch=True)


@st.composite
def option_parts(draw, sub: str) -> list[str]:
    parts: list[list[str]] = []
    for spec in SPECS[sub]:
        if not spec["required"] and not draw(st.booleans()):
            continue
        if spec["flag"]:
            parts.append([spec["opt"]])
        elif spec["is_int"]:
            parts.append([spec["opt"], str(draw(st.integers(0, 999)))])
        else:
            parts.append([spec["opt"], draw(_VALUE)])
    parts = draw(st.permutations(parts))
    return [tok for p in parts for tok in p]


@st.composite
def valid_args(draw) -> tuple[str, list[str]]:
    sub = draw(st.sampled_from(sorted(SPECS)))
    return sub, draw(option_parts(sub))


_PREFIXES = ["python -m opsmem", ".venv312\\Scripts\\python.exe -m opsmem", "py -3.12 -m opsmem", "opsmem"]
_PROMPTS = ["", "$ ", "PS> "]
_EOLS = ["\n", "\r\n"]
_PIPES = ["", " | Select-Object -Last 25", " | Select-Object -First 3"]


@settings(max_examples=150, deadline=None)
@given(
    args=valid_args(),
    prefix=st.sampled_from(_PREFIXES),
    prompt=st.sampled_from(_PROMPTS),
    eol=st.sampled_from(_EOLS),
    pipe=st.sampled_from(_PIPES),
)
def test_property_3_extraction_ignores_prefix_prompt_eol_pipe(args, prefix, prompt, eol, pipe) -> None:
    """Feature: m6-release-docs, Property 3: Command extraction ignores prefix, prompt, line endings and trailing pipes.

    **Validates: Requirements 9.1, 9.4, 9.6**
    """
    sub, rest = args
    body = " ".join([sub, *rest])
    expected = f"opsmem {body}"
    line = f"{prompt}{prefix} {body}{pipe}"
    doc = eol.join(
        [
            "```text", line, "```",
            "<!-- untested -->", "```bash", line, "```",
            "```powershell", line, "```",
            "```text", line, "```",
        ]
    )
    assert extract_commands(doc) == [expected]


@settings(max_examples=150, deadline=None)
@given(args=valid_args(), prefix=st.sampled_from(_PREFIXES))
def test_property_4_validation_accepts_parser_valid_commands(args, prefix) -> None:
    """Feature: m6-release-docs, Property 4: Command validation agrees with the parser (valid side).

    **Validates: Requirements 9.2, 9.3, 9.5**
    """
    sub, rest = args
    assert validate_command(" ".join([prefix, sub, *rest])) == []
    # agreement with the parser itself
    _PARSER.parse_args([sub, *rest])


@settings(max_examples=150, deadline=None)
@given(
    args=valid_args(),
    bad_opt=st.from_regex(r"--[a-z]{3,10}", fullmatch=True),
    bad_sub=st.from_regex(r"[a-z]{3,10}", fullmatch=True),
    prefix=st.sampled_from(_PREFIXES),
)
def test_property_4_validation_rejects_unknown_option_or_subcommand(args, bad_opt, bad_sub, prefix) -> None:
    """Feature: m6-release-docs, Property 4: Command validation agrees with the parser (invalid side).

    **Validates: Requirements 9.2, 9.3, 9.5**
    """
    sub, rest = args
    if bad_opt not in OPTION_TABLE[sub]:
        assert validate_command(" ".join([prefix, sub, *rest, bad_opt, "x"]))
    if bad_sub not in OPTION_TABLE:
        assert validate_command(" ".join([prefix, bad_sub, *rest]))
