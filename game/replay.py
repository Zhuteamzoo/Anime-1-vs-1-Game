"""Record matches and check that they play back exactly."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from game.data_files import fingerprint
from sim import columns as c
from sim.state import new_events, new_state
from sim.step import step
from sim.tables import build

CHECK_EVERY = 60


class ReplayError(Exception):
    pass


def checksum(match: np.ndarray, fighter: np.ndarray) -> str:
    """Fingerprint of the full state."""
    data = match.astype("<i8").tobytes() + fighter.astype("<i8").tobytes()
    return hashlib.sha256(data).hexdigest()


@dataclass
class Replay:
    rules_version: int
    data_fingerprint: str
    seed: int
    inputs: np.ndarray  # [ticks, 2]
    checks: list[tuple[int, str]]  # (ticks played, checksum)


class Recorder:
    def __init__(self, config: dict, seed: int):
        self.data_fingerprint = fingerprint(config)
        self.seed = seed
        self.inputs: list[tuple[int, int]] = []
        self.checks: list[tuple[int, str]] = []

    def add(self, buttons, match: np.ndarray, fighter: np.ndarray) -> None:
        """Call once after every tick, with the input that tick used."""
        self.inputs.append((int(buttons[0]), int(buttons[1])))
        if len(self.inputs) % CHECK_EVERY == 0:
            self.checks.append((len(self.inputs), checksum(match, fighter)))

    def finish(self, match: np.ndarray, fighter: np.ndarray) -> Replay:
        checks = list(self.checks)
        if not checks or checks[-1][0] != len(self.inputs):
            checks.append((len(self.inputs), checksum(match, fighter)))
        inputs = np.array(self.inputs, dtype=np.uint16).reshape(-1, 2)
        return Replay(c.RULES_VERSION, self.data_fingerprint, self.seed, inputs, checks)


def save(replay: Replay, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        rules_version=replay.rules_version,
        data_fingerprint=replay.data_fingerprint,
        seed=replay.seed,
        inputs=replay.inputs,
        check_ticks=np.array([tick for tick, _ in replay.checks], dtype=np.int64),
        checksums=np.array([value for _, value in replay.checks]),
    )


def load(path: Path) -> Replay:
    with np.load(path, allow_pickle=False) as data:
        checks = list(zip(data["check_ticks"].tolist(), data["checksums"].tolist(), strict=True))
        return Replay(
            int(data["rules_version"]),
            str(data["data_fingerprint"]),
            int(data["seed"]),
            data["inputs"],
            checks,
        )


def refuse_if_changed(replay: Replay, config: dict) -> None:
    if replay.rules_version != c.RULES_VERSION:
        raise ReplayError(
            f"Cannot play this replay: it was recorded with rules version "
            f"{replay.rules_version}, and this game uses version {c.RULES_VERSION}."
        )
    if replay.data_fingerprint != fingerprint(config):
        raise ReplayError(
            "Cannot play this replay: the move data has changed since it was recorded."
        )


def play(replay: Replay, config: dict, on_tick=None) -> None:
    """Run the replay, raising ReplayError at the first checkpoint that differs."""
    refuse_if_changed(replay, config)
    if not replay.checks or replay.checks[-1][0] != len(replay.inputs):
        raise ReplayError("Cannot play this replay: its final checksum is missing.")
    rules, moves = build(config)
    match, fighter = new_state(rules, [replay.seed])
    events = new_events(1)
    expected = dict(replay.checks)
    inputs = replay.inputs.astype(np.int64)
    for tick in range(len(inputs)):
        step(match, fighter, events, inputs[tick : tick + 1], rules, moves)
        if on_tick:
            on_tick(match, fighter)
        if tick + 1 in expected and checksum(match, fighter) != expected[tick + 1]:
            raise ReplayError(f"State differs from the recording by tick {tick + 1}.")
