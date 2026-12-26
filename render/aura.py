"""How strong each fighter's aura is. It follows the power meter and is only ever drawn behind."""

import math
from dataclasses import dataclass, field

from sim import columns as c

BURST_SECONDS = 0.6
FOLLOW = 5.0  # how quickly it eases toward the meter, per second
EMPTY_ALPHA, NEARLY_FULL_ALPHA, FULL_ALPHA = 0.32, 0.58, 0.78
EMPTY_RISE, FULL_RISE, BURST_RISE = 9.0, 24.0, 9.0  # pixels the wisps climb above him
MAX_ALPHA = 0.95


@dataclass
class Aura:
    level: float = 0.0  # 0 to 1, easing toward the meter
    burst: float = 0.0  # seconds of the burst still to come
    presence: float = 1.0  # fades to 0 once he is beaten
    full: bool = False
    seconds: float = field(default=0.0, repr=False)

    def update(self, meter: float, beaten: bool, seconds: float) -> None:
        """meter is 0 to 1."""
        ease = min(FOLLOW * seconds, 1.0)
        full = meter >= 1.0
        if full and not self.full:
            self.burst = BURST_SECONDS
        elif not full:
            self.burst = 0.0
        self.full = full
        self.burst = max(self.burst - seconds, 0.0)
        self.level += (meter - self.level) * ease
        self.presence += ((0.0 if beaten else 1.0) - self.presence) * ease
        self.seconds += seconds

    def look(self, calm: bool) -> tuple[float, float]:
        """(opacity, pixels the wisps climb). calm is the reduced flashes setting: half as
        strong, with no burst and no pulse."""
        rise = EMPTY_RISE + (FULL_RISE - EMPTY_RISE) * self.level
        if self.full:
            alpha = FULL_ALPHA
        else:
            alpha = EMPTY_ALPHA + (NEARLY_FULL_ALPHA - EMPTY_ALPHA) * self.level
        if calm:
            return alpha * self.presence / 2, rise * 0.75
        if self.full:
            alpha += 0.04 * math.sin(self.seconds * 3.0)
        burst = math.sin(math.pi * self.burst / BURST_SECONDS)  # swells and settles
        alpha = min(alpha + 0.17 * burst, MAX_ALPHA)
        return alpha * self.presence, rise + BURST_RISE * burst


def meter_share(f, rules) -> float:
    return int(f[c.METER]) / int(rules[c.R_METER_MAX])
