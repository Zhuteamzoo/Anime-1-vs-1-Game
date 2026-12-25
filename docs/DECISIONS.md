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

### Final benchmark results

Apple M5, macOS 27.3.1, AC power, stress mode, 60 seconds each, built-in Retina display. Times are milliseconds of work per frame. Limit: 12 ms.

| Run | Average | 99th percentile | Worst | Frames over limit |
| --- | --- | --- | --- | --- |
| Source, window | 2.68 | 3.70 | 6.91 | 0 of 3,600 |
| Packaged, window | 2.69 | 3.67 | 4.06 | 0 of 3,600 |
| Source, full screen | 3.44 | 4.85 | 5.21 | 0 of 3,600 |
| Packaged, full screen | 3.43 | 4.89 | 5.33 | 0 of 3,600 |

All four hands-off runs passed, with no focus changes. The source window run recorded some mouse movement.

### Open issues

- Earlier full-screen runs, while the Mac was in use, missed the limit (worst frames 12.1 to 33.8 ms). Interruptions are the likely cause, but this is not proven.
- The LG 75 Hz display has not been benchmarked.
- The user has not yet confirmed that the test scene looks right, or that the app opens by double-clicking.

## Milestone 1 (25 December 2026)

The plan's numbers and tool versions are unchanged. Pydantic 2.14.4 was added for development only.

### Values the plan did not give

All are in `data/combat.json`. Speeds are pixels per tick.

| Setting | Value |
| --- | --- |
| Walk forward / back | 2 / 1.5 |
| Dash | 4 for 14 ticks, toward the held direction, or forward |
| Jump | Upward speed 7, gravity 90 units per tick, sideways 2 |
| Body, standing / crouching | 28 × 56 / 28 × 38 |
| Hurtbox | Same as the body |
| Reach from the body: Light / Heavy / Low | 26 / 36 / 30 |
| Hitbox height above the feet: Light / Heavy / Low | 28–40 / 24–44 / 0–14 |
| Hit stun: Light / Heavy / Low | 15 / 25 / 17 ticks |
| Block stun: Light / Heavy / Low | 10 / 16 / 11 ticks |
| Push back: Light / Heavy / Low | 12 / 24 / 16, spread over the stun |
| Start gap | 200 |
| Furthest apart, centre to centre | 440 |
| Pause between rounds | 120 ticks |

### Rule choices

| Decision | Reason |
| --- | --- |
| Fighters can be at most 440 pixels apart | The stage is 960 wide but the screen shows 480. Only the fighter moving away is stopped. |
| Down + Light is Low. Down + Heavy is a normal Heavy. | The plan's controls have no Low button. There is no crouching Light. |
| Movement reuses Milestone 0's A/D and arrow keys | Milestone 0's other keys (Space, T, H, F, Esc) are not reused. |
| No blocking in the air, and a dash cannot be interrupted by your own attack or block | Neither was specified. |
| Attacks start on a new press only; Heavy wins if Light is pressed with it | There is no input buffer until Milestone 2. |
| Holding Up jumps again on landing | Up is a direction, not a button. |
| Blocking uses which side the opponent is on, not which way you face | It stays correct after someone jumps over you. |
| A match ends as a draw after five rounds even if one player leads 1–0 | As written: nobody reached two wins. |
| The fight stops during the pause between rounds | Nothing needs to move. |
| The simulation loops over matches with scalar functions | Numba can compile this later, and one match or many run the same code. |

### Replays

Replays hold the rules version, a fingerprint of `data/combat.json`, the seed, every input, and a checksum every 60 ticks and at the end. The rules use no randomness yet. After a deliberate rules change, raise `RULES_VERSION` in `sim/columns.py` and record the test matches again.

### Open issues

- The Milestone 1 packaged benchmarks, windowed and with the Mac in use, missed 12 ms: 3 of 1,199 frames in 20 seconds (worst 17.5 ms) and 6 of 3,594 frames in 60 seconds (worst 36.1 ms). Both runs recorded focus changes (1 and 7). In each worst frame the time went on input events; logic never took more than 0.9 ms. A hands-off rerun has not been done.
- Resolved: the user played a full match and confirmed that it works (25 December 2026).

### Replay saving in the packaged app (25 December 2026)

- No replay was found after the first confirmed match, and the cause was not established. Saving could not be made to fail in the packaged app.
- A replay written later by the unmodified app (10:02, 2,113 ticks) is in `~/Library/Application Support/FightingGame/replays` and replays exactly.
- The match-over screen now says whether the replay was saved, and shows the error if it was not.
