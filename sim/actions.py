"""Input buffer, choosing what to do, and cancels."""

from sim import columns as c
from sim.events import add_fighter_event
from sim.movement import held_direction, is_free


def update_buffer(f, buttons, rules, frozen):
    """Remember the newest press. Waiting presses do not grow old while the fight is frozen."""
    pressed = buttons & ~f[c.PREV_INPUT]  # holding a button does not repeat it
    if pressed & c.IN_THROW:
        button = c.IN_THROW
    elif pressed & c.IN_HEAVY:
        button = c.IN_HEAVY
    elif pressed & c.IN_LIGHT:
        button = c.IN_LIGHT
    elif pressed & c.IN_DASH:
        button = c.IN_DASH
    else:
        button = 0
    if button != 0:
        f[c.BUFFER_BUTTON] = button
        f[c.BUFFER_HELD] = buttons & c.DIRECTIONS
        f[c.BUFFER_LEFT] = rules[c.R_BUFFER]
    elif not frozen and f[c.BUFFER_BUTTON] != 0:
        if f[c.BUFFER_LEFT] == 0:
            clear_buffer(f)
        else:
            f[c.BUFFER_LEFT] -= 1


def clear_buffer(f):
    f[c.BUFFER_BUTTON] = 0
    f[c.BUFFER_HELD] = 0
    f[c.BUFFER_LEFT] = 0


def buffered_move(f):
    """The grounded move the waiting press asks for, or NO_MOVE."""
    button = f[c.BUFFER_BUTTON]
    down = f[c.BUFFER_HELD] & c.IN_DOWN
    if button == c.IN_THROW:
        return c.THROW
    if button == c.IN_HEAVY:
        return c.LAUNCHER if down else c.HEAVY
    if button == c.IN_LIGHT:
        return c.LOW if down else c.LIGHT
    return c.NO_MOVE


def start_attack(p, f, move, events):
    f[c.STATE] = c.ATTACK
    f[c.STATE_TICK] = 0
    f[c.MOVE] = move
    f[c.CONTACT] = c.NO_CONTACT
    f[c.FACING] = -f[c.SIDE]
    f[c.CROUCHING] = 1 if move == c.LOW else 0
    if move != c.AIR:
        f[c.VX] = 0
    clear_buffer(f)
    add_fighter_event(events, c.EV_MOVE, p, f)


def start_dash(p, f, rules, events):
    direction = held_direction(f[c.BUFFER_HELD])
    f[c.STATE] = c.DASH
    f[c.STATE_TICK] = 0
    f[c.CROUCHING] = 0
    f[c.VX] = (direction if direction != 0 else f[c.FACING]) * rules[c.R_DASH_SPEED]
    clear_buffer(f)
    add_fighter_event(events, c.EV_DASH, p, f)


def start_jump(p, f, direction, rules, events):
    f[c.STATE] = c.JUMP
    f[c.STATE_TICK] = 0
    f[c.MOVE] = c.NO_MOVE
    f[c.CROUCHING] = 0
    f[c.VY] = rules[c.R_JUMP_SPEED]
    f[c.VX] = direction * rules[c.R_JUMP_SIDEWAYS]
    add_fighter_event(events, c.EV_JUMP, p, f)


def act_when_free(p, f, buttons, rules, events):
    """Attack, then dash, jump, crouch, walk or stand."""
    f[c.FACING] = -f[c.SIDE]
    direction = held_direction(buttons)
    move = buffered_move(f)
    if move != c.NO_MOVE:
        start_attack(p, f, move, events)
    elif f[c.BUFFER_BUTTON] == c.IN_DASH:
        start_dash(p, f, rules, events)
    elif buttons & c.IN_UP:
        start_jump(p, f, direction, rules, events)
    elif buttons & c.IN_DOWN:
        f[c.STATE] = c.CROUCH
        f[c.CROUCHING] = 1
        f[c.VX] = 0
    else:
        f[c.CROUCHING] = 0
        if direction == 0:
            f[c.STATE] = c.IDLE
            f[c.VX] = 0
        else:
            f[c.STATE] = c.WALK
            forward = direction == f[c.FACING]
            f[c.VX] = direction * rules[c.R_WALK_FORWARD if forward else c.R_WALK_BACK]


def try_cancel(p, f, buttons, rules, moves, events):
    """After a hit, an attack may become one of the moves listed in its data."""
    allowed = moves[f[c.TYPE], f[c.MOVE], c.M_CANCELS]
    move = buffered_move(f)
    if move != c.NO_MOVE and (allowed >> move) & 1:
        start_attack(p, f, move, events)
    elif (allowed >> c.CANCEL_JUMP) & 1 and buttons & c.IN_UP:
        start_jump(p, f, held_direction(buttons), rules, events)


def choose_action(p, f, buttons, rules, moves, events):
    state = f[c.STATE]
    if is_free(f):
        act_when_free(p, f, buttons, rules, events)
    elif state == c.JUMP:
        # An air attack lasts until landing, so there is only ever one per jump.
        if f[c.BUFFER_BUTTON] == c.IN_LIGHT or f[c.BUFFER_BUTTON] == c.IN_HEAVY:
            start_attack(p, f, c.AIR, events)
    elif state == c.ATTACK and f[c.CONTACT] == c.TOUCHED_HIT:
        try_cancel(p, f, buttons, rules, moves, events)
    elif state == c.BLOCK_STUN:
        f[c.CROUCHING] = 1 if buttons & c.IN_DOWN else 0
