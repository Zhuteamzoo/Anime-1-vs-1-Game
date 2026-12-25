"""Column numbers and codes for the two state arrays and the number tables.

Change RULES_VERSION whenever a change in sim/ could alter how a fight plays out.
"""

RULES_VERSION = 1
TICKS_PER_SECOND = 60
UNITS_PER_PIXEL = 256

# match[matches, MATCH_COLUMNS]
(TICK, SEED, PHASE, ROUND, TIMER, PAUSE_LEFT, WINS_1, WINS_2, WINNER, ROUND_RESULT) = range(10)
MATCH_COLUMNS = 10

# fighter[matches, 2, FIGHTER_COLUMNS]
(
    X,  # centre of the body, units
    Y,  # feet height above the floor, units
    VX,
    VY,
    FACING,  # 1 right, -1 left
    SIDE,  # -1 if left of the opponent, 1 if right
    HEALTH,
    STATE,
    STATE_TICK,
    MOVE,  # attack in use, or NO_MOVE
    HAS_HIT,
    STUN,  # stunned ticks still to come
    CROUCHING,
    PUSH,  # signed total push back, units
    PUSH_TICKS,  # ticks it is spread over
    PUSH_DONE,
    PREV_INPUT,
) = range(17)
FIGHTER_COLUMNS = 17

# PHASE
FIGHT, PAUSE, OVER = range(3)
# WINNER and ROUND_RESULT
NOBODY, PLAYER_1, PLAYER_2, DRAW = range(4)
# STATE
IDLE, WALK, CROUCH, JUMP, DASH, ATTACK, BLOCK_STUN, HIT_STUN, DEFEATED = range(9)
# MOVE
NO_MOVE, LIGHT, HEAVY, LOW = -1, 0, 1, 2
MOVE_COUNT = 3

# Input bits. SPECIAL, SUPER and THROW are reserved so old replays stay readable.
IN_LEFT, IN_RIGHT, IN_UP, IN_DOWN = 1, 2, 4, 8
IN_LIGHT, IN_HEAVY, IN_SPECIAL, IN_SUPER, IN_THROW, IN_DASH = 16, 32, 64, 128, 256, 512
INPUT_MASK = 1023

# rules[RULE_COLUMNS]
(
    R_STAGE_WIDTH,
    R_MAX_SEPARATION,
    R_START_GAP,
    R_HEALTH,
    R_ROUND_TICKS,
    R_WINS_NEEDED,
    R_MAX_ROUNDS,
    R_INTERMISSION,
    R_WALK_FORWARD,
    R_WALK_BACK,
    R_DASH_SPEED,
    R_DASH_TICKS,
    R_JUMP_SPEED,
    R_GRAVITY,
    R_JUMP_SIDEWAYS,
    R_BODY_WIDTH,
    R_STAND_HEIGHT,
    R_CROUCH_HEIGHT,
) = range(18)
RULE_COLUMNS = 18

# moves[MOVE_COUNT, MOVE_COLUMNS]
(
    M_STARTUP,
    M_ACTIVE,
    M_RECOVERY,
    M_DAMAGE,
    M_REACH,
    M_BOTTOM,
    M_TOP,
    M_HIT_STUN,
    M_BLOCK_STUN,
    M_PUSH,
    M_MUST_CROUCH,
) = range(11)
MOVE_COLUMNS = 11
