"""Draws the scene: background, fighter, particles, glow, distortion, enlarge, text."""

import moderngl
import pygame

from render.hud import TimingText
from render.particles import FLOOR_Y, Particles
from render.shockwaves import MAX_WAVES, Shockwaves
from render.viewport import GAME_HEIGHT, GAME_WIDTH, fit

GAME_SIZE = (GAME_WIDTH, GAME_HEIGHT)
GLOW_SIZE = (GAME_WIDTH // 2, GAME_HEIGHT // 2)
FEET_ROW = 92  # row of the fighter's soles on its 96 x 96 canvas
STRESS_WAVE_GAP = 0.17  # seconds; keeps all four shockwaves alive
BORDER = (0.02, 0.02, 0.035)


class Renderer:
    def __init__(self, ctx: moderngl.Context, shaders: dict[str, str], fighter: pygame.Surface):
        self.ctx = ctx
        self.particles = Particles()
        self.waves = Shockwaves()
        self.timing = TimingText(ctx)
        self.viewport = fit(*GAME_SIZE)
        self.stress = False
        self.show_timing = True
        self.fighter_x = GAME_WIDTH / 2
        self._next_wave = 0.0

        def full_screen_pass(fragment: str) -> moderngl.VertexArray:
            program = ctx.program(shaders["fullscreen.vert"], shaders[fragment])
            return ctx.vertex_array(program, [])

        self.background = full_screen_pass("background.frag")
        self.bright = full_screen_pass("bright.frag")
        self.blur = full_screen_pass("blur.frag")
        self.compose = full_screen_pass("compose.frag")
        self.enlarge = full_screen_pass("enlarge.frag")
        self.sprite = ctx.vertex_array(
            ctx.program(shaders["sprite.vert"], shaders["sprite.frag"]), []
        )
        self.particle_buffer = ctx.buffer(reserve=self.particles.vertices.nbytes, dynamic=True)
        particle_program = ctx.program(shaders["particle.vert"], shaders["particle.frag"])
        self.particle_batch = ctx.vertex_array(
            particle_program,
            [(self.particle_buffer, "2f 1f 4f", "in_position", "in_size", "in_color")],
        )
        particle_program["u_game_size"] = GAME_SIZE
        self.background.program["u_floor"] = FLOOR_Y
        self.compose.program["u_scene"] = 0
        self.compose.program["u_glow"] = 1

        def target(size: tuple[int, int], smooth: bool) -> moderngl.Framebuffer:
            texture = ctx.texture(size, 4)
            mode = moderngl.LINEAR if smooth else moderngl.NEAREST
            texture.filter = (mode, mode)
            texture.repeat_x = texture.repeat_y = False
            return ctx.framebuffer([texture])

        self.scene = target(GAME_SIZE, smooth=False)
        self.glow_a = target(GLOW_SIZE, smooth=True)
        self.glow_b = target(GLOW_SIZE, smooth=True)
        self.final = target(GAME_SIZE, smooth=False)

        self.fighter = ctx.texture(fighter.get_size(), 4, pygame.image.tobytes(fighter, "RGBA"))
        self.fighter.filter = (moderngl.NEAREST, moderngl.NEAREST)

    def shockwave(self) -> None:
        x, y = self.fighter_x, FLOOR_Y - 28
        self.waves.trigger(x, y)
        self.particles.burst(x, y)

    def record_time(self, ms: float) -> None:
        self.timing.record(ms)

    def draw(self, fighter_x: float, facing: int, seconds: float, pixels: tuple[int, int]) -> None:
        """fighter_x is in game pixels; pixels is the window size in real screen pixels."""
        self.fighter_x = fighter_x
        if self.stress:
            self._next_wave -= seconds
            if self._next_wave <= 0:
                self._next_wave = STRESS_WAVE_GAP
                self.shockwave()
        self.particles.update(seconds)
        self.waves.update(seconds)

        self._draw_scene(fighter_x, facing)
        self._draw_glow()
        self._draw_distortion()
        self._draw_to_window(pixels)

    def _draw_scene(self, fighter_x: float, facing: int) -> None:
        self.scene.use()
        self.ctx.disable(moderngl.BLEND)
        self.background.render(moderngl.TRIANGLES, vertices=3)

        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        width, height = self.fighter.size
        # Snap to whole game pixels so the sprite stays crisp.
        left, top = round(fighter_x) - width // 2, int(FLOOR_Y) - FEET_ROW
        self._draw_image(self.fighter, (left, top, width, height), GAME_SIZE, facing < 0)

        self.ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
        self.particle_buffer.orphan()
        self.particle_buffer.write(self.particles.vertices)
        self.particle_batch.render(moderngl.POINTS)
        self.ctx.disable(moderngl.BLEND)

    def _draw_glow(self) -> None:
        self.glow_a.use()
        self.scene.color_attachments[0].use(0)
        self.bright.render(moderngl.TRIANGLES, vertices=3)
        for source, destination, direction in (
            (self.glow_a, self.glow_b, (1 / GLOW_SIZE[0], 0.0)),
            (self.glow_b, self.glow_a, (0.0, 1 / GLOW_SIZE[1])),
        ):
            destination.use()
            source.color_attachments[0].use(0)
            self.blur.program["u_step"] = direction
            self.blur.render(moderngl.TRIANGLES, vertices=3)

    def _draw_distortion(self) -> None:
        self.final.use()
        self.scene.color_attachments[0].use(0)
        self.glow_a.color_attachments[0].use(1)
        self.compose.program["u_waves"].write(self.waves.uniform())
        self.compose.render(moderngl.TRIANGLES, vertices=3)

    def _draw_to_window(self, pixels: tuple[int, int]) -> None:
        view = self.viewport = fit(*pixels)
        screen = self.ctx.screen
        screen.use()
        screen.viewport = (0, 0, *pixels)
        screen.clear(*BORDER)
        screen.viewport = (view.x, view.y, view.width, view.height)
        self.final.color_attachments[0].use(0)
        self.enlarge.render(moderngl.TRIANGLES, vertices=3)

        if self.show_timing:
            extra = f"   STRESS {self.waves.active}/{MAX_WAVES} waves" if self.stress else ""
            text = self.timing.prepare(view.scale, extra)
            margin = 5 * view.scale
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self._draw_image(text, (margin, margin, *text.size), (view.width, view.height), False)
            self.ctx.disable(moderngl.BLEND)

    def _draw_image(self, texture, rect, target_size, flip: bool) -> None:
        texture.use(0)
        self.sprite.program["u_rect"] = rect
        self.sprite.program["u_target"] = target_size
        self.sprite.program["u_flip"] = flip
        self.sprite.render(moderngl.TRIANGLE_STRIP, vertices=4)
