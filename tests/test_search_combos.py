"""The combo search must notice bad move data. The full search is run by hand."""

import copy

import pytest
from helpers import CONFIG

from tools.search_combos import Endless, Search, Start


def test_it_finds_an_endless_combo():
    broken = copy.deepcopy(CONFIG)
    broken["fighters"][0]["moves"]["light"] |= {"push": 1, "cancels": ["light"]}
    with pytest.raises(Endless):
        Search(broken).ground_pass(Start("touching", 400, 28))


def test_it_plays_a_launch_on_into_an_air_attack():
    search = Search(CONFIG)
    search.explore([(*search.begin(Start("touching", 400, 28)), ())], limit=2_000)
    launch = max(search.launches.values(), key=lambda item: item[0])
    search.air_pass(launch, limit=2_000)
    assert "Launcher" in search.route and "Air attack" in search.route
    assert launch[0] < search.damage <= search.ceiling
