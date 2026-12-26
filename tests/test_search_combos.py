"""The combo search must notice bad move data. The full search is run by hand."""

import copy

import pytest
from helpers import CONFIG

from tools.search_combos import Endless, Search, Start


def altered(**changes):
    """The shipped data with some of one move's values replaced."""
    config = copy.deepcopy(CONFIG)
    for move, values in changes.items():
        config["fighters"][0]["moves"][move] |= values
    return config


def small():
    """Few enough routes to search completely in a moment."""
    config = altered(light={"cancels": ["heavy"]}, low={"cancels": []}, heavy={"cancels": ["pull"]})
    config["fighters"][0]["moves"]["air"]["hit_stun"] = 6
    return config


def test_it_finds_an_endless_combo():
    broken = altered(light={"push": 0, "cancels": ["light"]})
    with pytest.raises(Endless):
        Search(broken).ground_pass([Start("touching", 400, 28)])


def test_a_pull_that_never_weakens_is_endless():
    """The loop the 20-tick second Pull exists to prevent."""
    broken = altered(pull={"repeat_hit_stun": 36})
    with pytest.raises(Endless):
        Search(broken).ground_pass([Start("touching", 400, 28)])


def test_it_finds_a_second_pull_and_plays_a_launch_on():
    search = Search(small())
    search.ground_pass([Start("near", 400, 40)])
    assert search.second_pull[1].count("Pull") == 2
    assert 0 < search.second_pull[0] <= search.damage <= search.ceiling
    launch = max(search.launches.values(), key=lambda item: item[0])
    in_air = Search(small())
    in_air.air_pass(launch, limit=2_000)
    assert "Launcher" in in_air.route and "Air attack" in in_air.route
    assert launch[0] < in_air.damage <= search.ceiling


def test_leaving_out_hopeless_routes_changes_nothing(monkeypatch):
    quick, full = Search(small()), Search(small())
    monkeypatch.setattr(full, "too_late", lambda fighter: False)
    monkeypatch.setattr(full, "useful", lambda fighter, options: options)
    group = [Start("open", 400, 40), Start("at the wall", 906, 40)]
    quick.ground_pass(group)
    full.ground_pass(group)
    assert len(quick.edges) < len(full.edges)
    assert quick.damage == full.damage
    assert quick.second_pull[0] == full.second_pull[0]
    assert quick.ceiling == full.ceiling


def test_ignoring_far_walls_changes_nothing(monkeypatch):
    for x in (14, 400, 906):  # attacker at the wall, open, opponent at the wall
        quick, full = Search(small()), Search(small())
        far = 10_000 * 256
        monkeypatch.setattr(full, "walls_that_matter", lambda a, b, far=far: (far, far))
        for search in (quick, full):
            search.ground_pass([Start("start", x, 40)])
        assert len(quick.edges) <= len(full.edges)
        assert (quick.damage, quick.ceiling) == (full.damage, full.ceiling)
        assert quick.second_pull[0] == full.second_pull[0]
