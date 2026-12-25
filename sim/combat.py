"""Hit detection, blocking and damage. Both fighters are judged from the same moment."""

from sim import columns as c
from sim.movement import body_height, held_direction, is_free


def is_active(f, moves):
    if f[c.STATE] != c.ATTACK:
        return False
    move = moves[f[c.MOVE]]
    return move[c.M_STARTUP] <= f[c.STATE_TICK] < move[c.M_STARTUP] + move[c.M_ACTIVE]


def hitbox(f, rules, moves):
    """(left, right, bottom, top) of the current attack, in units."""
    move = moves[f[c.MOVE]]
    front = f[c.X] + f[c.FACING] * (rules[c.R_BODY_WIDTH] // 2)
    far = front + f[c.FACING] * move[c.M_REACH]
    return min(front, far), max(front, far), f[c.Y] + move[c.M_BOTTOM], f[c.Y] + move[c.M_TOP]


def hurtbox(f, rules):
    half = rules[c.R_BODY_WIDTH] // 2
    return f[c.X] - half, f[c.X] + half, f[c.Y], f[c.Y] + body_height(f, rules)


def connects(attacker, defender, rules, moves):
    if not is_active(attacker, moves) or attacker[c.HAS_HIT]:
        return False
    left, right, bottom, top = hitbox(attacker, rules, moves)
    other_left, other_right, other_bottom, other_top = hurtbox(defender, rules)
    return left < other_right and other_left < right and bottom < other_top and other_bottom < top


def blocks(defender, buttons, move, moves):
    """Holding away from the opponent, on the ground, and able to block."""
    if not (is_free(defender) or defender[c.STATE] == c.BLOCK_STUN) or defender[c.Y] > 0:
        return False
    if held_direction(buttons) != defender[c.SIDE]:
        return False
    return not moves[move, c.M_MUST_CROUCH] or defender[c.CROUCHING] == 1


def apply_hit(defender, move, blocked, moves):
    data = moves[move]
    stun = data[c.M_BLOCK_STUN] if blocked else data[c.M_HIT_STUN]
    if not blocked:
        defender[c.HEALTH] = max(defender[c.HEALTH] - data[c.M_DAMAGE], 0)
    defender[c.STATE] = c.BLOCK_STUN if blocked else c.HIT_STUN
    if defender[c.HEALTH] == 0:
        defender[c.STATE] = c.DEFEATED
    defender[c.STATE_TICK] = 0
    defender[c.STUN] = stun
    defender[c.MOVE] = c.NO_MOVE
    defender[c.VX] = 0
    defender[c.PUSH] = defender[c.SIDE] * data[c.M_PUSH]  # away from the attacker
    defender[c.PUSH_TICKS] = stun
    defender[c.PUSH_DONE] = 0


def resolve_hits(fighter, buttons_0, buttons_1, rules, moves):
    """Work out both hits first, then apply them, so a trade never favours either player."""
    a = fighter[0]
    b = fighter[1]
    a_hits = connects(a, b, rules, moves)
    b_hits = connects(b, a, rules, moves)
    a_move = a[c.MOVE]
    b_move = b[c.MOVE]
    b_blocked = a_hits and blocks(b, buttons_1, a_move, moves)
    a_blocked = b_hits and blocks(a, buttons_0, b_move, moves)
    if a_hits:
        a[c.HAS_HIT] = 1
    if b_hits:
        b[c.HAS_HIT] = 1
    if a_hits:
        apply_hit(b, a_move, b_blocked, moves)
    if b_hits:
        apply_hit(a, b_move, a_blocked, moves)
