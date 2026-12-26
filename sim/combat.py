"""Hit detection, blocking, damage, combos and meter. Both fighters are judged from the same
moment."""

from sim import columns as c
from sim.events import add_event, add_fighter_event
from sim.movement import body_height, held_direction, is_free


def is_active(f, moves):
    if f[c.STATE] != c.ATTACK:
        return False
    move = moves[f[c.TYPE], f[c.MOVE]]
    return move[c.M_STARTUP] <= f[c.STATE_TICK] < move[c.M_STARTUP] + move[c.M_ACTIVE]


def hitbox(f, rules, moves):
    """(left, right, bottom, top) of the current attack, in units."""
    move = moves[f[c.TYPE], f[c.MOVE]]
    front = f[c.X] + f[c.FACING] * (rules[c.R_BODY_WIDTH] // 2)
    far = front + f[c.FACING] * move[c.M_REACH]
    return min(front, far), max(front, far), f[c.Y] + move[c.M_BOTTOM], f[c.Y] + move[c.M_TOP]


def hurtbox(f, rules):
    half = rules[c.R_BODY_WIDTH] // 2
    return f[c.X] - half, f[c.X] + half, f[c.Y], f[c.Y] + body_height(f, rules)


def is_airborne(f):
    return f[c.Y] > 0 or f[c.STATE] == c.LAUNCHED


def can_be_struck(f, rules):
    state = f[c.STATE]
    if state == c.DOWN or state == c.GETTING_UP or state == c.DEFEATED:
        return False
    return f[c.AIR_HITS] < rules[c.R_AIR_LIMIT]


def can_be_thrown(f, rules):
    state = f[c.STATE]
    if state == c.HIT_STUN or state == c.BLOCK_STUN or is_airborne(f):
        return False
    return can_be_struck(f, rules)


def connects(attacker, defender, rules, moves):
    if not is_active(attacker, moves) or attacker[c.CONTACT] != c.NO_CONTACT:
        return False
    if attacker[c.MOVE] == c.DOMAIN:
        return False  # it touches nobody; sim/domain.py starts it
    if attacker[c.MOVE] == c.THROW:
        if not can_be_thrown(defender, rules):
            return False
    elif not can_be_struck(defender, rules):
        return False
    left, right, bottom, top = hitbox(attacker, rules, moves)
    other_left, other_right, other_bottom, other_top = hurtbox(defender, rules)
    return left < other_right and other_left < right and bottom < other_top and other_bottom < top


def contact_point(attacker, defender, rules, moves):
    """The middle of where the attack and the opponent overlap."""
    left, right, bottom, top = hitbox(attacker, rules, moves)
    other_left, other_right, other_bottom, other_top = hurtbox(defender, rules)
    x = (max(left, other_left) + min(right, other_right)) // 2
    return x, (max(bottom, other_bottom) + min(top, other_top)) // 2


def blocks(defender, buttons, guard):
    """Holding away from the opponent, on the ground, able to block, and at the right height."""
    if guard == c.GUARD_NONE or defender[c.Y] > 0:
        return False
    if not (is_free(defender) or defender[c.STATE] == c.BLOCK_STUN):
        return False
    if held_direction(buttons) != defender[c.SIDE]:
        return False
    if guard == c.GUARD_CROUCH:
        return defender[c.CROUCHING] == 1
    if guard == c.GUARD_STAND:
        return defender[c.CROUCHING] == 0
    return True


def gain_meter(f, units, rules):
    f[c.METER] = min(f[c.METER] + units, rules[c.R_METER_MAX])


def set_push(f, distance, ticks):
    f[c.PUSH] = distance
    f[c.PUSH_TICKS] = ticks
    f[c.PUSH_DONE] = 0


def apply_block(defender, data):
    defender[c.STATE] = c.BLOCK_STUN
    defender[c.STATE_TICK] = 0
    defender[c.STUN] = data[c.M_BLOCK_STUN]
    defender[c.MOVE] = c.NO_MOVE
    defender[c.VX] = 0
    set_push(defender, defender[c.SIDE] * data[c.M_PUSH], data[c.M_BLOCK_STUN])


def in_power_windup(f, moves):
    """Restore and the domain take effect after hits, so they can be stopped one tick longer."""
    if f[c.STATE] != c.ATTACK or f[c.MOVE] < c.RESTORE:
        return False
    startup = moves[f[c.TYPE], f[c.MOVE], c.M_STARTUP]
    return f[c.STATE_TICK] < startup or (f[c.STATE_TICK] == startup and f[c.MOVE] != c.BEAM)


def apply_hit(p, match, attacker, defender, move, moves, rules, events):
    """Damage and what the hit does to the defender. Returns the damage dealt."""
    data = moves[attacker[c.TYPE], move]
    percent = max(100 - rules[c.R_SCALE_STEP] * defender[c.COMBO_HITS], rules[c.R_SCALE_FLOOR])
    damage = min(data[c.M_DAMAGE] * percent // 100, defender[c.HEALTH])
    defender[c.HEALTH] -= damage
    defender[c.COMBO_HITS] += 1
    defender[c.COMBO_DAMAGE] += damage
    # Moves that cost meter earn none, and neither does the owner of an active domain.
    if data[c.M_COST] == 0 and match[c.DOMAIN_OWNER] != c.PLAYER_1 + p:
        gain_meter(attacker, damage * rules[c.R_METER_DEALT], rules)
    if match[c.DOMAIN_OWNER] != c.PLAYER_1 + 1 - p:
        gain_meter(defender, damage * rules[c.R_METER_TAKEN], rules)
    if in_power_windup(defender, moves):
        add_fighter_event(events, c.EV_INTERRUPT, 1 - p, defender)

    was_airborne = is_airborne(defender)
    defender[c.STATE_TICK] = 0
    defender[c.MOVE] = c.NO_MOVE
    defender[c.VX] = 0
    defender[c.STUN] = 0
    stun = data[c.M_HIT_STUN]
    push_ticks = stun if stun > 0 else rules[c.R_KNOCK_PUSH_TICKS]
    set_push(defender, defender[c.SIDE] * data[c.M_PUSH], push_ticks)

    if defender[c.HEALTH] == 0:
        defender[c.STATE] = c.DEFEATED
    elif was_airborne:
        defender[c.STATE] = c.LAUNCHED
        defender[c.CROUCHING] = 0
        defender[c.VY] = rules[c.R_AIR_POP]
        defender[c.AIR_HITS] += 1
    elif move == c.THROW:
        defender[c.STATE] = c.DOWN
        defender[c.CROUCHING] = 1
        add_fighter_event(events, c.EV_KNOCKDOWN, 1 - p, defender)
    elif data[c.M_LAUNCH] > 0:
        defender[c.STATE] = c.LAUNCHED
        defender[c.CROUCHING] = 0
        defender[c.VY] = data[c.M_LAUNCH]
        add_fighter_event(events, c.EV_LAUNCH, p, defender)
    else:
        defender[c.STATE] = c.HIT_STUN
        defender[c.STUN] = stun
    return damage


def land_attack(p, match, fighter, move, blocked, x, y, rules, moves, events):
    """Apply one attack that connected. Returns how long the fight freezes."""
    attacker = fighter[p]
    defender = fighter[1 - p]
    data = moves[attacker[c.TYPE], move]
    if blocked:
        apply_block(defender, data)
        add_event(events, c.EV_BLOCK, p, move, 0, x, y)
        return data[c.M_HITSTOP] * rules[c.R_BLOCK_STOP_PERCENT] // 100
    damage = apply_hit(p, match, attacker, defender, move, moves, rules, events)
    add_event(events, c.EV_THROW if move == c.THROW else c.EV_HIT, p, move, damage, x, y)
    return data[c.M_HITSTOP]


def resolve_hits(match, fighter, buttons_0, buttons_1, rules, moves, events):
    """Work out both hits first, then apply them, so a trade never favours either player."""
    a = fighter[0]
    b = fighter[1]
    a_hits = connects(a, b, rules, moves)
    b_hits = connects(b, a, rules, moves)
    if not a_hits and not b_hits:
        return
    a_move = a[c.MOVE]
    b_move = b[c.MOVE]
    a_x = a_y = b_x = b_y = 0
    if a_hits:
        a_x, a_y = contact_point(a, b, rules, moves)
    if b_hits:
        b_x, b_y = contact_point(b, a, rules, moves)

    if a_hits and b_hits:
        if a_move == c.THROW and b_move == c.THROW:
            clash(match, fighter, a_x, a_y, rules, moves, events)
            return
        # A strike beats a throw that connects on the same tick.
        if a_move == c.THROW:
            a_hits = False
        elif b_move == c.THROW:
            b_hits = False

    b_blocked = a_hits and blocks(b, buttons_1, moves[a[c.TYPE], a_move, c.M_GUARD])
    a_blocked = b_hits and blocks(a, buttons_0, moves[b[c.TYPE], b_move, c.M_GUARD])
    if a_hits:
        a[c.CONTACT] = c.TOUCHED_BLOCK if b_blocked else c.TOUCHED_HIT
    if b_hits:
        b[c.CONTACT] = c.TOUCHED_BLOCK if a_blocked else c.TOUCHED_HIT
    if a_hits:
        freeze = land_attack(0, match, fighter, a_move, b_blocked, a_x, a_y, rules, moves, events)
        match[c.FREEZE] = max(match[c.FREEZE], freeze)
    if b_hits:
        freeze = land_attack(1, match, fighter, b_move, a_blocked, b_x, b_y, rules, moves, events)
        match[c.FREEZE] = max(match[c.FREEZE], freeze)


def clash(match, fighter, x, y, rules, moves, events):
    """Both throws connected: push apart, with no damage. Both throws still have to finish."""
    for p in range(2):
        f = fighter[p]
        f[c.CONTACT] = c.TOUCHED_BLOCK
        set_push(f, f[c.SIDE] * rules[c.R_CLASH_PUSH], rules[c.R_KNOCK_PUSH_TICKS])
        match[c.FREEZE] = max(match[c.FREEZE], moves[f[c.TYPE], c.THROW, c.M_HITSTOP])
    add_event(events, c.EV_THROW_CLASH, 0, c.THROW, 0, x, y)


def note_beams(fighter, moves, events):
    """Tells effects and sound that a beam is firing. The rules never read it."""
    for p in range(2):
        f = fighter[p]
        if (
            f[c.STATE] == c.ATTACK
            and f[c.MOVE] == c.BEAM
            and f[c.STATE_TICK] == moves[f[c.TYPE], c.BEAM, c.M_STARTUP]
        ):
            add_fighter_event(events, c.EV_BEAM_FIRE, p, f)


def finish_heals(fighter, rules, moves, events):
    """After hits, so a hit on the last tick of the windup still stops it."""
    for p in range(2):
        f = fighter[p]
        if f[c.STATE] != c.ATTACK:
            continue
        move = moves[f[c.TYPE], f[c.MOVE]]
        if move[c.M_HEAL] > 0 and f[c.STATE_TICK] == move[c.M_STARTUP]:
            healed = min(move[c.M_HEAL], rules[c.R_HEALTH] - f[c.HEALTH])
            f[c.HEALTH] += healed
            add_event(events, c.EV_HEAL, p, f[c.MOVE], healed, f[c.X], f[c.Y])
