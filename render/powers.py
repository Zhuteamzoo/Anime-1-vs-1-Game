"""Draws the three powers and the hit effects described by render/effects.py."""

import math

import moderngl

from render.effects import BLUE, GREEN, RED, beam_part, restore_part
from render.particles import FLOOR_Y
from sim import columns as c
from sim.combat import hitbox

CALM_WHITE = 0.42  # stands in for pure white with reduced flashes
ORBS = (GREEN, BLUE, RED)
PALM = 27.0  # how far in front of him the beam gathers


class Powers:
    def __init__(self, ctx: moderngl.Context, shaders: dict[str, str], size: tuple[int, int]):
        self.ctx, self.size = ctx, size
        self.domain = ctx.vertex_array(
            ctx.program(shaders["fullscreen.vert"], shaders["domain.frag"]), []
        )
        self.domain.program["u_floor"] = FLOOR_Y
        self.batches = {}
        for name in ("ball", "nova", "beam"):
            program = ctx.program(shaders["sprite.vert"], shaders[f"{name}.frag"])
            program["u_target"] = size
            self.batches[name] = ctx.vertex_array(program, [])

    def _quad(self, name: str, rect, **values) -> None:
        batch = self.batches[name]
        batch.program["u_rect"] = rect
        for key, value in values.items():
            batch.program[f"u_{key}"] = value
        batch.render(moderngl.TRIANGLE_STRIP, vertices=4)

    def draw_domain(self, effects, feet, camera: int, seconds: float, calm: bool) -> None:
        """Behind everything but the sky. feet is each fighter's (x, y) on screen."""
        if effects.splash <= 0 and effects.open <= 0:
            return
        program = self.domain.program
        program["u_splash"], program["u_open"] = effects.splash, effects.open
        program["u_closing"] = not effects.domain_on
        program["u_time"] = seconds * (0.5 if calm else 1.0)
        program["u_white"] = CALM_WHITE if calm else 1.0
        program["u_origin"] = (effects.domain_x - camera, FLOOR_Y - 50)
        (x_0, y_0), (x_1, y_1) = feet
        program["u_fighters"] = (x_0, y_0 - 30, x_1, y_1 - 30)
        self.domain.render(moderngl.TRIANGLES, vertices=3)

    def draw_beam(self, f, x: int, y: int, rules, moves, camera, seconds: float, calm) -> None:
        """Behind both fighters, so nobody disappears inside it."""
        part, done = beam_part(f, moves)
        if not part:
            return
        white = CALM_WHITE + 0.2 if calm else 1.0
        facing = 1 if f[c.FACING] > 0 else -1
        middle = (moves[f[c.TYPE], c.BEAM, c.M_BOTTOM] + moves[f[c.TYPE], c.BEAM, c.M_TOP]) / 2
        centre = x + facing * PALM, y - float(middle) / c.UNITS_PER_PIXEL
        if part == "spiral":
            wide = 24.0 * (1.0 - done**2) + 3.0
            for i, color in enumerate(ORBS):
                turn = facing * (done * done * 15.0 + i * math.tau / 3)
                at = centre[0] + wide * math.cos(turn), centre[1] + wide * 0.8 * math.sin(turn)
                self.ball(*at, 3.0 + 6.0 * done, color, 1.0, seconds)
            return
        radius = 5.0 + 15.0 * done if part == "nova" else 17.0 - 4.0 * done
        if part == "fire":
            left, right, bottom, top = (
                float(v) / c.UNITS_PER_PIXEL for v in hitbox(f, rules, moves)
            )
            start, end = (centre[0], right - camera) if facing > 0 else (left - camera, centre[0])
            half = (top - bottom) / 2
            rect = (start, centre[1] - half - 3, end - start, 2 * half + 6)
            self._quad("beam", rect, half=half, time=seconds, white=white, flip=facing < 0)
        box = (round(centre[0]) - 32, round(centre[1]) - 32, 64, 64)
        self._quad("nova", box, radius=radius, time=seconds * (0.4 if calm else 1), white=white)

    def draw_restore(self, f, x: int, y: int, moves, seconds: float) -> None:
        """A red ball that forms overhead, sinks and melts into him as it lands."""
        done = restore_part(f, moves)
        if done <= 0:
            return
        formed = min(done / 0.3, 1.0)
        sunk = max(done - 0.3, 0.0) / 0.7
        sunk = sunk * sunk * (3 - 2 * sunk)
        up = 88.0 - 54.0 * sunk
        # Smaller and clearer as it reaches his face, so his pose stays visible through it.
        merging = max(sunk - 0.35, 0.0) / 0.65
        self.ball(x, y - up, 17.0 * formed - 8.0 * merging, RED, 1.0 - 0.55 * merging, seconds)

    def ball(self, x: float, y: float, radius: float, color, alpha: float, seconds: float) -> None:
        reach = math.ceil(radius * 2) + 1
        rect = (round(x) - reach, round(y) - reach, 2 * reach, 2 * reach)
        self._quad("ball", rect, radius=max(radius, 1.0), color=color, alpha=alpha, time=seconds)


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
