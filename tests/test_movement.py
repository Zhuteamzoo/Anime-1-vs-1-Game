import pytest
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


# Dashing again


@pytest.mark.parametrize("early", range(2, 15))
def test_dash_pressed_at_any_time_in_a_dash_follows_with_no_gap(early):
    duel = Duel(gap=300)
    start = duel.a[c.X]
    duel.tick(DASH)
    for tick in range(1, 28):
        duel.tick(DASH if tick == early else 0)
        assert duel.a[c.STATE] == c.DASH
    assert moved(duel, start) == 28 * 4
    duel.tick(count=20)
    assert duel.count(c.EV_DASH) == 2  # one press, one dash


def test_a_remembered_dash_keeps_its_own_direction():
    duel = Duel(gap=300)
    start = duel.a[c.X]
    duel.tick(DASH)
    duel.tick()
    duel.tick(DASH | LEFT)
    duel.tick(count=25)
    assert duel.count(c.EV_DASH) == 2
    assert moved(duel, start) == 0


@pytest.mark.parametrize("button", [c.IN_LIGHT, c.IN_HEAVY, c.IN_THROW, c.IN_SPECIAL, UP, LEFT])
def test_a_dash_cannot_be_interrupted(button):
    duel = Duel(gap=300)
    duel.tick(DASH)
    for tick in range(13):
        duel.tick(button if tick % 2 else 0)
        assert duel.a[c.STATE] == c.DASH


def test_a_dash_cannot_block():
    duel = Duel(gap=34)
    duel.tick(c.IN_LIGHT, DASH)
    duel.until(c.EV_HIT, 0, RIGHT, limit=8)
    assert duel.count(c.EV_BLOCK) == 0


# Double jump


def airborne(ticks=10, first=UP, gap=300):
    duel = Duel(gap=gap)
    duel.tick(first)
    duel.tick(count=ticks)
    return duel


@pytest.mark.parametrize(("held", "speed"), [(0, 0), (LEFT, -2), (RIGHT, 2)])
@pytest.mark.parametrize("first", [UP, UP | RIGHT])
def test_double_jump_sets_speed_6_and_the_held_direction(first, held, speed):
    duel = airborne(first=first)
    height = duel.a[c.Y]
    duel.tick(UP | held)
    assert duel.a[c.Y] - height == 6 * UNIT
    assert duel.a[c.VY] == 6 * UNIT - RULES[c.R_GRAVITY]
    assert duel.a[c.VX] == speed * UNIT
    assert duel.count(c.EV_JUMP) == 2


def test_double_jump_works_while_falling_and_only_once_until_landing():
    duel = airborne(30)
    assert duel.a[c.VY] < 0
    for _ in range(3):
        duel.tick(UP)
        duel.tick()
    assert duel.count(c.EV_JUMP) == 2
    duel.until(c.EV_LAND)
    duel.tick(UP)
    duel.tick()
    duel.tick(UP)
    assert duel.count(c.EV_JUMP) == 4


def test_holding_jump_does_not_double_jump():
    duel = Duel(gap=300)
    duel.tick(UP, count=39)
    assert duel.count(c.EV_JUMP) == 1


def test_only_one_air_attack_even_after_a_double_jump():
    duel = airborne()
    duel.tick(UP)
    duel.tick(c.IN_LIGHT)
    assert (duel.a[c.STATE], duel.a[c.MOVE]) == (c.ATTACK, c.AIR)
    while duel.a[c.Y] > 0:
        duel.tick(c.IN_LIGHT)
        duel.tick(c.IN_HEAVY)
    assert duel.count(c.EV_MOVE) == 1


def test_no_double_jump_during_an_air_attack():
    duel = airborne()
    duel.tick(c.IN_LIGHT)
    while duel.a[c.Y] > 10 * UNIT:
        duel.tick(UP)
        duel.tick()
    assert duel.count(c.EV_JUMP) == 1


@pytest.mark.parametrize("state", [c.HIT_STUN, c.BLOCK_STUN, c.LAUNCHED, c.DOWN, c.GETTING_UP])
def test_no_double_jump_while_stunned_or_knocked_down(state):
    duel = Duel(gap=300)
    duel.a[c.STATE], duel.a[c.STUN] = state, 60
    if state == c.LAUNCHED:
        duel.a[c.Y], duel.a[c.VY] = 40 * UNIT, 3 * UNIT
    for _ in range(4):
        duel.tick(UP)
        duel.tick()
    assert duel.count(c.EV_JUMP) == 0


def test_being_hit_down_gives_the_double_jump_back():
    duel = airborne()
    duel.tick(UP)
    assert duel.a[c.AIR_JUMPS] == 1
    duel.a[c.STATE] = c.LAUNCHED
    duel.until(c.EV_KNOCKDOWN)
    assert duel.a[c.AIR_JUMPS] == 0


@pytest.mark.parametrize("wall", [14, 960 - 14])
def test_double_jump_stays_inside_the_walls(wall):
    toward = LEFT if wall == 14 else RIGHT
    duel = Duel()
    duel.a[c.X], duel.b[c.X] = wall * UNIT, 480 * UNIT
    duel.tick(UP | toward)
    for tick in range(90):
        duel.tick(toward | (UP if tick == 18 else 0))
        assert duel.a[c.X] == wall * UNIT


def test_double_jump_onto_a_cornered_opponent_lands_beside_them():
    duel = Duel(gap=60, at=960 - 14 - 60)
    duel.tick(UP | RIGHT)
    for tick in range(100):
        duel.tick(RIGHT | (UP if tick == 18 else 0))
        for f in (duel.a, duel.b):
            assert 14 * UNIT <= f[c.X] <= (960 - 14) * UNIT
    assert duel.a[c.Y] == 0
    assert abs(duel.a[c.X] - duel.b[c.X]) >= 28 * UNIT


# Dashing in the air


@pytest.mark.parametrize("double", [False, True])
@pytest.mark.parametrize(("held", "way"), [(0, 1), (RIGHT, 1), (LEFT, -1)])
def test_air_dash_is_level_for_14_ticks_then_falls(double, held, way):
    duel = airborne()
    if double:
        duel.tick(UP)
        duel.tick(count=4)
    x, y = duel.a[c.X], duel.a[c.Y]
    duel.tick(DASH | held)
    for _ in range(13):
        duel.tick()
        assert (duel.a[c.STATE], duel.a[c.Y]) == (c.DASH, y)
    assert duel.a[c.X] - x == way * 56 * UNIT
    duel.tick(count=2)
    assert duel.a[c.STATE] == c.JUMP and duel.a[c.Y] < y
    assert duel.a[c.VX] == way * 2 * UNIT
    duel.until(c.EV_LAND)
    assert duel.a[c.STATE] == c.IDLE


def test_one_air_dash_until_landing_even_after_a_double_jump():
    duel = airborne()
    duel.tick(DASH)
    duel.tick(count=14)
    duel.tick(UP)  # the double jump is still there
    assert duel.count(c.EV_JUMP) == 2
    duel.tick(DASH)
    duel.tick(count=10)  # long enough for the press to be forgotten
    assert duel.count(c.EV_DASH) == 1
    duel.until(c.EV_LAND)
    duel.tick(UP)
    duel.tick()
    duel.tick(DASH)
    assert duel.count(c.EV_DASH) == 2


def test_air_dash_cannot_be_interrupted_but_an_air_attack_can_follow():
    duel = airborne()
    duel.tick(DASH)
    for tick in range(13):
        duel.tick((UP | c.IN_LIGHT) if tick % 2 else 0)
        assert duel.a[c.STATE] == c.DASH
    duel.tick()
    assert (duel.a[c.STATE], duel.a[c.MOVE]) == (c.ATTACK, c.AIR)


def test_no_dash_during_an_air_attack():
    duel = airborne()
    duel.tick(c.IN_LIGHT)
    duel.tick(DASH)
    duel.tick(count=5)
    assert duel.count(c.EV_DASH) == 0


def test_a_hit_during_an_air_dash_launches():
    duel = airborne()
    duel.tick(DASH)
    duel.b[c.X], duel.b[c.Y] = duel.a[c.X] + 40 * UNIT, duel.a[c.Y]
    duel.b[c.STATE], duel.b[c.MOVE], duel.b[c.STATE_TICK] = c.ATTACK, c.AIR, 8
    duel.until(c.EV_HIT)
    assert duel.a[c.STATE] == c.LAUNCHED
    duel.until(c.EV_KNOCKDOWN)
    assert duel.a[c.AIR_DASHES] == 0


def test_forward_is_toward_the_opponent_after_jumping_over_them():
    duel = airborne(ticks=20)
    duel.b[c.X] = duel.a[c.X] - 60 * UNIT
    duel.tick()
    duel.tick(DASH)
    assert duel.a[c.VX] < 0


@pytest.mark.parametrize("wall", [14, 960 - 14])
def test_air_dash_stops_at_the_walls(wall):
    toward = LEFT if wall == 14 else RIGHT
    duel = Duel()
    duel.a[c.X], duel.b[c.X] = wall * UNIT, 480 * UNIT
    duel.tick(UP)
    duel.tick(count=10)
    duel.tick(toward | DASH)
    for _ in range(60):
        duel.tick()
        assert duel.a[c.X] == wall * UNIT
