"""What the entry documents tell a reader to run or open exists.

Relative links resolve in every document a newcomer meets, and each quoted line that starts with
``rupture``, ``uv run rupture``, ``docker ... rupture`` or ``make``, or holds
``python -m rupture...``, names a real command, option, target or module.
It says nothing about whether the prose around them is true.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any

import pytest
import typer.main

from rupture.cli import app

ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS = sorted(
    [
        ROOT / "README.md",
        ROOT / "CONTRIBUTING.md",
        ROOT / "docs" / "DEPLOYMENT.md",
        *(ROOT / "docs" / "expert-questions").rglob("*.md"),
    ]
)
LINK = re.compile(r"\]\(([^)\s]+)\)")
# Quoted in order to say that it does not exist (docs/DEPLOYMENT.md).
SAID_TO_BE_ABSENT = {"rupture forecast simulate"}
CODE = re.compile(r"^ *```[^\n]*\n(.*?)^ *```|`([^`]+)`", re.S | re.M)


def slug(heading: str) -> str:
    """GitHub's anchor for a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading.replace("`", "").replace("*", ""))
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def broken_links(document: Path) -> list[str]:
    broken = []
    for target in LINK.findall(document.read_text(encoding="utf-8")):
        path, _, anchor = target.partition("#")
        if "://" in target or target.startswith("mailto:"):
            continue
        file = (document.parent / path).resolve() if path else document
        if not file.exists():
            broken.append(target)
        elif anchor and file.suffix == ".md":
            headings = re.findall(r"^#+ (.+)$", file.read_text(encoding="utf-8"), re.M)
            if anchor not in {slug(h) for h in headings}:
                broken.append(target)
    return broken


def quoted_code(text: str) -> list[str]:
    """Lines of code blocks, and code spans, with continuations joined and comments dropped."""
    lines: list[str] = []
    for block, span in CODE.findall(text):
        code = block.replace("\\\n", " ") if block else " ".join(span.split())
        lines += [line.split(" #")[0].strip() for line in code.splitlines()]
    return [line for line in lines if line]


def wrong_command(line: str) -> str | None:
    """Why the command in ``line`` could not run, or None."""
    if match := re.match(r"make ([a-z][a-z-]*)(?=\s|$)", line):
        makefiles = [ROOT / "Makefile", *(ROOT / "mk").glob("*.mk")]
        rules = "\n".join(f.read_text(encoding="utf-8") for f in makefiles)
        found = re.search(rf"^{re.escape(match[1])}:", rules, re.M)
        return None if found else f"no make target {match[1]}"
    if match := re.search(r"python -m (rupture[\w.]*)", line):
        return None if importlib.util.find_spec(match[1]) else f"no module {match[1]}"
    match = re.match(r"(?:docker .*\S )?(?:uv run )?rupture (.+)", line)
    if not match:
        return None
    command: Any = typer.main.get_command(app)
    words = match[1].split()
    # A placeholder (`<gate>`, `...`) ends the part that can be checked.
    while words and hasattr(command, "commands") and re.fullmatch(r"[a-z][a-z-]*", words[0]):
        child = command.commands.get(words[0])
        if child is None:
            return f"no command {words[0]!r} under {command.name!r}"
        command = child
        words.pop(0)
    known = {opt for p in command.params for opt in (*p.opts, *p.secondary_opts)} | {"--help"}
    for option in re.findall(r"(?<![\w-])--[a-z][\w-]*", " ".join(words)):
        if option not in known:
            return f"{command.name!r} has no option {option}"
    return None


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: str(p.relative_to(ROOT)))
def test_relative_links_resolve(document: Path) -> None:
    assert broken_links(document) == []


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: str(p.relative_to(ROOT)))
def test_quoted_commands_exist(document: Path) -> None:
    lines = quoted_code(document.read_text(encoding="utf-8"))
    wrong = [(line, why) for line in lines if (why := wrong_command(line))]
    assert [(line, why) for line, why in wrong if line not in SAID_TO_BE_ABSENT] == []


@pytest.mark.parametrize(
    "line",
    [
        "make no-such",
        "uv run rupture region lst",
        "rupture region show x --rot",
        "python -m rupture.no",
    ],
)
def test_a_wrong_command_is_found(line: str) -> None:
    assert wrong_command(line)


def test_a_code_block_inside_a_list_is_read() -> None:
    text = "3. Build:\n\n   ```bash\n   uv run rupture catalog \\\n     biuld\n   ```\n"
    assert [wrong_command(line) for line in quoted_code(text)] != [None]


def test_a_wrong_link_is_found(tmp_path: Path) -> None:
    page = tmp_path / "a.md"
    page.write_text("# One `b`\n[x](#one-b) [y](#two) [z](gone.md) [w](https://e.org)\n")
    assert broken_links(page) == ["#two", "gone.md"]
