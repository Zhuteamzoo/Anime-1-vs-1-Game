"""Input buffer, choosing what to do, and cancels."""

from sim import columns as c
from sim.events import add_fighter_event
from sim.movement import held_direction, is_free

DASH_BIT = c.MOVE_COUNT  # dashing is not a move, so it gets the next bit
ALL_ACTIONS = (1 << (c.MOVE_COUNT + 1)) - 1


def update_buffer(f, buttons, rules, frozen):
    """Remember the newest press. Waiting presses do not grow old while the fight is frozen.
    Nor does a dash pressed during a dash, which outlasts the buffer."""
    pressed = buttons & ~f[c.PREV_INPUT]  # holding a button does not repeat it
    if pressed & c.IN_SUPER:
        button = c.IN_SUPER
    elif pressed & c.IN_SPECIAL:
        button = c.IN_SPECIAL
    elif pressed & c.IN_THROW:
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
    elif (
        not frozen
        and f[c.BUFFER_BUTTON] != 0
        and not (f[c.STATE] == c.DASH and f[c.BUFFER_BUTTON] == c.IN_DASH)
    ):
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
    if button == c.IN_SUPER:
        return c.DOMAIN
    if button == c.IN_SPECIAL:
        return c.BEAM if down else c.RESTORE
    if button == c.IN_THROW:
        return c.THROW
    if button == c.IN_HEAVY:
        return c.LAUNCHER if down else c.HEAVY
    if button == c.IN_LIGHT:
        return c.LOW if down else c.LIGHT
    return c.NO_MOVE


def can_start(f, move, allowed, moves):
    """allowed holds one bit per move, worked out for both fighters before either acts."""
    return (
        move != c.NO_MOVE
        and (allowed >> move) & 1
        and f[c.METER] >= moves[f[c.TYPE], move, c.M_COST]
        and not (f[c.USED_ONCE] >> move) & 1
    )


def allowed_moves(match, fighter, p):
    """Everything, except what an active domain or a domain windup rules out."""
    if match[c.DOMAIN_OWNER] == c.PLAYER_1 + 1 - p:
        return 0  # the opponent's domain: no attack, power, throw or dash
    allowed = ALL_ACTIONS
    if (
        match[c.DOMAIN_OWNER] != c.NOBODY
        or in_domain_move(fighter[0])
        or in_domain_move(fighter[1])
    ):
        allowed &= ~(1 << c.DOMAIN)
    return allowed


def in_domain_move(f):
    return f[c.STATE] == c.ATTACK and f[c.MOVE] == c.DOMAIN


def start_attack(p, f, move, moves, events):
    f[c.STATE] = c.ATTACK
    f[c.STATE_TICK] = 0
    f[c.MOVE] = move
    f[c.CONTACT] = c.NO_CONTACT
    f[c.FACING] = -f[c.SIDE]
    f[c.CROUCHING] = 1 if move == c.LOW else 0
    if move != c.AIR:
        f[c.VX] = 0
    f[c.METER] -= moves[f[c.TYPE], move, c.M_COST]
    f[c.USED_ONCE] |= moves[f[c.TYPE], move, c.M_ONCE] << move  # even if it is interrupted
    clear_buffer(f)
    add_fighter_event(events, c.EV_MOVE, p, f)


def start_dash(p, f, rules, events):
    direction = held_direction(f[c.BUFFER_HELD])
    f[c.STATE] = c.DASH
    f[c.STATE_TICK] = 0
    f[c.CROUCHING] = 0
    f[c.FACING] = -f[c.SIDE]  # it may have changed in the air
    f[c.VX] = (direction if direction != 0 else f[c.FACING]) * rules[c.R_DASH_SPEED]
    f[c.VY] = 0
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


def try_air_jump(p, f, buttons, rules, events):
    """Needs a new press of up, so holding it from the first jump does nothing."""
    pressed = buttons & ~f[c.PREV_INPUT]
    if pressed & c.IN_UP and f[c.AIR_JUMPS] < rules[c.R_AIR_JUMPS]:
        start_jump(p, f, held_direction(buttons), rules, events)
        f[c.VY] = rules[c.R_AIR_JUMP_SPEED]
        f[c.AIR_JUMPS] += 1


def act_when_free(p, f, buttons, allowed, rules, moves, events):
    """Attack, then dash, jump, crouch, walk or stand."""
    f[c.FACING] = -f[c.SIDE]
    direction = held_direction(buttons)
    move = buffered_move(f)
    if can_start(f, move, allowed, moves):
        start_attack(p, f, move, moves, events)
    elif f[c.BUFFER_BUTTON] == c.IN_DASH and (allowed >> DASH_BIT) & 1:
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


def try_cancel(p, f, buttons, allowed, rules, moves, events):
    """After a hit, an attack may become one of the moves listed in its data."""
    listed = moves[f[c.TYPE], f[c.MOVE], c.M_CANCELS]
    move = buffered_move(f)
    if can_start(f, move, allowed & listed, moves):
        start_attack(p, f, move, moves, events)
    elif (listed >> c.CANCEL_JUMP) & 1 and buttons & c.IN_UP:
        start_jump(p, f, held_direction(buttons), rules, events)


def choose_action(p, f, buttons, allowed, rules, moves, events):
    state = f[c.STATE]
    if is_free(f):
        act_when_free(p, f, buttons, allowed, rules, moves, events)
    elif state == c.JUMP:
        # An air attack lasts until landing, so there is only ever one, and no jump after it.
        pressed = f[c.BUFFER_BUTTON] == c.IN_LIGHT or f[c.BUFFER_BUTTON] == c.IN_HEAVY
        if pressed and can_start(f, c.AIR, allowed, moves):
            start_attack(p, f, c.AIR, moves, events)
        elif (
            f[c.BUFFER_BUTTON] == c.IN_DASH
            and (allowed >> DASH_BIT) & 1
            and f[c.AIR_DASHES] < rules[c.R_AIR_DASHES]
        ):
            start_dash(p, f, rules, events)
            f[c.AIR_DASHES] += 1
        else:
            try_air_jump(p, f, buttons, rules, events)
    elif state == c.ATTACK and f[c.CONTACT] == c.TOUCHED_HIT:
        try_cancel(p, f, buttons, allowed, rules, moves, events)
    elif state == c.BLOCK_STUN:
        f[c.CROUCHING] = 1 if buttons & c.IN_DOWN else 0
