"""Turn the move data into whole-number arrays. Runs when loading, never inside a tick."""

import numpy as np

from sim import columns as c

MOVE_NUMBERS = {
    "light": c.LIGHT,
    "heavy": c.HEAVY,
    "low": c.LOW,
    "launcher": c.LAUNCHER,
    "air": c.AIR,
    "throw": c.THROW,
    "restore": c.RESTORE,
    "beam": c.BEAM,
    "domain": c.DOMAIN,
}
CANCEL_BITS = MOVE_NUMBERS | {"jump": c.CANCEL_JUMP}
GUARDS = {
    "any": c.GUARD_ANY,
    "crouch": c.GUARD_CROUCH,
    "stand": c.GUARD_STAND,
    "none": c.GUARD_NONE,
}


def to_units(pixels: float) -> int:
    units = pixels * c.UNITS_PER_PIXEL
    if units != int(units):
        raise ValueError(f"{pixels} pixels is not a whole number of units")
    return int(units)


def meter_per_damage(damage_per_point: int) -> int:
    units, left_over = divmod(c.METER_UNITS, damage_per_point)
    if left_over:
        raise ValueError(f"{damage_per_point} damage per point does not divide METER_UNITS")
    return units


def build_rules(config: dict) -> np.ndarray:
    stage, match = config["stage"], config["match"]
    movement, body = config["movement"], config["body"]
    combo, knockdown, meter = config["combo"], config["knockdown"], config["meter"]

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
    rules[c.R_AIR_JUMPS] = movement["air_jumps"]
    rules[c.R_AIR_JUMP_SPEED] = to_units(movement["air_jump_speed"])
    rules[c.R_AIR_DASHES] = movement["air_dashes"]
    rules[c.R_LANDING_TICKS] = movement["landing_ticks"]
    rules[c.R_BODY_WIDTH] = to_units(body["width"])
    rules[c.R_STAND_HEIGHT] = to_units(body["stand_height"])
    rules[c.R_CROUCH_HEIGHT] = to_units(body["crouch_height"])
    rules[c.R_BUFFER] = config["input_buffer_ticks"]
    rules[c.R_BLOCK_STOP_PERCENT] = config["blocked_hitstop_percent"]
    rules[c.R_SCALE_STEP] = combo["scale_step_percent"]
    rules[c.R_SCALE_FLOOR] = combo["scale_floor_percent"]
    rules[c.R_AIR_POP] = to_units(combo["air_pop_speed"])
    rules[c.R_AIR_LIMIT] = combo["air_hit_limit"]
    rules[c.R_DOWN_TICKS] = knockdown["down_ticks"]
    rules[c.R_GET_UP_TICKS] = knockdown["get_up_ticks"]
    rules[c.R_KNOCK_PUSH_TICKS] = knockdown["push_ticks"]
    rules[c.R_CLASH_PUSH] = to_units(config["throw_clash_push"])
    rules[c.R_METER_MAX] = meter["max"] * c.METER_UNITS
    rules[c.R_METER_DEALT] = meter_per_damage(meter["damage_dealt_per_point"])
    rules[c.R_METER_TAKEN] = meter_per_damage(meter["damage_taken_per_point"])
    rules[c.R_DOMAIN_TICKS] = config["domain_ticks"]
    return rules


def build(config: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return (rules, moves). Lengths become units; speeds become units per tick."""
    fighters = config["fighters"]
    moves = np.zeros((len(fighters), c.MOVE_COUNT, c.MOVE_COLUMNS), dtype=np.int64)
    for kind, fighter in enumerate(fighters):
        for name, number in MOVE_NUMBERS.items():
            data, row = fighter["moves"][name], moves[kind, number]
            row[c.M_STARTUP] = data["startup"]
            row[c.M_ACTIVE] = data["active"]
            row[c.M_RECOVERY] = data["recovery"]
            row[c.M_DAMAGE] = data["damage"]
            row[c.M_REACH] = to_units(data["reach"])
            row[c.M_BOTTOM] = to_units(data["bottom"])
            row[c.M_TOP] = to_units(data["top"])
            row[c.M_HIT_STUN] = data["hit_stun"]
            row[c.M_BLOCK_STUN] = data["block_stun"]
            row[c.M_PUSH] = to_units(data["push"])
            row[c.M_HITSTOP] = data["hitstop"]
            row[c.M_LAUNCH] = to_units(data["launch_speed"])
            row[c.M_GUARD] = GUARDS[data["guard"]]
            row[c.M_CANCELS] = sum(1 << CANCEL_BITS[into] for into in data["cancels"])
            row[c.M_COST] = data.get("meter_cost", 0) * c.METER_UNITS
            row[c.M_START_FREEZE] = data.get("start_freeze", 0)
            row[c.M_HEAL] = data.get("heal", 0)
            row[c.M_ONCE] = int(data.get("once_per_round", False))
    return build_rules(config), moves
