"""Find and load files, both from source and inside the packaged app."""

import json
import sys
from pathlib import Path

import pygame


def root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def load_shaders() -> dict[str, str]:
    folder = root() / "render" / "shaders"
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.[vf]*"))}


def load_skin(name: str) -> dict:
    """What skin.json says, plus one sprite sheet per player under "sheets"."""
    folder = root() / "skins" / name
    skin = json.loads((folder / "skin.json").read_text(encoding="utf-8"))
    skin["sheets"] = [pygame.image.load(folder / f"player_{p}.png") for p in (1, 2)]
    return skin
