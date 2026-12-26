"""Choices remembered between sessions."""

import json
from pathlib import Path

DEFAULTS = {"reduce_flashes": False, "reduce_shake": False, "mute": False}
PATH = Path.home() / "Library" / "Application Support" / "FightingGame" / "settings.json"


def load(path: Path = PATH) -> dict[str, bool]:
    """A missing or damaged file means the defaults."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    return {
        name: saved[name] if isinstance(saved.get(name), bool) else default
        for name, default in DEFAULTS.items()
    }


def save(settings: dict[str, bool], path: Path = PATH) -> None:
    """Not being able to save must never stop the game."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=1) + "\n", encoding="utf-8")
    except OSError as error:
        print(f"settings not saved: {error}")
