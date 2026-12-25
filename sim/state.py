"""Match state: two int64 arrays with one slot per match."""

import numpy as np

from sim import columns as c


def reset_round(match, fighter, rules):
    """Put one match's fighters back at their starting places. Wins are kept."""
    centre = rules[c.R_STAGE_WIDTH] // 2
    half_gap = rules[c.R_START_GAP] // 2
    for p in range(2):
        f = fighter[p]
        previous = f[c.PREV_INPUT]
        f[:] = 0
        side = -1 if p == 0 else 1
        f[c.X] = centre + side * half_gap
        f[c.SIDE] = side
        f[c.FACING] = -side
        f[c.HEALTH] = rules[c.R_HEALTH]
        f[c.STATE] = c.IDLE
        f[c.MOVE] = c.NO_MOVE
        f[c.PREV_INPUT] = previous
    match[c.TIMER] = rules[c.R_ROUND_TICKS]
    match[c.PAUSE_LEFT] = 0
    match[c.PHASE] = c.FIGHT


def new_state(rules: np.ndarray, seeds) -> tuple[np.ndarray, np.ndarray]:
    """Return (match, fighter) arrays for one match per seed."""
    count = len(seeds)
    match = np.zeros((count, c.MATCH_COLUMNS), dtype=np.int64)
    fighter = np.zeros((count, 2, c.FIGHTER_COLUMNS), dtype=np.int64)
    for i in range(count):
        match[i, c.SEED] = seeds[i]
        match[i, c.ROUND] = 1
        reset_round(match[i], fighter[i], rules)
    return match, fighter
