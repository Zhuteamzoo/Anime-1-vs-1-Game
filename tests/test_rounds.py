from helpers import RULES, Duel

from sim import columns as c

PAUSE = int(RULES[c.R_INTERMISSION])


def knock_out(duel, loser):
    """Loser is one hit from defeat; the other fighter lands a light attack."""
    duel.place(463, 34)
    (duel.a if loser == 1 else duel.b)[c.HEALTH] = 10
    buttons = [c.IN_LIGHT, c.IN_LIGHT]
    buttons[loser - 1] = 0
    duel.tick(*buttons)
    duel.tick(count=5)


def test_three_round_wins_end_the_match():
    duel = Duel()
    for wins in (1, 2):
        knock_out(duel, loser=2)
        assert (duel.m[c.PHASE], duel.m[c.ROUND_RESULT]) == (c.PAUSE, c.PLAYER_1)
        assert duel.m[c.WINS_1] == wins
        duel.tick(count=PAUSE)
        assert (duel.m[c.PHASE], duel.m[c.ROUND]) == (c.FIGHT, wins + 1)
        assert duel.b[c.HEALTH] == 1000
    knock_out(duel, loser=2)
    assert (duel.m[c.PHASE], duel.m[c.WINNER]) == (c.OVER, c.PLAYER_1)
    frozen = duel.fighter.copy()
    duel.tick(c.IN_RIGHT, c.IN_RIGHT, count=10)
    assert (duel.fighter[..., : c.PREV_INPUT] == frozen[..., : c.PREV_INPUT]).all()


def test_time_runs_out_and_more_health_wins():
    duel = Duel()
    duel.b[c.HEALTH] = 900
    duel.tick(count=3599)
    assert (duel.m[c.PHASE], duel.m[c.TIMER]) == (c.FIGHT, 1)
    duel.tick()
    assert (duel.m[c.PHASE], duel.m[c.ROUND_RESULT]) == (c.PAUSE, c.PLAYER_1)


def test_equal_health_at_time_is_a_draw_and_seven_draws_end_the_match():
    duel = Duel()
    for number in range(1, 8):
        assert duel.m[c.ROUND] == number
        duel.m[c.TIMER] = 1
        duel.tick()
        assert duel.m[c.ROUND_RESULT] == c.DRAW
        assert duel.m[c.WINS_1] == duel.m[c.WINS_2] == 0
        if number < 7:
            duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.WINNER]) == (c.OVER, c.DRAW)


def test_two_draws_still_leave_room_for_a_winner():
    duel = Duel()
    for _ in range(2):
        duel.m[c.TIMER] = 1
        duel.tick(count=1 + PAUSE)
    for loser in (1, 2, 1, 2):
        knock_out(duel, loser)
        duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.ROUND]) == (c.FIGHT, 7)
    knock_out(duel, loser=2)
    assert (duel.m[c.PHASE], duel.m[c.WINNER]) == (c.OVER, c.PLAYER_1)


def test_two_wins_after_seven_rounds_is_still_a_draw():
    duel = Duel()
    for _ in range(2):
        knock_out(duel, loser=2)
        duel.tick(count=PAUSE)
    for _ in range(5):
        duel.m[c.TIMER] = 1
        duel.tick()
        duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.WINNER], duel.m[c.WINS_1]) == (c.OVER, c.DRAW, 2)


def test_both_falling_on_the_same_tick_is_a_draw():
    duel = Duel(gap=34)
    duel.a[c.HEALTH] = duel.b[c.HEALTH] = 40
    duel.tick(c.IN_LIGHT, c.IN_LIGHT)
    duel.tick(count=5)
    assert duel.a[c.STATE] == duel.b[c.STATE] == c.DEFEATED
    assert duel.m[c.ROUND_RESULT] == c.DRAW
    assert duel.m[c.WINS_1] == duel.m[c.WINS_2] == 0
