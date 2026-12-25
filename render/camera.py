"""Which part of the stage is on screen. Looks at the fighters, never changes them."""

from render.viewport import GAME_WIDTH


def camera_left(x_0: float, x_1: float, stage_width: float) -> int:
    """Left edge of the view in game pixels: centred on the fighters, inside the stage."""
    return round(min(max((x_0 + x_1) / 2 - GAME_WIDTH / 2, 0), stage_width - GAME_WIDTH))
