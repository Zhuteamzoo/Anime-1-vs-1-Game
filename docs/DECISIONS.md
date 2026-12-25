# Decisions

Changes to the plan, and choices it left open, with the reason for each.

## Milestone 0 (24 December 2026)

No numbers or tool versions from the plan were changed.

| Decision | Reason |
| --- | --- |
| Use pygame-ce's `Window` class instead of `pygame.display.set_mode` | It gives a true Retina picture. In our probe, creating the OpenGL context after `set_mode` failed. |
| Call SDL directly for two things: window size in real pixels, and refresh sync | pygame-ce 2.5.9 does not offer either for `Window`. The cost is a small piece of Mac-only code in `game/window.py`, which a Windows version must replace. |
| Time graphics work by waiting for the card to finish (`glFinish`), not with GPU timers | OpenGL timers always read 0 on this Mac (Apple M5, macOS 27.3.1). |
| Frame work includes input events, logic, drawing and graphics time | Event handling can stall too, so hiding it would make the numbers look better than they are. |
| The first 2 seconds of a benchmark are warm-up, reported separately | Opening the window and entering full screen causes one-off delays. |
| The benchmark records focus changes and mouse movement | A 10.5 ms stall landed on the moment another app took focus. |
| Smooth the drawn position between ticks | 60 ticks do not divide evenly into a 75 Hz display. It adds up to one tick (17 ms) of visual delay and never changes the simulation. |
| The test scene is one screen (480 pixels) wide | The 960-pixel stage needs a camera, which this milestone does not. |
