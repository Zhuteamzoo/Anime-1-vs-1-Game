import time

import numpy as np
from helpers import MOVES, RULES
from inputs import random_inputs

from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step


def test_one_tick_for_one_match_averages_under_2_ms():
    ticks = 20_000
    inputs = random_inputs(3, ticks)
    match, fighter = new_state(RULES, [1])
    events = new_events(1)
    fresh = match.copy(), fighter.copy()
    spent = 0
    for tick in range(ticks):
        if match[0, c.PHASE] == c.OVER:
            match[:], fighter[:] = fresh
        row = inputs[tick : tick + 1].astype(np.int64)
        start = time.perf_counter_ns()
        step(match, fighter, events, row, RULES, MOVES)
        spent += time.perf_counter_ns() - start
    average_ms = spent / ticks / 1e6
    print(f"average tick: {average_ms:.4f} ms")
    assert average_ms < 2
