"""The record of what happened this tick. Effects and sound read it; the rules never do."""

from sim import columns as c


def add_event(events, kind, player, move, value, x, y):
    """events is one match's [EVENT_SLOTS, EVENT_COLUMNS]."""
    for i in range(events.shape[0]):
        if events[i, c.E_KIND] == c.NO_EVENT:
            events[i, c.E_KIND] = kind
            events[i, c.E_PLAYER] = player
            events[i, c.E_MOVE] = move
            events[i, c.E_VALUE] = value
            events[i, c.E_X] = x
            events[i, c.E_Y] = y
            return


def add_fighter_event(events, kind, player, f):
    """An event at the fighter's feet."""
    add_event(events, kind, player, f[c.MOVE], 0, f[c.X], f[c.Y])
