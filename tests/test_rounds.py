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


def test_two_round_wins_end_the_match():
    duel = Duel()
    knock_out(duel, loser=2)
    assert (duel.m[c.PHASE], duel.m[c.ROUND_RESULT], duel.m[c.WINS_1]) == (c.PAUSE, c.PLAYER_1, 1)
    duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.ROUND], duel.b[c.HEALTH]) == (c.FIGHT, 2, 1000)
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


def test_equal_health_at_time_is_a_draw_and_five_draws_end_the_match():
    duel = Duel()
    for number in range(1, 6):
        assert duel.m[c.ROUND] == number
        duel.m[c.TIMER] = 1
        duel.tick()
        assert duel.m[c.ROUND_RESULT] == c.DRAW
        assert duel.m[c.WINS_1] == duel.m[c.WINS_2] == 0
        if number < 5:
            duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.WINNER]) == (c.OVER, c.DRAW)


def test_one_win_after_five_rounds_is_still_a_draw():
    duel = Duel()
    knock_out(duel, loser=2)
    duel.tick(count=PAUSE)
    for _ in range(4):
        duel.m[c.TIMER] = 1
        duel.tick()
        duel.tick(count=PAUSE)
    assert (duel.m[c.PHASE], duel.m[c.WINNER], duel.m[c.WINS_1]) == (c.OVER, c.DRAW, 1)


def test_both_falling_on_the_same_tick_is_a_draw():
    duel = Duel(gap=34)
    duel.a[c.HEALTH] = duel.b[c.HEALTH] = 40
    duel.tick(c.IN_LIGHT, c.IN_LIGHT)
    duel.tick(count=5)
    assert duel.a[c.STATE] == duel.b[c.STATE] == c.DEFEATED
    assert duel.m[c.ROUND_RESULT] == c.DRAW
    assert duel.m[c.WINS_1] == duel.m[c.WINS_2] == 0
