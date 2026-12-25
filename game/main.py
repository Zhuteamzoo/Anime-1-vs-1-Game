"""Milestone 0 test scene: one fighter, heavy effects and a frame timer."""

import argparse
import gc
import sys
import time
from pathlib import Path

import numpy as np
import pygame

from game import resources
from game.benchmark import Benchmark, write_report
from game.loop import FixedClock
from game.window import GameWindow
from render.renderer import Renderer
from render.viewport import GAME_HEIGHT, GAME_WIDTH
from sim.state import UNITS_PER_PIXEL, new_state
from sim.step import step

TITLE = "Fighting Game Test"
MIN_FRAME_SECONDS = 0.004  # stops a hidden window, which has no refresh wait, from spinning
AUTO_WALK_TICKS = 120


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=float, metavar="SECONDS")
    parser.add_argument("--report", type=Path, help="where to write the benchmark results")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--screenshot", type=Path, help="save a picture after 2 seconds and quit")
    return parser.parse_args()


def held_direction() -> int:
    keys = pygame.key.get_pressed()
    right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
    left = keys[pygame.K_a] or keys[pygame.K_LEFT]
    return int(right) - int(left)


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
    renderer = Renderer(
        window.ctx, resources.load_shaders(), resources.load_image("placeholder.png")
    )
    if args.fullscreen:
        window.toggle_fullscreen()

    state = new_state()
    previous_x = state.x.copy()
    direction = np.zeros(1, dtype=np.int8)
    clock = FixedClock()
    benchmark = Benchmark(args.benchmark) if args.benchmark else None
    automatic = benchmark is not None
    renderer.stress = args.stress or automatic

    gc.collect()
    gc.freeze()
    now = time.perf_counter_ns
    started = last = now()
    running = True

    while running:
        frame_start = now()
        frame_ns, last = frame_start - last, frame_start

        for event in pygame.event.get():
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                running = False
            elif benchmark and event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWFOCUSGAINED):
                benchmark.note_focus_change()
            elif benchmark and event.type == pygame.MOUSEMOTION:
                benchmark.note_mouse_move()
            elif event.type == pygame.KEYDOWN:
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

        events_done = now()

        ticks = clock.advance(frame_ns)
        for _ in range(ticks):
            previous_x[:] = state.x
            if automatic:
                direction[0] = 1 if (state.tick // AUTO_WALK_TICKS) % 2 == 0 else -1
            else:
                direction[0] = held_direction()
            step(state, direction)
        logic_done = now()

        # Smooth between the last two ticks, for drawing only.
        x_units = previous_x[0] + (state.x[0] - previous_x[0]) * clock.fraction
        renderer.draw(
            x_units / UNITS_PER_PIXEL,
            int(state.facing[0]),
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
