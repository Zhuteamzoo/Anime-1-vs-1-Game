"""Advance every match by exactly one tick.

Plain functions over whole-number arrays, so Numba can compile them later.
"""

from sim import columns as c
from sim.combat import resolve_hits
from sim.movement import (
    advance_timers,
    apply_push,
    choose_action,
    is_free,
    move_by_speed,
    separate,
    update_sides,
)
from sim.rounds import finish_tick, pause_tick


def fight_tick(match, fighter, buttons_0, buttons_1, rules, moves):
    start_0 = fighter[0, c.X]
    start_1 = fighter[1, c.X]
    for p in range(2):
        f = fighter[p]
        buttons = buttons_0 if p == 0 else buttons_1
        pressed = buttons & ~f[c.PREV_INPUT]  # holding a button does not repeat it
        advance_timers(f, rules, moves)
        if is_free(f) and f[c.Y] == 0:
            f[c.FACING] = -f[c.SIDE]
            choose_action(f, buttons, pressed, rules)
        elif f[c.STATE] == c.BLOCK_STUN:
            f[c.CROUCHING] = 1 if buttons & c.IN_DOWN else 0
    for p in range(2):
        move_by_speed(fighter[p], rules)
    apply_push(fighter, rules)
    separate(fighter, rules, start_0, start_1)
    update_sides(fighter)
    resolve_hits(fighter, buttons_0, buttons_1, rules, moves)
    finish_tick(match, fighter, rules)


def step_match(match, fighter, inputs, rules, moves):
    """One match: match[MATCH_COLUMNS], fighter[2, FIGHTER_COLUMNS], inputs[2]."""
    buttons_0 = inputs[0] & c.INPUT_MASK
    buttons_1 = inputs[1] & c.INPUT_MASK
    if match[c.PHASE] == c.FIGHT:
        fight_tick(match, fighter, buttons_0, buttons_1, rules, moves)
    elif match[c.PHASE] == c.PAUSE:
        pause_tick(match, fighter, rules)
    fighter[0, c.PREV_INPUT] = buttons_0
    fighter[1, c.PREV_INPUT] = buttons_1
    match[c.TICK] += 1


def step(match, fighter, inputs, rules, moves):
    """All matches. inputs is int64 [matches, 2]."""
    for i in range(match.shape[0]):
        step_match(match[i], fighter[i], inputs[i], rules, moves)
