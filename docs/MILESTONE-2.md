# Milestone 2: combat feel

Read CLAUDE.md, docs/PLAN.md and docs/DECISIONS.md before doing anything else.

The goal is Big Orb Guy with all nine moves, playing well enough that hits feel good. Both players use Big Orb Guy, in different colors. Chop Lord, bots and training come later.

## How to work

Show me a short plan first: new state columns, the order of steps inside a tick, files, and any value below that looks wrong. Wait for my approval.

Then work in three stages. After each one, run the checks, commit, tell me what to try, and **stop until I say it plays well**.

1. **Rules, still with boxes:** hitstop, input buffer, cancels, combo scaling, Launcher, Air attack, Throw, knockdown and the power meter.
2. **Powers, still with boxes:** Restore, Collapse Beam and Event Horizon.
3. **Presentation:** placeholder character, effects and sound.

## Controls

| Input | Move |
| --- | --- |
| Light / Down + Light | Light / Low, as now |
| Heavy / Down + Heavy | Heavy / Launcher (replaces the milestone 1 choice) |
| Light or Heavy in the air | Air attack, once until landing, even after a double jump |
| A new press of jump in the air | Double jump, once until landing |
| Throw | Throw |
| Special / Down + Special | Restore / Collapse Beam |
| Super | Event Horizon |

If several are pressed together, the order is Super, Special, Throw, Heavy, Light, Dash.

## Starting values

Timings are in ticks and distances in pixels. The plan already sets damage and timing for the six shared moves. Keep every number in the data folder and record the new ones in docs/DECISIONS.md.

| Move | Reach | Height above feet | Hit stun | Block stun | Push |
| --- | --- | --- | --- | --- | --- |
| Launcher | 26 | 20 to 70 | Until landing | 14 | 8 |
| Air attack | 24 | -8 to 24 | 18 | 12 | 12 |
| Throw | 20 | Standing or crouching opponents | Knockdown | Cannot be blocked | 60 |
| Collapse Beam | 440 | 16 to 44 | 30 | 24 | 40 |

| Power | Startup | Active | Recovery | Damage | Meter cost |
| --- | --- | --- | --- | --- | --- |
| Restore | 45 | None | 15 | None, heals 120 | 50 |
| Collapse Beam | 50 | 12 | 30 | 280, one hit | 50 |
| Event Horizon | 30 | 1 | 10 | 0 | 100 |

## Rules

- **Hitstop:** 6 ticks for Light, Low, Air attack and Throw; 10 for Heavy and Launcher; 16 for Collapse Beam. Blocked hits use half. The whole fight freezes, including the round timer, but button presses are still remembered.
- **Input buffer:** remember the latest attack or dash press for 6 ticks, with the direction held at that moment. Use it once, then clear it. A dash pressed during a dash is remembered until that dash ends.
- **Cancels:** only on a hit, never on a block. List each one in the move data.
  - Light into Low, Heavy, Launcher, Collapse Beam or Event Horizon
  - Low into Heavy, Launcher, Collapse Beam or Event Horizon
  - Heavy into Launcher, Collapse Beam or Event Horizon
  - Launcher into a jump
  - Nothing cancels into Restore
- **Combos:** a combo lasts while the opponent cannot act. Each extra hit does 10% less damage, down to 30%.
- **Air hits:** Launcher sends the opponent up at 6 pixels per tick. Any hit on an airborne fighter pops them up at 3 and leads to a knockdown. After three air hits in one combo, they cannot be hit again until they stand up.
- **Knockdown:** 30 ticks down and 12 getting up. They cannot be hit during either.
- **Double jump:** one extra jump in the air, on a new press. It sets upward speed to 6 and goes toward the held direction, or straight up. It comes back on landing. It cannot be used while stunned, knocked down or during an air attack.
- **Dash:** a new dash can start as soon as the last one ends. A dash cannot be interrupted by your own attack or block.
- **Air dash:** Dash also works while jumping or double jumping, once until landing. It stays level at the ground dash's speed and length, then falls. The trapped player in Event Horizon cannot do it.
- **Air attack:** must be blocked standing. It ends on landing, followed by 4 ticks of landing recovery.
- **Throw:** misses anyone who is airborne, stunned or knocked down. If both throws connect on the same tick, the fighters push apart with no damage.
- **Power meter:** starts at 0 and carries over between rounds. Gain 1 per 4 damage dealt and 1 per 5 damage taken. Moves that cost meter give their user none. Store it finely enough that small hits are not rounded away. It is spent when the windup starts, so an interrupted power is lost.
- **Restore:** a 45-tick windup on the ground, standing still, while a big red ball sinks into him. Any hit stops it and the meter is lost. It then restores 120 health, never above full, and has 15 ticks of recovery. Once per round for each player, and an interrupted Restore counts as used.
- **Collapse Beam:** can be blocked or jumped. Any hit during the windup stops it.
- **Event Horizon:** starts with a 90-tick freeze, and any hit during its windup stops it. For 180 ticks the opponent can move, jump, double jump and block, but cannot start an attack, power, throw or dash. An attack already under way finishes. The user gains no meter while it is active.
- **One domain at a time:** Super does nothing while a domain is active. If both would start on the same tick, they cancel out and both meters are spent. A domain ends with the round.

## Architecture

- Give each fighter a type number, and store moves per type, so Chop Lord can be added as data in milestone 3. The simulation never sees names.
- Put Big Orb Guy's name, colors, sprites and sounds in a separate skin folder.
- Have the simulation write a small whole-number record of what happened each tick, such as a hit, block, launch or domain start. Effects and sound read it. If several ticks run in one frame, none may be lost.
- Raise RULES_VERSION. Old replays should be refused with a clear message. Record the 100 test matches again as a deliberate change, using the new moves.
- Everything in CLAUDE.md still applies: whole numbers, no classes or dictionaries inside a tick, and both fighters judged from the same moment.

## Presentation (stage 3)

- **Look:** an original character with deep crimson hair, gold eyes and an open black jacket (white for player 2). Three small green, blue and red orbs always circle close to him, too small to look like attacks. He moves as if nothing is worth hurrying for. Do not copy or resemble any existing game or anime character.
- **Aura:** thin wisps of crimson energy with small green, blue and red flecks, always behind both fighters. Faint at an empty meter and stronger as it fills, with a short burst and a steady brighter glow when full. Reduced flashes halves it and removes the burst.
- **Poses:** draw simple pixel-art placeholders with a script. Every state and every move's startup, active and recovery needs a clearly different pose. Pictures never decide hitboxes.
- **Hit effects:** hit sparks, block sparks, a 2-tick white flash and camera shake on heavy hits, drawn over everything else. Fighters get a thin outline during the beam and Event Horizon, orange for player 1 and blue for player 2.
- **Restore:** a big glowing red ball appears above his head and sinks slowly, with red particles swirling round it. It merges into him on tick 45 with a pulse ring, his health bar fills over 15 ticks, and motes rise from him.
- **Collapse Beam:** green, blue and red orbs grow and spiral together while light streams into them. After a brief hush, a black-and-white supernova fires a beam with a white core, a black edge, colored strands, rings and sparks. If it hits, its light closes on the opponent as a small black hole, which does no extra damage.
- **Event Horizon:** the stage darkens and a white paint splash fills the first 30 frozen ticks. Over the next 60 it tears open onto a tunnel of thin light streaks, which ends at a large black hole with a bright rim, a tilted turning disk of green, blue and red, and stars bent around it. It stays behind the fighters, slowly drawing in dust and bits of floor, and ends with a collapse and a shockwave. The stage and walls do not change.
- **Interrupted powers** break apart at once.
- **Screen:** power meters, a combo counter, and a clear sign for who controls the domain and how long is left.
- **Sound:** simple sounds generated by a script for hits, blocks, throws, powers and round starts. Use no downloaded audio. Add a mute key.
- **Comfort:** one setting that reduces flashes and one that reduces shake. Remember both between sessions.

## Done when

- All nine moves work for both players, and I have approved each stage.
- Tests cover: every cancel that is allowed and one that is not, buffer length, hitstop, scaling, the air-hit limit, throws, knockdown safety, meter gain and spending, an interrupted power, and both domains starting together.
- An automated search of cancel routes, in the open and at the wall, finds no combo over 500 damage and no endless combo. Show me the strongest one found.
- The mirror, side-by-side and folder-rule tests still pass, and 100 newly recorded matches replay exactly in a fresh process.
- One simulation tick for one match still averages under 2 ms without Numba.
- With every effect running, the packaged app stays under 12 ms per frame for 60 seconds, windowed and full screen. Ask me before starting so I can leave the Mac alone. This also closes milestone 1's open benchmark. If a frame misses, report the cause and do not call it a pass.
- The packaged app opens, plays sound and saves a replay.
- I have had other people play it. The plan asks for five who say hits feel good. Remind me, and record how many did.

If a value plays badly, suggest a change with its trade-off and record it in docs/DECISIONS.md. Never claim a check passed unless you ran it. When everything passes, commit, push to my existing GitHub repository, and stop. Do not start milestone 3.
