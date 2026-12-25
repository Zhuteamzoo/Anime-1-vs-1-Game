from helpers import RULES, UNIT, Duel

from sim import columns as c

LEFT, RIGHT, UP, DOWN, DASH = c.IN_LEFT, c.IN_RIGHT, c.IN_UP, c.IN_DOWN, c.IN_DASH


def moved(duel, start):
    return (duel.a[c.X] - start) / UNIT


def test_state_is_int64_whole_numbers():
    duel = Duel()
    assert duel.match.dtype == duel.fighter.dtype == "int64"
    assert UNIT == 256


def test_walk_speeds_forward_and_back():
    duel = Duel()
    start = duel.a[c.X]
    duel.tick(RIGHT, count=10)
    assert moved(duel, start) == 20
    start = duel.a[c.X]
    duel.tick(LEFT, count=10)
    assert moved(duel, start) == -15


def test_crouch_lowers_the_body_and_stops_walking():
    duel = Duel()
    start = duel.a[c.X]
    duel.tick(DOWN | RIGHT, count=5)
    assert moved(duel, start) == 0
    assert duel.a[c.CROUCHING] == 1


def test_dash_lasts_14_ticks_toward_held_direction_or_forward():
    for buttons, expected in ((DASH, 56), (DASH | LEFT, -56)):
        duel = Duel()
        start = duel.a[c.X]
        duel.tick(buttons)
        duel.tick(count=13)
        assert moved(duel, start) == expected
        assert duel.a[c.STATE] == c.DASH
        duel.tick()
        assert duel.a[c.STATE] == c.IDLE
        assert moved(duel, start) == expected


def test_holding_dash_does_not_repeat():
    duel = Duel()
    start = duel.a[c.X]
    duel.tick(DASH, count=40)
    assert moved(duel, start) == 56


def test_jump_rises_and_lands():
    duel = Duel()
    heights = []
    duel.tick(UP | RIGHT)
    while duel.a[c.STATE] == c.JUMP:
        heights.append(duel.a[c.Y])
        duel.tick()
    assert 72 < max(heights) / UNIT < 74
    assert len(heights) == 40  # y is above zero for 40 ticks and lands on the 41st
    assert duel.a[c.Y] == duel.a[c.VY] == duel.a[c.VX] == 0


def test_walls_stop_fighters():
    for button, wall in ((LEFT, 14), (RIGHT, 960 - 14)):
        duel = Duel(gap=100)
        for _ in range(900):
            duel.tick(button, button)
        edge = min if button == LEFT else max
        assert edge(duel.a[c.X], duel.b[c.X]) == wall * UNIT


def test_bodies_push_apart_equally():
    duel = Duel(gap=30)
    middle = duel.a[c.X] + duel.b[c.X]
    duel.tick(RIGHT, LEFT, count=30)
    assert duel.b[c.X] - duel.a[c.X] == 28 * UNIT
    assert duel.a[c.X] + duel.b[c.X] == middle


def test_bodies_in_a_corner_do_not_overlap():
    duel = Duel(gap=28, at=14)
    duel.tick(count=1)
    duel.tick(0, LEFT, count=30)
    assert duel.a[c.X] == 14 * UNIT
    assert duel.b[c.X] == 42 * UNIT


def test_fighters_cannot_separate_beyond_the_limit_and_nobody_is_dragged():
    duel = Duel(gap=430)
    start_b = duel.b[c.X]
    duel.tick(LEFT, count=60)
    assert duel.b[c.X] - duel.a[c.X] == RULES[c.R_MAX_SEPARATION]
    assert duel.b[c.X] == start_b


def test_jumping_over_swaps_sides_and_facing():
    duel = Duel(gap=30)
    duel.tick(UP | RIGHT)
    duel.tick(RIGHT, count=60)
    assert duel.a[c.X] > duel.b[c.X]
    assert (duel.a[c.FACING], duel.b[c.FACING]) == (-1, 1)
