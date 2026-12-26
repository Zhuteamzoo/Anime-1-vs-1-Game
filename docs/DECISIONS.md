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

## Milestone 2, stage 1: rules (25 December 2026)

The values in `docs/MILESTONE-2.md` are used as written. `RULES_VERSION` is now 2, so older replays are refused with a message. The 100 test matches were recorded again, as a deliberate change.

### Approved for stage 2: Pull

Pull was listed with 20 hit stun, but Big Orb Guy needs 30 more ticks to finish the move, so the opponent would recover first and could punish a Pull that hit. Raising the stun alone would make Light, Low, Heavy, Pull repeat forever. The user chose: **the first Pull in a combo has 36 hit stun; a later Pull in the same combo still connects, but has 20**, so the opponent recovers first and the combo ends. The tests and the combo search must cover this.

### Values the brief did not give

| Setting | Value |
| --- | --- |
| Push from launches and throws, which have no stun to spread it over | Spread over 20 ticks |
| Two throws connect | Each fighter is pushed back 30 pixels; both finish their throw |

### Rule choices

| Decision | Reason |
| --- | --- |
| A strike beats a throw that connects on the same tick | The brief did not say. It rewards attacking a throw attempt. |
| Launcher always ends in a knockdown, even with no follow-up | The same landing rule for every launched fighter |
| Launcher pops an airborne fighter up at 3, not 6 | "Any hit on an airborne fighter" is the wider rule |
| Launcher itself is not one of the three air hits | It hits a grounded fighter |
| Presses waiting in the buffer do not age during hitstop | Hitstop can last longer than the buffer |
| A cancel can start at any time from the hit until the move ends | The brief gives no window |
| An air attack turns to face the opponent when it starts | Otherwise it points the wrong way after jumping over them |
| A knocked-down fighter is as low as a crouching one | Lets the other fighter jump over |
| Meter is stored in 40ths of a point | 1 per 8 and 1 per 10 damage are then both whole numbers |
| Meter bars and a hit counter are already drawn | Stage 1 cannot be judged without them |

### Known behavior to judge in play

Pushback can carry the opponent out of reach during longer combos. Measured from centre to centre in the open, with the bodies touching at 28:

| Combo | Works from |
| --- | --- |
| Light, Heavy | 28 to 53 |
| Light, Launcher | 28 to 45 |
| Heavy, Launcher | 28 to 43 |
| Light, Low, Heavy | 28 to 45 |
| Light, Heavy, Launcher | 28 to 33 |
| Light, Low, Heavy, Launcher | Never |

### Combo search result

`tools/search_combos.py` played 72 starting places through the real rules: in the open, opponent at the wall and attacker at the wall. It took 6 minutes 30 seconds.

- **Strongest combo found: 314 damage**, against an opponent at the wall: jumping air attack, Light, Heavy, Launcher, jumping air attack, Low, Heavy.
- **Ceiling: 359.** Every ground route is tried, then each remaining air hit is counted as the strongest strike. The limit is 500.
- **No endless combo.**
- The air part is sampled (200 of 27,342 launches, in steps of 2 to 4 ticks), so a real combo could be stronger than 314, but not above 359.

One tick for one match averages 0.023 ms (limit 2 ms). The 12 ms frame benchmark has not been run for this stage.

## Milestone 2, stage 2: powers (25 December 2026)

The user approved stage 1 as playing well. `RULES_VERSION` is now 3, and the 100 test matches were recorded again with the powers in use.

Pull has 36 hit stun the first time it hits in a combo and 20 after that, as approved. By test, the opponent recovers 7 ticks after Big Orb Guy the first time and 9 ticks before Big Orb Guy the second time.

### Rule choices

| Decision | Reason |
| --- | --- |
| Pull's 80 pixels are spread over its hit stun and stop on touching | Otherwise a close Pull would shove Big Orb Guy backwards |
| Event Horizon freezes the fight for 30 ticks, then has a 30-tick windup | The opponent needs a moment when a hit can stop it |
| Super also does nothing while the other fighter's Event Horizon is winding up | Only one domain at a time. Pressing on the same tick is the one exception: both cancel and both pay. |
| Attacks already started inside a domain finish, but cannot cancel into another attack | A cancel starts a new attack. Launcher into a jump still works, because it is movement. |
| The domain timer stops during hitstop | The whole fight freezes |
| A press that cannot be paid for does nothing | It never turns into a cheaper move |
| The opponent still gains meter from damage taken inside a domain | The brief stops only the user's gain |

Light into Pull is a real cancel but not a real combo: the opponent can block it with one tick to spare. Collapse Beam and Event Horizon cannot combo from any hit, because their windups are longer than any stun.

A forgiving input window, turning a Heavy into a Launcher if Down arrives up to 4 ticks late, was suggested but has not been approved or built.

### Combo search result

84 starting places, 4 minutes 39 seconds.

- **Strongest combo found: 362 damage**, against an opponent at the wall: jumping air attack, Low, Heavy, Pull, Light, Heavy, Launcher, jumping air attack, Low, Heavy.
- **Ceiling: 383.** The limit is 500.
- **No endless combo.** A test confirms that the search does report one if the second Pull keeps its full 36 hit stun.
- **Strongest ground combo with a second Pull: 302.** The second Pull connects and the combo ends there.
- As in stage 1, the air part is sampled, so a real combo could beat 362, but not 383.

The first version of this search was stopped after 58 minutes. It replayed everything after a state each time it reached that state with more damage. It now plays each state once and adds damage up afterwards. It also treats mirror images as equal, and ignores a wall when nobody can still be moved into it, which is exact to within 1/256 pixel. No moves or starting places were removed. Tests compare the shortcuts with the full search on smaller move data and get the same answers.

### Changes after playing stage 2 (25 December 2026)

Both were asked for by the user. `RULES_VERSION` is now 4 and the 100 test matches were recorded again.

| Setting | Before | Now |
| --- | --- | --- |
| Round wins needed for the match | 2 | 3 |
| Most rounds in a match | 5 | 7 |
| Meter from damage dealt | 1 per 8 | 1 per 4 |
| Meter from damage taken | 1 per 10 | 1 per 5 |

- The limit of seven rounds was not asked for, but follows from the first change. It keeps two spare rounds for draws, as before. With five, a single drawn round could end a match before anyone reached three wins.
- Costs and the other meter rules are unchanged. Dealing 200 damage now pays for Collapse Beam, and 400 pays for Event Horizon.
- Matches can now last up to about seven minutes of fighting, plus freezes and pauses.
- Combo search rerun in 3 minutes 55 seconds: strongest found 362, ceiling 383, none endless. This is the same as before, because meter does not change what can combo.

### Dash and double jump (25 December 2026)

Both were asked for by the user. `RULES_VERSION` is now 5 and the 100 test matches were recorded again.

**The full combo search has not passed for this version.** It was stopped by the user before finishing. The "none over 500, none endless" result above belongs to the rules before the double jump. The starts in the open and with the opponent at the wall finished their ground part. The starts with the attacker at the wall, and all of the air part, did not finish, so there is no strongest combo or ceiling to report.

- **Dash delay:** there was never a cooldown. A dash lasts 14 ticks but a press was remembered for only 6, so a second press in the first 7 ticks of a dash was thrown away. A dash pressed during a dash is now remembered until that dash ends, and the next one starts with no gap.
- **Double jump:** one extra jump in the air at upward speed 6.

| Decision | Reason |
| --- | --- |
| With no direction held, a double jump goes straight up | The same as the first jump |
| If an attack and jump are pressed on the same tick in the air, the attack wins | Attacks already come before jumps on the ground |
| Up pressed during a freeze and still held when it ends counts as a new press | Otherwise a double jump pressed as Event Horizon begins would be lost |
| Being knocked down also gives the double jump back | It is a landing |
| The camera still never moves up | The highest double jump lifts the feet 127 pixels, and the whole body stays below the health and meter bars |

### Restore replaces Pull (25 December 2026)

Asked for by the user. `RULES_VERSION` is now 6 and the 100 test matches were recorded again. Pull, its drag toward the user, its weaker second hit and its cancels are gone.

Restore: 50 meter, spent as the windup starts. 45-tick windup standing still, then 120 health, never above full, then 15 ticks of recovery. Any hit in the windup stops it. Once per round, used up even if it is stopped. No move cancels into it.

| Decision | Reason |
| --- | --- |
| A hit on the tick the heal would happen still stops it | Event Horizon already works this way |
| It can be started at full health, and then restores nothing | The request did not rule it out |
| Special pressed just before landing starts it on landing | The normal 6-tick input buffer |
| It cannot be started while trapped in Event Horizon | It is a power, and powers are already ruled out there |
| Big Orb Guy no longer has a way to pull the opponent close | The trade-off of the swap. The style in the plan is still "controls space", now through the Beam and Event Horizon only. |

**The full combo search finished and passed for this version**, in 3 minutes 7 seconds with a 5-minute limit. This also covers the double jump and chained dashes, which had not passed with Pull in the game.

- **Strongest combo found: 314 damage**, against an opponent at the wall: jumping air attack, Light, Heavy, Launcher, jumping air attack, Low, Heavy. It was 362 with Pull.
- **Ceiling: 359.** The limit is 500.
- **No endless combo.**
- 96 starting places. As before, the air part is sampled, so a real combo could beat 314, but not 359.

### Air dash (25 December 2026)

Asked for by the user: Dash also works while jumping or double jumping. `RULES_VERSION` is now 7 and the 100 test matches were recorded again.

**The combo search is unchecked with the air dash.** The full search was stopped unfinished at its 5-minute limit, so there is no strongest combo or ceiling for this version. The search's own tests became too slow with every mix of air moves, so they now try the double jump and the air dash separately. They pass that way (6 tests, 51 seconds), but the two together are unchecked. They are marked `slow` and left out of the normal test run. The last version that passed is `f2bc655`, before the air dash.

| Decision | Reason |
| --- | --- |
| Once until landing, separate from the double jump | Unlimited dashes would let a fighter stay in the air |
| Level, at the ground dash's speed and length, then a fall that keeps its direction | The same feel as on the ground |
| No attack, jump or block during it. One air attack can follow. | The ground dash works the same way |
| With no direction held it goes toward the opponent | The ground dash does too |
| The player trapped in Event Horizon cannot do it | They cannot dash on the ground either |

## Milestone 2, stage 3: presentation (25 December 2026)

The user approved stage 2 as playing well, and gave a design for stage 3 that replaces the look in the brief.

### Part 1: the character

No rules changed, so `RULES_VERSION` stays 7 and the test matches were not recorded again.

| Decision | Reason |
| --- | --- |
| A script poses a small skeleton and shades it; only the heads are placed by hand | Changing a pose is one line, and both jackets always match |
| Player 2 wears a white jacket with a black shirt | Approved, so the two can be told apart |
| Orbs are 5 pixels across and stay within 2 pixels of the body's edges | The user asked for them small and close |
| Fists and feet end within 8 pixels of the attack's reach | A test checks this. Hitboxes still come only from the move data. |
| When a round ends, anyone in the air is drawn dropping to the floor | The rules stop at that moment and would leave them hanging. Only the picture moves. |
| Whoever is attacking is drawn in front | Keeps the attack readable when they overlap |

The beam and the Restore glow are still plain stand-ins until part 2.

### Aura

Asked for by the user. Visual only, so no rules changed.

| Decision | Reason |
| --- | --- |
| Wisps climb from the outline of the picture being shown, and fade out 9 to 14 pixels from his middle | They follow every pose, but nothing trails from a fist or foot where it could look like an attack |
| Both auras are drawn before either fighter | Neither can cover a face or a pose |
| It eases toward the meter instead of jumping, and fades out when he is beaten | Sudden changes would look like a hit |
| Reduced flashes (key 4) halves it and removes the burst and the slow pulse | The setting was planned for the next part, but the aura needs it now. It is remembered between sessions in `~/Library/Application Support/FightingGame/settings.json`. |

### Part 2: powers, hit effects, sound and settings

`RULES_VERSION` is now 8 and the 100 test matches were recorded again, because Event Horizon's opening freeze is longer. The full combo search was not run.

| Decision | Reason |
| --- | --- |
| Event Horizon's opening freeze is 90 ticks, up from 30 | The user asked for it, to give the splash and the tunnel time to be seen. No other timing or rule changed. |
| A new event says when the beam fires | The picture and sound need the exact tick. The rules never read it. |
| The beam and tunnel are drawn behind both fighters, and the tunnel is darker around them | Fighters stay readable |
| Firing the beam shakes the camera but makes no shockwave | The shockwave bent the picture of whoever fired |
| On-screen text has a dark edge | The round timer vanished against the white splash |
| Reduced flashes turns the white splash and the supernova gray; reduced shake keeps a quarter of the shake | Both effects still show what is happening |
| Sounds are written by `tools/make_sounds.py`; a sound plays at most once per tick, and an interrupted power's charging sound stops | Nothing is downloaded, and two hits at once are not twice as loud |
| Stress mode (T, and every benchmark) now draws every power for both players with full auras, on top of its 2,000 particles and shockwaves | It is heavier than any real fight, so passing it covers them all |
| Benchmarks and demos run silently | They do the same sound work at zero volume |

### Part 3: stronger powers

The user found the powers too weak and asked for each to be redone. Drawing only: rules, timings and `RULES_VERSION` are unchanged.

**Event Horizon** (approved)

| Decision | Reason |
| --- | --- |
| The shader follows each ray of light as it bends around the hole | The stars and the far side of the disk then curve correctly by themselves |
| Dust and debris are 340 particles of their own; the stress fountain gives up that many | The user set a cap of 2,000 live particles in all |
| The domain timer is higher up | It crossed the middle of the black hole |

**Collapse Beam** (approved)

| Decision | Reason |
| --- | --- |
| A beam that hits ends as a small black hole on the opponent, for half a second | The user asked for it. It is only a picture. A blocked or missed beam has none. |
| The stage darkens for the beam, and the sky flashes as it fires | It stands out more, and both stay behind the fighters. Reduced flashes removes the sky flash. |
| A beam that ends the round finishes by itself | The rules stop with the round, which left the beam on screen |

The user then asked for a slightly slower charge and slightly more damage. This part does change the rules: `RULES_VERSION` is now 9 and the 100 test matches were recorded again. The full combo search was not run.

| Decision | Reason |
| --- | --- |
| Collapse Beam's windup is 50 ticks, up from 40 | More time to see it, and to jump or interrupt it |
| It deals 280 damage, up from 250 | A bigger reward for the longer risk. After a hit, the shooter still never recovers before the opponent does. |

**Restore**

| Decision | Reason |
| --- | --- |
| The ball and the beam's orbs are shaded as glowing spheres | The old shading split them into two halves, which looked too much like a well-known ball from another game |
| Motes rise behind the fighters | In front, they covered his face |

### Frame time with every effect on

The first 60-second benchmark of the packaged app missed the 12 ms limit: 3 of 3,600 frames went over, average 6.6 ms, worst 12.8 ms. The time went on many small pieces of Python work for each frame, not on the graphics card.

| Decision | Reason |
| --- | --- |
| Balls and their trails are drawn together in one call | Each was its own call, about 24 quads a frame |
| The streak and dust updates do less repeated work | They were the two dearest particle updates |

Nothing looks different: 2,973 frames, covering every power, reduced flashes and stress mode, were identical pixel for pixel before and after.

The second benchmark, with these changes, also missed: 1 of 3,599 frames went over. The average was 5.5 ms, 99% of frames took 7.4 ms or less, and the worst took 29.1 ms. In that frame, 24.5 ms went on collecting window and keyboard events from macOS, and 4.6 ms on drawing and the graphics card. What held it up is not known. No effects were cut, and the frame time check is still open.

The third benchmark ran the same build, unchanged, and passed: no frames over 12 ms in 3,600.

| Run (25 December 2026) | Average | 99% within | Worst | Over 12 ms | Result |
| --- | --- | --- | --- | --- | --- |
| 1, before the speedups | 6.6 ms | 10.5 ms | 12.8 ms | 3 of 3,600 | Missed |
| 2, with the speedups | 5.5 ms | 7.4 ms | 29.1 ms | 1 of 3,599 | Missed |
| 3, the same as run 2 | 5.5 ms | 7.4 ms | 10.0 ms | 0 of 3,600 | Passed |

The step that collects window and keyboard events caused the worst frame in both run 2 (24.5 ms) and run 3 (5.7 ms). It normally takes about 0.1 ms. The cause is not known.

## The full combo search is no longer required (25 December 2026)

| Decision | Reason |
| --- | --- |
| Milestone 2 can pass without the full combo search. It is run only if the user asks. | The user decided this is a casual game and does not need it |

What this leaves unchecked: the search last passed at `f2bc655` (strongest combo 314, ceiling 359). Since then the air dash was added and Collapse Beam went from 250 to 280 damage, so nothing has confirmed that every combo stays under half of health. The search tool stays in the project.

## Where we are and what's next (25 December 2026)

**Now:** milestone 2, stage 3 is built. Big Orb Guy has his art, aura, three powers, hit effects, sounds and comfort settings. The normal tests pass, the 100 recorded matches replay exactly, and the packaged app passed the 60-second windowed benchmark on its third run, after two misses.

**Still to do for milestone 2:**

1. The user plays the finished stage 3, including the new Restore and the sounds, and approves it.
2. The same 60-second benchmark in full screen. The milestone asks for both, and only the windowed one has been run with these effects. Ask before starting.
3. Five other people play it. Record how many say hits feel good. None recorded so far.

**Known issue:** collecting window and keyboard events is sometimes slow (24.5 ms once, 5.7 ms once). Left alone unless a stutter is noticed.

**Next:** milestone 3, a second fighter (Chop Lord) and four scripted bots. Do not start it until milestone 2 passes and the user agrees.
