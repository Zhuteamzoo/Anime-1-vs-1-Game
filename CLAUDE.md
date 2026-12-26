# 1v1 fighting game

A 2D pixel-art fighter in Python for Apple silicon Macs. The full plan is in `docs/PLAN.md`.

## How we work

- Work on **one milestone at a time**. Do not start the next until its "done when" check passes and the user agrees.
- Show a short plan and get approval before writing code for a milestone.
- Do not quietly change the plan. Explain the trade-off, then record changed numbers or tools in `docs/DECISIONS.md` with the reason.
- Never say a check passed unless it was run. Show measured numbers.
- Commit after each passing check.
- Use original art, names and characters only. Nothing from Nintendo or any anime.

## Testing while we tune

This section overrides the testing requirements in `docs/MILESTONE-2.md` until the user says otherwise.

- After each change, run only Ruff and the normal tests.
- The full combo search is not required: this is a casual game. Do not run it, or its slow tests, unless the user asks. Do not list it as outstanding or as a skipped check. This overrides the combo search check in `docs/MILESTONE-2.md` and the combo limit check for milestone 2 in `docs/PLAN.md`.
- Record the 100 test replays again only when a rule change breaks them.
- Do not run benchmarks unless the user asks.
- If a check is taking more than 5 minutes, stop it and tell the user.
- Always say which checks were skipped.

**Full combo search history, for reference only:** not passed for the double jump with Pull (`11b4da1`, stopped early). It passed once with the double jump, after Restore replaced Pull (`f2bc655`: strongest 314, ceiling 359). It has not passed since the air dash was added: it was stopped unfinished at the 5-minute limit.

## Commands

uv lives in `~/.local/bin`, which may not be on the PATH. Run everything from the project folder.

| Job | Command |
| --- | --- |
| Set up | `uv sync --managed-python` |
| Run | `uv run python -m game.main` |
| Test | `uv run pytest` |
| Test the combo search (slow, not in the normal run) | `uv run pytest -m slow` |
| Check code | `uv run ruff check . && uv run ruff format --check .` |
| Package | `uv run pyinstaller --noconfirm tools/game.spec` (writes `dist/Fighting Game Test.app`) |
| Draw Big Orb Guy again | `uv run python -m tools.draw_big_orb_guy` (after changing a pose; writes `skins/big_orb_guy`) |
| Make the sounds again | `uv run python -m tools.make_sounds` (writes `skins/big_orb_guy/sounds`) |
| Check move data | `uv run python -m tools.check_data` |
| Verify replays | `uv run python -m tools.verify_replays tests/replays` |
| Search for the strongest combo | `uv run python -m tools.search_combos` |
| Record test replays again | `uv run python -m tools.record_replays` (only after a deliberate rules or data change) |
| Benchmark source | `uv run python -m game.main --benchmark 60 --report "$PWD/benchmarks/source.json"` |
| Benchmark app | `open -W -n "dist/Fighting Game Test.app" --args --benchmark 60 --report "$PWD/benchmarks/app.json"` |

Add `--fullscreen` to benchmark in full screen. Rebuild the app before benchmarking it.

Keys for player 1 / player 2: move W A S D / arrows, Light C / `,`, Heavy V / `.`, Dash B / `/`. Throw G / `;`. Down + Light is Low, Down + Heavy is Launcher, Light or Heavy in the air is the air attack. Up again in the air is the double jump, and Dash works once in the air. Special Z / K is Restore (50 meter, once a round), Down + Special is Collapse Beam (50 meter), Super X / L is Event Horizon (100 meter).

Shared keys: 1 2 3 body, hurt and hit boxes, 4 reduced flashes, 5 reduced shake, M mute, P pause, O step, R new match, Space shockwave, T stress mode, H frame time, F full screen, Esc quit.

## Simulation rules

- **Fixed tick:** logic runs at 60 ticks per second, separate from drawing.
- **Whole numbers only:** positions and speeds are integers, 256 units to a pixel.
- **Seeded randomness:** any random choice uses a seed stored with the match.
- **One simulation:** state lives in arrays with a slot per match. The game runs one match, training runs many. Never write a second version.
- **Two run modes:** from milestone 4, Numba compiles the same functions for training. A test must show identical results in both modes.
- **Change `RULES_VERSION`** (`sim/columns.py`) when a change could alter how a fight plays out.
- **Events:** `step` replaces a small whole-number list each tick (`sim/events.py`). Effects and sound read it; the rules never do.
- **Fighter types:** moves are stored per type number. The simulation never sees names.
- **Move data** lives in `data/combat.json`, never in the logic.
- **No classes, dictionaries or text inside a tick**, so Numba can compile it.
- `sim` never imports graphics, sound, window, input or clock code. `tests/test_folder_rules.py` enforces this.

## Folder rules

| Folder | Holds | May import |
| --- | --- | --- |
| `sim` | Movement, hits, damage, fighter states | NumPy, and Numba when training |
| `data` | Move tables, stats, hitboxes | Nothing |
| `game` | Main loop, menus, input, match flow | `sim`, `render`, `audio`, `ai` |
| `render` | Sprites, camera, particles, shaders | `sim` state, read only |
| `skins` | One folder per fighter: name, sprite sheets and sounds. No code. | Nothing |
| `audio` | Music and sound effects | `sim` events, read only |
| `ai` | Bots, observations, NumPy policy runner | `sim` |
| `training` | PPO, opponent pool, evaluation | `sim`, `ai` |
| `tools` | Sprite tools, viewers, packaging | Anything |
| `tests` | Rule checks and replays | Anything |

Create a folder only when a milestone needs it.

## Graphics rules

- OpenGL 3.3 core, forward-compatible, shaders at `#version 330 core`. No compute shaders: macOS lacks them.
- Draw at 480 × 270, then enlarge by the largest whole number that fits, using real pixels rather than Retina points.
- Order: background, fighters, particles, glow, distortion, enlarge, text.
- Logic plus drawing, including graphics card time, stays under 12 ms per frame.
- Load files through `game/resources.py`, so they work from source and in the packaged app.

## Tool versions

Python 3.13 managed by uv 0.14.0, not Anaconda. Exact versions are pinned in `pyproject.toml` and `uv.lock`: pygame-ce 2.5.9 (never also install pygame), ModernGL 5.13.0 (stay below 6), NumPy 2.5.5, pytest 9.2.0, Ruff 0.17.8, PyInstaller 6.22.3, and Pydantic 2.14.4 for development only.

PyTorch, Numba, Stable-Baselines3 and the other training tools wait until milestone 4. PyTorch never goes in the shipped app.
