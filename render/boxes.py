"""The debug outlines, as plain rectangles."""

from render.particles import FLOOR_Y
from sim import columns as c
from sim.combat import can_be_struck, hitbox, hurtbox, is_active

PLAYER_COLORS = ((0.86, 0.42, 0.22), (0.20, 0.55, 0.82))
BODY_OUTLINE = (1.0, 1.0, 1.0, 1.0)
HURT_OUTLINE = (0.3, 1.0, 0.4, 1.0)
HIT_OUTLINE = (1.0, 0.2, 0.2, 1.0)


def screen_rect(box, camera: int):
    """(left, right, bottom, top) in units to (x, y, width, height) in game pixels."""
    left, right, bottom, top = (float(v) / c.UNITS_PER_PIXEL for v in box)
    return (round(left) - camera, round(FLOOR_Y - top), round(right - left), round(top - bottom))


def outline(rect, color):
    x, y, w, h = rect
    return [
        ((x, y, w, 1), color),
        ((x, y + h - 1, w, 1), color),
        ((x, y, 1, h), color),
        ((x + w - 1, y, 1, h), color),
    ]


def outline_rects(fighter, rules, moves, camera: int, show: set[str]):
    """The body, hurt and hit boxes chosen with keys 1 to 3."""
    result = []
    for f in fighter:
        if "body" in show:
            result += outline(screen_rect(hurtbox(f, rules), camera), BODY_OUTLINE)
        if "hurt" in show and can_be_struck(f, rules):
            result += outline(screen_rect(hurtbox(f, rules), camera), HURT_OUTLINE)
        if "hit" in show and is_active(f, moves):
            result += outline(screen_rect(hitbox(f, rules, moves), camera), HIT_OUTLINE)
    return result
