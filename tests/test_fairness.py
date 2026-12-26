import numpy as np
import pytest
from helpers import MOVES, RULES
from inputs import mirror, random_inputs

from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step

SWAPPED = {c.NOBODY: c.NOBODY, c.PLAYER_1: c.PLAYER_2, c.PLAYER_2: c.PLAYER_1, c.DRAW: c.DRAW}


def mirrored_view(match, fighter):
    """What the same fight looks like in a mirror, with the players' numbers swapped."""
    m = match.copy()
    f = fighter[::-1].copy()
    f[:, c.X] = RULES[c.R_STAGE_WIDTH] - f[:, c.X]
    for column in (c.VX, c.FACING, c.SIDE, c.PUSH):
        f[:, column] *= -1
    for column in (c.PREV_INPUT, c.BUFFER_HELD):
        f[:, column] = mirror(f[:, column])
    m[c.WINS_1], m[c.WINS_2] = match[c.WINS_2], match[c.WINS_1]
    m[c.DOMAIN_OWNER] = SWAPPED[int(match[c.DOMAIN_OWNER])]
    m[c.WINNER] = SWAPPED[int(match[c.WINNER])]
    m[c.ROUND_RESULT] = SWAPPED[int(match[c.ROUND_RESULT])]
    return m, f


@pytest.mark.parametrize("seed", range(12))
def test_neither_side_has_an_advantage(seed):
    inputs = random_inputs(seed, 2500)
    match_a, fighter_a = new_state(RULES, [1])
    events = new_events(1)
    match_b, fighter_b = new_state(RULES, [1])
    for tick, (one, two) in enumerate(inputs):
        step(match_a, fighter_a, events, np.array([[one, two]]), RULES, MOVES)
        step(match_b, fighter_b, events, mirror(np.array([[two, one]])), RULES, MOVES)
        expected_match, expected_fighter = mirrored_view(match_a[0], fighter_a[0])
        assert (match_b[0] == expected_match).all(), f"match differs at tick {tick}"
        assert (fighter_b[0] == expected_fighter).all(), f"fighters differ at tick {tick}"


def test_side_by_side_matches_equal_matches_run_alone():
    count, ticks = 12, 1500
    inputs = np.stack([random_inputs(100 + i, ticks) for i in range(count)], axis=1)
    together = new_state(RULES, list(range(count)))
    all_events, one_event = new_events(count), new_events(1)
    alone = [new_state(RULES, [i]) for i in range(count)]
    for tick in range(ticks):
        step(*together, all_events, inputs[tick], RULES, MOVES)
        for i, (match, fighter) in enumerate(alone):
            step(match, fighter, one_event, inputs[tick, i : i + 1], RULES, MOVES)
            assert (together[0][i] == match[0]).all(), f"match {i}, tick {tick}"
            assert (together[1][i] == fighter[0]).all(), f"match {i}, tick {tick}"
            assert (all_events[i] == one_event[0]).all(), f"match {i}, tick {tick}"
