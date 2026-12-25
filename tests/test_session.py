from helpers import CONFIG

from game import controls, replay
from game.main import Session
from sim import columns as c


def test_a_match_recorded_by_the_game_replays(tmp_path):
    session = Session(CONFIG, save_replays=False)
    demo = controls.Demo(seed=5)
    while session.match[0, c.PHASE] != c.OVER:
        session.tick(demo.next(session.fighter))
    recording = session.recorder.finish(session.match, session.fighter)
    replay.save(recording, tmp_path / "match.npz")
    replay.play(replay.load(tmp_path / "match.npz"), CONFIG)
