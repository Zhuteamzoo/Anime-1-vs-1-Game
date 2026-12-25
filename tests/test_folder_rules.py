"""The simulation must never know that graphics, sound or a window exist."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PROJECT = {"sim", "data", "game", "render", "audio", "ai", "training", "tools", "tests"}
ALLOWED = {
    "sim": set(),
    "data": set(),
    "game": {"sim", "render", "audio", "ai"},
    "render": {"sim"},
    "audio": {"sim"},
    "ai": {"sim"},
    "training": {"sim", "ai"},
}
SIM_LIBRARIES = {"numpy", "numba", "dataclasses", "enum", "typing", "collections", "functools"}


def imports(source: str) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {name.name.split(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.add(node.module.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level > 1:
            found.add("import from outside the folder")
        elif isinstance(node, ast.Name) and node.id in {"__import__", "importlib"}:
            found.add(node.id)
    return found


def problems(folder: str, source: str) -> set[str]:
    found = imports(source) - {folder}
    if folder == "sim":
        return found - SIM_LIBRARIES
    return (found & PROJECT) - ALLOWED[folder]


@pytest.mark.parametrize("folder", ALLOWED)
def test_folder_dependencies(folder):
    for path in (ROOT / folder).rglob("*.py"):
        assert not problems(folder, path.read_text()), f"{path.relative_to(ROOT)} breaks the rules"


@pytest.mark.parametrize(
    "line", ["import pygame", "from moderngl import Context", "import render.hud", "import time"]
)
def test_the_check_catches_a_broken_rule(line):
    assert problems("sim", line)


def test_running_the_simulation_loads_no_graphics():
    code = (
        "import sys, sim.state, sim.step\n"
        "bad = {'pygame', 'moderngl', 'glcontext', 'render', 'audio', 'game'} & set(sys.modules)\n"
        "assert not bad, bad"
    )
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)
