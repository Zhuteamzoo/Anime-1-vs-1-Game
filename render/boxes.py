"""The two coloured boxes, their attacks and the debug outlines, as rectangles."""

from render.particles import FLOOR_Y
from sim import columns as c
from sim.combat import can_be_struck, hitbox, hurtbox, is_active
from sim.movement import body_height

PLAYER_COLORS = ((0.86, 0.42, 0.22), (0.20, 0.55, 0.82))
WINDUP = (1.0, 0.85, 0.35)
HEAL_GLOW = (0.35, 1.0, 0.45)
DOMAIN_SHADE = (0.03, 0.0, 0.10, 0.6)
BODY_OUTLINE = (1.0, 1.0, 1.0, 1.0)
HURT_OUTLINE = (0.3, 1.0, 0.4, 1.0)
HIT_OUTLINE = (1.0, 0.2, 0.2, 1.0)


def screen_rect(box, camera: int):
    """(left, right, bottom, top) in units to (x, y, width, height) in game pixels."""
    left, right, bottom, top = (float(v) / c.UNITS_PER_PIXEL for v in box)
    return (round(left) - camera, round(FLOOR_Y - top), round(right - left), round(top - bottom))


def outline(rect, color):
    x, y, w, h = rect
    return [
        ((x, y, w, 1), color),
        ((x, y + h - 1, w, 1), color),
        ((x, y, 1, h), color),
        ((x + w - 1, y, 1, h), color),
    ]


def domain_shade(match, fighter, size):
    """Darkens the stage while a domain is starting or active."""
    starting = (fighter[:, c.STATE] == c.ATTACK) & (fighter[:, c.MOVE] == c.DOMAIN)
    if match[c.DOMAIN_OWNER] != c.NOBODY or starting.any():
        return [((0, 0, *size), DOMAIN_SHADE)]
    return []


def heal_charge(f, moves) -> float:
    """How far through a Restore windup, from just above 0 to 1, or 0 if not in one."""
    if f[c.STATE] != c.ATTACK or f[c.MOVE] != c.RESTORE:
        return 0.0
    startup = int(moves[f[c.TYPE], c.RESTORE, c.M_STARTUP])
    tick = int(f[c.STATE_TICK])
    return (tick + 1) / (startup + 1) if tick <= startup else 0.0


def heal_glow(body, charge: float):
    """Soft green layers around the body that widen and brighten as it charges."""
    x, y, w, h = body
    layers = []
    for spread in (12, 8, 4):
        grow = round(spread * (0.4 + 0.6 * charge))
        rect = (x - grow, y - grow, w + 2 * grow, h + grow)  # it stops at the floor
        layers.append((rect, (*HEAL_GLOW, 0.12 + 0.22 * charge)))
    return layers


def fighter_rects(fighter, rules, moves, camera: int, show: set[str]):
    """fighter is one match's [2, columns] array. Returns a list of (rect, rgba)."""
    result = []
    for p in range(2):
        f = fighter[p]
        base = PLAYER_COLORS[p]
        color = (*base, 1.0)
        if f[c.STATE] == c.HIT_STUN:
            color = (1.0, 0.93, 0.85, 1.0) if f[c.STATE_TICK] < 4 else (0.55, 0.22, 0.22, 1.0)
        elif f[c.STATE] == c.BLOCK_STUN:
            color = (*(v * 0.45 + 0.35 for v in base), 1.0)
        elif f[c.STATE] in (c.LAUNCHED, c.DOWN):
            color = (0.55, 0.22, 0.22, 1.0)
        elif f[c.STATE] == c.GETTING_UP:  # cannot be hit
            color = (*base, 0.5)
        elif f[c.STATE] == c.ATTACK and f[c.MOVE] in (c.BEAM, c.DOMAIN):
            # Brightens through the windup, as a warning.
            startup = int(moves[f[c.TYPE], f[c.MOVE], c.M_STARTUP])
            glow = min(int(f[c.STATE_TICK]) / startup, 1.0) * 0.8 + 0.2
            color = (*(v + (w - v) * glow for v, w in zip(base, WINDUP, strict=True)), 1.0)
        elif f[c.STATE] == c.LANDING:
            color = (*(v * 0.7 for v in base), 1.0)
        half = int(rules[c.R_BODY_WIDTH]) // 2
        charge = heal_charge(f, moves)
        height = int(body_height(f, rules))
        feet = f[c.Y]
        if f[c.STATE] == c.DEFEATED:  # lies on the floor, even if beaten mid-jump
            feet = 0
            height //= 4
        elif f[c.STATE] == c.DOWN:
            height //= 3
        body = screen_rect((f[c.X] - half, f[c.X] + half, feet, feet + height), camera)
        if charge > 0:
            result += heal_glow(body, charge)
            color = (
                *(v + (w - v) * charge * 0.6 for v, w in zip(base, HEAL_GLOW, strict=True)),
                1.0,
            )
        result.append((body, color))
        x, y, w, _ = body
        eye_x = x + w - 9 if f[c.FACING] > 0 else x + 4
        result.append(((eye_x, y + 5, 5, 4), (0.08, 0.06, 0.12, 1.0)))

        if f[c.STATE] == c.ATTACK and f[c.MOVE] not in (c.RESTORE, c.DOMAIN):
            strike = hitbox(f, rules, moves)
            if is_active(f, moves):
                result.append((screen_rect(strike, camera), (*base, 1.0)))
            else:  # a short, faint limb shows the windup and recovery
                x_, y_, w_, h_ = screen_rect(strike, camera)
                short = min(w_ // 3, 14)
                start = x_ if f[c.FACING] > 0 else x_ + w_ - short
                result.append(((start, y_, short, h_), (*base, 0.55)))

        if "body" in show:
            result += outline(body, BODY_OUTLINE)
        if "hurt" in show and can_be_struck(f, rules):
            result += outline(screen_rect(hurtbox(f, rules), camera), HURT_OUTLINE)
        if "hit" in show and is_active(f, moves):
            result += outline(screen_rect(hitbox(f, rules, moves), camera), HIT_OUTLINE)
    return result
