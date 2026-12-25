import numpy as np
import pytest

from render.particles import COUNT, Particles
from render.shockwaves import DURATION, MAX_WAVES, Shockwaves
from render.viewport import Viewport, fit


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
