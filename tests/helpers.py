"""Small helpers for driving one match in tests."""

import numpy as np

from game.data_files import load_config
from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step
from sim.tables import build

CONFIG = load_config()
RULES, MOVES = build(CONFIG)
MOVES_0 = MOVES[0]
UNIT = c.UNITS_PER_PIXEL


class Duel:
    def __init__(self, gap=None, at=None, seed=1):
        self.match, self.fighter = new_state(RULES, [seed])
        self.events = new_events(1)
        self.m = self.match[0]
        self.log = []  # every event so far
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
            inputs = np.array([[one, two]], dtype=np.int64)
            step(self.match, self.fighter, self.events, inputs, RULES, MOVES)
            row = self.events[0]
            self.log += [tuple(int(v) for v in e) for e in row if e[c.E_KIND] != c.NO_EVENT]

    def thaw(self, one=0, two=0):
        """Play through a freeze, if there is one. Returns how many ticks it lasted."""
        ticks = 0
        while self.m[c.FREEZE] > 0:
            self.tick(one, two)
            ticks += 1
        return ticks

    def until(self, kind, one=0, two=0, limit=120):
        """Tick until an event of this kind happens and return it. Raise if it never does."""
        for _ in range(limit):
            seen = len(self.log)
            self.tick(one, two)
            for event in self.log[seen:]:
                if event[c.E_KIND] == kind:
                    return event
        raise AssertionError(f"event {kind} did not happen in {limit} ticks")

    def count(self, kind):
        return sum(event[c.E_KIND] == kind for event in self.log)
