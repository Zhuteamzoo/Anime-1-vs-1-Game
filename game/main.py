"""Two local players, first to three rounds, and the Milestone 0 effects for stress tests."""

import argparse
import gc
import sys
import time
from pathlib import Path

import numpy as np
import pygame

from audio.player import VOLUME, Sounds
from game import controls, replay, resources, settings
from game.benchmark import Benchmark, write_report
from game.data_files import load_config
from game.loop import FixedClock
from game.window import GameWindow
from render.renderer import Renderer
from render.viewport import GAME_HEIGHT, GAME_WIDTH
from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step
from sim.tables import build

TITLE = "Fighting Game Test"
SKIN = "big_orb_guy"
MIN_FRAME_SECONDS = 0.004  # stops a hidden window, which has no refresh wait, from spinning
SETTING_KEYS = {
    pygame.K_4: ("reduce_flashes", "Reduced flashes"),
    pygame.K_5: ("reduce_shake", "Reduced shake"),
    pygame.K_m: ("mute", "Mute"),
}
BOX_KEYS = {pygame.K_1: "body", pygame.K_2: "hurt", pygame.K_3: "hit"}


def replay_folder() -> Path:
    if getattr(sys, "frozen", False):  # the app bundle must not be written to
        return Path.home() / "Library" / "Application Support" / "FightingGame" / "replays"
    return resources.root() / "replays"


class Session:
    """One match in progress and its recording."""

    def __init__(self, config: dict, save_replays: bool):
        self.config = config
        self.rules, self.moves = build(config)
        self.save_replays = save_replays
        self.restart()

    def restart(self) -> None:
        seed = time.time_ns() % 2**31
        self.match, self.fighter = new_state(self.rules, [seed])
        self.events = new_events(1)
        self.previous = self.fighter.copy()
        self.replay_note = ""  # shown on the match-over screen
        self.recorder = replay.Recorder(self.config, seed)

    def tick(self, buttons: list[int]) -> bool:
        """Returns whether anything was played, and so whether there are new events."""
        if self.match[0, c.PHASE] == c.OVER:
            self.previous[:] = self.fighter
            return False
        self.previous[:] = self.fighter
        current_round = self.match[0, c.ROUND]
        inputs = np.array([buttons], dtype=np.int64)
        step(self.match, self.fighter, self.events, inputs, self.rules, self.moves)
        if self.match[0, c.ROUND] != current_round:
            self.previous[:] = self.fighter  # do not glide back to the start places
        self.recorder.add(buttons, self.match, self.fighter)
        if self.match[0, c.PHASE] == c.OVER and self.save_replays:
            self.save()
        return True

    def save(self) -> None:
        """A failed save is shown on screen instead of ending the game."""
        path = replay_folder() / f"{time.strftime('%Y%m%d-%H%M%S')}.npz"
        try:
            replay.save(self.recorder.finish(self.match, self.fighter), path)
        except OSError as error:
            self.replay_note = f"Replay NOT saved: {error.strerror}"
            print(f"replay not saved: {error}")
        else:
            self.replay_note = f"Replay saved: {path.name}"
            print(f"replay saved to {path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=float, metavar="SECONDS")
    parser.add_argument("--report", type=Path, help="where to write the benchmark results")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--demo", action="store_true", help="random input for both players")
    parser.add_argument("--boxes", action="store_true", help="start with all boxes shown")
    parser.add_argument("--screenshot", type=Path, help="save a picture after 2 seconds and quit")
    return parser.parse_args()


def save_screenshot(window: GameWindow, path: Path) -> None:
    size = window.pixel_size()
    window.ctx.screen.viewport = (0, 0, *size)
    data = window.ctx.screen.read(viewport=(0, 0, *size), components=3, alignment=1)
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(pygame.image.frombytes(data, size, "RGB", True), path)


def main() -> int:
    args = parse_args()
    pygame.init()
    window = GameWindow(TITLE, (GAME_WIDTH * 2, GAME_HEIGHT * 2), (GAME_WIDTH, GAME_HEIGHT))
    renderer = Renderer(window.ctx, resources.load_shaders(), resources.load_skin(SKIN))
    if args.fullscreen:
        window.toggle_fullscreen()

    benchmark = Benchmark(args.benchmark) if args.benchmark else None
    automatic = benchmark is not None or args.demo
    demo = controls.Demo() if automatic else None
    session = Session(load_config(), save_replays=not automatic)
    renderer.stress = args.stress or benchmark is not None
    chosen = dict(settings.DEFAULTS) if automatic else settings.load()
    renderer.reduce_flashes = chosen["reduce_flashes"]
    renderer.reduce_shake = chosen["reduce_shake"]
    # Benchmarks and demos do the same work, silently.
    volume = 0.0 if automatic else VOLUME
    folder = resources.root() / "skins" / SKIN / "sounds"
    sounds = Sounds(folder, chosen["mute"], volume)
    if args.boxes:
        renderer.show_boxes = {"body", "hurt", "hit"}

    clock = FixedClock()
    pressed_since_tick = [0, 0]  # so a tap shorter than one frame is not lost
    paused = False

    gc.collect()
    gc.freeze()
    now = time.perf_counter_ns
    started = last = now()
    running = True

    def buttons() -> list[int]:
        if demo:
            return demo.next(session.fighter)
        result = [h | p for h, p in zip(controls.held(), pressed_since_tick, strict=True)]
        pressed_since_tick[:] = [0, 0]
        return result

    while running:
        frame_start = now()
        frame_ns, last = frame_start - last, frame_start
        step_once = False

        for event in pygame.event.get():
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                running = False
            elif benchmark and event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWFOCUSGAINED):
                benchmark.note_focus_change()
            elif event.type == pygame.WINDOWFOCUSLOST and not automatic:
                paused = True
                pressed_since_tick[:] = [0, 0]
            elif benchmark and event.type == pygame.MOUSEMOTION:
                benchmark.note_mouse_move()
            elif event.type == pygame.KEYDOWN:
                for player, keys in enumerate(controls.PLAYER_KEYS):
                    pressed_since_tick[player] |= keys.get(event.key, 0)
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    renderer.shockwave()
                elif event.key == pygame.K_t:
                    renderer.stress = not renderer.stress
                elif event.key == pygame.K_h:
                    renderer.show_timing = not renderer.show_timing
                elif event.key == pygame.K_f:
                    window.toggle_fullscreen()
                elif event.key == pygame.K_p:
                    paused = not paused
                elif event.key == pygame.K_o:
                    step_once = paused
                elif event.key == pygame.K_r:
                    session.restart()
                    renderer.reset()
                    sounds.silence()
                    paused = False
                elif event.key in SETTING_KEYS:
                    name, label = SETTING_KEYS[event.key]
                    chosen[name] = not chosen[name]
                    renderer.reduce_flashes = chosen["reduce_flashes"]
                    renderer.reduce_shake = chosen["reduce_shake"]
                    sounds.set_muted(chosen["mute"])
                    renderer.say(f"{label} {'on' if chosen[name] else 'off'}")
                    if not automatic:
                        settings.save(chosen)
                elif event.key in BOX_KEYS:
                    renderer.toggle_boxes(BOX_KEYS[event.key])

        events_done = now()

        ticks = clock.advance(frame_ns)  # capped, so a stall cannot cause a burst
        if paused:
            ticks = 1 if step_once else 0
        if automatic and session.match[0, c.PHASE] == c.OVER:
            session.restart()
            renderer.reset()
        for _ in range(ticks):
            if session.tick(buttons()):
                renderer.absorb(
                    session.events[0], session.match[0], session.fighter[0], session.moves
                )
                sounds.absorb(session.events[0])
        logic_done = now()

        renderer.draw(
            session.match[0],
            session.fighter[0],
            session.previous[0],
            1.0 if paused else clock.fraction,
            session.rules,
            session.moves,
            paused,
            session.replay_note,
            min(frame_ns / 1e9, 0.1),
            window.pixel_size(),
        )
        draw_done = now()
        window.ctx.finish()  # waits until the graphics card has really finished
        work_done = now()
        renderer.record_time((work_done - frame_start) / 1e6)

        if args.screenshot and work_done - started > 2_000_000_000:
            save_screenshot(window, args.screenshot)
            running = False
        if benchmark and benchmark.add(
            frame_ns,
            (
                events_done - frame_start,
                logic_done - events_done,
                draw_done - logic_done,
                work_done - draw_done,
            ),
            ticks,
        ):
            running = False

        window.flip()
        spare = MIN_FRAME_SECONDS - (now() - frame_start) / 1e9
        if spare > 0:
            time.sleep(spare)

    if benchmark and benchmark.elapsed >= benchmark.seconds:
        report = benchmark.report(
            build="packaged" if getattr(sys, "frozen", False) else "source",
            fullscreen=window.fullscreen,
            pixels=window.pixel_size(),
            scale=renderer.viewport.scale,
            refresh_sync=window.synced,
            particles=renderer.particles.count,
            gpu=window.ctx.info["GL_RENDERER"],
        )
        if args.report:
            write_report(args.report, report)
        print(report)
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
