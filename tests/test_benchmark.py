from game.benchmark import Benchmark


def run(slow_part=None):
    benchmark = Benchmark(1)
    done = False
    while not done:
        parts = [1_000_000] * 4  # 4 ms of work in total
        if slow_part is not None and len(benchmark.rows) == 10:
            parts[slow_part] = 20_000_000
        done = benchmark.add(20_000_000, tuple(parts), 1)
    return benchmark.report()


def test_steady_run_passes():
    report = run()
    assert report["passed"]
    assert report["work_ms"] == {"average": 4.0, "p99": 4.0, "worst": 4.0}


def test_one_slow_frame_fails_whichever_part_is_slow():
    for part in range(4):
        report = run(part)
        assert not report["passed"]
        assert report["frames_over_limit"] == 1
        assert report["worst_frame"]["index"] == 10


def test_interruptions_count_only_after_warmup():
    benchmark = Benchmark(1)
    benchmark.note_focus_change()
    while benchmark.elapsed < 0:
        benchmark.add(20_000_000, (1, 1, 1, 1), 1)
    benchmark.note_focus_change()
    benchmark.note_mouse_move()
    while not benchmark.add(20_000_000, (1, 1, 1, 1), 1):
        pass
    report = benchmark.report()
    assert (report["focus_changes"], report["mouse_moves"]) == (1, 1)
