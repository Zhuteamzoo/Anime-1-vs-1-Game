import pytest

from game.loop import NS_PER_SECOND, FixedClock


@pytest.mark.parametrize("fps", [24, 30, 60, 75, 144])
def test_sixty_ticks_per_second_at_any_frame_rate(fps):
    clock = FixedClock()
    # Whole-nanosecond frame lengths that add up to exactly ten seconds.
    edges = [i * NS_PER_SECOND // fps for i in range(fps * 10 + 1)]
    ticks = sum(clock.advance(b - a) for a, b in zip(edges, edges[1:], strict=False))
    assert ticks == 600
    assert clock.fraction == 0


def test_long_stall_does_not_cause_a_burst():
    clock = FixedClock(max_ticks_per_frame=5)
    assert clock.advance(3 * NS_PER_SECOND) == 5
    assert clock.advance(0) == 0


def test_fraction_is_between_ticks():
    clock = FixedClock()
    assert clock.advance(NS_PER_SECOND // 120) == 0
    assert clock.fraction == pytest.approx(0.5)
