import pytest
from helpers import MOVES_0, UNIT, Duel

from sim import columns as c

LEFT, RIGHT, DOWN = c.IN_LEFT, c.IN_RIGHT, c.IN_DOWN
ATTACKS = [(c.IN_LIGHT, c.LIGHT), (c.IN_HEAVY, c.HEAVY), (DOWN | c.IN_LIGHT, c.LOW)]


def timing(move):
    return tuple(int(MOVES_0[move, i]) for i in (c.M_STARTUP, c.M_ACTIVE, c.M_RECOVERY))


def hit_tick(button, appear_at, gap=34):
    """Player 2 is out of reach until the given tick of the attack. Return the tick hit."""
    duel = Duel(gap=200, at=300)
    for tick in range(60):
        if tick == appear_at:
            duel.b[c.X] = duel.a[c.X] + gap * UNIT
        duel.tick(button if tick == 0 else 0)
        if duel.b[c.HEALTH] < 1000:
            return tick
    return None


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_first_and_last_active_tick(button, move):
    startup, active, _ = timing(move)
    assert hit_tick(button, 0) == startup  # nothing during startup
    assert hit_tick(button, startup + active - 1) == startup + active - 1
    assert hit_tick(button, startup + active) is None


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_attacker_is_free_after_recovery(button, move):
    duel = Duel(gap=200)
    duel.tick(button)
    duel.tick(count=sum(timing(move)) - 1)
    assert duel.a[c.STATE] == c.ATTACK
    duel.tick()
    assert duel.a[c.STATE] == c.IDLE


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_one_hit_per_use(button, move):
    duel = Duel(gap=34)
    duel.tick(button)
    duel.tick(count=60)
    assert duel.b[c.HEALTH] == 1000 - MOVES_0[move, c.M_DAMAGE]


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_reach_is_measured_from_the_body(button, move):
    edge = 28 + int(MOVES_0[move, c.M_REACH]) // UNIT
    startup = timing(move)[0]
    assert hit_tick(button, 0, gap=edge - 1) == startup
    assert hit_tick(button, 0, gap=edge) is None


@pytest.mark.parametrize(("button", "move"), ATTACKS)
@pytest.mark.parametrize("crouch", [False, True])
def test_standing_and_crouching_blocks(button, move, crouch):
    guard = RIGHT | (DOWN if crouch else 0)  # player 2 is on the right, so right is away
    duel = Duel(gap=34)
    duel.tick(button, guard)
    for _ in range(timing(move)[0]):
        duel.tick(0, guard)
    blocked = crouch or move != c.LOW
    assert duel.b[c.STATE] == (c.BLOCK_STUN if blocked else c.HIT_STUN)
    assert duel.b[c.HEALTH] == 1000 - (0 if blocked else MOVES_0[move, c.M_DAMAGE])


def test_holding_toward_the_opponent_does_not_block():
    duel = Duel(gap=34)
    duel.tick(c.IN_LIGHT, LEFT)
    duel.tick(0, LEFT, count=5)
    assert duel.b[c.STATE] == c.HIT_STUN


def test_cannot_block_in_the_air_or_while_attacking():
    jumper = Duel(gap=34)
    jumper.tick(c.IN_HEAVY, c.IN_UP)
    jumper.tick(0, RIGHT, count=12)
    assert 0 < jumper.b[c.Y] and jumper.b[c.STATE] != c.BLOCK_STUN
    busy = Duel(gap=34)
    busy.tick(c.IN_LIGHT, c.IN_HEAVY)
    busy.tick(0, RIGHT, count=5)
    assert busy.b[c.STATE] == c.HIT_STUN


@pytest.mark.parametrize(("button", "move"), ATTACKS)
@pytest.mark.parametrize("blocked", [False, True])
def test_stun_lasts_exactly_as_listed(button, move, blocked):
    guard = (RIGHT | DOWN) if blocked else 0
    stun = int(MOVES_0[move, c.M_BLOCK_STUN if blocked else c.M_HIT_STUN])
    stunned = c.BLOCK_STUN if blocked else c.HIT_STUN
    duel = Duel(gap=34)
    duel.tick(button, guard)
    for _ in range(timing(move)[0]):
        duel.tick(0, guard)
    assert duel.b[c.STATE] == stunned
    duel.thaw()
    for _ in range(stun):
        duel.tick()
        assert duel.b[c.STATE] == stunned
    duel.tick()
    assert duel.b[c.STATE] == c.IDLE


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_push_back_adds_up_exactly(button, move):
    duel = Duel(gap=34)
    duel.tick(button)
    duel.tick(count=60)
    assert duel.b[c.X] - duel.a[c.X] == 34 * UNIT + MOVES_0[move, c.M_PUSH]


@pytest.mark.parametrize(("button", "move"), ATTACKS)
def test_against_a_wall_the_attacker_is_pushed_instead(button, move):
    duel = Duel(gap=34, at=960 - 14 - 34)
    wall = duel.b[c.X]
    start = duel.a[c.X]
    duel.tick(button)
    duel.tick(count=60)
    assert duel.b[c.X] == wall
    assert start - duel.a[c.X] == MOVES_0[move, c.M_PUSH]


def test_a_trade_hurts_both():
    duel = Duel(gap=34)
    duel.tick(c.IN_LIGHT, c.IN_LIGHT)
    duel.tick(count=5)
    assert duel.a[c.HEALTH] == duel.b[c.HEALTH] == 960
    assert duel.a[c.STATE] == duel.b[c.STATE] == c.HIT_STUN
