"""Expanding rings that bend the picture."""

import numpy as np

MAX_WAVES = 4
DURATION = 0.7
MAX_RADIUS = 260.0
STRENGTH = 14.0


class Shockwaves:
    def __init__(self):
        self.origin = np.zeros((MAX_WAVES, 2), dtype=np.float32)
        self.age = np.full(MAX_WAVES, DURATION, dtype=np.float32)

    def trigger(self, x: float, y: float) -> None:
        slot = int(self.age.argmax())  # a finished wave, or else the oldest
        self.origin[slot] = (x, y)
        self.age[slot] = 0.0

    def update(self, seconds: float) -> None:
        np.minimum(self.age + seconds, DURATION, out=self.age)

    @property
    def active(self) -> int:
        return int((self.age < DURATION).sum())

    def uniform(self) -> bytes:
        """x, y, radius and strength for each wave, in game pixels."""
        progress = self.age / DURATION
        data = np.empty((MAX_WAVES, 4), dtype=np.float32)
        data[:, :2] = self.origin
        data[:, 2] = MAX_RADIUS * (1 - (1 - progress) ** 2)
        data[:, 3] = STRENGTH * (1 - progress)
        return data.tobytes()
