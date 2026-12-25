"""Read the move data. Its fingerprint is stored in every replay."""

import hashlib
import json

from game import resources


def load_config() -> dict:
    return json.loads((resources.root() / "data" / "combat.json").read_text(encoding="utf-8"))


def fingerprint(config: dict) -> str:
    """Changes when any value changes, but not when the file is only re-spaced."""
    text = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()
