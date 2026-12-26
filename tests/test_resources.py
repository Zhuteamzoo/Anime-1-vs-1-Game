import sys

from game import resources


def test_every_shader_loads_and_targets_opengl_33():
    shaders = resources.load_shaders()
    on_disk = {p.name for p in (resources.root() / "render" / "shaders").iterdir()}
    assert set(shaders) == on_disk
    assert all(text.startswith("#version 330 core") for text in shaders.values())


def test_packaged_app_uses_its_own_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert resources.root() == tmp_path
