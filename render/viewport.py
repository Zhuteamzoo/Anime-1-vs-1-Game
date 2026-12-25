"""Largest whole-number enlargement of the game picture that fits a window."""

from dataclasses import dataclass

GAME_WIDTH = 480
GAME_HEIGHT = 270


@dataclass(frozen=True)
class Viewport:
    x: int
    y: int
    width: int
    height: int
    scale: int


def fit(pixel_width: int, pixel_height: int) -> Viewport:
    """Sizes are real screen pixels, not Retina points."""
    scale = max(1, min(pixel_width // GAME_WIDTH, pixel_height // GAME_HEIGHT))
    width, height = GAME_WIDTH * scale, GAME_HEIGHT * scale
    return Viewport((pixel_width - width) // 2, (pixel_height - height) // 2, width, height, scale)
