"""Timers, actions, movement, walls and body pushing."""

from sim import columns as c


def is_free(f):
    """Able to act, block and turn: standing, walking or crouching."""
    state = f[c.STATE]
    return state == c.IDLE or state == c.WALK or state == c.CROUCH


def body_height(f, rules):
    return rules[c.R_CROUCH_HEIGHT] if f[c.CROUCHING] else rules[c.R_STAND_HEIGHT]


def advance_timers(f, rules, moves):
    state = f[c.STATE]
    if state == c.ATTACK:
        f[c.STATE_TICK] += 1
        move = moves[f[c.MOVE]]
        if f[c.STATE_TICK] >= move[c.M_STARTUP] + move[c.M_ACTIVE] + move[c.M_RECOVERY]:
            f[c.STATE] = c.IDLE
            f[c.MOVE] = c.NO_MOVE
    elif state == c.DASH:
        f[c.STATE_TICK] += 1
        if f[c.STATE_TICK] >= rules[c.R_DASH_TICKS]:
            f[c.STATE] = c.IDLE
            f[c.VX] = 0
    elif state == c.HIT_STUN or state == c.BLOCK_STUN:
        f[c.STATE_TICK] += 1
        if f[c.STUN] > 0:
            f[c.STUN] -= 1
        elif f[c.Y] == 0:
            f[c.STATE] = c.IDLE


def held_direction(buttons):
    """-1, 0 or 1. Left and right together cancel."""
    return (1 if buttons & c.IN_RIGHT else 0) - (1 if buttons & c.IN_LEFT else 0)


def start_attack(f, move):
    f[c.STATE] = c.ATTACK
    f[c.STATE_TICK] = 0
    f[c.MOVE] = move
    f[c.HAS_HIT] = 0
    f[c.VX] = 0
    f[c.CROUCHING] = 1 if move == c.LOW else 0


def choose_action(f, buttons, pressed, rules):
    """A free fighter picks: attack, then dash, jump, crouch, walk or stand."""
    direction = held_direction(buttons)
    down = buttons & c.IN_DOWN
    if pressed & c.IN_HEAVY:
        start_attack(f, c.HEAVY)
    elif pressed & c.IN_LIGHT:
        start_attack(f, c.LOW if down else c.LIGHT)
    elif pressed & c.IN_DASH:
        f[c.STATE] = c.DASH
        f[c.STATE_TICK] = 0
        f[c.CROUCHING] = 0
        f[c.VX] = (direction if direction != 0 else f[c.FACING]) * rules[c.R_DASH_SPEED]
    elif buttons & c.IN_UP:
        f[c.STATE] = c.JUMP
        f[c.CROUCHING] = 0
        f[c.VY] = rules[c.R_JUMP_SPEED]
        f[c.VX] = direction * rules[c.R_JUMP_SIDEWAYS]
    elif down:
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


def move_by_speed(f, rules):
    f[c.X] += f[c.VX]
    if f[c.Y] > 0 or f[c.VY] > 0:
        f[c.Y] += f[c.VY]
        f[c.VY] -= rules[c.R_GRAVITY]
        if f[c.Y] <= 0:
            f[c.Y] = 0
            f[c.VY] = 0
            f[c.VX] = 0
            if f[c.STATE] == c.JUMP:
                f[c.STATE] = c.IDLE


def push_step(f):
    """This tick's signed share of the push back. Shares always add up to the total."""
    ticks = f[c.PUSH_TICKS]
    if ticks == 0:
        return 0
    size = abs(f[c.PUSH])
    done = f[c.PUSH_DONE]
    # Divide the size, never the signed value: // rounds negative numbers downwards.
    share = size * (done + 1) // ticks - size * done // ticks
    f[c.PUSH_DONE] = done + 1
    if done + 1 == ticks:
        f[c.PUSH_TICKS] = 0
    return share if f[c.PUSH] > 0 else -share


def apply_push(fighter, rules):
    """Push back. What a wall stops is handed to the other fighter, the other way."""
    low = rules[c.R_BODY_WIDTH] // 2
    high = rules[c.R_STAGE_WIDTH] - low
    step_0 = push_step(fighter[0])
    step_1 = push_step(fighter[1])
    wanted_0 = fighter[0, c.X] + step_0
    wanted_1 = fighter[1, c.X] + step_1
    blocked_0 = wanted_0 - min(max(wanted_0, low), high) if step_0 != 0 else 0
    blocked_1 = wanted_1 - min(max(wanted_1, low), high) if step_1 != 0 else 0
    fighter[0, c.X] = wanted_0 - blocked_0 - blocked_1
    fighter[1, c.X] = wanted_1 - blocked_1 - blocked_0


def separate(fighter, rules, start_0, start_1):
    """Walls, then bodies that overlap, then the furthest the fighters may be apart."""
    width = rules[c.R_BODY_WIDTH]
    low = width // 2
    high = rules[c.R_STAGE_WIDTH] - low
    a = fighter[0]
    b = fighter[1]
    a[c.X] = min(max(a[c.X], low), high)
    b[c.X] = min(max(b[c.X], low), high)

    # If both stand on exactly the same spot, keep the sides they had.
    a_is_left = a[c.X] < b[c.X] or (a[c.X] == b[c.X] and a[c.SIDE] < 0)
    left = a if a_is_left else b
    right = b if a_is_left else a

    level = a[c.Y] < b[c.Y] + body_height(b, rules) and b[c.Y] < a[c.Y] + body_height(a, rules)
    overlap = width - (right[c.X] - left[c.X])
    if level and overlap > 0:
        half = (overlap + 1) // 2  # both move the same, so neither side gains
        left[c.X] -= half
        right[c.X] += half
        if left[c.X] < low:
            left[c.X] = low
            right[c.X] = low + width
        if right[c.X] > high:
            right[c.X] = high
            left[c.X] = high - width

    excess = right[c.X] - left[c.X] - rules[c.R_MAX_SEPARATION]
    if excess > 0:
        # Take back movement only from whoever moved away this tick.
        left_start = start_0 if a_is_left else start_1
        right_start = start_1 if a_is_left else start_0
        left_out = max(left_start - left[c.X], 0)
        right_out = max(right[c.X] - right_start, 0)
        half = (excess + 1) // 2
        take_left = min(left_out, half)
        take_right = min(right_out, half)
        take_left += max(min(excess - take_left - take_right, left_out - take_left), 0)
        take_right += max(min(excess - take_left - take_right, right_out - take_right), 0)
        left[c.X] += take_left
        right[c.X] -= take_right


def update_sides(fighter):
    if fighter[0, c.X] != fighter[1, c.X]:
        side = -1 if fighter[0, c.X] < fighter[1, c.X] else 1
        fighter[0, c.SIDE] = side
        fighter[1, c.SIDE] = -side
