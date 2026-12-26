import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from helpers import CONFIG, Duel

from game import replay
from sim import columns as c

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "tests" / "replays"
PARTS = 4


def test_100_recorded_matches_replay_exactly_in_fresh_processes():
    command = [sys.executable, "-m", "tools.verify_replays", str(FOLDER), "--parts", str(PARTS)]
    running = [
        subprocess.Popen([*command, "--part", str(i)], cwd=ROOT, stdout=subprocess.PIPE, text=True)
        for i in range(PARTS)
    ]
    total = Counter()
    failures = []
    for process in running:
        output = process.communicate()[0]
        result = json.loads(output.splitlines()[-1])
        failures += result.pop("failures")
        total.update(result)
    print(dict(total))
    assert not failures
    assert total["checked"] == total["finished"] == 100
    assert total["with_blocks"] >= 5
    assert total["with_timeout"] >= 5
    assert total["with_double_fall"] >= 3
    assert total["with_domain"] >= 10
    assert total["with_double_jump"] >= 10
    assert total["with_restore"] >= 10
    assert total["with_air_dash"] >= 10
    for move in ("light", "heavy", "low", "launcher", "air", "throw", "beam"):
        assert total[f"with_{move}_hit"] >= 10, move


def short_recording():
    duel = Duel(seed=7)
    recorder = replay.Recorder(CONFIG, seed=7)
    for _ in range(150):
        duel.tick(c.IN_RIGHT)
        recorder.add((c.IN_RIGHT, 0), duel.match, duel.fighter)
    return recorder.finish(duel.match, duel.fighter)


def test_save_load_and_play(tmp_path):
    original = short_recording()
    assert [tick for tick, _ in original.checks] == [60, 120, 150]
    replay.save(original, tmp_path / "a.npz")
    replay.play(replay.load(tmp_path / "a.npz"), CONFIG)


def test_refuses_changed_rules_or_data_and_says_why():
    recording = short_recording()
    changed = json.loads(json.dumps(CONFIG))
    changed["fighters"][0]["moves"]["light"]["damage"] = 41
    with pytest.raises(replay.ReplayError, match="move data has changed"):
        replay.play(recording, changed)
    recording.rules_version += 1
    with pytest.raises(replay.ReplayError, match="rules version"):
        replay.play(recording, CONFIG)


def test_a_changed_input_is_caught():
    recording = short_recording()
    recording.inputs[10, 0] = c.IN_LEFT
    with pytest.raises(replay.ReplayError, match="by tick 60"):
        replay.play(recording, CONFIG)
