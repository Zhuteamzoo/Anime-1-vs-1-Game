"""Advance every match by exactly one tick.

Plain functions over whole-number arrays, so Numba can compile them later.
"""

from sim import columns as c
from sim.actions import allowed_moves, choose_action, update_buffer
from sim.combat import finish_heals, note_beams, resolve_hits
from sim.domain import cancel_double_start, update_domain
from sim.events import add_event
from sim.movement import advance_timers, apply_push, move_by_speed, separate, update_sides
from sim.rounds import finish_tick, pause_tick


def fight_tick(match, fighter, buttons_0, buttons_1, rules, moves, events):
    if match[c.TIMER] == rules[c.R_ROUND_TICKS]:
        add_event(events, c.EV_ROUND_START, 0, c.NO_MOVE, match[c.ROUND], 0, 0)
    start_0 = fighter[0, c.X]
    start_1 = fighter[1, c.X]
    allowed_0 = allowed_moves(match, fighter, 0)
    allowed_1 = allowed_moves(match, fighter, 1)
    for p in range(2):
        buttons = buttons_0 if p == 0 else buttons_1
        allowed = allowed_0 if p == 0 else allowed_1
        advance_timers(fighter[p], rules, moves)
        choose_action(p, fighter[p], buttons, allowed, rules, moves, events)
    cancel_double_start(fighter, events)
    for p in range(2):
        move_by_speed(p, fighter[p], rules, events)
    apply_push(fighter, rules)
    separate(fighter, rules, start_0, start_1)
    update_sides(fighter)
    note_beams(fighter, moves, events)
    resolve_hits(match, fighter, buttons_0, buttons_1, rules, moves, events)
    finish_heals(fighter, rules, moves, events)
    update_domain(match, fighter, rules, moves, events)
    finish_tick(match, fighter, rules, events)


def step_match(match, fighter, events, inputs, rules, moves):
    """One match: match[MATCH_COLUMNS], fighter[2, FIGHTER_COLUMNS],
    events[EVENT_SLOTS, EVENT_COLUMNS], inputs[2]."""
    events[:] = 0
    buttons_0 = inputs[0] & c.INPUT_MASK
    buttons_1 = inputs[1] & c.INPUT_MASK
    if match[c.PHASE] == c.FIGHT:
        frozen = match[c.FREEZE] > 0
        update_buffer(fighter[0], buttons_0, rules, frozen)
        update_buffer(fighter[1], buttons_1, rules, frozen)
        if frozen:
            match[c.FREEZE] -= 1
            # Up pressed now and still held afterwards is a new press then.
            buttons_0 &= fighter[0, c.PREV_INPUT] | ~c.IN_UP
            buttons_1 &= fighter[1, c.PREV_INPUT] | ~c.IN_UP
        else:
            fight_tick(match, fighter, buttons_0, buttons_1, rules, moves, events)
    elif match[c.PHASE] == c.PAUSE:
        pause_tick(match, fighter, rules)
    fighter[0, c.PREV_INPUT] = buttons_0
    fighter[1, c.PREV_INPUT] = buttons_1
    match[c.TICK] += 1


def step(match, fighter, events, inputs, rules, moves):
    """All matches. inputs is int64 [matches, 2]."""
    for i in range(match.shape[0]):
        step_match(match[i], fighter[i], events[i], inputs[i], rules, moves)
