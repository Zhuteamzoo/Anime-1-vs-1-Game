"""What the effects are doing. Reads the match and its events, and never changes them.

absorb() is called once for every tick, so nothing is lost when several ticks share a frame.
update() runs once a frame. render/powers.py does the drawing.
"""

import math

from render.inflow import BALLS, GOALS, Inflow
from render.orbs import centre_height
from render.particles import FLOOR_Y
from render.pull import HOLE, Pull
from render.shockwaves import Shockwaves
from render.sparks import Sparks
from sim import columns as c

FLASH_TICKS = 2
HEAL_SECONDS = 0.35
PULSE_SECONDS = 0.45  # the ring as the red ball merges
MOTES_SECONDS = 0.7  # how long motes keep rising after it
HEALTH_PER_SECOND = 480.0  # so 120 health fills in the 15 ticks of recovery
SPLASH_TICKS = 30  # of the frozen opening; the tunnel opens over the rest
CLOSE_SECONDS = 0.35
ARRIVED = 0.85  # how open it is when the black hole starts to draw things in
SHAKE_FADE = 9.0  # per second
CALM_SHAKE = 0.25
SHAKES = {c.HEAVY: 3.0, c.LAUNCHER: 4.0, c.THROW: 4.0, c.BEAM: 9.0}  # pixels
PALM = 32.0  # how far in front of him the beam gathers
HUSH, NOVA = 0.70, 0.84  # when those parts of the beam's windup begin
SWELL_SECONDS = 0.06  # for the beam to reach its full thickness
COLLAPSE_SECONDS = 0.5  # the beam's light closing on whoever it hit
FLASH_SECONDS = 0.09  # of the sky behind the fighters, as the beam fires
WHITE, STRAW, AMBER = (1.0, 1.0, 1.0), (1.0, 0.94, 0.62), (1.0, 0.72, 0.25)
PALE, SKY = (0.86, 0.95, 1.0), (0.45, 0.75, 1.0)
GREEN, BLUE, RED = (0.30, 0.90, 0.50), (0.35, 0.60, 1.0), (1.0, 0.32, 0.32)
HIT_COLORS, BLOCK_COLORS = (WHITE, WHITE, STRAW, AMBER), (PALE, SKY)
MAGIC = (GREEN, BLUE, RED)
WARM = (RED, (1.0, 0.6, 0.55), (1.0, 0.18, 0.24))
STRONG = (c.HEAVY, c.LAUNCHER, c.THROW, c.BEAM)
DUST = ((0.62, 0.58, 0.74), (0.45, 0.42, 0.58))


class Effects:
    def __init__(self):
        self.sparks = Sparks()
        self.pull = Pull()
        self.waves = Shockwaves()
        self.inflow = Inflow()
        self.camera = 0
        self.reset()

    def reset(self) -> None:
        """A new match."""
        self.sparks.clear()
        self.pull.clear()
        self.inflow.clear()
        self.gloom = 0.0  # how far the stage is darkened for a beam
        self.part = ["", ""]  # of each fighter's beam, as of the last tick
        self.part_done = [0.0, 0.0]
        self.centre = [(0.0, 0.0), (0.0, 0.0)]  # where it gathers: stage x, and height
        self.beam_age = [0.0, 0.0]  # seconds since each beam fired
        self.spent = [False, False]  # over, although its fighter has not moved on
        self.struck = [False, False]  # who the beam now firing has hit
        self.collapse = [0.0, 0.0]  # seconds left of the beam closing on each fighter
        self.fighting = True
        self.flash = [0, 0]  # ticks each fighter stays white
        self.heal = [0.0, 0.0]  # seconds of red warmth left after a Restore
        self.since_heal = [9.0, 9.0]  # seconds
        self.ball = [0.0, 0.0]  # how far through a Restore each is, as of the last tick
        self.ball_up = [0.0, 0.0]  # where the ball last was
        self.health = [0.0, 0.0]  # as shown on the bars
        self.stars: list[list[float]] = []  # x, y, seconds left, size, blocked
        self.shake, self.clock = 0.0, 0.0
        self.splash = self.open = 0.0  # Event Horizon, 0 to 1
        self.domain_x = 0.0  # where it began, on the stage
        self.domain_on = False

    def absorb(self, events, match, fighter, moves) -> None:
        """One tick of the match has just been played."""
        for p in range(2):
            self.flash[p] = max(self.flash[p] - 1, 0)
        for event in events:
            if event[c.E_KIND] == c.NO_EVENT:
                break
            self._happened(event)
        self._follow_domain(match, fighter, moves)
        self.fighting = match[c.PHASE] == c.FIGHT
        for p in range(2):
            self._follow_beam(p, fighter, moves)
            self.ball[p] = restore_part(fighter[p], moves) if self.fighting else 0.0
            if self.ball[p] > 0:
                self.ball_up[p] = ball_look(self.ball[p])[0]

    def _happened(self, event) -> None:
        kind, player, move = (int(event[i]) for i in (c.E_KIND, c.E_PLAYER, c.E_MOVE))
        x, y = (int(event[i]) / c.UNITS_PER_PIXEL for i in (c.E_X, c.E_Y))
        burst = self.sparks.burst
        if kind in (c.EV_HIT, c.EV_THROW):
            strong = move in STRONG
            self.struck[1 - player] |= move == c.BEAM
            self.flash[1 - player] = FLASH_TICKS
            self.shake = max(self.shake, SHAKES.get(move, 0.0))
            burst(x, y, 34 if strong else 16, 300 if strong else 210, HIT_COLORS, 0.35, size=3)
            self.stars.append([x, y, 0.11, 15.0 if strong else 9.0, 0.0])
        elif kind == c.EV_BLOCK:
            self.shake = max(self.shake, 2.0 if move == c.BEAM else 0.0)
            burst(x, y, 10, 150, BLOCK_COLORS, 0.25)
            self.stars.append([x, y, 0.11, 9.0, 1.0])
        elif kind == c.EV_THROW_CLASH:
            burst(x, y, 18, 200, (WHITE, PALE), 0.3)
        elif kind == c.EV_LAUNCH:
            self.waves.trigger(x - self.camera, 232.0 - y - 28)
        elif kind == c.EV_KNOCKDOWN:
            burst(x, 1, 12, 110, DUST, 0.4, angle=math.pi / 2, spread=2.6)
        elif kind == c.EV_INTERRUPT:
            colors = {c.RESTORE: (RED, (0.7, 0.1, 0.15)), c.BEAM: (*MAGIC, WHITE)}
            burst(x, y + (62 if move == c.RESTORE else 34), 36, 230, colors.get(move, MAGIC), 0.5)
        elif kind == c.EV_HEAL:
            self.heal[player] = HEAL_SECONDS
            self.since_heal[player] = 0.0
            self.shake = max(self.shake, 2.5)
            burst(x, y + 34, 30, 200, WARM, 0.4, size=3)
        elif kind == c.EV_BEAM_FIRE:
            self.shake = max(self.shake, 8.0)
            self.beam_age[player] = 0.0
            self.struck[1 - player] = False
            self.collapse[1 - player] = 0.0
        elif kind == c.EV_DOMAIN_CLASH:
            burst(x, y + 40, 60, 320, (*MAGIC, WHITE), 0.6)

    def _follow_domain(self, match, fighter, moves) -> None:
        """How far the opening has got. Once it stops, update() closes it again."""
        self.domain_on = match[c.DOMAIN_OWNER] != c.NOBODY
        if self.domain_on:
            self.splash = self.open = 1.0
            return
        for f in fighter:
            if f[c.STATE] != c.ATTACK or f[c.MOVE] != c.DOMAIN:
                continue
            move = moves[f[c.TYPE], c.DOMAIN]
            if f[c.STATE_TICK] >= move[c.M_STARTUP]:
                continue  # it has already ended, with the round
            freeze = int(move[c.M_START_FREEZE])
            done = freeze - int(match[c.FREEZE]) if f[c.STATE_TICK] == 0 else freeze
            self.domain_on = True
            self.domain_x = int(f[c.X]) / c.UNITS_PER_PIXEL
            self.splash = min(done / SPLASH_TICKS, 1.0)
            self.open = min(max(done - SPLASH_TICKS, 0) / max(freeze - SPLASH_TICKS, 1), 1.0)
            if done == SPLASH_TICKS // 4:  # the paint lands
                self.shake = max(self.shake, 4.0)
            elif 0 < self.open < ARRIVED:  # rushing through the tunnel
                self.shake = max(self.shake, 1.4)

    def _follow_beam(self, p: int, fighter, moves) -> None:
        f, before = fighter[p], self.part[p]
        self.part[p], self.part_done[p] = beam_part(f, moves)
        if self.part[p]:
            self.centre[p] = beam_centre(f, moves)
        if before == "fire" and self.part[p] != "fire":
            self._beam_over(p)
        if self.part[p] != "fire":  # a round can end with somebody still charging
            self.spent[p] = bool(self.part[p]) and not self.fighting

    def _beam_over(self, p: int) -> None:
        if self.struck[1 - p] and not self.spent[p]:
            self.struck[1 - p] = False
            self.collapse[1 - p] = COLLAPSE_SECONDS

    def _update_beams(self, fighter, seconds: float) -> None:
        gloom, rates = 0.0, [0.0] * GOALS
        for p in range(2):
            part, done = self.part[p], self.part_done[p]
            self.beam_age[p] += seconds
            if part == "fire" and not self.spent[p]:
                if not self.fighting and self.beam_age[p] > 0.45:
                    # The rules stop with the round, but the beam must still end.
                    self._beam_over(p)
                    self.spent[p] = True
                self._beam_sparks(p, fighter[p], seconds)
            if part and not self.spent[p]:
                gloom = max(gloom, {"spiral": 0.40 * done, "hush": 0.85}.get(part, 0.55))
                rates[p] = 170.0 if part == "spiral" and done < 0.85 else 0.0
            if self.collapse[p] > 0:
                gloom = max(gloom, 0.45)
                rates[2 + p] = 190.0 if self.collapse[p] > 0.4 * COLLAPSE_SECONDS else 0.0
                self.collapse[p] = max(self.collapse[p] - seconds, 0.0)
                if self.collapse[p] == 0:
                    x, up = middle_of(fighter[p])
                    self.shake = max(self.shake, 7.0)
                    self.waves.trigger(x - self.camera, FLOOR_Y - up)
                    self.sparks.burst(x, up, 70, 380, (*MAGIC, WHITE, WHITE), 0.5, size=3)
            if self.ball[p] > 0:
                gloom = max(gloom, 0.40 * min(self.ball[p] * 3.0, 1.0))
                rates[BALLS + p] = 230.0 if self.ball[p] < 0.85 else 0.0
            self.since_heal[p] += seconds
            if self.since_heal[p] < MOTES_SECONDS and self.clock % 0.05 < seconds:
                x, up = middle_of(fighter[p])
                self.sparks.rise(x, up - 14, 7, WARM, 1.3)
        self.gloom += (gloom - self.gloom) * min(18.0 * seconds, 1.0)
        self.inflow.update(seconds, rates, rush="hush" in self.part)

    def _beam_sparks(self, p: int, f, seconds: float) -> None:
        self.shake = max(self.shake, 3.5)
        x, up = self.centre[p]
        ahead = 0.0 if f[c.FACING] > 0 else math.pi
        colors = (WHITE, WHITE, *MAGIC)
        amount = max(round(420 * seconds), 1)
        self.sparks.burst(x, up, amount, 420, colors, 0.35, angle=ahead, spread=1.5, size=3)

    def goals(self, fighter) -> list[tuple[float, float]]:
        """Where the streaks of light are heading, on screen."""
        places = [*self.centre, *(middle_of(f) for f in fighter)]
        for p, f in enumerate(fighter):
            up = f[c.Y] / c.UNITS_PER_PIXEL + self.ball_up[p]
            places.append((f[c.X] / c.UNITS_PER_PIXEL, up))
        return [(x - self.camera, FLOOR_Y - up) for x, up in places]

    def update(self, fighter, seconds: float) -> None:
        self.clock += seconds
        self._update_beams(fighter, seconds)
        self.sparks.update(seconds)
        self.waves.update(seconds)
        self.shake *= max(1.0 - SHAKE_FADE * seconds, 0.0)
        for star in self.stars:
            star[2] -= seconds
        self.stars = [star for star in self.stars if star[2] > 0]
        if not self.domain_on:
            step = seconds / CLOSE_SECONDS
            self.splash = 0.0
            if 0 < self.open <= step:  # the last of it has fallen in
                self.shake = max(self.shake, 6.0)
                self.pull.clear()
                self.waves.trigger(*HOLE)
                self.sparks.burst(
                    self.camera + HOLE[0], FLOOR_Y - HOLE[1], 90, 420, (*MAGIC, WHITE), 0.6, size=3
                )
            self.open = max(self.open - step, 0.0)
        self.pull.update(seconds, self.camera, self.domain_on and self.open >= ARRIVED)
        for p in range(2):
            self.heal[p] = max(self.heal[p] - seconds, 0.0)
            real = float(fighter[p, c.HEALTH])
            # Damage shows at once. Healing fills up smoothly, unless a new round has begun.
            if real <= self.health[p] or real >= self.health[p] + 200:
                self.health[p] = real
            else:
                self.health[p] = min(self.health[p] + HEALTH_PER_SECOND * seconds, real)

    def shift(self, calm: bool) -> tuple[int, int]:
        """How far the camera is knocked, in whole pixels. Positions and hitboxes never move."""
        size = self.shake * (CALM_SHAKE if calm else 1.0)
        return (
            round(size * math.sin(self.clock * 71.0)),
            round(size * 0.6 * math.sin(self.clock * 93.0 + 1.0)),
        )


def beam_part(f, moves) -> tuple[str, float]:
    """Which part of Collapse Beam a fighter is showing, and how far through it from 0 to 1."""
    if f[c.STATE] != c.ATTACK or f[c.MOVE] != c.BEAM:
        return "", 0.0
    move = moves[f[c.TYPE], c.BEAM]
    tick, startup, active = int(f[c.STATE_TICK]), int(move[c.M_STARTUP]), int(move[c.M_ACTIVE])
    hush, nova = round(startup * HUSH), round(startup * NOVA)
    if tick < hush:
        return "spiral", tick / hush
    if tick < nova:
        return "hush", (tick - hush) / (nova - hush)
    if tick < startup:
        return "nova", (tick - nova) / (startup - nova)
    if tick < startup + active:
        return "fire", (tick - startup) / active
    return "", 0.0


def beam_centre(f, moves) -> tuple[float, float]:
    """Where the beam gathers: stage x, and pixels above the floor."""
    move = moves[f[c.TYPE], c.BEAM]
    ahead = PALM if f[c.FACING] > 0 else -PALM
    up = (float(move[c.M_BOTTOM]) + float(move[c.M_TOP])) / 2 + float(f[c.Y])
    return float(f[c.X]) / c.UNITS_PER_PIXEL + ahead, up / c.UNITS_PER_PIXEL


def middle_of(f) -> tuple[float, float]:
    """The middle of a fighter's body: stage x, and pixels above the floor."""
    return float(f[c.X]) / c.UNITS_PER_PIXEL, float(f[c.Y]) / c.UNITS_PER_PIXEL + centre_height(f)


def restore_part(f, moves) -> float:
    """How far through a Restore windup, from just above 0 to 1, or 0 if not in one."""
    if f[c.STATE] != c.ATTACK or f[c.MOVE] != c.RESTORE:
        return 0.0
    startup, tick = int(moves[f[c.TYPE], c.RESTORE, c.M_STARTUP]), int(f[c.STATE_TICK])
    return (tick + 1) / (startup + 1) if tick <= startup else 0.0


def ball_look(done: float) -> tuple[float, float, float]:
    """The red ball of a Restore: pixels above the feet, radius and opacity."""
    formed = min(done / 0.3, 1.0)
    sunk = max(done - 0.3, 0.0) / 0.7
    sunk = sunk * sunk * (3 - 2 * sunk)
    # Smaller and clearer as it reaches his face, so his pose stays visible through it.
    merging = max(sunk - 0.35, 0.0) / 0.65
    return 92.0 - 58.0 * sunk, 19.0 * formed - 10.0 * merging, 1.0 - 0.55 * merging
