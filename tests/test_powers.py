"""Restore, the beam and the domain."""

import pytest
from helpers import MOVES_0, RULES, UNIT, Duel

from sim import columns as c

LEFT, RIGHT, UP, DOWN = c.IN_LEFT, c.IN_RIGHT, c.IN_UP, c.IN_DOWN
RESTORE, BEAM, DOMAIN = c.IN_SPECIAL, DOWN | c.IN_SPECIAL, c.IN_SUPER
FULL = int(RULES[c.R_METER_MAX])
HALF = FULL // 2


def ready(gap=100, meter=FULL, other_meter=0):
    duel = Duel(gap=gap)
    duel.a[c.METER], duel.b[c.METER] = meter, other_meter
    return duel


def start_domain(gap=100):
    duel = ready(gap)
    duel.tick(DOMAIN)
    duel.until(c.EV_DOMAIN_START)
    return duel


# Restore


def charging(gap=300, health=500, ticks=0):
    duel = ready(gap)
    duel.a[c.HEALTH] = health
    duel.tick(RESTORE)
    duel.tick(count=ticks)
    return duel


def test_restore_costs_half_and_heals_120_after_45_ticks_then_recovers_for_15():
    duel = charging()
    start = duel.a[c.X]
    assert duel.a[c.MOVE] == c.RESTORE and duel.a[c.METER] == FULL - HALF
    for _ in range(44):
        duel.tick(LEFT | UP | c.IN_LIGHT)  # nothing gets out of it
        assert duel.a[c.HEALTH] == 500
    duel.tick()
    assert duel.a[c.HEALTH] == 620
    assert duel.log[-1][:4] == (c.EV_HEAL, 0, c.RESTORE, 120)
    duel.a[c.BUFFER_BUTTON] = 0
    for _ in range(14):
        duel.tick(RIGHT)
        assert duel.a[c.STATE] == c.ATTACK
    assert duel.a[c.X] == start
    duel.tick()
    assert duel.a[c.STATE] == c.IDLE
    assert duel.a[c.HEALTH] == 620 and duel.count(c.EV_HEAL) == 1


@pytest.mark.parametrize(("health", "after"), [(880, 1000), (950, 1000), (1000, 1000)])
def test_restore_never_goes_above_full(health, after):
    duel = charging(health=health)
    assert duel.until(c.EV_HEAL)[c.E_VALUE] == after - health
    assert duel.a[c.HEALTH] == after


@pytest.mark.parametrize("button", [c.IN_LIGHT, c.IN_THROW])
@pytest.mark.parametrize("last_tick", [False, True])
def test_any_hit_stops_restore_and_it_counts_as_used(button, last_tick):
    startup = 5 if button == c.IN_LIGHT else 6
    duel = charging(gap=34, ticks=45 - startup - 1 if last_tick else 5)
    duel.tick(0, button)
    duel.until(c.EV_INTERRUPT)
    if last_tick:
        assert duel.count(c.EV_MOVE) == 2
    assert duel.a[c.HEALTH] == 500 - (40 if button == c.IN_LIGHT else 100)
    duel.a[c.METER] = FULL
    duel.tick(count=90)
    duel.tick(RESTORE)
    duel.tick(count=70)
    assert duel.count(c.EV_HEAL) == 0 and duel.a[c.METER] == FULL


def test_restore_works_once_a_round_and_again_in_the_next():
    duel = charging(ticks=70)
    duel.a[c.METER] = FULL
    duel.tick(RESTORE)
    duel.tick(count=70)
    assert duel.count(c.EV_HEAL) == 1 and duel.a[c.METER] == FULL
    duel.m[c.TIMER] = 1
    duel.tick(count=2 + int(RULES[c.R_INTERMISSION]))
    assert duel.m[c.ROUND] == 2
    duel.tick(RESTORE)
    duel.until(c.EV_HEAL)


def test_each_player_has_their_own_restore():
    duel = ready(gap=300, other_meter=FULL)
    duel.a[c.HEALTH] = duel.b[c.HEALTH] = 500
    duel.tick(RESTORE, RESTORE)
    duel.tick(count=45)
    assert duel.a[c.HEALTH] == duel.b[c.HEALTH] == 620


def test_restore_cannot_start_in_the_air():
    duel = ready(gap=300)
    duel.tick(UP)
    duel.tick(count=5)
    duel.tick(RESTORE)
    duel.tick(count=50)
    assert duel.count(c.EV_MOVE) == 0


def test_beam_can_be_jumped():
    duel = ready(gap=200)
    duel.tick(BEAM)
    duel.tick(count=30)
    duel.tick(0, UP)
    duel.tick(count=80)
    assert duel.b[c.HEALTH] == 1000


# Collapse Beam


def test_beam_crosses_the_screen_for_280_and_costs_50():
    duel = ready(gap=440)
    duel.tick(BEAM)
    assert duel.a[c.METER] == FULL - HALF
    event = duel.until(c.EV_HIT)
    assert (event[c.E_MOVE], event[c.E_VALUE]) == (c.BEAM, 280)
    assert duel.thaw() == 16
    duel.tick(count=60)
    assert duel.count(c.EV_HIT) == 1
    assert duel.a[c.METER] == FULL - HALF  # it earns its user nothing
    assert duel.b[c.METER] == 280 * RULES[c.R_METER_TAKEN]


def test_beam_can_be_blocked():
    duel = ready(gap=200)
    duel.tick(BEAM, RIGHT | DOWN)
    duel.until(c.EV_BLOCK, 0, RIGHT | DOWN)
    assert duel.thaw(0, RIGHT | DOWN) == 8
    assert duel.b[c.HEALTH] == 1000


@pytest.mark.parametrize(("power", "cost"), [(RESTORE, HALF), (BEAM, HALF), (DOMAIN, FULL)])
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


def test_domain_starts_with_a_90_tick_freeze_then_a_30_tick_windup():
    duel = ready()
    duel.tick(DOMAIN)
    assert duel.a[c.METER] == 0
    assert duel.thaw() == 90
    assert duel.a[c.STATE_TICK] == 0
    for _ in range(29):
        duel.tick()
        assert duel.m[c.DOMAIN_OWNER] == c.NOBODY
    duel.tick()
    assert (duel.m[c.DOMAIN_OWNER], duel.m[c.DOMAIN_LEFT]) == (c.PLAYER_1, 180)


@pytest.mark.parametrize(
    "buttons",
    [c.IN_LIGHT, DOWN | c.IN_LIGHT, c.IN_HEAVY, c.IN_THROW, c.IN_DASH, RESTORE, BEAM, DOMAIN],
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


def test_the_owner_can_air_dash_but_the_trapped_player_cannot():
    duel = start_domain(gap=300)
    duel.tick(count=12)
    duel.tick(UP, UP)
    duel.tick(count=10)
    duel.tick(c.IN_DASH, c.IN_DASH)
    assert (duel.a[c.STATE], duel.b[c.STATE]) == (c.DASH, c.JUMP)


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
