"""Round and match results."""

from sim import columns as c
from sim.events import add_event
from sim.state import reset_round


def finish_tick(match, fighter, rules, events):
    """Count the round timer down and decide whether the round or match has ended."""
    match[c.TIMER] -= 1
    health_0 = fighter[0, c.HEALTH]
    health_1 = fighter[1, c.HEALTH]
    if health_0 > 0 and health_1 > 0 and match[c.TIMER] > 0:
        return

    # More health wins. Both at zero, or equal at time, is a draw.
    if health_0 > health_1:
        result = c.PLAYER_1
        match[c.WINS_1] += 1
    elif health_1 > health_0:
        result = c.PLAYER_2
        match[c.WINS_2] += 1
    else:
        result = c.DRAW
    match[c.ROUND_RESULT] = result
    match[c.DOMAIN_OWNER] = c.NOBODY  # a domain ends with the round
    match[c.DOMAIN_LEFT] = 0
    add_event(events, c.EV_ROUND_END, 0, c.NO_MOVE, result, 0, 0)

    if match[c.WINS_1] >= rules[c.R_WINS_NEEDED] or match[c.WINS_2] >= rules[c.R_WINS_NEEDED]:
        match[c.PHASE] = c.OVER
        match[c.WINNER] = result
    elif match[c.ROUND] >= rules[c.R_MAX_ROUNDS]:
        match[c.PHASE] = c.OVER
        match[c.WINNER] = c.DRAW
    else:
        match[c.PHASE] = c.PAUSE
        match[c.PAUSE_LEFT] = rules[c.R_INTERMISSION]


def pause_tick(match, fighter, rules):
    match[c.PAUSE_LEFT] -= 1
    if match[c.PAUSE_LEFT] == 0:
        match[c.ROUND] += 1
        match[c.ROUND_RESULT] = c.NOBODY
        reset_round(match, fighter, rules)
