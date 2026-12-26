"""Draws both fighters from their sprite sheets, with their orbs."""

import moderngl
import pygame

from render.orbs import orbs
from render.particles import FLOOR_Y
from render.poses import ending_height, ending_pose, pose
from sim import columns as c

GETTING_UP_ALPHA = 0.6  # they cannot be hit


class Fighters:
    def __init__(self, ctx: moderngl.Context, program: moderngl.Program, skin: dict, target):
        self.quad = ctx.vertex_array(program, [])
        self.program = program
        self.frames, self.cell, self.floor = skin["frames"], skin["cell"], skin["floor"]
        self.sheets = []
        for image in skin["sheets"]:
            sheet = ctx.texture(image.get_size(), 4, pygame.image.tobytes(image, "RGBA"))
            sheet.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self.sheets.append(sheet)
        program["u_target"] = target

    def draw(self, match, shown, camera: int, seconds: float, ended: float, moves) -> None:
        """shown is the two fighter rows as drawn. seconds runs the orbs. ended is how long the
        round has been over."""
        # Whoever is attacking goes in front.
        order = sorted(range(2), key=lambda p: shown[p, c.STATE] == c.ATTACK)
        for p in order:
            f = shown[p]
            height = float(f[c.Y]) / c.UNITS_PER_PIXEL
            tick = int(match[c.TICK])
            if match[c.PHASE] == c.FIGHT:
                name = pose(f, tick, moves)
            else:
                height = ending_height(height, ended)
                won = match[c.ROUND_RESULT] == c.PLAYER_1 + p
                name = ending_pose(f, height, won, ended, tick, moves)
            x = round(float(f[c.X]) / c.UNITS_PER_PIXEL) - camera
            y = round(FLOOR_Y - height)
            alpha = GETTING_UP_ALPHA if f[c.STATE] == c.GETTING_UP else 1.0
            around = orbs(f, seconds)
            self.sheets[p].use(0)
            for orb, across, up, front in around:
                if not front:
                    self._frame(orb, x + round(across), y - round(up), False, 1.0)
            self._frame(name, x, y, f[c.FACING] < 0, alpha)
            for orb, across, up, front in around:
                if front:
                    self._frame(orb, x + round(across), y - round(up), False, 1.0)

    def _frame(self, name: str, x: int, y: int, flip: bool, alpha: float) -> None:
        """Put a frame's anchor at x, and its floor row, or its centre for an orb, at y."""
        frame, size = self.frames[name], self.cell
        anchor = size - frame["anchor"] if flip else frame["anchor"]
        program = self.program
        program["u_rect"] = (x - anchor, y - frame.get("base", self.floor), size, size)
        program["u_source"] = (frame["x"], frame["y"], size, size)
        program["u_flip"] = bool(flip)
        program["u_alpha"] = alpha
        self.quad.render(moderngl.TRIANGLE_STRIP, vertices=4)
