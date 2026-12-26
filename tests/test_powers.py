"""Pull, the beam and the domain."""

import pytest
from helpers import MOVES_0, RULES, UNIT, Duel

from sim import columns as c

LEFT, RIGHT, UP, DOWN = c.IN_LEFT, c.IN_RIGHT, c.IN_UP, c.IN_DOWN
PULL, BEAM, DOMAIN = c.IN_SPECIAL, DOWN | c.IN_SPECIAL, c.IN_SUPER
FULL = int(RULES[c.R_METER_MAX])
HALF = FULL // 2


def ready(gap=100, meter=FULL, other_meter=0):
    duel = Duel(gap=gap)
    duel.a[c.METER], duel.b[c.METER] = meter, other_meter
    return duel


def distance(duel):
    return (duel.b[c.X] - duel.a[c.X]) / UNIT


def start_domain(gap=100):
    duel = ready(gap)
    duel.tick(DOMAIN)
    duel.until(c.EV_DOMAIN_START)
    return duel


# Pull


def test_pull_drags_80_pixels_and_costs_nothing():
    duel = ready(gap=150, meter=0)
    duel.tick(PULL)
    event = duel.until(c.EV_HIT)
    assert (event[c.E_MOVE], event[c.E_VALUE]) == (c.PULL, 40)
    assert duel.a[c.STATE_TICK] == 16
    assert duel.thaw() == 6
    duel.tick(count=40)
    assert distance(duel) == 70
    assert duel.a[c.METER] > 0  # it is free, so it earns meter


def test_pull_stops_on_touching_and_does_not_shove_the_user():
    duel = ready(gap=60)
    start = duel.a[c.X]
    duel.tick(PULL)
    duel.until(c.EV_HIT)
    duel.tick(count=60)
    assert distance(duel) == 28
    assert duel.a[c.X] == start


@pytest.mark.parametrize("guard", [RIGHT, RIGHT | DOWN])
def test_blocked_pull_does_not_drag(guard):
    duel = ready(gap=100)
    duel.tick(PULL)
    duel.tick(count=14)
    duel.tick(0, guard)
    before = duel.b[c.X]
    duel.until(c.EV_BLOCK, 0, guard)
    walked = duel.b[c.X] - before
    before += walked
    duel.tick(count=14)  # 3 frozen, then 11 of the 12 stunned
    assert duel.b[c.X] == before and duel.b[c.HEALTH] == 1000


def test_pull_reach():
    for gap, hits in ((28 + 159, True), (28 + 160, False)):
        duel = ready(gap)
        duel.tick(PULL)
        duel.tick(count=50)
        assert (duel.b[c.HEALTH] < 1000) == hits


@pytest.mark.parametrize(("power", "gap"), [(PULL, 100), (BEAM, 200)])
def test_pull_and_beam_can_be_jumped(power, gap):
    duel = ready(gap)
    duel.tick(power)
    duel.tick(count=7 if power == PULL else 30)
    duel.tick(0, UP)
    duel.tick(count=80)
    assert duel.b[c.HEALTH] == 1000


def free_ticks_after_pull(earlier_pulls):
    """How many ticks after the user the opponent recovers. Negative is sooner."""
    duel = ready(gap=60)
    duel.b[c.STATE], duel.b[c.STUN] = c.HIT_STUN, 60
    if earlier_pulls:
        duel.b[c.COMBO_HITS], duel.b[c.COMBO_MOVES] = 1, 1 << c.PULL
    duel.tick(PULL)
    duel.until(c.EV_HIT)
    duel.thaw()
    free = [None, None]
    for tick in range(80):
        duel.tick()
        for i, f in enumerate((duel.a, duel.b)):
            if free[i] is None and f[c.STATE] == c.IDLE:
                free[i] = tick
    return free[1] - free[0]


def test_first_pull_sets_up_a_hit_and_a_second_one_ends_the_combo():
    assert free_ticks_after_pull(0) == 7  # Light needs 5
    assert free_ticks_after_pull(1) == -9


def test_second_pull_in_a_real_combo_connects_but_nothing_can_follow():
    duel = ready(gap=60)
    buttons = [PULL, c.IN_LIGHT, c.IN_HEAVY, PULL]
    for i, button in enumerate(buttons):
        while button == c.IN_LIGHT and duel.a[c.STATE] == c.ATTACK:
            duel.tick()
        duel.tick(button)
        duel.until(c.EV_HIT)
        assert duel.b[c.COMBO_HITS] == i + 1
    assert duel.b[c.STUN] == 20
    hits = duel.count(c.EV_HIT)
    for i in range(80):  # keep trying; player 2 blocks as soon as possible
        duel.tick(c.IN_LIGHT if i % 2 else 0, RIGHT)
    assert duel.count(c.EV_HIT) == hits


def test_pull_works_again_at_full_strength_in_the_next_combo():
    duel = ready(gap=60)
    for _ in range(2):
        duel.tick(PULL)
        duel.until(c.EV_HIT)
        assert duel.b[c.STUN] == 36
        duel.tick(count=80)


# Collapse Beam


def test_beam_crosses_the_screen_for_250_and_costs_50():
    duel = ready(gap=440)
    duel.tick(BEAM)
    assert duel.a[c.METER] == FULL - HALF
    event = duel.until(c.EV_HIT)
    assert (event[c.E_MOVE], event[c.E_VALUE]) == (c.BEAM, 250)
    assert duel.thaw() == 16
    duel.tick(count=60)
    assert duel.count(c.EV_HIT) == 1
    assert duel.a[c.METER] == FULL - HALF  # it earns its user nothing
    assert duel.b[c.METER] == 250 * RULES[c.R_METER_TAKEN]


def test_beam_can_be_blocked():
    duel = ready(gap=200)
    duel.tick(BEAM, RIGHT | DOWN)
    duel.until(c.EV_BLOCK, 0, RIGHT | DOWN)
    assert duel.thaw(0, RIGHT | DOWN) == 8
    assert duel.b[c.HEALTH] == 1000


@pytest.mark.parametrize(("power", "cost"), [(BEAM, HALF), (DOMAIN, FULL)])
def test_without_enough_meter_nothing_happens(power, cost):
    duel = ready(meter=cost - 1)
    duel.tick(power)
    duel.tick(count=10)
    assert duel.count(c.EV_MOVE) == 0 and duel.a[c.METER] == cost - 1


@pytest.mark.parametrize("power", [BEAM, DOMAIN])
def test_a_hit_in_the_windup_stops_it_and_the_meter_is_lost(power):
    duel = ready(gap=34)
    duel.tick(power)
    left = duel.a[c.METER]
    duel.thaw()
    duel.tick(count=5)
    duel.tick(0, c.IN_LIGHT)
    duel.until(c.EV_INTERRUPT)
    assert duel.a[c.STATE] == c.HIT_STUN
    assert duel.a[c.METER] == left + 40 * RULES[c.R_METER_TAKEN]
    duel.tick(count=80)
    assert duel.b[c.HEALTH] == 1000 and duel.count(c.EV_DOMAIN_START) == 0


# Event Horizon


def test_domain_starts_with_a_30_tick_freeze_then_a_30_tick_windup():
    duel = ready()
    duel.tick(DOMAIN)
    assert duel.a[c.METER] == 0
    assert duel.thaw() == 30
    assert duel.a[c.STATE_TICK] == 0
    for _ in range(29):
        duel.tick()
        assert duel.m[c.DOMAIN_OWNER] == c.NOBODY
    duel.tick()
    assert (duel.m[c.DOMAIN_OWNER], duel.m[c.DOMAIN_LEFT]) == (c.PLAYER_1, 180)


@pytest.mark.parametrize(
    "buttons",
    [c.IN_LIGHT, DOWN | c.IN_LIGHT, c.IN_HEAVY, c.IN_THROW, c.IN_DASH, PULL, BEAM, DOMAIN],
)
def test_the_opponent_cannot_start_anything_for_exactly_180_ticks(buttons):
    duel = start_domain()
    duel.b[c.METER] = FULL
    started = duel.count(c.EV_MOVE)
    for i in range(180):
        # Let go at the end so nothing is left waiting in the buffer.
        duel.tick(0, buttons if i % 2 == 0 and i < 170 else 0)
        assert duel.b[c.STATE] in (c.IDLE, c.CROUCH)
    assert duel.m[c.DOMAIN_OWNER] == c.NOBODY
    duel.tick(0, buttons)
    assert duel.b[c.STATE] in (c.ATTACK, c.DASH)
    assert duel.count(c.EV_MOVE) == started + (buttons != c.IN_DASH)


def test_the_opponent_can_move_jump_and_block_but_not_attack_in_the_air():
    duel = start_domain(gap=34)
    start = duel.b[c.X]
    duel.tick(0, RIGHT)
    assert duel.b[c.X] > start
    duel.tick(count=12)  # player 1 is still recovering
    duel.tick(c.IN_LIGHT, RIGHT)
    duel.until(c.EV_BLOCK, 0, RIGHT)
    duel.tick(count=30)
    duel.tick(0, UP)
    duel.tick(0, c.IN_LIGHT)
    assert duel.b[c.STATE] == c.JUMP


def test_an_attack_already_under_way_finishes():
    duel = ready(gap=100)
    duel.tick(DOMAIN)
    duel.thaw()
    duel.tick(count=25)
    duel.tick(0, c.IN_HEAVY)
    duel.until(c.EV_DOMAIN_START)
    assert duel.b[c.STATE] == c.ATTACK
    duel.b[c.X] = duel.a[c.X] + 34 * UNIT
    assert duel.until(c.EV_HIT)[c.E_PLAYER] == 1


def test_the_owner_gains_no_meter_while_it_lasts():
    duel = start_domain(gap=34)
    duel.tick(count=12)
    duel.tick(c.IN_LIGHT)
    duel.until(c.EV_HIT)
    assert duel.a[c.METER] == 0
    assert duel.b[c.METER] == 40 * RULES[c.R_METER_TAKEN]


def test_both_domains_on_the_same_tick_cancel_and_both_pay():
    duel = ready(meter=FULL, other_meter=FULL)
    duel.tick(DOMAIN, DOMAIN)
    assert duel.count(c.EV_DOMAIN_CLASH) == 1
    assert duel.a[c.METER] == duel.b[c.METER] == 0
    assert duel.a[c.STATE] == duel.b[c.STATE] == c.IDLE
    duel.tick(count=80)
    assert duel.count(c.EV_DOMAIN_START) == 0


def test_no_second_domain_during_a_windup_or_an_active_one():
    duel = ready(meter=FULL, other_meter=FULL)
    duel.tick(DOMAIN)
    duel.thaw()
    duel.tick(0, DOMAIN)
    assert duel.b[c.STATE] == c.IDLE and duel.b[c.METER] == FULL
    duel.until(c.EV_DOMAIN_START)
    duel.tick(count=15)
    duel.a[c.METER] = FULL
    duel.tick(DOMAIN)
    assert duel.a[c.STATE] == c.IDLE and duel.a[c.METER] == FULL


def test_hitstop_pauses_the_domain_and_the_round_end_ends_it():
    duel = start_domain(gap=34)
    duel.tick(count=12)
    duel.tick(c.IN_LIGHT)
    duel.until(c.EV_HIT)
    left = duel.m[c.DOMAIN_LEFT]
    assert duel.thaw() == 6
    assert duel.m[c.DOMAIN_LEFT] == left
    duel.m[c.TIMER] = 1
    duel.tick()
    assert (duel.m[c.DOMAIN_OWNER], duel.m[c.DOMAIN_LEFT]) == (c.NOBODY, 0)


def test_the_domain_itself_never_touches_anyone():
    duel = start_domain(gap=28)
    assert duel.b[c.HEALTH] == 1000
    assert MOVES_0[c.DOMAIN, c.M_DAMAGE] == 0


def test_the_trapped_player_can_double_jump_but_not_dash():
    duel = start_domain(gap=200)
    duel.tick(0, UP)
    duel.tick(count=10)
    duel.tick(0, UP)
    assert duel.b[c.VY] == 6 * UNIT - RULES[c.R_GRAVITY]
    assert duel.m[c.DOMAIN_OWNER] == c.PLAYER_1
    while duel.b[c.Y] > 0:
        duel.tick(0, c.IN_DASH)
        duel.tick()
    duel.tick(count=5)
    duel.tick(0, c.IN_DASH)
    assert duel.m[c.DOMAIN_OWNER] == c.PLAYER_1
    assert duel.count(c.EV_JUMP) == 2 and duel.count(c.EV_DASH) == 0


def test_a_dash_remembered_from_before_the_domain_does_not_start_inside_it():
    duel = ready(gap=300)
    duel.tick(DOMAIN)
    duel.thaw()
    duel.tick(count=20)
    duel.tick(0, c.IN_DASH)
    duel.tick()
    duel.tick(0, c.IN_DASH)
    duel.until(c.EV_DOMAIN_START)
    duel.tick(count=30)
    assert duel.count(c.EV_DASH) == 1


@pytest.mark.parametrize("held_on", [True, False])
def test_double_jump_pressed_in_the_domain_freeze_counts_if_still_held(held_on):
    duel = ready(gap=300)
    duel.tick(0, UP)
    duel.tick(count=10)
    duel.tick(DOMAIN)
    duel.tick(count=5)
    duel.tick(0, UP, count=5)
    duel.thaw(0, UP if held_on else 0)
    duel.tick(0, UP if held_on else 0, count=3)
    assert duel.count(c.EV_JUMP) == (2 if held_on else 1)
