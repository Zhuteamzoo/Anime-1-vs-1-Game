import copy

import pytest
from helpers import CONFIG
from pydantic import ValidationError

from game.data_files import fingerprint
from tools.check_data import check


def test_shipped_data_is_valid():
    check(CONFIG)


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [("body", "width", -1), ("match", "health", "lots"), ("movement", "walk_back", 1.001)],
)
def test_bad_data_is_rejected(section, key, value):
    bad = copy.deepcopy(CONFIG)
    bad[section][key] = value
    with pytest.raises((ValidationError, ValueError)):
        check(bad)


def test_fingerprint_changes_with_any_value():
    changed = copy.deepcopy(CONFIG)
    changed["fighters"][0]["moves"]["light"]["damage"] += 1
    assert fingerprint(changed) != fingerprint(CONFIG)
