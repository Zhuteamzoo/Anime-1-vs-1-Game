"""Find and load files, both from source and inside the packaged app."""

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


def load_image(name: str) -> pygame.Surface:
    return pygame.image.load(root() / "render" / "sprites" / name)
