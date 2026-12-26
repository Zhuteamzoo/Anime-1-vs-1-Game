"""The aura follows the meter, and settings are remembered."""

import pytest
from helpers import CONFIG

from game import settings
from render.aura import BURST_SECONDS, Aura


def settled(meter, beaten=False, seconds=3.0):
    aura = Aura()
    for _ in range(int(seconds * 60)):
        aura.update(meter, beaten, 1 / 60)
    return aura


@pytest.mark.parametrize("calm", [False, True])
def test_it_grows_with_the_meter_and_steps_up_when_full(calm):
    looks = [settled(meter).look(calm) for meter in (0.0, 0.25, 0.5, 0.75, 0.99, 1.0)]
    alphas, rises = zip(*looks, strict=True)
    assert list(alphas) == sorted(alphas) and list(rises) == sorted(rises)
    assert 0 < alphas[0] < 0.35
    assert alphas[-1] - alphas[-2] > alphas[-2] - alphas[-3]


def test_filling_up_bursts_once_then_glows_steadily():
    aura = settled(0.9)
    alphas = []
    for _ in range(240):
        aura.update(1.0, False, 1 / 60)
        alphas.append(aura.look(False)[0])
    burst = int(BURST_SECONDS * 60)
    assert max(alphas[:burst]) > max(alphas[burst:]) + 0.05
    assert max(alphas[burst:]) - min(alphas[burst:]) < 0.1
    assert min(alphas[burst:]) > settled(0.99).look(False)[0]
    aura.update(0.5, False, 1 / 60)
    assert aura.burst == 0


def test_reduced_flashes_is_much_calmer_with_no_burst_or_pulse():
    aura = settled(0.99)
    seen = []
    for _ in range(120):
        aura.update(1.0, False, 1 / 60)
        assert aura.look(True)[0] < aura.look(False)[0] * 0.6
        seen.append(aura.look(True)[0])
    assert max(seen) - min(seen) < 1e-3


def test_it_fades_out_when_beaten():
    assert settled(1.0, beaten=True).look(False)[0] < 0.01


def test_wisps_never_climb_past_the_picture():
    aura = settled(0.99)
    highest = 0.0
    for _ in range(120):
        aura.update(1.0, False, 1 / 60)
        highest = max(highest, aura.look(False)[1])
    assert highest <= 34  # the shader looks no further
    assert highest + CONFIG["body"]["stand_height"] + 3 <= 96


def test_settings_are_remembered_and_a_damaged_file_is_ignored(tmp_path):
    path = tmp_path / "new" / "settings.json"
    assert settings.load(path) == settings.DEFAULTS
    chosen = settings.DEFAULTS | {"reduce_flashes": True, "mute": True}
    settings.save(chosen, path)
    assert settings.load(path) == chosen
    for bad in ("{", "[]", '{"reduce_flashes": "yes"}'):
        path.write_text(bad)
        assert settings.load(path) == settings.DEFAULTS
    settings.save({"reduce_flashes": True}, tmp_path)  # a folder: reported, not raised
