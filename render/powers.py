"""Draws the three powers and the hit effects described by render/effects.py."""

import math

import moderngl
import numpy as np

from render.effects import (
    BLUE,
    COLLAPSE_SECONDS,
    GREEN,
    PULSE_SECONDS,
    RED,
    SWELL_SECONDS,
    ball_look,
    beam_centre,
    beam_part,
    restore_part,
)
from render.particles import FLOOR_Y
from render.pull import HOLE
from sim import columns as c
from sim.combat import hitbox

CALM_WHITE = 0.42  # stands in for pure white with reduced flashes
MOST_BALLS = 64  # in one go
BALL_FIELDS = ("in_rect", "in_radius", "in_color", "in_alpha", "in_time")
ORBS = (GREEN, BLUE, RED)


class Powers:
    def __init__(self, ctx: moderngl.Context, shaders: dict[str, str], size: tuple[int, int]):
        self.ctx, self.size = ctx, size
        self.domain = ctx.vertex_array(
            ctx.program(shaders["fullscreen.vert"], shaders["domain.frag"]), []
        )
        self.domain.program["u_floor"] = FLOOR_Y
        self.batches = {}
        self.last: dict[tuple[str, str], object] = {}  # what each batch was last told
        ball = ctx.program(shaders["ball.vert"], shaders["ball.frag"])
        ball["u_target"] = size
        self.waiting: list[tuple[float, ...]] = []  # balls to draw together
        self.ball_buffer = ctx.buffer(reserve=MOST_BALLS * 40, dynamic=True)
        layout = (self.ball_buffer, "4f 1f 3f 1f 1f/i", *BALL_FIELDS)
        self.balls = ctx.vertex_array(ball, [layout])
        for name in ("nova", "beam", "ring"):
            program = ctx.program(shaders["sprite.vert"], shaders[f"{name}.frag"])
            program["u_target"] = size
            self.batches[name] = ctx.vertex_array(program, [])

    def _quad(self, name: str, rect, **values) -> None:
        self.flush()
        batch = self.batches[name]
        batch.program["u_rect"] = rect
        for key, value in values.items():
            if self.last.get((name, key)) != value:
                batch.program[f"u_{key}"] = self.last[name, key] = value
        batch.render(moderngl.TRIANGLE_STRIP, vertices=4)

    def draw_domain(self, effects, feet, camera: int, seconds: float, calm: bool) -> None:
        """Behind everything but the sky. feet is each fighter's (x, y) on screen."""
        if effects.splash <= 0 and effects.open <= 0:
            return
        program = self.domain.program
        program["u_small"], program["u_hole"] = 0, HOLE
        program["u_splash"], program["u_open"] = effects.splash, effects.open
        program["u_closing"] = not effects.domain_on
        program["u_time"] = seconds * (0.5 if calm else 1.0)
        program["u_white"] = CALM_WHITE if calm else 1.0
        program["u_origin"] = (effects.domain_x - camera, FLOOR_Y - 50)
        (x_0, y_0), (x_1, y_1) = feet
        program["u_fighters"] = (x_0, y_0 - 30, x_1, y_1 - 30)
        self.domain.render(moderngl.TRIANGLES, vertices=3)

    def draw_beam(self, p, f, effects, rules, moves, seconds: float, calm) -> None:
        """Behind both fighters, so nobody disappears inside it."""
        part, done = beam_part(f, moves)
        if not part or effects.spent[p]:
            return
        white = CALM_WHITE + 0.2 if calm else 1.0
        facing, camera = (1 if f[c.FACING] > 0 else -1), effects.camera
        x, up = beam_centre(f, moves)
        x, y = x - camera, FLOOR_Y - up
        if part == "spiral":
            # Drawn oldest first, so each orb trails fading copies of itself.
            for back in (4, 3, 2, 1, 0):
                then = done - back * 0.035
                if then >= 0:
                    self._spiral(x, y, facing, then, 0.16 * (4 - back) if back else 1.0, seconds)
        elif part == "hush":
            # The three have become one point of light, and everything holds still.
            self.ball(x, y, 19.0 * (1.0 - done) ** 2 + 2.0, (1.0, 1.0, 1.0), 1.0, 0.0)
        else:
            radius = 4.0 + 26.0 * done**0.5 if part == "nova" else 24.0 - 14.0 * done
            if part == "fire":
                left, right, bottom, top = (
                    float(v) / c.UNITS_PER_PIXEL for v in hitbox(f, rules, moves)
                )
                far = right - camera if facing > 0 else left - camera
                swell = min(max(effects.beam_age[p] / SWELL_SECONDS, done * 6.0) + 0.3, 1.0)
                swell *= 1.0 - 0.45 * max(done - 0.6, 0.0) / 0.4
                self._beam(x, far, y, (top - bottom) / 2, swell, seconds, white, True)
            box = (round(x) - 56, round(y) - 56, 112, 112)
            self._quad("nova", box, radius=radius, time=seconds * (0.4 if calm else 1), white=white)

    def _spiral(self, x, y, facing, done, alpha, seconds) -> None:
        """The three orbs, growing as they wind inward."""
        wide = 36.0 * (1.0 - done**2.5)
        for i, color in enumerate(ORBS):
            turn = facing * (done * done * 16.0 + i * math.tau / 3)
            at = x + wide * math.cos(turn), y + wide * 0.8 * math.sin(turn)
            self.ball(*at, (3.0 + 13.0 * done) * (0.6 + 0.4 * alpha), color, alpha, seconds)

    def _beam(self, start, end, y, half, swell, seconds, white, rings) -> None:
        tall = 2 * (half + 20)
        rect = (min(start, end), round(y - half - 20), abs(end - start), tall)
        self._quad(
            "beam",
            rect,
            half=half,
            swell=swell,
            time=seconds,
            white=white,
            rings=rings,
            flip=end < start,
        )

    def draw_collapse(self, p, x, y, effects, seconds: float, calm, front: bool) -> None:
        """The beam's light rushes into whoever it hit and closes there as a small black hole.
        Drawn once behind both fighters, then again for the part of its disk in front."""
        if effects.collapse[p] <= 0:
            return
        done = 1.0 - effects.collapse[p] / COLLAPSE_SECONDS
        white = CALM_WHITE + 0.2 if calm else 1.0
        if not front and done < 0.35:
            left = 1.0 - (done / 0.35) ** 2
            # From his hands on one side, and from where it was heading on the other.
            hands = effects.centre[1 - p][0] - effects.camera - x
            for reach in (hands, math.copysign(300, -hands)):
                self._beam(x + reach * left, x, y, 14.0, 0.75 * left, seconds, white, False)
        size = min(done / 0.35, 1.0) ** 0.6 * (1.0 - max(done - 0.72, 0.0) / 0.28) ** 0.7
        program = self.domain.program
        program["u_small"], program["u_size"] = 2 if front else 1, size
        program["u_hole"] = (x, y)
        program["u_time"] = seconds * (2.0 if calm else 6.0)
        program["u_white"] = white
        self.domain.render(moderngl.TRIANGLES, vertices=3)

    def draw_restore(self, f, x: int, y: int, moves, seconds: float) -> None:
        """A red ball that forms overhead, sinks and melts into him as it lands."""
        done = restore_part(f, moves)
        if done > 0:
            up, radius, alpha = ball_look(done)
            radius += 1.2 * math.sin(seconds * 14.0) * alpha
            self.ball(x, y - up, radius, RED, alpha, seconds)

    def draw_pulse(self, x: float, y: float, feet: float, since: float, calm: bool) -> None:
        """The rings as the ball merges: one around him and one along the floor."""
        done = since / PULSE_SECONDS
        if done >= 1.0:
            return
        alpha = 0.45 if calm else 0.95
        for middle, wide, flat in ((y, 150, 1.0), (feet, 230, 0.16)):
            tall = round(wide * flat)
            rect = (round(x) - wide // 2, round(middle) - tall // 2, wide, tall)
            self._quad("ring", rect, done=done, flat=flat, color=RED, alpha=alpha)

    def ball(self, x: float, y: float, radius: float, color, alpha: float, seconds: float) -> None:
        reach = math.ceil(radius * 2) + 1
        rect = (round(x) - reach, round(y) - reach, 2 * reach, 2 * reach)
        self.waiting.append((*rect, max(radius, 1.0), *color, alpha, seconds))
        if len(self.waiting) == MOST_BALLS:
            self.flush()

    def flush(self) -> None:
        """Draw the waiting balls, in order. Call before drawing anything over them."""
        if self.waiting:
            self.ball_buffer.orphan()
            self.ball_buffer.write(np.array(self.waiting, dtype=np.float32))
            self.balls.render(moderngl.TRIANGLE_STRIP, vertices=4, instances=len(self.waiting))
            self.waiting.clear()


def star_rects(stars, camera: int):
    """A quick four-pointed star where a hit lands, or a short upright bar for a block."""
    result = []
    for x, y, left, size, blocked in stars:
        x, y = round(x) - camera, round(FLOOR_Y - y)
        reach = round(size * min(left / 0.08, 1.0))
        if blocked:
            result.append(((x - 1, y - reach, 3, 2 * reach), (0.55, 0.80, 1.0, 0.9)))
            result.append(((x, y - reach + 2, 1, max(2 * reach - 4, 1)), (1.0, 1.0, 1.0, 1.0)))
            continue
        for wide, color in ((1, (1.0, 0.85, 0.45, 0.9)), (0, (1.0, 1.0, 1.0, 1.0))):
            result.append(((x - reach, y - wide, 2 * reach + 1, 2 * wide + 1), color))
            result.append(((x - wide, y - reach, 2 * wide + 1, 2 * reach + 1), color))
        core = max(reach // 3, 1)
        result.append(((x - core, y - core, 2 * core + 1, 2 * core + 1), (1.0, 1.0, 1.0, 1.0)))
    return result
