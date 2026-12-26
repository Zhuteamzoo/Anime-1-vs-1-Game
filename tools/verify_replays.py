"""Play recorded matches back and compare every checksum.

Run with: uv run python -m tools.verify_replays tests/replays
"""

import argparse
import json
from pathlib import Path

from game import replay
from game.data_files import load_config
from sim import columns as c
from sim.tables import MOVE_NUMBERS


def verify(paths: list[Path]) -> dict:
    config = load_config()
    result = {"checked": 0, "failures": [], "ticks": 0, "checksums": 0}
    result |= {
        "finished": 0,
        "with_blocks": 0,
        "with_timeout": 0,
        "with_double_fall": 0,
        "with_domain": 0,
        "with_double_jump": 0,
        "with_restore": 0,
        "with_air_dash": 0,
    }
    hit_names = {
        number: f"with_{name}_hit"
        for name, number in MOVE_NUMBERS.items()
        if number < c.RESTORE or number == c.BEAM
    }
    result |= dict.fromkeys(hit_names.values(), 0)
    restore_startup = config["fighters"][0]["moves"]["restore"]["startup"]
    for path in paths:
        seen = set()

        def watch(match, fighter, seen=seen):
            if (
                (fighter[0, :, c.STATE] == c.BLOCK_STUN) & (fighter[0, :, c.STATE_TICK] == 0)
            ).any():
                seen.add("with_blocks")
            if fighter[0, :, c.AIR_JUMPS].any():
                seen.add("with_double_jump")
            if fighter[0, :, c.AIR_DASHES].any():
                seen.add("with_air_dash")
            for f in fighter[0]:
                if f[c.MOVE] == c.RESTORE and f[c.STATE_TICK] == restore_startup:
                    seen.add("with_restore")
                if f[c.CONTACT] == c.TOUCHED_HIT and f[c.MOVE] != c.NO_MOVE:
                    seen.add(hit_names[int(f[c.MOVE])])
            if match[0, c.DOMAIN_OWNER] != c.NOBODY:
                seen.add("with_domain")
            if match[0, c.PHASE] != c.FIGHT:
                if match[0, c.TIMER] == 0:
                    seen.add("with_timeout")
                if (fighter[0, :, c.HEALTH] == 0).all():
                    seen.add("with_double_fall")
                if match[0, c.PHASE] == c.OVER:
                    seen.add("finished")

        try:
            recording = replay.load(path)
            replay.play(recording, config, watch)
        except replay.ReplayError as error:
            result["failures"].append(f"{path.name}: {error}")
            continue
        result["checked"] += 1
        result["ticks"] += len(recording.inputs)
        result["checksums"] += len(recording.checks)
        for name in seen:
            result[name] += 1
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--parts", type=int, default=1)
    args = parser.parse_args()
    outcome = verify(sorted(args.folder.glob("*.npz"))[args.part :: args.parts])
    print(json.dumps(outcome))
    raise SystemExit(1 if outcome["failures"] else 0)
