"""Effects and sounds follow the match exactly, miss nothing and never change it."""

import os

import numpy as np
import pytest
from helpers import MOVES, RULES, Duel

from render.effects import (
    CLOSE_SECONDS,
    COLLAPSE_SECONDS,
    FLASH_TICKS,
    PULSE_SECONDS,
    Effects,
    beam_part,
    restore_part,
)
from render.inflow import COUNT as STREAKS
from render.inflow import TRAIL
from render.pull import COUNT as PULLED
from render.pull import HOLE
from render.sparks import COUNT as SPARKS
from sim import columns as c

FRAME = 1 / 60
DOWN = c.IN_DOWN


class Watched(Duel):
    """A duel with effects following it, as the game does."""

    def __init__(self, **place):
        super().__init__(**place)
        self.effects = Effects()
        self.seen = []
        happened = self.effects._happened

        def record(event):
            self.seen.append(tuple(int(v) for v in event))
            happened(event)

        self.effects._happened = record
        self.a[c.METER] = self.b[c.METER] = RULES[c.R_METER_MAX]

    def tick(self, one=0, two=0, count=1):
        for _ in range(count):
            super().tick(one, two)
            self.effects.absorb(self.events[0], self.m, self.fighter[0], MOVES)

    def frame(self, one=0, two=0, count=1):
        for _ in range(count):
            self.tick(one, two)
            self.effects.update(self.fighter[0], FRAME)


def test_no_event_is_lost_and_the_match_is_never_changed():
    random = np.random.default_rng(5)
    watched, plain = Watched(gap=60), Duel(gap=60)
    plain.a[c.METER] = plain.b[c.METER] = RULES[c.R_METER_MAX]
    for i in range(6000):
        one, two = (int(v) for v in random.integers(0, 2**10, 2))
        watched.tick(one, two)
        plain.tick(one, two)
        if i % 3 == 0:  # several ticks to a frame, as on a slow frame
            watched.effects.update(watched.fighter[0], 3 * FRAME)
        assert np.array_equal(watched.match, plain.match)
        assert np.array_equal(watched.fighter, plain.fighter)
    assert watched.seen == plain.log
    assert len({event[c.E_KIND] for event in plain.log}) >= 10


def test_a_hit_flashes_white_for_two_ticks():
    d = Watched(gap=46)
    d.tick(c.IN_LIGHT)
    d.until(c.EV_HIT)
    lit = 0
    while d.effects.flash[1]:
        lit += 1
        d.tick()
    assert lit == FLASH_TICKS == 2
    assert d.effects.flash[0] == 0
    assert d.effects.stars


def test_a_block_does_not_flash():
    d = Watched(gap=36)
    d.tick(c.IN_LIGHT, c.IN_RIGHT)
    d.until(c.EV_BLOCK, 0, c.IN_RIGHT)
    assert d.effects.flash == [0, 0]
    assert d.effects.stars[0][4]


def test_event_horizon_splashes_for_30_ticks_then_opens_over_60():
    d = Watched(gap=120)
    d.tick(c.IN_SUPER)
    splash, opening = [], []
    while d.m[c.FREEZE] > 0:
        splash.append(d.effects.splash)
        opening.append(d.effects.open)
        d.frame()
    assert len(splash) == 90
    assert splash == sorted(splash) and opening == sorted(opening)
    assert splash.index(1.0) == 30
    assert opening[30] == 0 < opening[31]
    d.frame()
    assert d.effects.open == 1.0
    d.until(c.EV_DOMAIN_START)
    d.until(c.EV_DOMAIN_END, limit=400)
    frames = 0
    while d.effects.open > 0:
        d.frame()
        frames += 1
    assert frames <= round(CLOSE_SECONDS / FRAME) + 1


def test_an_interrupted_event_horizon_closes():
    d = Watched(gap=40)
    d.tick(c.IN_SUPER)
    d.thaw()
    d.frame(0, c.IN_LIGHT)
    d.until(c.EV_INTERRUPT)
    d.frame(count=round(CLOSE_SECONDS / FRAME) + 2)
    assert d.effects.splash == d.effects.open == 0


def test_the_beam_goes_through_its_parts_and_fires_with_its_sound():
    d = Watched(gap=200)
    d.tick(DOWN | c.IN_SPECIAL)
    parts = []
    while d.a[c.STATE] == c.ATTACK:
        part, done = beam_part(d.a, MOVES)
        assert 0 <= done <= 1
        if part and d.m[c.FREEZE] == 0 and (not parts or parts[-1] != part):
            parts.append(part)
            if part == "fire":
                assert d.count(c.EV_BEAM_FIRE) == 1
        d.tick()
    assert parts == ["spiral", "hush", "nova", "fire"]
    assert d.count(c.EV_BEAM_FIRE) == 1


@pytest.mark.parametrize(
    "buttons,part",
    [(c.IN_SPECIAL, lambda f: restore_part(f, MOVES)), (DOWN | c.IN_SPECIAL, None)],
)
def test_an_interrupted_power_vanishes_and_breaks_apart(buttons, part):
    part = part or (lambda f: beam_part(f, MOVES)[1])
    d = Watched(gap=40)
    d.tick(buttons)
    d.tick(count=12)
    assert part(d.a) > 0
    d.tick(0, c.IN_LIGHT)
    d.until(c.EV_INTERRUPT)
    assert part(d.a) == 0
    assert d.count(c.EV_BEAM_FIRE) == 0
    assert (d.effects.sparks.life > 0).sum() > 20


def test_restored_health_fills_smoothly_in_15_ticks():
    d = Watched(gap=300)
    d.a[c.HEALTH] = 500
    d.frame()
    d.frame(c.IN_SPECIAL)
    while not d.count(c.EV_HEAL):
        assert restore_part(d.a, MOVES) > 0
        assert d.effects.health[0] == 500
        d.frame()
    shown = [d.effects.health[0]]
    while shown[-1] < 620:
        d.frame()
        shown.append(d.effects.health[0])
    assert shown == sorted(shown)
    assert len(shown) == 15
    d.a[c.HEALTH] = 400  # damage shows at once
    d.frame()
    assert d.effects.health[0] == 400


def test_reduced_shake_is_a_quarter_and_shake_fades():
    d = Watched(gap=46)
    d.tick(c.IN_HEAVY)
    d.until(c.EV_HIT)
    full, calm = [], []
    for _ in range(60):
        d.effects.update(d.fighter[0], FRAME)
        full.append(max(map(abs, d.effects.shift(False))))
        calm.append(max(map(abs, d.effects.shift(True))))
    assert max(full) >= 2 > max(calm)
    assert full[-1] == 0


@pytest.fixture
def sounds(monkeypatch):
    monkeypatch.setitem(os.environ, "SDL_AUDIODRIVER", "dummy")
    import pygame

    from audio.player import Sounds
    from game import resources

    pygame.mixer.quit()
    yield Sounds(resources.root() / "skins" / "big_orb_guy" / "sounds")
    pygame.mixer.quit()


def test_every_event_has_a_sound_that_exists(sounds):
    from audio.player import name_for

    event = np.zeros(c.E_Y + 1, dtype=np.int64)
    kinds = [value for name, value in vars(c).items() if name.startswith("EV_")]
    assert len(kinds) == 18
    for kind in kinds:
        for move in range(c.MOVE_COUNT):
            event[c.E_KIND], event[c.E_MOVE] = kind, move
            assert name_for(event) in sounds.sounds


def test_a_stopped_power_stops_charging_and_mute_is_silent(sounds):
    d = Duel(gap=40)
    d.a[c.METER] = RULES[c.R_METER_MAX]
    d.tick(c.IN_SPECIAL)
    assert "restore_charge" in sounds.absorb(d.events[0])
    charge = sounds.sounds["restore_charge"]
    assert charge.get_num_channels() == 1
    d.tick(count=10)
    d.tick(0, c.IN_LIGHT)
    d.until(c.EV_INTERRUPT)
    assert "shatter" in sounds.absorb(d.events[0])
    assert charge.get_num_channels() == 0
    sounds.set_muted(True)
    assert all(s.get_num_channels() == 0 for s in sounds.sounds.values())
    assert sounds.absorb(d.events[0]) == []


def test_no_sound_output_is_not_an_error(monkeypatch, tmp_path):
    import pygame

    from audio.player import Sounds

    def refuse(*_):
        raise pygame.error("no output")

    pygame.mixer.quit()
    monkeypatch.setattr(pygame.mixer, "init", refuse)
    silent = Sounds(tmp_path)
    d = Duel(gap=100)
    d.tick(c.IN_LIGHT)
    silent.absorb(d.events[0])
    silent.set_muted(True)


def test_the_black_hole_draws_specks_in_and_takes_them_all_when_it_collapses():
    d = Watched(gap=120)
    pull = d.effects.pull
    d.tick(c.IN_SUPER)
    while d.effects.open < 0.8:
        assert not pull.alive.any()
        d.frame()
    d.until(c.EV_DOMAIN_START)
    d.frame(count=90)
    assert len(pull.vertices()) > 250
    before, alive = pull.position.copy(), pull.alive & (pull.age > 0.1)
    d.frame()
    assert np.all(far_from_hole(pull.position)[alive] <= far_from_hole(before)[alive] + 0.01)
    d.until(c.EV_DOMAIN_END, limit=400)
    waves = d.effects.waves.active
    while d.effects.open > 0:
        assert d.effects.waves.active == waves
        d.frame()
    assert d.effects.waves.active == waves + 1
    assert not pull.alive.any()


def far_from_hole(position):
    return np.hypot(*(position - HOLE).T)


def test_live_particles_leave_room_under_the_cap():
    assert SPARKS + PULLED + STREAKS * TRAIL <= 1500  # the rest is the fountain's


def fire_beam(d, guard=0):
    d.frame(DOWN | c.IN_SPECIAL)
    while beam_part(d.a, MOVES)[0] != "fire":
        d.frame(0, guard)
    while beam_part(d.a, MOVES)[0] == "fire" and not d.effects.spent[0]:
        assert d.effects.collapse == [0, 0]
        d.frame(0, guard)


def test_the_air_is_empty_before_the_beam_bursts():
    d = Watched(gap=200)
    d.frame(DOWN | c.IN_SPECIAL)
    most = 0
    while beam_part(d.a, MOVES)[0] != "nova":
        d.frame()
        most = max(most, (d.effects.inflow.far > 0).sum())
    assert most > 30
    assert not (d.effects.inflow.far > 0).any()


def test_a_beam_that_hits_closes_on_the_one_it_hit():
    d = Watched(gap=150)
    fire_beam(d)
    assert d.effects.collapse[1] > 0 == d.effects.collapse[0]
    waves, frames = d.effects.waves.active, 0
    while d.effects.collapse[1] > 0:
        assert d.effects.waves.active == waves
        d.frame()
        frames += 1
    assert abs(frames - COLLAPSE_SECONDS / FRAME) <= 1
    assert d.effects.waves.active == waves + 1


def test_a_blocked_beam_does_not_collapse():
    d = Watched(gap=150)
    fire_beam(d, guard=c.IN_RIGHT)
    assert d.count(c.EV_BLOCK) == 1
    assert d.effects.collapse == [0, 0]


def test_a_beam_that_wins_the_round_still_ends():
    d = Watched(gap=150)
    d.b[c.HEALTH] = 10
    fire_beam(d)
    assert d.count(c.EV_ROUND_END) == 1
    d.frame(count=60)
    assert d.effects.collapse == [0, 0]
    assert d.effects.gloom < 0.05


def test_restore_swirls_then_pulses_and_leaves_motes_rising():
    d = Watched(gap=300)
    d.a[c.HEALTH] = 500
    d.frame(c.IN_SPECIAL)
    heights, most = [], 0
    while not d.count(c.EV_HEAL):
        assert d.effects.since_heal[0] > PULSE_SECONDS
        most = max(most, (d.effects.inflow.far > 0).sum())
        d.frame()
        if d.effects.ball[0] > 0:
            heights.append(d.effects.ball_up[0])
    assert most > 40
    assert heights == sorted(heights, reverse=True)
    assert d.effects.since_heal[0] <= 2 * FRAME
    assert d.effects.ball_up[0] == heights[-1]  # what is left of the swirl does not jump
    d.frame(count=36)
    sparks = d.effects.sparks
    motes = (sparks.life > 0) & (sparks.weight < 0)
    assert motes.sum() > 30
    before = sparks.position[motes, 1].copy()
    d.frame()
    assert np.all(sparks.position[motes, 1] > before)
