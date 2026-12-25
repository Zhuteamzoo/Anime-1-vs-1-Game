"""Match state. One array slot per match, whole numbers only."""

from dataclasses import dataclass

import numpy as np

TICKS_PER_SECOND = 60
UNITS_PER_PIXEL = 256

# Milestone 0 test scene: one screen wide. The real 960-pixel stage arrives in milestone 1.
SCENE_WIDTH = 480 * UNITS_PER_PIXEL
FIGHTER_HALF_WIDTH = 14 * UNITS_PER_PIXEL


@dataclass
class MatchState:
    """All positions are in units (256 to a pixel)."""

    x: np.ndarray  # int32, centre of the fighter
    facing: np.ndarray  # int8, 1 is right and -1 is left
    tick: int = 0


def new_state(matches: int = 1) -> MatchState:
    return MatchState(
        x=np.full(matches, SCENE_WIDTH // 2, dtype=np.int32),
        facing=np.ones(matches, dtype=np.int8),
    )
