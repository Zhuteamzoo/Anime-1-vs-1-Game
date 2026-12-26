"""Big Orb Guy's pictures, and which one is shown when. How they look is judged by eye."""

import pygame
import pytest
from helpers import CONFIG, MOVES, RULES, UNIT, Duel
from inputs import random_inputs

from game import resources
from game.main import SKIN
from render.orbs import NAMES, orbs
from render.poses import MOVE_NAMES, WIN_DELAY, WIN_TURN, ending_pose, pose
from sim import columns as c
from sim.combat import hitbox

LOADED = resources.load_skin(SKIN)
FRAMES, CELL = LOADED["frames"], LOADED["cell"]


def picture(name, player=0):
    frame = FRAMES[name]
    return LOADED["sheets"][player].subsurface((frame["x"], frame["y"], CELL, CELL))


def test_sheets_match_the_art_spec():
    assert CELL == 96 and 70 <= len(FRAMES) <= 100
    for player in (0, 1):
        colors = set()
        for name in FRAMES:
            image = picture(name, player)
            box = image.get_bounding_rect()
            assert box.width and box.height, name
            if name not in NAMES:
                assert box.bottom <= LOADED["floor"] + 1, name
                pixels = pygame.image.tobytes(image, "RGBA")
                colors |= {pixels[i : i + 4] for i in range(0, len(pixels), 4) if pixels[i + 3]}
        assert len(colors) <= 24
        assert 54 <= picture("idle_0", player).get_bounding_rect().height <= 60


def test_every_picture_is_different_and_so_is_every_jacket():
    for player in (0, 1):
        seen = {pygame.image.tobytes(picture(name, player), "RGBA") for name in FRAMES}
        assert len(seen) >= len(FRAMES) - 1  # breathing in and out share one
    for name in FRAMES:
        same = pygame.image.tobytes(picture(name, 0), "RGBA") == pygame.image.tobytes(
            picture(name, 1), "RGBA"
        )
        assert same == (name in NAMES), name


def row(state, move=c.NO_MOVE, tick=0, **more):
    f = Duel().a.copy()
    f[c.STATE], f[c.MOVE], f[c.STATE_TICK] = state, move, tick
    for name, value in more.items():
        f[getattr(c, name)] = value
    return f


@pytest.mark.parametrize("move", MOVE_NAMES)
def test_startup_active_and_recovery_each_have_their_own_picture(move):
    data = MOVES[0, move]
    startup, active = int(data[c.M_STARTUP]), int(data[c.M_ACTIVE])
    parts = [range(startup), range(startup, startup + active)]
    parts.append(range(startup + active, startup + active + max(int(data[c.M_RECOVERY]), 5)))
    shown = [{pose(row(c.ATTACK, move, tick), 0, MOVES) for tick in part} for part in parts]
    assert all(names <= set(FRAMES) for names in shown)
    assert not (shown[0] & shown[1] or shown[1] & shown[2] or shown[0] & shown[2])
    assert all(name.startswith(MOVE_NAMES[move]) for names in shown for name in names)


def test_every_state_has_its_own_picture():
    air = 20 * UNIT
    rows = {
        "idle": row(c.IDLE),
        "walk": row(c.WALK),
        "crouch": row(c.CROUCH),
        "jump": row(c.JUMP, VY=5, Y=air),
        "fall": row(c.JUMP, VY=-5, Y=air),
        "double jump": row(c.JUMP, VY=5, Y=air, AIR_JUMPS=1),
        "dash": row(c.DASH, VX=5),
        "dash back": row(c.DASH, VX=-5),
        "air dash": row(c.DASH, VX=5, Y=air),
        "air dash back": row(c.DASH, VX=-5, Y=air),
        "block": row(c.BLOCK_STUN),
        "low block": row(c.BLOCK_STUN, CROUCHING=1),
        "hit": row(c.HIT_STUN),
        "launched": row(c.LAUNCHED, VY=5, Y=air),
        "launched, falling": row(c.LAUNCHED, VY=-5, Y=air),
        "down": row(c.DOWN),
        "getting up": row(c.GETTING_UP),
        "landing": row(c.LANDING),
        "defeated": row(c.DEFEATED),
    }
    names = [pose(f, 0, MOVES) for f in rows.values()]
    assert set(names) <= set(FRAMES)
    assert len(set(names)) == len(rows)


@pytest.mark.parametrize("name", ["light", "heavy", "low", "launcher", "air"])
def test_fists_and_feet_reach_about_as_far_as_the_attack(name):
    """Within 8 pixels. The picture never decides a hit, but it should not lie about one."""
    move = {v: k for k, v in MOVE_NAMES.items()}[name]
    f = row(c.ATTACK, move, X=0, FACING=1)
    _, far, bottom, top = (int(v) / UNIT for v in hitbox(f, RULES, MOVES))
    frame, box = FRAMES[f"{name}_active"], picture(f"{name}_active").get_bounding_rect()
    assert abs((box.right - frame["anchor"]) - far) <= 8
    if name == "launcher":
        assert abs((LOADED["floor"] - box.top) - top) <= 8
    if name == "air":
        assert abs((LOADED["floor"] - box.bottom) - bottom) <= 12


def test_the_winner_turns_away_then_glances_back():
    f = row(c.IDLE)
    shown = [
        ending_pose(f, 0.0, True, seconds, 0, MOVES)
        for seconds in (0.0, WIN_DELAY, WIN_DELAY + WIN_TURN)
    ]
    assert shown == ["idle_0", "win_0", "win_1"]
    assert ending_pose(f, 0.0, False, 2.0, 0, MOVES).startswith("idle")
    assert ending_pose(row(c.DEFEATED), 0.0, False, 2.0, 0, MOVES) == "defeated"


def test_orbs_stay_small_and_close():
    for name in NAMES:
        box = picture(name).get_bounding_rect()
        assert max(box.size) <= 6
    f = row(c.IDLE)
    for i in range(300):
        placed = orbs(f, i / 60)
        assert [name for name, *_ in placed] == list(NAMES)
        for _, across, up, _ in placed:
            assert abs(across) + 3 <= CONFIG["body"]["width"] / 2 + 2
            assert 20 < up < 50


def test_choosing_pictures_never_changes_a_fight_and_always_finds_one():
    watched, plain = Duel(), Duel()
    for one, two in random_inputs(3, 4000):
        for duel in (watched, plain):
            duel.tick(one, two)
        before = watched.fighter.copy(), watched.match.copy()
        for p in range(2):
            f = watched.fighter[0, p]
            height = int(f[c.Y]) / UNIT
            assert pose(f, int(watched.m[c.TICK]), MOVES) in FRAMES
            for seconds in (0.0, 0.2, 1.0):
                assert ending_pose(f, height, p == 0, seconds, 0, MOVES) in FRAMES
            orbs(f, 1.0)
        assert (watched.fighter == before[0]).all() and (watched.match == before[1]).all()
    assert (watched.fighter == plain.fighter).all() and (watched.match == plain.match).all()
