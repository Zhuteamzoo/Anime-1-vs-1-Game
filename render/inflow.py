"""Streaks of light drawn into a point: the merging orbs, whoever the beam closes on, or the
red ball of a Restore.

Each one is kept as a distance and an angle from its goal, so it follows a goal that moves."""

import numpy as np

COUNT = 120
TRAIL = 3  # specks drawn for each streak
GOALS = 6  # for each player: the charging orbs, the collapse, and then the red ball
BALLS = 4  # the first of the red balls
PALE, GREEN, BLUE, RED = (0.95, 0.97, 1.0), (0.35, 1.0, 0.55), (0.40, 0.66, 1.0), (1.0, 0.38, 0.42)
REDS = np.array([(1.0, 0.30, 0.32), (1.0, 0.16, 0.22), (1.0, 0.66, 0.60)], dtype=np.float32)
COLORS = np.array([PALE, PALE, GREEN, BLUE, RED], dtype=np.float32)


class Inflow:
    def __init__(self, seed: int = 4):
        self.rng = np.random.default_rng(seed)
        self.goal = np.zeros(COUNT, dtype=np.int64)
        self.far = np.zeros(COUNT, dtype=np.float32)  # 0 when not in use
        self.turn = np.zeros(COUNT, dtype=np.float32)
        self.speed = np.zeros(COUNT, dtype=np.float32)
        self.age = np.zeros(COUNT, dtype=np.float32)
        self.color = COLORS[self.rng.integers(0, len(COLORS), COUNT)]
        self.owed = np.zeros(GOALS)

    def clear(self) -> None:
        self.far[:] = 0

    def update(self, seconds: float, rates, rush: bool = False) -> None:
        """rates is how many new streaks a second each goal draws in. rush empties
        the air at once, for the hush before the beam."""
        used = self.far > 0
        self.age[used] += seconds
        self.speed[used] += (16000.0 if rush else 520.0) * seconds
        # Those around the red ball circle it much more than they fall.
        swirl = np.where(self.goal[used] >= BALLS, 7.0, 2.6)
        self.turn[used] += swirl * seconds * np.minimum(40.0 / self.far[used], 2.0)
        self.far[used] = np.maximum(self.far[used] - self.speed[used] * seconds, 0.0)
        for goal, rate in enumerate(rates):
            self.owed[goal] = self.owed[goal] + rate * seconds if rate else 0.0
            new = np.flatnonzero(self.far <= 0)[: int(self.owed[goal])]
            self.owed[goal] -= int(self.owed[goal])
            self.goal[new] = goal
            self.far[new] = self.rng.uniform(45, 105, len(new))
            self.turn[new] = self.rng.uniform(0, 2 * np.pi, len(new))
            self.speed[new] = self.rng.uniform(40, 120, len(new))
            self.age[new] = 0.0
            palette = REDS if goal >= BALLS else COLORS
            self.color[new] = palette[self.rng.integers(0, len(palette), len(new))]
            if goal >= BALLS:
                self.far[new] *= 0.55
                self.speed[new] *= 0.2

    def vertices(self, goals) -> np.ndarray:
        """goals is the (x, y) of each goal on screen."""
        used = np.flatnonzero(self.far > 0)
        middle = np.asarray(goals, dtype=np.float32)[self.goal[used]]
        rows = np.empty((TRAIL, len(used), 7), dtype=np.float32)
        for i in range(TRAIL):
            far = self.far[used] + i * np.maximum(self.speed[used] * 0.012, 1.0)
            turn = self.turn[used] - np.where(self.goal[used] >= BALLS, 0.11, 0.03) * i
            rows[i, :, 0] = middle[:, 0] + far * np.cos(turn)
            rows[i, :, 1] = middle[:, 1] + far * np.sin(turn) * 0.8
            rows[i, :, 2] = np.where(self.goal[used] >= BALLS, 3.0 - i, 2.0 if i == 0 else 1.0)
            rows[i, :, 3:6] = self.color[used]
            rows[i, :, 6] = np.minimum(self.age[used] * 8.0, 1.0) * (1.0 - 0.28 * i)
        return rows.reshape(-1, 7)
