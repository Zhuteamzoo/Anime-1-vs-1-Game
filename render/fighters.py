"""Draws both fighters from their sprite sheets, with their auras and orbs."""

import moderngl
import pygame

from render.aura import Aura, meter_share
from render.effects import HEAL_SECONDS, beam_part
from render.orbs import centre_height, orbs
from render.particles import FLOOR_Y
from render.poses import ending_height, ending_pose, pose
from sim import columns as c

GETTING_UP_ALPHA = 0.6  # they cannot be hit
OUTLINES = ((1.0, 0.62, 0.30, 1.0), (0.42, 0.78, 1.0, 1.0))  # player 1 and 2, during big effects
CLEAR = (0.0, 0.0, 0.0, 0.0)


def tint(flash: int, heal: float, calm: bool) -> tuple[float, float, float, float]:
    """White for a moment when hit, or a red warmth that fades after a Restore."""
    if flash > 0:
        return (1.0, 1.0, 1.0, 0.25 if calm else 0.92)
    return (1.0, 0.25, 0.25, 0.45 * heal / HEAL_SECONDS * (0.5 if calm else 1.0))


class Fighters:
    def __init__(self, ctx: moderngl.Context, shaders: dict[str, str], skin: dict, target):
        self.program = ctx.program(shaders["fighter.vert"], shaders["fighter.frag"])
        self.aura_program = ctx.program(shaders["fighter.vert"], shaders["aura.frag"])
        self.quad = ctx.vertex_array(self.program, [])
        self.aura_quad = ctx.vertex_array(self.aura_program, [])
        self.auras = [Aura(), Aura()]
        self.frames, self.cell, self.floor = skin["frames"], skin["cell"], skin["floor"]
        self.sheets = []
        for image in skin["sheets"]:
            sheet = ctx.texture(image.get_size(), 4, pygame.image.tobytes(image, "RGBA"))
            sheet.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self.sheets.append(sheet)
        self.program["u_target"] = self.aura_program["u_target"] = target
        self.aura_program["u_floor"] = self.floor

    def update(self, fighter, rules, seconds: float, full: bool = False) -> None:
        """full pretends both meters are full, for stress mode."""
        for aura, f in zip(self.auras, fighter, strict=True):
            meter = 1.0 if full else meter_share(f, rules)
            aura.update(meter, f[c.STATE] == c.DEFEATED, seconds)

    def places(self, match, shown, camera: int, ended: float, moves) -> list[tuple[str, int, int]]:
        """Each fighter's picture, and where its anchor goes on screen. ended is how long the
        round has been over."""
        return [self._place(match, shown[p], p, camera, ended, moves) for p in range(2)]

    def draw(self, shown, places, seconds: float, moves, effects, outlined: bool, calm) -> None:
        """shown is the two fighter rows as drawn. seconds runs the orbs. calm is the reduced
        flashes setting."""
        # Both auras go under both fighters, so neither can hide a face or a pose.
        for p in range(2):
            self._draw_aura(p, shown[p], *places[p], seconds, calm)
        # Whoever is attacking goes in front.
        for p in sorted(range(2), key=lambda p: shown[p, c.STATE] == c.ATTACK):
            f, (name, x, y) = shown[p], places[p]
            alpha = GETTING_UP_ALPHA if f[c.STATE] == c.GETTING_UP else 1.0
            # In the beam's windup the orbs have left him to become the beam.
            around = [] if beam_part(f, moves)[0] else orbs(f, seconds)
            self.sheets[p].use(0)
            self.program["u_tint"] = self.program["u_outline"] = CLEAR
            for orb, across, up, front in around:
                if not front:
                    self._frame(self.program, orb, x + round(across), y - round(up), False, 1.0)
            self.program["u_tint"] = tint(effects.flash[p], effects.heal[p], calm)
            self.program["u_outline"] = OUTLINES[p] if outlined else CLEAR
            self._frame(self.program, name, x, y, f[c.FACING] < 0, alpha)
            self.program["u_tint"] = self.program["u_outline"] = CLEAR
            for orb, across, up, front in around:
                if front:
                    self._frame(self.program, orb, x + round(across), y - round(up), False, 1.0)

    def _place(self, match, f, p: int, camera: int, ended: float, moves) -> tuple[str, int, int]:
        """The picture to show, and where its anchor goes on screen."""
        height = float(f[c.Y]) / c.UNITS_PER_PIXEL
        tick = int(match[c.TICK])
        if match[c.PHASE] == c.FIGHT:
            name = pose(f, tick, moves)
        else:
            height = ending_height(height, ended)
            won = match[c.ROUND_RESULT] == c.PLAYER_1 + p
            name = ending_pose(f, height, won, ended, tick, moves)
        x = round(float(f[c.X]) / c.UNITS_PER_PIXEL) - camera
        return name, x, round(FLOOR_Y - height)

    def _draw_aura(self, p: int, f, name: str, x: int, y: int, seconds: float, calm) -> None:
        aura = self.auras[p]
        alpha, rise = aura.look(calm)
        if alpha < 0.01:
            return
        program = self.aura_program
        program["u_anchor"] = self.frames[name]["anchor"]
        program["u_height"] = centre_height(f) * 1.5
        program["u_rise"] = rise
        program["u_level"] = aura.level
        program["u_time"] = seconds + p * 11.0  # so the two do not move alike
        self.sheets[p].use(0)
        self._frame(program, name, x, y, f[c.FACING] < 0, alpha)

    def _frame(self, program, name: str, x: int, y: int, flip: bool, alpha: float) -> None:
        """Put a frame's anchor at x, and its floor row, or its centre for an orb, at y."""
        frame, size = self.frames[name], self.cell
        anchor = size - frame["anchor"] if flip else frame["anchor"]
        program["u_rect"] = (x - anchor, y - frame.get("base", self.floor), size, size)
        program["u_source"] = (frame["x"], frame["y"], size, size)
        program["u_flip"] = bool(flip)
        program["u_alpha"] = alpha
        quad = self.quad if program is self.program else self.aura_quad
        quad.render(moderngl.TRIANGLE_STRIP, vertices=4)
