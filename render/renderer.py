"""Draws the match: background, fighters, particles, glow, distortion, enlarge, text."""

import moderngl

from render import match_hud
from render.boxes import domain_shade, effect_rects, outline_rects
from render.camera import camera_left
from render.fighters import Fighters
from render.hud import FrameTimes, TextCache
from render.particles import FLOOR_Y, Particles
from render.shockwaves import MAX_WAVES, Shockwaves
from render.viewport import GAME_HEIGHT, GAME_WIDTH, fit
from sim import columns as c

GAME_SIZE = (GAME_WIDTH, GAME_HEIGHT)
GLOW_SIZE = (GAME_WIDTH // 2, GAME_HEIGHT // 2)
MESSAGE_SECONDS = 1.5
STRESS_WAVE_GAP = 0.17  # seconds; keeps all four shockwaves alive
BORDER = (0.02, 0.02, 0.035)


class Renderer:
    def __init__(self, ctx: moderngl.Context, shaders: dict[str, str], skin: dict):
        self.ctx = ctx
        self.seconds = 0.0  # runs whatever keeps moving while the rules stand still
        self.ended = 0.0  # how long the round has been over
        self.particles = Particles()
        self.waves = Shockwaves()
        self.text = TextCache(ctx)
        self.timing = FrameTimes()
        self.viewport = fit(*GAME_SIZE)
        self.stress = False
        self.show_timing = True
        self.reduce_flashes = False
        self.message, self.message_left = "", 0.0
        self.show_boxes: set[str] = set()
        self.centre = (GAME_WIDTH / 2, FLOOR_Y - 28)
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
        self.rect = ctx.vertex_array(ctx.program(shaders["sprite.vert"], shaders["rect.frag"]), [])
        self.fighters = Fighters(ctx, shaders, skin, GAME_SIZE)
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

    def toggle_boxes(self, name: str) -> None:
        self.show_boxes ^= {name}

    def say(self, message: str) -> None:
        """Show a short note at the bottom of the screen, such as a changed setting."""
        self.message, self.message_left = message, MESSAGE_SECONDS

    def shockwave(self) -> None:
        self.waves.trigger(*self.centre)
        self.particles.burst(*self.centre)

    def record_time(self, ms: float) -> None:
        self.timing.record(ms)

    def draw(self, match, fighter, previous, fraction, rules, moves, paused, note, seconds, pixels):
        """match and fighter are one match's rows, read only. previous is the last tick's
        fighter rows; fraction blends between the two so movement looks even."""
        shown = fighter.copy()
        for column in (c.X, c.Y):
            start = previous[:, column]
            shown[:, column] = start + (fighter[:, column] - start) * fraction
        x_0, x_1 = (float(v) / c.UNITS_PER_PIXEL for v in shown[:, c.X])
        camera = camera_left(x_0, x_1, int(rules[c.R_STAGE_WIDTH]) / c.UNITS_PER_PIXEL)
        self.centre = ((x_0 + x_1) / 2 - camera, FLOOR_Y - 28)

        if self.stress:
            self._next_wave -= seconds
            if self._next_wave <= 0:
                self._next_wave = STRESS_WAVE_GAP
                self.shockwave()
        if not paused:
            self.particles.update(seconds)
            self.waves.update(seconds)
            self.seconds += seconds
            self.fighters.update(fighter, rules, seconds)
            self.ended = 0.0 if match[c.PHASE] == c.FIGHT else self.ended + seconds

        self.message_left = max(self.message_left - seconds, 0.0)

        effects = self.stress or self.waves.active > 0
        rects = domain_shade(match, fighter, GAME_SIZE)
        rects += effect_rects(shown, rules, moves, camera)
        self._draw_background(rects, camera)
        self.fighters.draw(
            match, shown, camera, self.seconds, self.ended, moves, self.reduce_flashes
        )
        self._draw_rects(outline_rects(shown, rules, moves, camera, self.show_boxes), GAME_SIZE)
        self._draw_particles(effects)
        self._draw_glow()
        self._draw_distortion(effects)
        self._draw_to_window(match, fighter, rules, paused, note, pixels)

    def _draw_rects(self, rects, target_size) -> None:
        program = self.rect.program
        program["u_target"] = target_size
        for rect, color in rects:
            program["u_rect"] = rect
            program["u_color"] = color
            self.rect.render(moderngl.TRIANGLE_STRIP, vertices=4)

    def _draw_background(self, rects, camera: int) -> None:
        self.scene.use()
        self.ctx.disable(moderngl.BLEND)
        self.background.program["u_camera"] = camera
        self.background.render(moderngl.TRIANGLES, vertices=3)

        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self._draw_rects(rects, GAME_SIZE)

    def _draw_particles(self, effects: bool) -> None:
        if effects:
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

    def _draw_distortion(self, effects: bool) -> None:
        self.final.use()
        self.scene.color_attachments[0].use(0)
        self.glow_a.color_attachments[0].use(1)
        self.compose.program["u_waves"].write(self.waves.uniform())
        # Fighters should not glow; the glow belongs to the effects.
        self.compose.program["u_glow_strength"] = 0.9 if effects else 0.0
        self.compose.render(moderngl.TRIANGLES, vertices=3)

    def _draw_to_window(self, match, fighter, rules, paused, note, pixels) -> None:
        view = self.viewport = fit(*pixels)
        screen = self.ctx.screen
        screen.use()
        screen.viewport = (0, 0, *pixels)
        screen.clear(*BORDER)
        screen.viewport = (view.x, view.y, view.width, view.height)
        self.final.color_attachments[0].use(0)
        self.enlarge.render(moderngl.TRIANGLES, vertices=3)

        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self._draw_rects(match_hud.bars(match, fighter, rules), GAME_SIZE)
        size = (view.width, view.height)
        texts = match_hud.texts(match, fighter, rules, paused, note)
        if self.message_left > 0:
            texts.append((self.message, GAME_WIDTH // 2, 244, 14))
        for text, centre_x, top, height in texts:
            image = self.text.get(text, height * view.scale)
            left = centre_x * view.scale - image.width // 2
            self._draw_image(image, (left, top * view.scale, *image.size), size, False)
        if self.show_timing:
            extra = f"   STRESS {self.waves.active}/{MAX_WAVES} waves" if self.stress else ""
            image = self.text.get(self.timing.label + extra, 11 * view.scale)
            margin = 5 * view.scale
            place = (margin, view.height - margin - image.height, *image.size)
            self._draw_image(image, place, size, False)
        self.ctx.disable(moderngl.BLEND)

    def _draw_image(self, texture, rect, target_size, flip: bool) -> None:
        texture.use(0)
        self.sprite.program["u_rect"] = rect
        self.sprite.program["u_target"] = target_size
        self.sprite.program["u_flip"] = flip
        self.sprite.render(moderngl.TRIANGLE_STRIP, vertices=4)
