"""Turn the move data into whole-number arrays. Runs when loading, never inside a tick."""

import numpy as np

from sim import columns as c


def to_units(pixels: float) -> int:
    units = pixels * c.UNITS_PER_PIXEL
    if units != int(units):
        raise ValueError(f"{pixels} pixels is not a whole number of units")
    return int(units)


def build(config: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return (rules, moves). Lengths become units; speeds become units per tick."""
    stage, match = config["stage"], config["match"]
    movement, body = config["movement"], config["body"]

    rules = np.zeros(c.RULE_COLUMNS, dtype=np.int64)
    rules[c.R_STAGE_WIDTH] = to_units(stage["width"])
    rules[c.R_MAX_SEPARATION] = to_units(stage["max_separation"])
    rules[c.R_START_GAP] = to_units(stage["start_gap"])
    rules[c.R_HEALTH] = match["health"]
    rules[c.R_ROUND_TICKS] = match["round_ticks"]
    rules[c.R_WINS_NEEDED] = match["wins_needed"]
    rules[c.R_MAX_ROUNDS] = match["max_rounds"]
    rules[c.R_INTERMISSION] = match["intermission_ticks"]
    rules[c.R_WALK_FORWARD] = to_units(movement["walk_forward"])
    rules[c.R_WALK_BACK] = to_units(movement["walk_back"])
    rules[c.R_DASH_SPEED] = to_units(movement["dash_speed"])
    rules[c.R_DASH_TICKS] = movement["dash_ticks"]
    rules[c.R_JUMP_SPEED] = to_units(movement["jump_speed"])
    rules[c.R_GRAVITY] = movement["gravity_units"]
    rules[c.R_JUMP_SIDEWAYS] = to_units(movement["jump_sideways"])
    rules[c.R_BODY_WIDTH] = to_units(body["width"])
    rules[c.R_STAND_HEIGHT] = to_units(body["stand_height"])
    rules[c.R_CROUCH_HEIGHT] = to_units(body["crouch_height"])

    moves = np.zeros((c.MOVE_COUNT, c.MOVE_COLUMNS), dtype=np.int64)
    for index, name in ((c.LIGHT, "light"), (c.HEAVY, "heavy"), (c.LOW, "low")):
        attack = config["attacks"][name]
        moves[index, c.M_STARTUP] = attack["startup"]
        moves[index, c.M_ACTIVE] = attack["active"]
        moves[index, c.M_RECOVERY] = attack["recovery"]
        moves[index, c.M_DAMAGE] = attack["damage"]
        moves[index, c.M_REACH] = to_units(attack["reach"])
        moves[index, c.M_BOTTOM] = to_units(attack["bottom"])
        moves[index, c.M_TOP] = to_units(attack["top"])
        moves[index, c.M_HIT_STUN] = attack["hit_stun"]
        moves[index, c.M_BLOCK_STUN] = attack["block_stun"]
        moves[index, c.M_PUSH] = to_units(attack["push"])
        moves[index, c.M_MUST_CROUCH] = attack["must_crouch_block"]
    return rules, moves
