"""Short-lived bright specks for hits, blocks and broken powers. Placed on the stage, not the
screen, so they stay put when the camera moves."""

import numpy as np

from render.particles import FLOOR_Y

COUNT = 512
GRAVITY = 260.0  # pixels per second squared


class Sparks:
    def __init__(self, seed: int = 2):
        self.rng = np.random.default_rng(seed)
        self.position = np.zeros((COUNT, 2), dtype=np.float32)  # stage x, and up from the floor
        self.velocity = np.zeros((COUNT, 2), dtype=np.float32)
        self.life = np.zeros(COUNT, dtype=np.float32)
        self.duration = np.ones(COUNT, dtype=np.float32)
        self.size = np.ones(COUNT, dtype=np.float32)
        self.weight = np.ones(COUNT, dtype=np.float32)  # below 0 floats upward
        self.color = np.ones((COUNT, 3), dtype=np.float32)
        self.next = 0

    def burst(
        self, x, y, amount, speed, colors, seconds, angle=0.0, spread=2 * np.pi, size=2, wide=5
    ):
        """Throw specks out from one point. angle is 0 for right and rises counterclockwise.
        wide is how far from the point they can begin."""
        index = (self.next + np.arange(amount)) % COUNT  # the oldest are reused first
        self.next = (self.next + amount) % COUNT
        turn = angle + self.rng.uniform(-spread / 2, spread / 2, amount)
        out = np.stack([np.cos(turn), np.sin(turn)], axis=1)
        self.position[index] = (x, y) + out * self.rng.uniform(0, wide, (amount, 1))
        self.velocity[index] = out * self.rng.uniform(speed * 0.35, speed, (amount, 1))
        self.duration[index] = self.life[index] = self.rng.uniform(seconds * 0.5, seconds, amount)
        self.weight[index] = 1.0
        self.size[index] = self.rng.integers(1, size + 1, amount)
        palette = np.asarray(colors, dtype=np.float32)
        self.color[index] = palette[self.rng.integers(0, len(palette), amount)]

    def rise(self, x, y, amount, colors, seconds) -> None:
        """Motes that drift up from around a fighter."""
        first = self.next
        self.burst(x, y, amount, 70, colors, seconds, angle=np.pi / 2, spread=0.8, wide=30)
        self.weight[(first + np.arange(amount)) % COUNT] = -0.6

    def clear(self) -> None:
        self.life[:] = 0

    def update(self, seconds: float) -> None:
        self.life -= seconds
        self.velocity[:, 1] -= GRAVITY * self.weight * seconds
        self.velocity *= max(1.0 - 3.0 * seconds, 0.0)
        self.position += self.velocity * seconds
        np.maximum(self.position[:, 1], 0.0, out=self.position[:, 1])

    def vertices(self, camera: int, rising: bool = False) -> np.ndarray:
        """x, y, size, red, green, blue and opacity for each speck still alive.
        rising picks the drifting motes, which go behind the fighters, or all the others."""
        alive = np.flatnonzero((self.life > 0) & ((self.weight < 0) == rising))
        rows = np.empty((len(alive), 7), dtype=np.float32)
        rows[:, 0] = self.position[alive, 0] - camera
        rows[:, 1] = FLOOR_Y - 1 - self.position[alive, 1]
        rows[:, 2] = self.size[alive]
        rows[:, 3:6] = self.color[alive]
        rows[:, 6] = np.minimum(1.0, 2.0 * self.life[alive] / self.duration[alive])
        return rows
