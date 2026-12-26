# 1v1 fighting game

A 2D pixel-art fighting game written in Python, for Apple silicon Macs.

## Run from source

Open the project folder in VS Code, open a terminal (**Terminal > New Terminal**) and run:

```sh
~/.local/bin/uv run python -m game.main
```

The game starts in [`game/main.py`](game/main.py).

Run the command from the project folder. Running `game/main.py` as a file, including with VS Code's **Run Python File** button, fails with `ModuleNotFoundError: No module named 'game'`.

The command needs [uv](https://docs.astral.sh/uv/) 0.14.0. To set up the project's Python and packages ahead of time:

```sh
~/.local/bin/uv sync --managed-python
```

## Controls

| Action | Player 1 | Player 2 |
| --- | --- | --- |
| Move and jump | W A S D | Arrow keys |
| Light attack | C | `,` |
| Heavy attack | V | `.` |
| Dash | B | `/` |
| Throw | G | `;` |
| Restore, half a meter, once a round | Z | K |
| Collapse Beam, half a meter | S + Z | Down + K |
| Event Horizon, a full meter | X | L |

Hold Down with Light for a low attack, or with Heavy for a launcher. Light or Heavy in the air is an air attack. Press jump again in the air for one double jump, and Dash once in the air for an air dash. Hold away from the opponent to block. Restore heals 120 health after a short charge, unless you are hit first. The power meter under the health bar fills as you deal and take damage, and carries over between rounds. The first player to win three rounds wins the match. Press 4 to reduce flashes, 5 to reduce screen shake and M to mute; all three are remembered. Press P to pause, R for a new match, F for full screen and Esc to quit.
