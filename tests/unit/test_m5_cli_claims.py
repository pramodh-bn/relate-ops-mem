"""M5 task 10.2 (unit): claim discipline of the CLI source and help texts.

Feature: m5-cli-demo.
Validates: Requirements 2.10, 8.1, 8.3, 8.6, 11.2, 11.5
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest

from opsmem.cli.main import COMMANDS, build_parser, main
from opsmem.gateway.render import find_forbidden

ROOT = Path(__file__).resolve().parents[2]
CLI_DIR = ROOT / "src" / "opsmem" / "cli"
SOURCES = sorted(CLI_DIR.glob("*.py")) + [ROOT / "src" / "opsmem" / "__main__.py"]

# The owner's word list, matched as whole words (same fragments as test_m4_render_claims).
OWNER_WORDS = re.compile(
    r"\b(" + "sa" + "fe|appro" + "ved|authori" + "zed|guaran" + "tee[ds]?" + r")\b", re.I
)
# Words that would present an output as a verdict (Requirement 8.6).
VERDICT_WORDS = re.compile(r"\b(pass|passed|fail|failed|certification)\b", re.I)


def test_source_files_found():
    assert len(SOURCES) >= 9 and all(p.is_file() for p in SOURCES)


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_cli_source_has_no_forbidden_wording(path):
    text = path.read_text(encoding="utf-8")
    assert find_forbidden(text) == [], f"{path.name}: forbidden wording in source"
    assert OWNER_WORDS.findall(text) == [], f"{path.name}: owner word in source"


def test_scanner_detects_forbidden_text():
    """Self-test: the scans are not vacuous."""
    bad = "this is " + "sa" + "fe and appro" + "ved"
    assert find_forbidden(bad)
    assert OWNER_WORDS.search(bad)
    assert not find_forbidden("advisory familiarity only")


def _help_texts() -> dict[str, str]:
    texts = {}
    out = io.StringIO()
    assert main(["--help"], stdout=out, stderr=io.StringIO()) == 0
    texts["(top)"] = out.getvalue()
    for name in COMMANDS:
        out = io.StringIO()
        assert main([name, "--help"], stdout=out, stderr=io.StringIO()) == 0
        texts[name] = out.getvalue()
    return texts


def test_every_subcommand_has_help():
    assert set(COMMANDS) == {"seed", "inspect", "check", "evaluate", "demo"}
    assert set(_help_texts()) == {"(top)", *COMMANDS}


@pytest.mark.parametrize("name", ["(top)", "seed", "inspect", "check", "evaluate", "demo"])
def test_help_text_is_advisory_and_clean(name):
    text = _help_texts()[name]
    assert text.strip()
    assert find_forbidden(text) == []
    assert OWNER_WORDS.findall(text) == []
    assert VERDICT_WORDS.findall(text) == []
    assert "advisory" in text.lower()


@pytest.mark.parametrize("name", sorted(COMMANDS))
def test_module_help_constant_is_advisory(name):
    help_text = COMMANDS[name].HELP
    assert find_forbidden(help_text) == []
    assert "advisory" in help_text.lower()


def test_parser_help_strings_clean():
    parser = build_parser(io.StringIO())
    assert find_forbidden(parser.format_help()) == []
