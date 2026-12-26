"""The three small orbs that always circle Big Orb Guy, kept close so they never look like
attacks."""

import math

from sim import columns as c

NAMES = ("orb_green", "orb_blue", "orb_red")
WIDE, DEEP = 13.0, 4.0  # pixels from his middle, across and toward the viewer
TURNS_PER_SECOND = 0.35


def centre_height(f) -> float:
    """Chest height, in pixels above the feet."""
    if f[c.STATE] in (c.DOWN, c.DEFEATED):
        return 12.0
    return 24.0 if f[c.CROUCHING] else 35.0


def orbs(f, seconds: float):
    """(name, across, up, in front) for each orb, measured from the feet."""
    middle = centre_height(f)
    result = []
    for i, name in enumerate(NAMES):
        turn = (seconds * TURNS_PER_SECOND + i / len(NAMES)) * math.tau
        up = middle - DEEP * math.sin(turn) + 1.5 * math.sin(seconds * 2 + i * 2)
        result.append((name, WIDE * math.cos(turn), up, math.sin(turn) > 0))
    return result
