from helpers import CONFIG

from game import controls, main, replay
from sim import columns as c


def test_a_match_recorded_by_the_game_replays(tmp_path):
    session = main.Session(CONFIG, save_replays=False)
    demo = controls.Demo(seed=5)
    while session.match[0, c.PHASE] != c.OVER:
        session.tick(demo.next(session.fighter))
    recording = session.recorder.finish(session.match, session.fighter)
    replay.save(recording, tmp_path / "match.npz")
    replay.play(replay.load(tmp_path / "match.npz"), CONFIG)


def finish_quickly(session):
    while session.match[0, c.PHASE] != c.OVER:
        session.match[0, c.TIMER] = 1
        session.tick([0, 0])


def test_a_finished_match_writes_a_replay_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "replay_folder", lambda: tmp_path / "new" / "replays")
    session = main.Session(CONFIG, save_replays=True)
    finish_quickly(session)
    (saved,) = (tmp_path / "new" / "replays").glob("*.npz")
    assert session.replay_note == f"Replay saved: {saved.name}"


def test_a_failed_save_is_reported_without_crashing(tmp_path, monkeypatch):
    (tmp_path / "blocked").write_text("a file where the folder should be")
    monkeypatch.setattr(main, "replay_folder", lambda: tmp_path / "blocked" / "replays")
    session = main.Session(CONFIG, save_replays=True)
    finish_quickly(session)
    assert session.replay_note.startswith("Replay NOT saved")
