"""Seeded random button presses, held for a few ticks like a real player's."""

import numpy as np

from sim import columns as c

CHOICES = [
    0,
    c.IN_LEFT,
    c.IN_RIGHT,
    c.IN_UP,
    c.IN_UP | c.IN_LEFT,
    c.IN_UP | c.IN_RIGHT,
    c.IN_DOWN,
    c.IN_DOWN | c.IN_LEFT,
    c.IN_DOWN | c.IN_RIGHT,
    c.IN_LIGHT,
    c.IN_HEAVY,
    c.IN_DOWN | c.IN_LIGHT,
    c.IN_DOWN | c.IN_HEAVY,
    c.IN_UP | c.IN_LIGHT,
    c.IN_UP | c.IN_RIGHT | c.IN_HEAVY,
    c.IN_THROW,
    c.IN_SPECIAL,
    c.IN_DOWN | c.IN_SPECIAL,
    c.IN_SUPER,
    c.IN_DASH,
    c.IN_DASH | c.IN_LEFT,
    c.IN_DASH | c.IN_RIGHT,
]


def random_inputs(seed: int, ticks: int) -> np.ndarray:
    """int64 [ticks, 2]"""
    rng = np.random.default_rng(seed)
    out = np.zeros((ticks, 2), dtype=np.int64)
    for player in range(2):
        tick = 0
        while tick < ticks:
            held = int(rng.integers(1, 20))
            out[tick : tick + held, player] = CHOICES[rng.integers(len(CHOICES))]
            tick += held
    return out


def mirror(buttons: np.ndarray) -> np.ndarray:
    """Swap left and right."""
    left = buttons & c.IN_LEFT
    right = buttons & c.IN_RIGHT
    return (buttons & ~(c.IN_LEFT | c.IN_RIGHT)) | (left << 1) | (right >> 1)
