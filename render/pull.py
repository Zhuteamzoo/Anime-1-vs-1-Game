"""Star dust and bits of floor that the black hole slowly draws in. Visual only."""

import numpy as np

from render.particles import FLOOR_Y

STARS, DEBRIS = 200, 140
COUNT = STARS + DEBRIS
HOLE = (240.0, 104.0)  # the same as in domain.frag
SWALLOWED = 44.0  # pixels from its middle
COLLAPSE = 16.0  # times faster while it closes
PALE, GREEN, BLUE, RED = (0.85, 0.90, 1.0), (0.35, 0.95, 0.55), (0.40, 0.62, 1.0), (1.0, 0.36, 0.42)
STAR_COLORS = np.array([PALE, PALE, GREEN, BLUE, RED], dtype=np.float32)
DEBRIS_COLORS = np.array([[0.46, 0.43, 0.62], [0.33, 0.31, 0.47], [0.62, 0.58, 0.78]], np.float32)


class Pull:
    def __init__(self, seed: int = 3):
        self.rng = np.random.default_rng(seed)
        self.position = np.zeros((COUNT, 2), dtype=np.float32)  # on screen
        self.age = np.zeros(COUNT, dtype=np.float32)  # below 0 is waiting to appear
        self.alive = np.zeros(COUNT, dtype=bool)
        self.size = np.ones(COUNT, dtype=np.float32)
        self.color = np.ones((COUNT, 3), dtype=np.float32)
        self.color[:STARS] = STAR_COLORS[self.rng.integers(0, len(STAR_COLORS), STARS)]
        self.color[STARS:] = DEBRIS_COLORS[self.rng.integers(0, len(DEBRIS_COLORS), DEBRIS)]
        self.size[:STARS] = self.rng.choice([1, 1, 1, 2], STARS)
        self.size[STARS:] = self.rng.choice([1, 2, 2, 3, 4], DEBRIS)
        self.camera = 0

    def clear(self) -> None:
        self.alive[:] = False

    def _spawn(self, index: np.ndarray) -> None:
        stars, debris = index[index < STARS], index[index >= STARS]
        turn = self.rng.uniform(0, 2 * np.pi, len(stars))
        far = self.rng.uniform(90, 290, len(stars))
        self.position[stars, 0] = HOLE[0] + far * np.cos(turn)
        self.position[stars, 1] = HOLE[1] + far * np.sin(turn) * 0.6
        self.position[debris, 0] = self.rng.uniform(-20, 500, len(debris))
        self.position[debris, 1] = self.rng.uniform(FLOOR_Y - 2, FLOOR_Y + 14, len(debris))
        self.age[index] = -self.rng.uniform(0, 1.2, len(index))
        self.alive[index] = True

    def update(self, seconds: float, camera: int, on: bool) -> None:
        """on while the domain lasts. Afterward what is left rushes in and is not replaced."""
        if on:
            self._spawn(np.flatnonzero(~self.alive))
        if not self.alive.any():
            self.camera = camera
            return
        self.position[STARS:, 0] -= camera - self.camera  # the floor moves with the stage
        self.camera = camera
        self.age += seconds
        moving = self.alive & (self.age > 0)
        away = self.position[moving] - HOLE
        far = np.maximum(np.hypot(away[:, 0], away[:, 1]), 1.0)[:, None]
        inward = -away / far
        sideways = np.stack([-inward[:, 1], inward[:, 0]], axis=1)
        speed = 16.0 + 3200.0 / far  # slow far off, quicker near the hole
        speed *= np.minimum(0.25 + self.age[moving], 1.0)[:, None]  # it takes a moment to lift
        step = (inward + sideways * np.minimum(50.0 / far, 0.8)) * speed
        step *= seconds * (1.0 if on else COLLAPSE)
        length = np.maximum(np.hypot(step[:, 0], step[:, 1]), 1e-6)[:, None]
        self.position[moving] += step * np.minimum(far / length, 1.0)  # never past the hole
        away = self.position - HOLE
        self.alive &= np.hypot(away[:, 0], away[:, 1]) > (SWALLOWED if on else 12.0)

    def vertices(self) -> np.ndarray:
        """x, y, size, red, green, blue and opacity for each one showing."""
        shown = np.flatnonzero(self.alive & (self.age > 0))
        away = self.position[shown] - HOLE
        near = np.clip((np.hypot(away[:, 0], away[:, 1]) - SWALLOWED) / 50.0, 0.25, 1.0)
        rows = np.empty((len(shown), 7), dtype=np.float32)
        rows[:, :2] = self.position[shown]
        rows[:, 2] = np.maximum(np.round(self.size[shown] * (0.4 + 0.6 * near)), 1.0)
        rows[:, 3:6] = self.color[shown]
        rows[:, 6] = np.minimum(self.age[shown] * 2.0, 1.0) * near
        return rows
