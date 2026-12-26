"""Keyboard layout for two players, and random input for demos and benchmarks."""

import numpy as np
import pygame

from sim import columns as c

PLAYER_KEYS = (
    {
        pygame.K_a: c.IN_LEFT,
        pygame.K_d: c.IN_RIGHT,
        pygame.K_w: c.IN_UP,
        pygame.K_s: c.IN_DOWN,
        pygame.K_c: c.IN_LIGHT,
        pygame.K_v: c.IN_HEAVY,
        pygame.K_b: c.IN_DASH,
        pygame.K_z: c.IN_SPECIAL,
        pygame.K_x: c.IN_SUPER,
        pygame.K_g: c.IN_THROW,
    },
    {
        pygame.K_LEFT: c.IN_LEFT,
        pygame.K_RIGHT: c.IN_RIGHT,
        pygame.K_UP: c.IN_UP,
        pygame.K_DOWN: c.IN_DOWN,
        pygame.K_COMMA: c.IN_LIGHT,
        pygame.K_PERIOD: c.IN_HEAVY,
        pygame.K_SLASH: c.IN_DASH,
        pygame.K_k: c.IN_SPECIAL,
        pygame.K_l: c.IN_SUPER,
        pygame.K_SEMICOLON: c.IN_THROW,
    },
)


def held() -> list[int]:
    pressed = pygame.key.get_pressed()
    return [sum(bit for key, bit in keys.items() if pressed[key]) for keys in PLAYER_KEYS]


class Demo:
    """Seeded random presses, so benchmarks and screenshots show a moving fight."""

    CHOICES = (
        c.IN_LEFT,
        c.IN_RIGHT,
        c.IN_UP,
        c.IN_DOWN,
        c.IN_LIGHT,
        c.IN_HEAVY,
        c.IN_DOWN | c.IN_LIGHT,
        c.IN_DOWN | c.IN_HEAVY,
        c.IN_UP | c.IN_LIGHT,
        c.IN_THROW,
        c.IN_SPECIAL,
        c.IN_DOWN | c.IN_SPECIAL,
        c.IN_SUPER,
        c.IN_DASH,
    )

    def __init__(self, seed: int = 1):
        self.rng = np.random.default_rng(seed)
        self.buttons = [0, 0]
        self.left = [0, 0]

    def next(self, fighter: np.ndarray) -> list[int]:
        for p in range(2):
            if self.left[p] == 0:
                self.left[p] = int(self.rng.integers(2, 20))
                if self.rng.random() < 0.4:  # walk toward the opponent
                    self.buttons[p] = c.IN_RIGHT if fighter[0, p, c.SIDE] < 0 else c.IN_LEFT
                else:
                    self.buttons[p] = self.CHOICES[self.rng.integers(len(self.CHOICES))]
            self.left[p] -= 1
        return list(self.buttons)
