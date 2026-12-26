"""Which picture shows what a fighter is doing. Reads the match, never changes it."""

from sim import columns as c

MOVE_NAMES = {
    c.LIGHT: "light",
    c.HEAVY: "heavy",
    c.LOW: "low",
    c.LAUNCHER: "launcher",
    c.AIR: "air",
    c.THROW: "throw",
    c.RESTORE: "restore",
    c.BEAM: "beam",
    c.DOMAIN: "domain",
}
IDLE_TICKS, WALK_TICKS, DASH_TICKS = 16, 6, 5
FALL_SPEED = 450.0  # pixels per second squared, for the picture only, once a round is over
WIN_DELAY, WIN_TURN = 0.5, 0.35  # seconds


def cycle(name: str, tick: int, ticks_each: int, count: int, backward: bool = False) -> str:
    i = tick // ticks_each % count
    return f"{name}_{count - 1 - i if backward else i}"


def halves(name: str, done: int, length: int) -> str:
    """The first or second picture of a part of a move that has two."""
    return f"{name}_{int(done * 2 >= length)}"


def attack_pose(f, moves) -> str:
    move = moves[f[c.TYPE], f[c.MOVE]]
    name, tick = MOVE_NAMES[int(f[c.MOVE])], int(f[c.STATE_TICK])
    startup, active, recovery = (int(move[i]) for i in (c.M_STARTUP, c.M_ACTIVE, c.M_RECOVERY))
    if tick < startup:
        if name == "domain":
            return "domain_raise"
        if name in ("restore", "beam"):
            return halves(f"{name}_windup", tick, startup)
        return halves("heavy_startup", tick, startup) if name == "heavy" else f"{name}_startup"
    if tick < startup + active:
        return "domain_snap" if name == "domain" else f"{name}_active"
    done = tick - startup - active
    if name in ("heavy", "launcher"):
        return halves(f"{name}_recovery", done, recovery)
    if name == "throw" and f[c.CONTACT] == c.TOUCHED_HIT and done * 2 < recovery:
        return "throw_toss"
    return f"{name}_recovery"


def pose(f, tick: int, moves) -> str:
    """The name of the picture for one fighter's row."""
    state, state_tick = int(f[c.STATE]), int(f[c.STATE_TICK])
    backward = f[c.VX] * f[c.FACING] < 0
    if state == c.WALK:
        return cycle("walk", tick, WALK_TICKS, 6, backward)
    if state == c.CROUCH:
        return "crouch"
    if state == c.JUMP:
        if f[c.VY] <= 0:
            return "jump_down"
        if f[c.AIR_JUMPS] > 0:
            return "double_0" if state_tick < 4 else "double_1"
        return "jump_up"
    if state == c.DASH:
        name = "air_dash" if f[c.Y] > 0 else "dash"
        return cycle(f"{name}_back" if backward else name, state_tick, DASH_TICKS, 2)
    if state == c.ATTACK:
        return attack_pose(f, moves)
    if state == c.BLOCK_STUN:
        return "block_low" if f[c.CROUCHING] else "block"
    if state == c.HIT_STUN:
        return "hurt_0" if state_tick < 8 else "hurt_1"
    if state == c.LAUNCHED:
        return "launched_0" if f[c.VY] > 0 else "launched_1"
    if state == c.GETTING_UP:
        return "get_up_0" if state_tick < 6 else "get_up_1"
    still = {c.DOWN: "down", c.DEFEATED: "defeated", c.LANDING: "land"}
    return still.get(state) or cycle("idle", tick, IDLE_TICKS, 4)


def ending_height(height: float, seconds: float) -> float:
    """The rules stop when a round ends. The picture still lets everyone drop to the floor."""
    return max(height - FALL_SPEED * seconds * seconds / 2, 0.0)


def ending_pose(f, height: float, won: bool, seconds: float, tick: int, moves) -> str:
    """Once a round is over: the winner turns away and glances back. height is as drawn."""
    state = f[c.STATE]
    if state == c.DEFEATED:
        if height > 0:
            return "launched_1"
        return "hurt_0" if seconds < 0.15 else "defeated"
    if height > 0:
        return pose(f, tick, moves)
    if state == c.LAUNCHED or state == c.DOWN:
        return "down"
    if seconds < WIN_DELAY:
        return "land" if f[c.Y] > 0 else pose(f, tick, moves)
    if won:
        return "win_0" if seconds < WIN_DELAY + WIN_TURN else "win_1"
    return cycle("idle", int(seconds * c.TICKS_PER_SECOND), IDLE_TICKS, 4)
