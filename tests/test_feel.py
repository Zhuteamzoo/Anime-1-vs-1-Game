"""Hitstop, input buffer, cancels, scaling, air hits, throws, knockdown and meter."""

import numpy as np
import pytest
from helpers import CONFIG, MOVES, MOVES_0, RULES, UNIT, Duel
from inputs import random_inputs

from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step

LEFT, RIGHT, UP, DOWN = c.IN_LEFT, c.IN_RIGHT, c.IN_UP, c.IN_DOWN
BUTTONS = {
    "light": c.IN_LIGHT,
    "low": DOWN | c.IN_LIGHT,
    "heavy": c.IN_HEAVY,
    "launcher": DOWN | c.IN_HEAVY,
    "throw": c.IN_THROW,
    "restore": c.IN_SPECIAL,
    "beam": DOWN | c.IN_SPECIAL,
    "domain": c.IN_SUPER,
}
POWERS = ["beam", "domain"]
NUMBERS = {
    "light": c.LIGHT,
    "low": c.LOW,
    "heavy": c.HEAVY,
    "launcher": c.LAUNCHER,
    "throw": c.THROW,
    "restore": c.RESTORE,
    "beam": c.BEAM,
    "domain": c.DOMAIN,
}
ALLOWED = {
    ("light", "low"),
    ("light", "heavy"),
    ("light", "launcher"),
    ("low", "heavy"),
    ("low", "launcher"),
    ("heavy", "launcher"),
} | {(first, power) for first in ("light", "low", "heavy") for power in POWERS}
STRIKES = ["light", "low", "heavy", "launcher"]


def land(name, guard=0, gap=34):
    """Player 1 lands this move. Stops on the tick it connects."""
    duel = Duel(gap=gap)
    duel.tick(BUTTONS[name], guard)
    duel.until(c.EV_BLOCK if guard else c.EV_HIT, 0, guard)
    return duel


def jump_in(guard=0):
    """Player 1 lands an air attack while coming down. Stops on the tick it connects."""
    duel = Duel(gap=34)
    duel.tick(UP)
    duel.tick(count=24)  # guarding earlier would walk player 2 out of reach
    duel.tick(c.IN_LIGHT, guard)
    return duel, duel.until(c.EV_BLOCK if guard == RIGHT else c.EV_HIT, 0, guard)


# Hitstop


@pytest.mark.parametrize(("name", "ticks"), [("light", 6), ("low", 6), ("heavy", 10)])
def test_hitstop_freezes_everything_but_the_buttons(name, ticks):
    duel = land(name)
    timer = duel.m[c.TIMER]
    before = duel.fighter[0, :, : c.BUFFER_BUTTON].copy()
    for _ in range(ticks):
        assert duel.m[c.FREEZE] > 0
        duel.tick(RIGHT, LEFT)
        assert (duel.fighter[0, :, : c.BUFFER_BUTTON] == before).all()
        assert duel.m[c.TIMER] == timer
    assert duel.m[c.FREEZE] == 0
    duel.tick()
    assert duel.m[c.TIMER] == timer - 1
    assert duel.a[c.STATE_TICK] == before[0, c.STATE_TICK] + 1


@pytest.mark.parametrize(("name", "ticks"), [("light", 3), ("heavy", 5), ("launcher", 5)])
def test_blocked_hits_freeze_for_half_as_long(name, ticks):
    assert land(name, guard=RIGHT).thaw(0, RIGHT) == ticks


def test_throw_launcher_and_air_attack_hitstop():
    assert land("launcher").thaw() == 10
    assert jump_in()[0].thaw() == 6
    duel = Duel(gap=34)
    duel.tick(c.IN_THROW)
    duel.until(c.EV_THROW)
    assert duel.thaw() == 6


# Input buffer


def ticks_until_free(press_early):
    """Press Light this many ticks before player 1's heavy (whiffed) ends."""
    duel = Duel(gap=200)
    duel.tick(c.IN_HEAVY)
    duel.tick(count=35 - press_early)  # the heavy is 36 ticks long
    duel.tick(c.IN_LIGHT)
    duel.tick(count=press_early)
    return duel


def test_buffer_lasts_exactly_6_ticks():
    for early in range(0, 7):
        duel = ticks_until_free(early)
        assert (duel.a[c.STATE], duel.a[c.MOVE], duel.a[c.STATE_TICK]) == (c.ATTACK, c.LIGHT, 0)
    duel = ticks_until_free(7)
    assert duel.a[c.STATE] == c.IDLE
    duel.tick(count=20)
    assert duel.count(c.EV_MOVE) == 1


def test_buffer_is_used_once():
    duel = ticks_until_free(3)
    duel.tick(count=60)
    assert duel.count(c.EV_MOVE) == 2


def test_buffer_keeps_the_direction_held_at_the_press():
    duel = Duel(gap=200)
    duel.tick(c.IN_HEAVY)
    duel.tick(count=32)
    duel.tick(DOWN | c.IN_LIGHT)  # Down is let go before the move can start
    duel.until(c.EV_MOVE)
    assert duel.a[c.MOVE] == c.LOW
    duel = Duel(gap=200)
    duel.tick(c.IN_HEAVY)
    duel.tick(count=32)
    duel.tick(LEFT | c.IN_DASH)
    duel.until(c.EV_DASH)
    assert duel.a[c.VX] < 0


def test_buffer_keeps_the_latest_press():
    duel = Duel(gap=200)
    duel.tick(c.IN_HEAVY)
    duel.tick(count=31)
    duel.tick(c.IN_LIGHT)
    duel.tick(c.IN_THROW)
    assert duel.until(c.EV_MOVE)[c.E_MOVE] == c.THROW


def test_presses_do_not_grow_old_during_hitstop():
    duel = land("heavy")
    duel.tick(DOWN | c.IN_HEAVY)  # 10 frozen ticks follow, more than the buffer holds
    assert duel.until(c.EV_MOVE, limit=11)[c.E_MOVE] == c.LAUNCHER


def test_button_priority():
    both = c.IN_SUPER | c.IN_SPECIAL | c.IN_THROW | c.IN_HEAVY | c.IN_LIGHT | c.IN_DASH
    order = [
        (c.IN_SUPER, c.DOMAIN),
        (c.IN_SPECIAL, c.RESTORE),
        (c.IN_THROW, c.THROW),
        (c.IN_HEAVY, c.HEAVY),
        (c.IN_LIGHT, c.LIGHT),
    ]
    for button, move in order:
        duel = Duel()
        duel.a[c.METER] = RULES[c.R_METER_MAX]
        duel.tick(both)
        assert duel.a[c.MOVE] == move
        both &= ~button


# Cancels


@pytest.mark.parametrize("first", STRIKES)
@pytest.mark.parametrize("second", BUTTONS)
def test_only_listed_cancels_work(first, second):
    duel = land(first)
    duel.a[c.METER] = RULES[c.R_METER_MAX]
    duel.thaw()
    duel.tick(BUTTONS[second])
    started = duel.a[c.STATE_TICK] == 0 and duel.a[c.MOVE] == NUMBERS[second]
    assert started == ((first, second) in ALLOWED)


def test_the_cancel_list_is_the_move_data():
    listed = {
        (name, into)
        for name, move in CONFIG["fighters"][0]["moves"].items()
        for into in move["cancels"]
    }
    assert listed == ALLOWED | {("launcher", "jump")}


@pytest.mark.parametrize(("first", "second"), sorted(ALLOWED))
def test_no_cancel_on_block_or_miss(first, second):
    blocked = land(first, guard=RIGHT | DOWN)
    blocked.thaw(0, RIGHT | DOWN)
    blocked.tick(BUTTONS[second], RIGHT | DOWN)
    assert blocked.a[c.MOVE] == NUMBERS[first]
    missed = Duel(gap=200)
    missed.tick(BUTTONS[first])
    missed.tick(count=int(MOVES_0[NUMBERS[first], c.M_STARTUP]) + 1)
    missed.tick(BUTTONS[second])
    assert missed.a[c.MOVE] == NUMBERS[first]


def test_launcher_cancels_into_a_jump_only_after_a_hit():
    duel = land("launcher")
    duel.thaw(UP)
    duel.tick(UP | RIGHT)
    assert duel.a[c.STATE] == c.JUMP and duel.a[c.Y] > 0
    duel = land("launcher", guard=RIGHT)
    duel.tick(UP, RIGHT, count=10)
    assert duel.a[c.STATE] == c.ATTACK


# Combos and scaling


def test_each_extra_hit_does_10_percent_less_down_to_30():
    duel = Duel(gap=34)
    lost = []
    for already in range(10):
        duel.a[:], duel.b[:] = (row.copy() for row in Duel(gap=34).fighter[0])
        duel.b[c.STATE], duel.b[c.STUN], duel.b[c.COMBO_HITS] = c.HIT_STUN, 60, already
        duel.tick(c.IN_LIGHT)
        lost.append(duel.until(c.EV_HIT)[c.E_VALUE])
        duel.thaw()
        duel.tick()
    assert lost == [40, 36, 32, 28, 24, 20, 16, 12, 12, 12]


def test_a_real_combo_scales_and_ends_when_the_opponent_can_act():
    duel = land("light")
    duel.tick(DOWN | c.IN_LIGHT)
    duel.until(c.EV_HIT)
    duel.tick(c.IN_HEAVY)
    duel.until(c.EV_HIT)
    assert duel.b[c.COMBO_HITS] == 3
    assert duel.b[c.COMBO_DAMAGE] == 40 + 45 + 72 == 1000 - duel.b[c.HEALTH]
    duel.thaw()
    duel.tick(count=25)
    assert duel.b[c.COMBO_HITS] == 3
    duel.tick()
    assert duel.b[c.COMBO_HITS] == duel.b[c.COMBO_DAMAGE] == 0


# Launches and air hits


def test_launcher_sends_up_and_ends_in_a_knockdown():
    duel = land("launcher")
    assert duel.b[c.VY] == 6 * UNIT
    duel.until(c.EV_KNOCKDOWN)
    assert duel.b[c.STATE] == c.DOWN and duel.b[c.Y] == 0


def test_launcher_jump_air_attack_combo():
    duel = land("launcher")
    duel.thaw()
    duel.tick(UP | RIGHT)
    duel.tick(c.IN_LIGHT)
    assert duel.until(c.EV_HIT)[c.E_VALUE] == 54  # 60, less 10%
    assert duel.b[c.STATE] == c.LAUNCHED
    assert duel.b[c.VY] == 3 * UNIT
    assert duel.b[c.AIR_HITS] == 1  # the launcher itself hit a grounded fighter


@pytest.mark.parametrize("name", STRIKES)
def test_any_hit_on_an_airborne_fighter_pops_up_and_knocks_down(name):
    duel = Duel(gap=34)
    duel.b[c.Y], duel.b[c.STATE] = 14 * UNIT, c.JUMP
    duel.b[c.VY] = 5 * UNIT
    if name == "low":
        duel.b[c.Y] = 0
        duel.b[c.STATE], duel.b[c.VY] = c.LAUNCHED, 1  # skimming the floor
        duel.a[c.STATE], duel.a[c.MOVE], duel.a[c.STATE_TICK] = c.ATTACK, c.LOW, 6
    elif name in ("heavy", "launcher"):
        duel.a[c.STATE], duel.a[c.MOVE], duel.a[c.STATE_TICK] = c.ATTACK, NUMBERS[name], 9
    else:
        duel.a[c.STATE], duel.a[c.MOVE], duel.a[c.STATE_TICK] = c.ATTACK, c.LIGHT, 4
    duel.until(c.EV_HIT)
    assert duel.b[c.STATE] == c.LAUNCHED
    assert duel.b[c.VY] == 3 * UNIT
    duel.until(c.EV_KNOCKDOWN)


def test_after_three_air_hits_nothing_connects_until_they_stand():
    duel = Duel(gap=34)
    duel.b[c.STATE], duel.b[c.Y] = c.LAUNCHED, 20 * UNIT
    for expected in (1, 2, 3):
        duel.a[c.STATE], duel.a[c.MOVE] = c.ATTACK, c.LAUNCHER
        duel.a[c.STATE_TICK], duel.a[c.CONTACT] = 9, c.NO_CONTACT
        duel.b[c.Y] = 20 * UNIT
        duel.tick()
        assert duel.b[c.AIR_HITS] == expected
        duel.thaw()
    duel.a[c.STATE], duel.a[c.MOVE] = c.ATTACK, c.LAUNCHER
    duel.a[c.STATE_TICK], duel.a[c.CONTACT] = 9, c.NO_CONTACT
    duel.b[c.Y] = 20 * UNIT
    duel.tick(count=4)
    assert duel.count(c.EV_HIT) == 3
    while duel.b[c.STATE] != c.IDLE:
        duel.tick()
    assert duel.b[c.AIR_HITS] == duel.b[c.COMBO_HITS] == 0


# Air attack


def test_air_attack_is_blocked_standing_but_not_crouching():
    assert jump_in(guard=RIGHT)[0].b[c.HEALTH] == 1000
    assert jump_in(guard=RIGHT | DOWN)[0].b[c.HEALTH] == 940


def test_one_air_attack_per_jump_then_4_ticks_of_landing():
    duel = Duel(gap=200)
    duel.tick(UP)
    for i in range(38):  # keep tapping
        duel.tick(c.IN_LIGHT if i % 2 == 0 else 0)
    assert duel.count(c.EV_MOVE) == 1
    while duel.a[c.STATE] == c.ATTACK:
        duel.tick()
    duel.a[c.BUFFER_BUTTON] = 0
    for _ in range(3):
        assert duel.a[c.STATE] == c.LANDING
        duel.tick()
    assert duel.a[c.STATE] == c.LANDING
    duel.tick()
    assert duel.a[c.STATE] == c.IDLE


# Throws and knockdown


@pytest.mark.parametrize("guard", [0, RIGHT, RIGHT | DOWN])
def test_throw_beats_blocking_and_pushes_60(guard):
    duel = Duel(gap=34)
    duel.tick(c.IN_THROW, guard)
    duel.until(c.EV_THROW, 0, guard)
    assert duel.b[c.HEALTH] == 900
    assert duel.b[c.STATE] == c.DOWN
    start = duel.b[c.X]
    duel.tick(count=30)
    assert duel.b[c.X] - start == 60 * UNIT


@pytest.mark.parametrize(
    "state", [c.HIT_STUN, c.BLOCK_STUN, c.LAUNCHED, c.DOWN, c.GETTING_UP, c.JUMP]
)
def test_throw_misses_airborne_stunned_and_downed_fighters(state):
    duel = Duel(gap=34)
    duel.b[c.STATE] = state
    if state in (c.LAUNCHED, c.JUMP):
        duel.b[c.Y], duel.b[c.VY] = 10 * UNIT, 3 * UNIT
    duel.b[c.STUN] = 60
    duel.a[c.STATE], duel.a[c.MOVE], duel.a[c.STATE_TICK] = c.ATTACK, c.THROW, 5
    duel.tick(count=2)
    assert duel.a[c.STATE] == c.ATTACK and duel.a[c.CONTACT] == c.NO_CONTACT
    assert duel.b[c.HEALTH] == 1000


def test_two_throws_push_apart_with_no_damage():
    duel = Duel(gap=34)
    duel.tick(c.IN_THROW, c.IN_THROW)
    duel.until(c.EV_THROW_CLASH)
    gap = duel.b[c.X] - duel.a[c.X]
    duel.tick(count=60)
    assert duel.a[c.HEALTH] == duel.b[c.HEALTH] == 1000
    assert duel.b[c.X] - duel.a[c.X] == gap + 60 * UNIT
    assert duel.count(c.EV_THROW) == 0


def test_a_strike_beats_a_throw_on_the_same_tick():
    duel = Duel(gap=34)
    duel.tick(c.IN_THROW)
    duel.tick(0, c.IN_LIGHT)  # starts one tick later and is one tick faster
    duel.until(c.EV_HIT)
    assert (duel.a[c.HEALTH], duel.b[c.HEALTH]) == (960, 1000)
    assert duel.count(c.EV_THROW) == 0


def test_knockdown_is_safe_for_30_plus_12_ticks():
    duel = Duel(gap=34)
    duel.tick(c.IN_THROW)
    duel.until(c.EV_THROW)
    duel.thaw()
    states = []
    while duel.b[c.STATE] != c.IDLE:
        states.append(int(duel.b[c.STATE]))
        # An attack that is active and touching on every single tick.
        duel.a[c.X] = duel.b[c.X] - 34 * UNIT
        duel.a[c.STATE], duel.a[c.MOVE] = c.ATTACK, c.LOW
        duel.a[c.STATE_TICK], duel.a[c.CONTACT] = 7, c.NO_CONTACT
        duel.tick(0, RIGHT | DOWN)
        if duel.b[c.STATE] == c.BLOCK_STUN:  # able to act, so able to block
            break
    # The tick of the throw itself is the first of the 30.
    assert states == [c.DOWN] * 30 + [c.GETTING_UP] * 12
    assert duel.count(c.EV_HIT) == 0


# Meter


def test_meter_gain_is_exact():
    duel = land("light")
    assert duel.a[c.METER] / c.METER_UNITS == 40 / 4
    assert duel.b[c.METER] / c.METER_UNITS == 40 / 5
    duel.thaw()
    duel.tick(DOWN | c.IN_LIGHT)
    duel.until(c.EV_HIT)
    assert duel.a[c.METER] * 4 == (40 + 45) * c.METER_UNITS  # no part of a point is lost
    assert duel.b[c.METER] * 5 == (40 + 45) * c.METER_UNITS


def test_blocking_gives_no_meter_and_meter_stops_at_100():
    duel = land("heavy", guard=RIGHT)
    assert duel.a[c.METER] == duel.b[c.METER] == 0
    duel = Duel(gap=34)
    duel.a[c.METER] = RULES[c.R_METER_MAX] - 1
    duel.tick(c.IN_HEAVY)
    duel.until(c.EV_HIT)
    assert duel.a[c.METER] == RULES[c.R_METER_MAX] == 100 * c.METER_UNITS


def test_meter_carries_over_between_rounds():
    duel = land("light")
    kept = duel.fighter[0, :, c.METER].copy()
    duel.m[c.TIMER] = 1
    duel.thaw()
    duel.tick(count=1 + int(RULES[c.R_INTERMISSION]))
    assert duel.m[c.ROUND] == 2
    assert (duel.fighter[0, :, c.METER] == kept).all() and kept.all()


# Events


def test_events_are_replaced_each_tick_and_never_fill_the_list():
    match, fighter = new_state(RULES, [1])
    fresh = match.copy(), fighter.copy()
    events = new_events(1)
    most, kinds = 0, set()
    inputs = np.concatenate([random_inputs(seed, 20_000) for seed in (5, 6, 7)])
    for row in inputs:
        if match[0, c.PHASE] == c.OVER:
            match[:], fighter[:] = fresh
        step(match, fighter, events, row[None], RULES, MOVES)
        used = events[0, :, c.E_KIND] != c.NO_EVENT
        most = max(most, int(used.sum()))
        assert not np.diff(used.astype(int)).max(initial=0) > 0  # no gaps
        kinds |= set(events[0, used, c.E_KIND].tolist())
    print(f"most events in one tick: {most}")
    assert most <= c.EVENT_SLOTS // 2
    rare = {c.EV_THROW_CLASH, c.EV_DOMAIN_CLASH}
    assert kinds | rare == set(range(1, 19))


def test_round_events():
    duel = Duel()
    duel.tick(count=3)
    assert duel.count(c.EV_ROUND_START) == 1
    duel.m[c.TIMER] = 1
    duel.tick()
    assert duel.log[-1][:4] == (c.EV_ROUND_END, 0, c.NO_MOVE, c.DRAW)
    duel.tick(count=int(RULES[c.R_INTERMISSION]) + 1)
    assert duel.log[-1][:4] == (c.EV_ROUND_START, 0, c.NO_MOVE, 2)
