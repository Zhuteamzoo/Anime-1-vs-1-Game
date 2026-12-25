"""Fixed 60-tick clock, independent of how often frames are drawn."""

from sim.columns import TICKS_PER_SECOND

NS_PER_SECOND = 1_000_000_000


class FixedClock:
    """Turns elapsed time into whole ticks. Integer arithmetic, so it never drifts."""

    def __init__(self, max_ticks_per_frame: int = 5):
        self.max_ticks = max_ticks_per_frame
        self._stored = 0  # elapsed nanoseconds times TICKS_PER_SECOND

    def advance(self, elapsed_ns: int) -> int:
        """Return how many ticks are due. After a long stall the excess is dropped."""
        self._stored += elapsed_ns * TICKS_PER_SECOND
        due, self._stored = divmod(self._stored, NS_PER_SECOND)
        return min(due, self.max_ticks)

    @property
    def fraction(self) -> float:
        """How far drawing is between the last tick and the next one, from 0 to 1."""
        return self._stored / NS_PER_SECOND
