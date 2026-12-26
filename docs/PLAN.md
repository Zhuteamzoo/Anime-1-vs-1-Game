# 1v1 fighting game: build plan and specs

Dec 25, 2026 · @Terence

## The plan in brief

Build a Mac-first Python game in eight milestones: prove the renderer, build the fight rules, make combat feel good, then train the AI and finish the art. Web and iPhone come after the Python version ships.

| Decision | Choice | Why, and what it costs |
| --- | --- | --- |
| Game style | Grounded 1v1 fighter with health bars, first to three round wins | Smash is the look only, so there are no platforms or ring-outs. A flat stage is also easier for the AI to learn. |
| Look | Chunky pixel art, bright colors, big readable effects | Small sprites are quick to make and swap. Fine facial detail is lost. |
| Engine | pygame-ce for window, input and sound, with ModernGL for drawing | Stays in Python and puts effects on the graphics card. You maintain a few shaders. |
| AI method | PPO with self-play, not DQN | Self-play opponents keep changing, which makes DQN’s stored experience go stale. PPO needs more game steps, so the simulation must be fast. |
| First release | Mac app for Apple silicon | It matches your computer. Windows needs its own build later. |
| iPhone | Out of scope for version 1 | There is no well-supported route from this stack. It would mean rebuilding the drawing and input layers in an engine such as Godot. |

Health bars and first-to-three rounds are confirmed. The engine, the AI method and the other numbers below are recommendations. Change any of them before milestone 1 and the cost is low.

## Tools and versions

Use Python 3.13 on macOS 14 or later. The Python packages below resolved together for an Apple silicon Mac on 25 December 2026. That confirms the versions are compatible, not that the game has been run on them.

| Job | Tool | Version | Used in the shipped game? |
| --- | --- | --- | --- |
| Window, input, sound | [pygame-ce](https://pypi.org/project/pygame-ce/) | 2.5.9 | Yes |
| GPU drawing | [ModernGL](https://pypi.org/project/moderngl/) | 5.13.0, stay below 6 | Yes |
| Game state and running the trained AI | [NumPy](https://pypi.org/project/numpy/) | 2.5.5 | Yes |
| Fast simulation for training | [Numba](https://pypi.org/project/numba/) | 0.68.1 | No |
| Training | [Stable-Baselines3](https://pypi.org/project/stable-baselines3/) and [sb3-contrib](https://pypi.org/project/sb3-contrib/) | 2.9.2 | No |
| Neural network library | [PyTorch](https://pypi.org/project/torch/) | 2.16.0 | No |
| Training interface | [Gymnasium](https://pypi.org/project/gymnasium/) | 1.4.0 | No |
| Checking move data files | [Pydantic](https://pypi.org/project/pydantic/) | 2.14.4 | No, run at build time |
| Training charts | [TensorBoard](https://pypi.org/project/tensorboard/) | 2.22.0 | No |
| Tests and code checks | [pytest](https://pypi.org/project/pytest/) and [Ruff](https://pypi.org/project/ruff/) | 9.2.0 and 0.17.8 | No |
| Mac app packaging | [PyInstaller](https://pypi.org/project/pyinstaller/) | 6.22.3 | Builds it |
| Installing and locking versions | [uv](https://pypi.org/project/uv/) | 0.14.0 | No |
| Sprite editing | Aseprite (paid) or LibreSprite (free) | Current release | No |

- **Use a fresh environment.** Let uv create one for this project instead of sharing an Anaconda environment. Mixed environments are a common source of broken installs.
- **Install pygame-ce, never both.** The older pygame package uses the same import name and the two conflict.
- **Stay on ModernGL 5 for now.** Version 6 is a pre-release with a [porting guide](https://github.com/moderngl/moderngl), so moving early means chasing changes.
- **No PyTorch in the shipped app.** The trained network is small enough to run as a few NumPy matrix multiplications. This keeps the download smaller and avoids an extra ONNX dependency.

## Architecture

One rule protects the whole project: the simulation never knows that graphics, sound or training exist.

**When someone plays**

1. Keyboard, controller or AI → one action per fighter
2. Actions → simulation, which advances exactly one tick (60 ticks per second)
3. Simulation → new game state, plus events such as “heavy hit landed”
4. State and events → renderer, effects and sound

**When the AI trains**

1. Many matches advance together with no window
2. Game state → observation numbers → policy → actions
3. Actions → the same simulation
4. Results → PPO update → new saved policy → opponent pool

### Simulation rules

- **Fixed tick.** Logic always runs at 60 ticks per second. Drawing may run faster or slower without changing the fight.
- **Whole numbers only.** Store positions and speeds as integers, with 256 units to a pixel. Whole numbers make replays match exactly.
- **Seeded randomness.** Any random choice uses a seed stored with the match.
- **One simulation, not two.** State lives in arrays with a slot per match. The game runs one match and training runs many. Separate game and training versions would drift apart, and the AI would learn the wrong game.
- **Two run modes.** Numba compiles the simulation for training. The shipped game runs the same functions uncompiled. An automated test must show identical results in both.

### Project folders

| Folder | Holds | May depend on |
| --- | --- | --- |
| sim | Movement, hit detection, damage, fighter states | NumPy, and Numba when training |
| data | Move tables, character stats, hitboxes | Nothing |
| game | Main loop, menus, input, match flow | sim, render, audio, ai |
| render | Sprites, camera, particles, shaders | Reads sim state only |
| audio | Music and sound effects | Reads sim events only |
| ai | Scripted bots, observations, NumPy policy runner | sim |
| training | PPO setup, opponent pool, evaluation | sim, ai |
| tools | Sprite packing, hitbox viewer, replay viewer | Anything |
| tests | Rule checks and recorded replays | Anything |

### Fighter states

Each fighter is always in one state:

- **Free:** idle, walk, crouch, jump, dash
- **Committed:** startup, active, recovery
- **Defending:** block, block stun
- **Hurt:** hit stun, launched, knocked down, getting up
- **Finished:** defeated

## Game specifications

The full roster is five original fighters. Version 1 has the first two, one flat stage and nine moves each. These are starting values for playtesting.

| Setting | Starting value |
| --- | --- |
| Match | First to three round wins, 60 seconds a round, at most seven rounds |
| Health | 1,000 |
| Power meter | 0 to 100. Gain 1 per 4 damage dealt and 1 per 5 damage taken |
| Stage width | 960 game pixels, two screens wide |
| Input buffer | 6 ticks (100 ms), so slightly early presses still count |
| Dash | 4 pixels a tick for 14 ticks. The next can start as soon as it ends |
| Jump | Upward speed 7, plus one extra jump in the air at speed 6 |
| Air dash | Once until landing, level, same speed and length as on the ground |
| Hitstop | 6 ticks on light hits, 10 on heavy, 16 on supers |
| Combo damage | Each extra hit does 10% less, down to a 30% floor |
| Controls | Direction plus Light, Heavy, Special, Super, Throw and Dash |
| Blocking | Hold away from the opponent; crouch to block low attacks |

Simple button controls beat long motion inputs here. New players learn them faster, and the AI has fewer meaningless inputs to explore. The cost is less execution skill for expert players.

### Fighters

Names are confirmed; looks are placeholders. Big Orb Guy and Chop Lord come first because together they test the hardest systems: projectiles, healing and domains.

| Order | Fighter | Style | Look | Weakness |
| --- | --- | --- | --- | --- |
| 1 | Big Orb Guy | Gravity mage who controls space | Crimson hair, gold eyes, black jacket, three circling orbs | Slow attacks up close |
| 2 | Chop Lord | Ranged blade fighter who pressures from afar | Rust-red armor, curved twin blades | Few escapes when cornered |
| 3 | Bald Guy | Slow heavy hitter with one huge punch | Stocky bearded dockworker, oversized work gloves | Easy to interrupt |
| 4 | Sigma Mogger | Summoner who fights with helpers | Smug lantern bearer in a long gray cloak | Weak when helpers are gone |
| 5 | Slashy Slashy Guy | Agile swordfighter who darts in and out | Yellow scarf, thin straight sword | Low health, 900 instead of 1,000 |

### Shared move timing

All timings are in ticks; 60 ticks is one second.

| Move | Startup | Active | Recovery | Damage | Purpose |
| --- | --- | --- | --- | --- | --- |
| Light | 5 | 3 | 9 | 40 | Fast poke, starts combos |
| Heavy | 12 | 4 | 20 | 90 | Punishes mistakes |
| Low | 7 | 3 | 13 | 50 | Must be blocked crouching |
| Launcher | 10 | 4 | 26 | 70 | Starts air combos |
| Air attack | 8 | 6 | Until landing | 60 | Must be blocked standing |
| Throw | 6 | 2 | 28 | 100 | Beats blocking |

Light, Heavy and Special moves can cancel into the next stronger move when they hit. Nothing cancels into Restore. Every cancel must be listed in the move data, never hidden in logic.

### Powers

Each fighter has two specials and one super. Every big power has a visible windup and a clear answer, because a power with no answer is frustrating and the AI will use nothing else.

| Fighter | Power | Slot and meter cost | Startup | Effect | How to beat it |
| --- | --- | --- | --- | --- | --- |
| Big Orb Guy | Restore | Special 1, 50 | 45 | Restores 120 health, once a round | Hit Big Orb Guy during the windup |
| Big Orb Guy | Collapse Beam | Special 2, 50 | 40 | Full-screen beam, 250 damage | Jump, or hit Big Orb Guy during the windup |
| Big Orb Guy | Event Horizon (domain) | Super, 100 | 30 | For 3 seconds the opponent can move, double jump and block, but cannot attack or dash | Keep blocking and escape throws |
| Chop Lord | Far Cut | Special 1, free | 16 | Flying slash, 90 damage | Block or jump |
| Chop Lord | Cross Cut | Special 2, free | 8 | Close double slash, 100 damage | Block, then punish |
| Chop Lord | Blade Garden (domain) | Super, 100 | 30 | For 3 seconds, slashes hit within 160 pixels, up to 225 damage | Leave the area, or block |
| Bald Guy | Long Dash | Special 1, free | 10 | Crosses 320 pixels in 10 ticks, no damage | Attack where it ends |
| Bald Guy | Quick Jabs | Special 2, free | 7 | Four fast hits, 100 damage in total | Block, then punish |
| Bald Guy | Last Punch | Super, 50 | 90 | 500 damage, cannot be blocked | Any hit cancels it; moving away avoids it |
| Sigma Mogger | Lantern Strike | Special 1, free | 12 | Mid-range swing, 80 damage | Block |
| Sigma Mogger | Night Watch | Special 2, 50 | 24 | Two helpers for 4 seconds, 50 damage per hit | One hit defeats a helper; hitting Sigma Mogger removes both |
| Sigma Mogger | Nightfall | Super, 100 | 20 | Grabs the opponent into a dark arena where helpers attack for 4 seconds | Jump the grab; hitting Sigma Mogger ends it early |
| Slashy Slashy Guy | Thunder Step | Special 1, free | 14 | Dashing slash across 120 pixels, 90 damage | Block, then punish |
| Slashy Slashy Guy | Rising Arc | Special 2, free | 6 | Upward slash against jumps, 90 damage | Bait it, then punish |
| Slashy Slashy Guy | Sun Flurry | Super, 100 | 12 | Twelve fast slashes, 300 damage | Block |

Last Punch takes exactly half of a full health bar, so two clean hits win a round.

### Rules for the big powers

- **Domains and Nightfall change the picture, not the stage.** The background is swapped while positions and walls stay the same. A second real arena would complicate every rule and the AI’s view.
- **Only one domain at a time.** If both start on the same tick, they cancel out and both fighters lose the meter.
- **Cap the helpers at two per fighter.** Each has a position, a timer and one attack. A real army would slow training and hide the fight; draw extra background figures for the look.
- **Check the whole path of fast moves.** Long Dash covers 32 pixels per tick, so testing only its end position could skip past a fighter.
- **Separate the fighter from its skin.** The simulation uses neutral numbers for fighters. Names, sprites, colors and sounds live in a separate skin folder, so they can change without touching rules or retraining the AI.

## Art and effects

Draw everything at 480 × 270 pixels, then enlarge it by whole numbers (4× fills 1920 × 1080). This keeps pixels crisp and makes effects much cheaper to draw. Screens that don’t divide evenly get a thin border.

| Item | Specification |
| --- | --- |
| Fighter size | About 56 pixels tall on a 96 × 96 canvas |
| Colors | Up to 24 per fighter, with a dark outline |
| Animation | Drawn at 12 frames per second; attack poses follow the move timing |
| Frames | About 80 to 100 per fighter |
| Files | One sprite sheet per fighter, plus a file naming each frame |
| Hitboxes | Stored in move data, never worked out from the picture |

### Who makes the art

1. **Claude makes** placeholder fighters, effects, health bars, menus and simple backgrounds.
2. **Prototype with** colored placeholder fighters until combat feels good.
3. **Final fighters come from** a licensed sprite pack or a pixel artist. AI image tools can help with concept poses, but usually need cleanup to stay consistent between frames.

Use original names, looks and move names. Publishing with existing game or anime characters needs the rights holders’ permission.

### Drawing order

Background → fighters → particles and slashes → glow → distortion and flashes → enlarge to screen → health bars and text

### Effects toolkit

| Effect | Used for | How |
| --- | --- | --- |
| Particles | Sparks, embers, dust | Up to 2,000, moved in NumPy and drawn in one batch |
| Slash trails | Heavy attacks | Stretched, fading shapes |
| Glow | Fire, lightning, auras | Blur of bright areas at half size |
| Shockwave | Launchers, supers | Shader that bends the picture outward |
| Hit flash | Every hit | Fighter turns white for 2 ticks |
| Screen shake | Heavy hits, supers | Camera only; never moves hitboxes |
| Super freeze | Supers | Fight pauses for 90 ticks while the background changes |

- **Write shaders for OpenGL 3.3.** macOS [stops at OpenGL 4.1 and has no compute shaders](https://docs.unity.com/en-us/engine/6000.6/manual/platform-specific/cross-platform-features/graphics-apis/open-glcore-details), so avoid tutorials that rely on them for particles.
- **Performance limit:** drawing plus logic must finish within 12 ms per frame, leaving headroom inside the 16.7 ms that 60 FPS allows.
- **Accessibility:** include settings to reduce flashes and screen shake from the first version.

## AI training specifications

Train with PPO on game numbers, not screen images, and give the AI human-like reactions from the first run. A [2019 study of a commercial fighting game](https://arxiv.org/pdf/1904.03821) used self-play with an average 230 ms delay. Its agents won 62% of matches against five professional players. It used a different actor-critic method from PPO, so it supports the self-play and delay choices, not PPO itself.

| Setting | Starting value | Reason |
| --- | --- | --- |
| Algorithm | MaskablePPO from sb3-contrib | Ignores moves that are impossible right now |
| Decision rate | Every 4 ticks (15 per second) | Quick enough to fight, slow enough to learn |
| Reaction delay | 14 ticks (about 233 ms) | Stops superhuman blocking |
| Actions | One list of about 25 useful direction and button pairs | Simpler to mask than separate choices |
| Network | Two layers of 256 units | Small enough to run in NumPy |
| Matches at once | 256, then tune | Collects experience quickly |
| Discount | 0.995 | Values outcomes several seconds away |
| Hardware | Mac processor first | Stable-Baselines3 says PPO is [meant to run mainly on the CPU](https://stable-baselines3.readthedocs.io/en/master/modules/ppo.html) for networks like this |

### What the AI sees

- Both fighters’ positions, speeds, facing, health and meter
- Current state, current move and ticks into that move
- Projectile and helper positions and speeds, plus any active domain and its time left
- Distance to each wall and round time left
- Its own last four actions, so it can account for the delay

Opponent information arrives 14 ticks late. The AI’s own state is current. It must never see the opponent’s button presses.

### Rewards

- **Main reward:** plus 1 for winning a round, minus 1 for losing.
- **Early guidance:** a small reward for health gained over the opponent, faded out during self-play.
- **Avoid** rewards for attacking, combos or moving forward. The AI will farm them instead of winning.

### Training stages

1. **Still target:** learn to approach and hit.
2. **Scripted bots:** beat a rusher, a zoner, a blocker and a random bot.
3. **Self-play:** half of matches against the latest version, 30% against older versions, 20% against scripted bots.
4. **Style variants:** adjust rewards slightly for aggressive and defensive personalities.

Train one policy per fighter. A shared policy saves training time but tends to blur their styles.

### Difficulty levels

| Level | Policy | Reaction delay | Extra |
| --- | --- | --- | --- |
| Easy | Early saved version | 24 ticks (400 ms) | Sometimes picks a weaker action |
| Medium | Middle saved version | 18 ticks (300 ms) | Rarely picks a weaker action |
| Hard | Best version | 14 ticks (233 ms) | None |

Each level needs a short training run at its own delay. Simply changing the delay on a finished policy makes it behave erratically.

### How to know it works

- Test each new version over 200 matches against every scripted bot and five older versions.
- Keep a rating table for all saved versions. A new version that beats only the latest one may be going in circles.
- Train a fresh opponent against the finished AI. If it quickly finds an easy win, players will too.

## Milestones

Work in this order, and move on only when the check passes.

| Milestone | Build | Done when |
| --- | --- | --- |
| 0. Prove the tools | Project setup, window, one sprite, 2,000 particles, glow and shockwave; then package it as a Mac app | The packaged app stays under 12 ms per frame on your Mac |
| 1. Simulation core | Movement, jumping, hit detection, blocking, health, rounds, replay recording | Two boxes can finish a match, and 100 recorded replays reproduce exactly |
| 2. Combat feel | All nine Big Orb Guy moves, hitstop, cancels, input buffer, placeholder art and sound | Five players say hits feel good, and no combo removes more than half of health |
| 3. Second fighter and bots | Chop Lord, plus the four scripted bots | Both fighters win 40% to 60% of 1,000 bot-against-bot matches |
| 4. First trained AI | Numba mode, training setup, NumPy policy runner | The AI beats every scripted bot in at least 90% of 200 matches |
| **Move freeze** | Lock move timing, damage and hitboxes | You are happy with balance; later changes mean retraining |
| 5. Self-play | Opponent pool, rating table, three difficulty levels | Playtesters rank easy, medium and hard in the right order |
| 6. Final art and effects | Final sprites, supers, stage, music, menus | Still under 12 ms per frame in the busiest super |
| 7. Ship the Mac version | Settings, controller support, signing, playtests | A stranger can download, open and finish a match without help |
| 8. Later: web, Windows, iPhone | Separate decisions, one at a time | Version 1 has players who want it |

Milestone 0 includes packaging on purpose. Graphics libraries that work in development can fail once packaged, and that is cheapest to find on day one.

Final art can start alongside milestone 4, because the move list is nearly settled. Don’t commission it earlier.

Add Bald Guy, Sigma Mogger and Slashy Slashy Guy after version 1, one at a time. Two fighters make 3 possible pairings to balance and train; five make 15. Each addition also means retraining the existing fighters against it.

## Main risks

| Risk | Early sign | Response |
| --- | --- | --- |
| Training is too slow | Under 20,000 decisions per second across all matches at milestone 4 | Profile the simulation first, then rent a many-core cloud machine |
| AI finds one unbeatable trick | One move makes up over 40% of its actions | Fix the move’s balance, then retrain |
| Art takes over the project | Final sprites started before milestone 4 | Return to placeholders until the check passes |
| Mac app is blocked on other computers | Security warning on a second Mac | Sign and notarize it, which needs a paid Apple Developer account |
| Web version is harder than expected | Drawing or speed problems in the browser | Treat it as a port and test early in milestone 8 |

For the web, Pyodide looks like the better route to test first. ModernGL’s version 6 pre-release says [the same code runs there](https://github.com/moderngl/moderngl). The usual pygame web tool, pygbag, says [Pyodide packages don’t work with it as they are](https://github.com/pygame-web/pygbag). Neither has been tested with this game.

## Using this plan in Claude Code

1. Save this plan in the project as a Markdown file in a docs folder.
2. Ask Claude Code to create its project instructions file from the simulation rules, folder table and tool versions.
3. Work on one milestone at a time. Ask for a plan first, then approve it before any code is written.
4. Have it write the “done when” check as an automated test wherever possible.
5. Commit after each passing check, so a bad change is easy to undo.
6. Keep a short decisions file. Record any number you change and why.
