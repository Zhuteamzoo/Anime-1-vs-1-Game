"""Advance the simulation by exactly one tick."""

import numpy as np

from sim.state import FIGHTER_HALF_WIDTH, SCENE_WIDTH, MatchState

WALK_SPEED = 384  # units per tick: 1.5 pixels per tick, 90 pixels per second


def step(state: MatchState, direction: np.ndarray) -> None:
    """Move each fighter. direction holds -1, 0 or 1 for each match."""
    move = np.sign(direction).astype(np.int32)
    state.x += move * WALK_SPEED
    np.clip(state.x, FIGHTER_HALF_WIDTH, SCENE_WIDTH - FIGHTER_HALF_WIDTH, out=state.x)
    state.facing[:] = np.where(move != 0, move, state.facing)
    state.tick += 1
