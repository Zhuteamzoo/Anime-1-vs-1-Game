"""Record the 100 test matches. Run again only after a deliberate rules or data change.

Run with: uv run python -m tools.record_replays
"""

from multiprocessing import Pool
from pathlib import Path

import numpy as np

from game import replay
from game.data_files import load_config
from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step
from sim.tables import build

FOLDER = Path(__file__).resolve().parent.parent / "tests" / "replays"
KINDS = ["random"] * 70 + ["brawl"] * 10 + ["turtle"] * 10 + ["mirror"] * 6 + ["timeout"] * 4
ATTACKS = [
    c.IN_LIGHT,
    c.IN_HEAVY,
    c.IN_DOWN | c.IN_LIGHT,
    c.IN_DOWN | c.IN_HEAVY,
    c.IN_THROW,
]
JUMPS = [c.IN_UP, c.IN_UP | c.IN_LEFT, c.IN_UP | c.IN_RIGHT]
POWERS = [c.IN_SPECIAL, c.IN_DOWN | c.IN_SPECIAL, c.IN_SUPER]
BUTTONS = c.IN_LIGHT | c.IN_HEAVY | c.IN_THROW | c.IN_SPECIAL | c.IN_SUPER
ANYTHING = [0, c.IN_LEFT, c.IN_RIGHT, c.IN_DOWN, c.IN_DASH, *JUMPS, *ATTACKS, *POWERS]


class Player:
    def __init__(self, kind: str, number: int, rng: np.random.Generator):
        self.kind, self.number, self.rng = kind, number, rng
        self.buttons, self.left = 0, 0

    def choose(self, fighter: np.ndarray) -> int:
        if self.left == 0:
            self.left = int(self.rng.integers(1, 16))
            self.buttons = self._decide(fighter)
        self.left -= 1
        return self.buttons

    def _decide(self, fighter: np.ndarray) -> int:
        me, other = fighter[self.number], fighter[1 - self.number]
        side = me[c.SIDE]
        toward, away = (c.IN_RIGHT, c.IN_LEFT) if side < 0 else (c.IN_LEFT, c.IN_RIGHT)
        if me[c.STATE] == c.JUMP and self.rng.random() < 0.5:
            return c.IN_LIGHT
        if me[c.STATE] == c.JUMP and self.rng.random() < 0.5:
            # A double jump, unless up was already held, or a dash.
            return [*JUMPS, c.IN_DASH, c.IN_DASH | away][self.rng.integers(5)]
        if me[c.CONTACT] == c.TOUCHED_HIT and self.rng.random() < 0.6:  # try a cancel
            return ATTACKS[self.rng.integers(len(ATTACKS))] | c.IN_UP
        near = abs(me[c.X] - other[c.X]) < 60 * c.UNITS_PER_PIXEL
        roll = self.rng.random()
        attack = ATTACKS[self.rng.integers(len(ATTACKS))]
        if self.kind == "random":
            return ANYTHING[self.rng.integers(len(ANYTHING))] if roll < 0.8 else toward
        if self.kind == "turtle" and self.number == 1:
            return away | (c.IN_DOWN if roll < 0.5 else 0) if roll < 0.9 else attack
        if self.kind == "timeout":  # one early poke, then stand still until time runs out
            if self.number == 1:
                return 0
            return 0 if other[c.HEALTH] < 1000 else (attack if near else toward)
        # brawl, turtle's attacker and mirror
        self.left = min(self.left, 8)
        if not near:
            if roll < 0.7:
                return toward
            return POWERS[self.rng.integers(3)] if roll < 0.85 else toward | c.IN_DASH
        if roll < 0.7:
            return attack
        return away if roll < 0.8 else (toward | c.IN_UP if roll < 0.9 else 0)


def mirrored(buttons: int) -> int:
    left, right = buttons & c.IN_LEFT, buttons & c.IN_RIGHT
    return (buttons & ~(c.IN_LEFT | c.IN_RIGHT)) | (left << 1) | (right >> 1)


def record(number: int) -> int:
    kind = KINDS[number]
    config = load_config()
    rules, moves = build(config)
    match, fighter = new_state(rules, [number])
    rng = np.random.default_rng(1000 + number)
    players = [Player(kind, 0, rng), Player(kind, 1, rng)]
    events = new_events(1)
    recorder = replay.Recorder(config, number)
    previous = 0
    while match[0, c.PHASE] != c.OVER:
        one = players[0].choose(fighter[0])
        # Let go for a tick now and then, or a held attack would never repeat.
        if one == previous and one & BUTTONS:
            one = 0
        previous = one
        two = mirrored(one) if kind == "mirror" else players[1].choose(fighter[0])
        inputs = np.array([[one, two]], dtype=np.int64)
        step(match, fighter, events, inputs, rules, moves)
        recorder.add(inputs[0], match, fighter)
    replay.save(recorder.finish(match, fighter), FOLDER / f"{number:03d}_{kind}.npz")
    return len(recorder.inputs)


if __name__ == "__main__":
    for old in FOLDER.glob("*.npz"):
        old.unlink()
    with Pool(4) as pool:
        ticks = pool.map(record, range(len(KINDS)))
    print(f"recorded {len(ticks)} matches, {sum(ticks)} ticks")
