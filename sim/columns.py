"""Column numbers and codes for the state arrays, the event list and the number tables.

Change RULES_VERSION whenever a change in sim/ could alter how a fight plays out.
"""

RULES_VERSION = 8
TICKS_PER_SECOND = 60
UNITS_PER_PIXEL = 256
METER_UNITS = 40  # per point of meter, so 1 per 4 damage and 1 per 5 are both whole

# match[matches, MATCH_COLUMNS]
(
    TICK,
    SEED,
    PHASE,
    ROUND,
    TIMER,
    PAUSE_LEFT,
    WINS_1,
    WINS_2,
    WINNER,
    ROUND_RESULT,
    FREEZE,  # frozen ticks still to come, after a hit or as a domain begins
    DOMAIN_OWNER,  # NOBODY, PLAYER_1 or PLAYER_2
    DOMAIN_LEFT,
) = range(13)
MATCH_COLUMNS = 13

# fighter[matches, 2, FIGHTER_COLUMNS]
(
    X,  # centre of the body, units
    Y,  # feet height above the floor, units
    VX,
    VY,
    FACING,  # 1 right, -1 left
    SIDE,  # -1 if left of the opponent, 1 if right
    TYPE,  # which fighter's moves to use
    HEALTH,
    METER,  # in METER_UNITS, kept between rounds
    STATE,
    STATE_TICK,
    MOVE,  # attack in use, or NO_MOVE
    CONTACT,  # what this use of the attack has touched
    STUN,  # stunned ticks still to come
    CROUCHING,
    PUSH,  # signed total push back, units
    PUSH_TICKS,  # ticks it is spread over
    PUSH_DONE,
    COMBO_HITS,  # hits taken since last able to act
    COMBO_DAMAGE,
    AIR_HITS,  # the ones taken in the air
    USED_ONCE,  # bits: once-per-round moves already started this round
    AIR_JUMPS,  # extra jumps used since last on the floor
    AIR_DASHES,  # dashes used since last on the floor
    BUFFER_BUTTON,  # latest attack or dash press not yet used, or 0
    BUFFER_HELD,  # directions held when it was pressed
    BUFFER_LEFT,  # ticks before it is forgotten
    PREV_INPUT,
) = range(28)
FIGHTER_COLUMNS = 28

# events[matches, EVENT_SLOTS, EVENT_COLUMNS]: what happened this tick, first slots first
(E_KIND, E_PLAYER, E_MOVE, E_VALUE, E_X, E_Y) = range(6)
EVENT_COLUMNS = 6
EVENT_SLOTS = 16  # more than one tick can fill; a test checks this
# E_KIND. E_PLAYER is 0 or 1: who acted, or who landed.
(
    NO_EVENT,
    EV_ROUND_START,  # value: round number
    EV_ROUND_END,  # value: ROUND_RESULT code
    EV_MOVE,  # an attack started
    EV_JUMP,
    EV_DASH,
    EV_LAND,
    EV_HIT,  # value: damage
    EV_BLOCK,
    EV_THROW,  # value: damage
    EV_THROW_CLASH,
    EV_LAUNCH,
    EV_KNOCKDOWN,  # player: who fell
    EV_INTERRUPT,  # a power was stopped in its windup; player: who lost it
    EV_DOMAIN_START,
    EV_DOMAIN_END,
    EV_DOMAIN_CLASH,
    EV_HEAL,  # value: health restored
    EV_BEAM_FIRE,  # the beam's windup is over
) = range(19)

# PHASE
FIGHT, PAUSE, OVER = range(3)
# WINNER and ROUND_RESULT
NOBODY, PLAYER_1, PLAYER_2, DRAW = range(4)
# STATE
(
    IDLE,
    WALK,
    CROUCH,
    JUMP,
    DASH,
    ATTACK,
    BLOCK_STUN,
    HIT_STUN,
    DEFEATED,
    LAUNCHED,
    DOWN,
    GETTING_UP,
    LANDING,
) = range(13)
# MOVE
NO_MOVE, LIGHT, HEAVY, LOW, LAUNCHER, AIR, THROW = -1, 0, 1, 2, 3, 4, 5
RESTORE, BEAM, DOMAIN = 6, 7, 8  # the powers
MOVE_COUNT = 9
CANCEL_JUMP = 30  # bit in M_CANCELS; lower bits are move numbers
# CONTACT
NO_CONTACT, TOUCHED_HIT, TOUCHED_BLOCK = range(3)

# Input bits
IN_LEFT, IN_RIGHT, IN_UP, IN_DOWN = 1, 2, 4, 8
IN_LIGHT, IN_HEAVY, IN_SPECIAL, IN_SUPER, IN_THROW, IN_DASH = 16, 32, 64, 128, 256, 512
DIRECTIONS = 15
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
    R_AIR_JUMPS,
    R_AIR_JUMP_SPEED,
    R_AIR_DASHES,
    R_LANDING_TICKS,
    R_BODY_WIDTH,
    R_STAND_HEIGHT,
    R_CROUCH_HEIGHT,
    R_BUFFER,
    R_BLOCK_STOP_PERCENT,
    R_SCALE_STEP,
    R_SCALE_FLOOR,
    R_AIR_POP,
    R_AIR_LIMIT,
    R_DOWN_TICKS,
    R_GET_UP_TICKS,
    R_KNOCK_PUSH_TICKS,  # for launches and throws, which have no stun to spread it over
    R_CLASH_PUSH,
    R_METER_MAX,
    R_METER_DEALT,  # METER_UNITS gained per damage
    R_METER_TAKEN,
    R_DOMAIN_TICKS,
) = range(36)
RULE_COLUMNS = 36

# moves[fighter types, MOVE_COUNT, MOVE_COLUMNS]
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
    M_PUSH,  # away from the attacker
    M_HITSTOP,
    M_LAUNCH,  # upward speed given to a grounded opponent, or 0
    M_GUARD,
    M_CANCELS,  # bits: moves this one may become after a hit
    M_COST,  # in METER_UNITS, spent as the windup starts
    M_START_FREEZE,
    M_HEAL,  # health given to the user as the windup ends
    M_ONCE,  # 1 if it can be started only once a round
) = range(18)
MOVE_COLUMNS = 18
# M_GUARD: how it must be blocked. Throws cannot be.
GUARD_ANY, GUARD_CROUCH, GUARD_STAND, GUARD_NONE = range(4)
