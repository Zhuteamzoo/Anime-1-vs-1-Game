import numpy as np

from sim.state import FIGHTER_HALF_WIDTH, SCENE_WIDTH, UNITS_PER_PIXEL, new_state
from sim.step import WALK_SPEED, step


def walk(state, direction, ticks):
    for _ in range(ticks):
        step(state, np.full(len(state.x), direction, dtype=np.int8))


def test_position_is_whole_numbers():
    state = new_state()
    walk(state, 1, 10)
    assert UNITS_PER_PIXEL == 256
    assert state.x.dtype == np.int32
    assert state.x[0] == SCENE_WIDTH // 2 + 10 * WALK_SPEED
    assert state.tick == 10


def test_facing_follows_movement_and_stays_when_idle():
    state = new_state()
    walk(state, -1, 1)
    walk(state, 0, 5)
    assert state.facing[0] == -1


def test_fighter_stops_at_both_edges():
    state = new_state()
    walk(state, 1, 1000)
    assert state.x[0] == SCENE_WIDTH - FIGHTER_HALF_WIDTH
    walk(state, -1, 1000)
    assert state.x[0] == FIGHTER_HALF_WIDTH


def test_matches_do_not_affect_each_other():
    state = new_state(3)
    step(state, np.array([-1, 0, 1], dtype=np.int8))
    assert (state.x - SCENE_WIDTH // 2).tolist() == [-WALK_SPEED, 0, WALK_SPEED]
