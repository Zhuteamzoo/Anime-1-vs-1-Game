import numpy as np
import pytest
from helpers import CONFIG, MOVES, RULES, UNIT, Duel

from render.boxes import HEAL_GLOW, fighter_rects, screen_rect
from render.camera import camera_left
from render.particles import COUNT, Particles
from render.shockwaves import DURATION, MAX_WAVES, Shockwaves
from render.viewport import GAME_WIDTH, Viewport, fit
from sim import columns as c
from sim.combat import hurtbox


@pytest.mark.parametrize(
    ("pixels", "expected"),
    [
        ((1920, 1080), Viewport(0, 0, 1920, 1080, 4)),
        ((3420, 2148), Viewport(30, 129, 3360, 1890, 7)),  # built-in Retina, full screen
        ((1919, 1080), Viewport(239, 135, 1440, 810, 3)),
        ((480, 270), Viewport(0, 0, 480, 270, 1)),
    ],
)
def test_largest_whole_number_scale(pixels, expected):
    assert fit(*pixels) == expected


def test_all_2000_particles_stay_alive_and_move():
    particles = Particles()
    before = particles.position.copy()
    for i in range(300):
        if i % 10 == 0:
            particles.burst(240, 200)
        particles.update(1 / 60)
        assert (particles.life > 0).all()
    assert COUNT == len(particles.vertices) == 2000
    assert (particles.position != before).any(axis=1).all()
    assert np.isfinite(particles.vertices).all()


def test_shockwave_ends_and_slots_are_reused():
    waves = Shockwaves()
    for _ in range(MAX_WAVES + 3):
        waves.trigger(10, 20)
    assert waves.active == MAX_WAVES
    waves.update(DURATION)
    assert waves.active == 0


HUD_BOTTOM = 29  # the lowest edge of the health and meter bars


@pytest.mark.parametrize("walls", ["left", "open", "right"])
def test_highest_double_jumps_stay_on_screen_below_the_bars(walls):
    """Both fighters, as far apart as they can get, jumping again at the top of the first."""
    apart = CONFIG["stage"]["max_separation"]
    left = {"left": 14, "open": 260, "right": 960 - 14 - apart}[walls]
    duel = Duel(gap=apart, at=left)
    highest = 0
    duel.tick(c.IN_UP, c.IN_UP)
    for tick in range(90):
        again = c.IN_UP if tick == 18 else 0
        duel.tick(again | c.IN_LEFT, again | c.IN_RIGHT)
        camera = camera_left(duel.a[c.X] / UNIT, duel.b[c.X] / UNIT, CONFIG["stage"]["width"])
        for f in (duel.a, duel.b):
            x, y, width, _ = screen_rect(hurtbox(f, RULES), camera)
            assert x >= 0 and x + width <= GAME_WIDTH
            assert y > HUD_BOTTOM
            highest = max(highest, f[c.Y] / UNIT)
    print(f"highest feet: {highest:.1f} pixels")
    assert 125 < highest < 130


def test_an_opponent_hit_at_the_top_of_a_double_jump_stays_on_screen():
    duel = Duel(gap=34)
    duel.tick(0, c.IN_UP)
    for tick in range(35):
        duel.tick(0, c.IN_UP if tick == 18 else 0)
    # Three hits, each at the top of the last pop, is more than a real combo can do.
    for _ in range(3):
        duel.a[c.Y], duel.a[c.STATE], duel.a[c.MOVE] = duel.b[c.Y], c.ATTACK, c.AIR
        duel.a[c.STATE_TICK], duel.a[c.CONTACT] = 8, c.NO_CONTACT
        duel.a[c.X] = duel.b[c.X] - 34 * UNIT
        duel.until(c.EV_HIT)
        duel.thaw()
        while duel.b[c.VY] > 0:
            duel.tick()
            assert screen_rect(hurtbox(duel.b, RULES), 0)[1] >= 0


def test_a_green_glow_grows_only_while_restore_charges():
    duel = Duel()
    duel.a[c.METER] = RULES[c.R_METER_MAX]

    def green():
        rects = fighter_rects(duel.fighter[0], RULES, MOVES, 0, set())
        return [rect[2] for rect, color in rects if color[:3] == HEAL_GLOW]

    assert not green()
    duel.tick(c.IN_SPECIAL)
    first = green()
    duel.tick(count=44)
    assert max(green()) > max(first) > 28
    duel.tick(count=2)
    assert duel.a[c.MOVE] == c.RESTORE and not green()
