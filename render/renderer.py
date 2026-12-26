"""Draws the match: background, fighters, particles, glow, distortion, enlarge, text."""

import moderngl

from render import match_hud
from render.boxes import outline_rects
from render.camera import camera_left
from render.effects import (
    COLLAPSE_SECONDS,
    FLASH_SECONDS,
    HIT_COLORS,
    PULSE_SECONDS,
    Effects,
    beam_part,
)
from render.fighters import Fighters
from render.hud import FrameTimes, TextCache
from render.inflow import TRAIL
from render.particles import FLOOR_Y, Particles
from render.powers import Powers, star_rects
from render.shockwaves import DURATION, MAX_WAVES
from render.sparks import COUNT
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
        self.effects = Effects()
        self.fountain = 0.0  # seconds of the test fountain still to come
        self.text = TextCache(ctx)
        self.timing = FrameTimes()
        self.viewport = fit(*GAME_SIZE)
        self.stress = False
        self.show_timing = True
        self.reduce_flashes = False
        self.reduce_shake = False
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
        ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        self.particle_buffer = ctx.buffer(reserve=self.particles.vertices.nbytes, dynamic=True)
        particle_program = ctx.program(shaders["particle.vert"], shaders["particle.frag"])
        self.particle_batch = ctx.vertex_array(
            particle_program,
            [(self.particle_buffer, "2f 1f 4f", "in_position", "in_size", "in_color")],
        )
        self.spark_buffer = ctx.buffer(reserve=COUNT * 28, dynamic=True)
        self.spark_batch = ctx.vertex_array(
            particle_program,
            [(self.spark_buffer, "2f 1f 4f", "in_position", "in_size", "in_color")],
        )
        self.powers = Powers(ctx, shaders, GAME_SIZE)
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
        """The test effect on the space bar."""
        self.effects.waves.trigger(*self.centre)
        self.particles.burst(*self.centre)
        self.fountain = DURATION

    def absorb(self, events, match, fighter, moves) -> None:
        """Call once after every tick, so no event is missed."""
        self.effects.absorb(events, match, fighter, moves)

    def reset(self) -> None:
        self.effects.reset()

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
                for x in (x_0, x_1):
                    self.effects.sparks.burst(x, 40, 34, 300, HIT_COLORS, 0.35, size=3)
                    self.effects.stars.append([x, 40, 0.11, 15.0, 0.0])
                self.effects.shake = 7.0
        effects, calm = self.effects, self.reduce_flashes
        effects.camera = camera
        if not paused:
            self.seconds += seconds
            self.ended = 0.0 if match[c.PHASE] == c.FIGHT else self.ended + seconds
            self.fountain = max(self.fountain - seconds, 0.0)
            if self.stress or self.fountain > 0:
                self.particles.update(seconds)
            if self.stress:
                effects.domain_on, effects.splash, effects.open = True, 1.0, 1.0
                effects.since_heal = [t % PULSE_SECONDS for t in effects.since_heal]
                effects.collapse = [left or COLLAPSE_SECONDS for left in effects.collapse]
            effects.update(fighter, seconds)
            self.fighters.update(fighter, rules, seconds, full=self.stress)
        self.message_left = max(self.message_left - seconds, 0.0)

        # Rows whose powers are drawn. Stress mode adds every power for both players at once.
        casting = [(p, shown[p]) for p in range(2)]
        if self.stress:
            casting += self._every_power(shown, moves)

        places = self.fighters.places(match, shown, camera, self.ended, moves)
        self._draw_background(camera)
        self.powers.draw_domain(effects, [at[1:] for at in places], camera, self.seconds, calm)
        self._draw_specks(effects.pull.vertices())
        self._draw_mood(calm)
        for p, f in casting:
            self.powers.draw_beam(p, f, effects, rules, moves, self.seconds, calm)
        self.powers.flush()
        goals = effects.goals(shown)
        for p in range(2):
            self.powers.draw_collapse(p, *goals[2 + p], effects, self.seconds, calm, False)
            self.powers.draw_pulse(*goals[2 + p], places[p][2], effects.since_heal[p], calm)
        self._draw_specks(effects.inflow.vertices(goals))
        self._draw_specks(effects.sparks.vertices(camera, rising=True))
        outlined = effects.open > 0 or effects.splash > 0
        outlined = outlined or any(beam_part(f, moves)[0] for _, f in casting)
        outlined = outlined or max(effects.collapse) > 0
        self.fighters.draw(shown, places, self.seconds, moves, effects, outlined, calm)
        for p in range(2):
            self.powers.draw_collapse(p, *goals[2 + p], effects, self.seconds, calm, True)
        for p, f in casting:
            self.powers.draw_restore(f, *places[p][1:], moves, self.seconds)
        self.powers.flush()
        self._draw_rects(outline_rects(shown, rules, moves, camera, self.show_boxes), GAME_SIZE)
        self._draw_rects(star_rects(effects.stars, camera), GAME_SIZE)
        self._draw_particles(camera)
        self._draw_glow()
        self._draw_distortion()
        self._draw_to_window(match, fighter, rules, paused, note, pixels)

    def _every_power(self, shown, moves):
        """Made-up rows that run through every power, only for drawing."""
        rows = []
        tick = int(self.seconds * c.TICKS_PER_SECOND)
        for p in range(2):
            for move, length in ((c.BEAM, 62), (c.RESTORE, 45)):
                f = shown[p].copy()
                f[c.STATE], f[c.MOVE], f[c.STATE_TICK] = c.ATTACK, move, (tick + p * 12) % length
                rows.append((p, f))
        return rows

    def _draw_rects(self, rects, target_size) -> None:
        program = self.rect.program
        program["u_target"] = target_size
        for rect, color in rects:
            program["u_rect"] = rect
            program["u_color"] = color
            self.rect.render(moderngl.TRIANGLE_STRIP, vertices=4)

    def _draw_background(self, camera: int) -> None:
        self.scene.use()
        self.ctx.disable(moderngl.BLEND)
        self.background.program["u_camera"] = camera
        self.background.render(moderngl.TRIANGLES, vertices=3)

        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA

    def _draw_mood(self, calm: bool) -> None:
        """The stage darkens for a beam, and its sky flashes as the beam fires."""
        whole = (0, 0, *GAME_SIZE)
        if self.effects.gloom > 0.01:
            self._draw_rects([(whole, (0.0, 0.0, 0.02, self.effects.gloom))], GAME_SIZE)
        age = min(
            (a for a, part in zip(self.effects.beam_age, self.effects.part, strict=True) if part),
            default=FLASH_SECONDS,
        )
        if age < FLASH_SECONDS and not calm and "fire" in self.effects.part:
            sky = (0, 0, GAME_WIDTH, FLOOR_Y)
            fade = 0.8 * (1.0 - age / FLASH_SECONDS)
            self._draw_rects([(sky, (1.0, 1.0, 1.0, fade))], GAME_SIZE)

    def _draw_particles(self, camera: int) -> None:
        self._draw_specks(self.effects.sparks.vertices(camera))
        if self.stress or self.fountain > 0:
            self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
            self.particle_buffer.orphan()
            self.particle_buffer.write(self.particles.vertices)
            # Never more than 2,000 live particles of every kind together.
            others = int((self.effects.sparks.life > 0).sum() + self.effects.pull.alive.sum())
            others += int((self.effects.inflow.far > 0).sum()) * TRAIL
            self.particle_batch.render(moderngl.POINTS, vertices=self.particles.count - others)
        self.ctx.disable(moderngl.BLEND)

    def _draw_specks(self, rows) -> None:
        if len(rows):
            self.spark_buffer.orphan()
            self.spark_buffer.write(rows)
            self.spark_batch.render(moderngl.POINTS, vertices=len(rows))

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
        self.compose.program["u_waves"].write(self.effects.waves.uniform())
        across, down = self.effects.shift(self.reduce_shake)
        self.compose.program["u_shake"] = (across, -down)
        # Fighters should not glow; the glow belongs to the effects.
        self.compose.program["u_glow_strength"] = 0.9 if self.stress or self.fountain > 0 else 0.0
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
        self._draw_rects(match_hud.bars(match, fighter, rules, self.effects.health), GAME_SIZE)
        size = (view.width, view.height)
        texts = match_hud.texts(match, fighter, rules, paused, note)
        if self.message_left > 0:
            texts.append((self.message, GAME_WIDTH // 2, 244, 14))
        for text, centre_x, top, height in texts:
            image = self.text.get(text, height * view.scale)
            left = centre_x * view.scale - image.width // 2
            self._draw_image(image, (left, top * view.scale, *image.size), size, False)
        if self.show_timing:
            extra = (
                f"   STRESS {self.effects.waves.active}/{MAX_WAVES} waves" if self.stress else ""
            )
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
