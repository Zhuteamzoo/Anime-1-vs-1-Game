"""The one move that changes the rules for a while. Only one domain can be active."""

from sim import columns as c
from sim.actions import in_domain_move
from sim.events import add_event, add_fighter_event
from sim.movement import stand_up


def cancel_double_start(fighter, events):
    """Both started on this tick: neither happens, and both have already paid."""
    a = fighter[0]
    b = fighter[1]
    if in_domain_move(a) and in_domain_move(b) and a[c.STATE_TICK] == 0 and b[c.STATE_TICK] == 0:
        add_event(events, c.EV_DOMAIN_CLASH, 0, c.DOMAIN, 0, (a[c.X] + b[c.X]) // 2, 0)
        stand_up(a)
        stand_up(b)


def update_domain(match, fighter, rules, moves, events):
    """After hits, so a hit on the last tick of the windup still stops it."""
    if match[c.DOMAIN_LEFT] > 0:
        match[c.DOMAIN_LEFT] -= 1
        if match[c.DOMAIN_LEFT] == 0:
            owner = match[c.DOMAIN_OWNER] - c.PLAYER_1
            match[c.DOMAIN_OWNER] = c.NOBODY
            add_fighter_event(events, c.EV_DOMAIN_END, owner, fighter[owner])
    for p in range(2):
        f = fighter[p]
        if not in_domain_move(f):
            continue
        move = moves[f[c.TYPE], c.DOMAIN]
        if f[c.STATE_TICK] == 0:
            match[c.FREEZE] = max(match[c.FREEZE], move[c.M_START_FREEZE])
        elif f[c.STATE_TICK] == move[c.M_STARTUP]:
            match[c.DOMAIN_OWNER] = c.PLAYER_1 + p
            match[c.DOMAIN_LEFT] = rules[c.R_DOMAIN_TICKS]
            add_fighter_event(events, c.EV_DOMAIN_START, p, f)
