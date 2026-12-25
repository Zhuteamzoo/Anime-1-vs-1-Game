"""2,000 particles moved with NumPy. Visual only, so decimals are fine here."""

import numpy as np

COUNT = 2000
FLOOR_Y = 232.0
GRAVITY = 150.0
COLORS = np.array(
    [[1.0, 0.85, 0.35], [1.0, 0.5, 0.15], [0.35, 0.85, 1.0], [0.75, 0.45, 1.0]], dtype=np.float32
)


class Particles:
    def __init__(self, count: int = COUNT, seed: int = 1):
        self.count = count
        self.rng = np.random.default_rng(seed)
        self.position = np.zeros((count, 2), dtype=np.float32)
        self.velocity = np.zeros((count, 2), dtype=np.float32)
        self.life = np.zeros(count, dtype=np.float32)
        self.duration = np.ones(count, dtype=np.float32)
        # One row per particle for the graphics card: x, y, size, red, green, blue, brightness
        self.vertices = np.zeros((count, 7), dtype=np.float32)
        self.vertices[:, 2] = self.rng.choice([1, 1, 2, 2, 3], count)
        self.vertices[:, 3:6] = COLORS[self.rng.integers(0, len(COLORS), count)]
        self._spawn(np.arange(count))
        self.life *= self.rng.random(count, dtype=np.float32)

    def _spawn(self, index: np.ndarray) -> None:
        n = len(index)
        self.position[index, 0] = self.rng.uniform(0, 480, n)
        self.position[index, 1] = self.rng.uniform(FLOOR_Y - 20, FLOOR_Y, n)
        self.velocity[index, 0] = self.rng.uniform(-35, 35, n)
        self.velocity[index, 1] = self.rng.uniform(-240, -60, n)
        self.duration[index] = self.life[index] = self.rng.uniform(0.8, 2.4, n)

    def burst(self, x: float, y: float, amount: int = 500) -> None:
        """Throw some of the existing particles outward from one point."""
        index = self.rng.choice(self.count, amount, replace=False)
        angle = self.rng.uniform(0, 2 * np.pi, amount)
        speed = self.rng.uniform(60, 300, amount)
        outward = np.stack([np.cos(angle), np.sin(angle)], axis=1)
        # Start in a ring so the burst does not hide the fighter.
        self.position[index] = (x, y) + outward * self.rng.uniform(32, 60, (amount, 1))
        self.velocity[index] = outward * speed[:, None]
        self.duration[index] = self.life[index] = self.rng.uniform(0.4, 1.2, amount)

    def update(self, seconds: float) -> None:
        self.life -= seconds
        dead = np.flatnonzero(self.life <= 0)
        if len(dead):
            self._spawn(dead)
        self.velocity[:, 1] += GRAVITY * seconds
        self.position += self.velocity * seconds
        below = self.position[:, 1] > FLOOR_Y
        self.velocity[below, 1] *= -0.5
        self.position[below, 1] = FLOOR_Y
        self.vertices[:, :2] = self.position
        self.vertices[:, 6] = np.minimum(1.0, 1.6 * self.life / self.duration)
