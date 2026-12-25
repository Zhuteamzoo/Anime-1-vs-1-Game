"""Small helpers for driving one match in tests."""

import numpy as np

from game.data_files import load_config
from sim import columns as c
from sim.state import new_state
from sim.step import step
from sim.tables import build

CONFIG = load_config()
RULES, MOVES = build(CONFIG)
UNIT = c.UNITS_PER_PIXEL


class Duel:
    def __init__(self, gap=None, at=None, seed=1):
        self.match, self.fighter = new_state(RULES, [seed])
        self.m = self.match[0]
        self.a = self.fighter[0, 0]
        self.b = self.fighter[0, 1]
        if gap is not None:
            self.place(at if at is not None else 480 - gap / 2, gap)

    def place(self, left_x, gap):
        """Put player 1 at left_x and player 2 gap pixels to the right."""
        self.a[c.X] = int(left_x * UNIT)
        self.b[c.X] = int((left_x + gap) * UNIT)

    def tick(self, one=0, two=0, count=1):
        for _ in range(count):
            step(self.match, self.fighter, np.array([[one, two]], dtype=np.int64), RULES, MOVES)
