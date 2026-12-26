"""Make Big Orb Guy's sounds from plain waves and noise. Nothing is recorded or downloaded.

Run with: uv run python -m tools.make_sounds
"""

import wave
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent.parent / "skins" / "big_orb_guy" / "sounds"
RATE = 22050
rng = np.random.default_rng(7)


def clock(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def tone(seconds, start, end=None, shape="sine"):
    """A note that slides from one pitch to another."""
    t = clock(seconds)
    end = start if end is None else end
    pitch = start * (end / start) ** (t / seconds)
    phase = np.cumsum(pitch) / RATE
    if shape == "sine":
        return np.sin(2 * np.pi * phase)
    if shape == "square":
        return np.sign(np.sin(2 * np.pi * phase)) * 0.6
    return 2 * (phase % 1) - 1


def noise(seconds, low, high):
    """Hiss between two pitches."""
    n = int(RATE * seconds)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    pitch = np.fft.rfftfreq(n, 1 / RATE)
    spectrum[(pitch < low) | (pitch > high)] = 0
    made = np.fft.irfft(spectrum, n)
    return made / max(np.abs(made).max(), 1e-9)


def fade(sound, rise=0.002, fall=6.0):
    """A quick start, then dying away. A larger fall is shorter."""
    t = np.arange(len(sound)) / RATE
    return sound * np.minimum(t / rise, 1) * np.exp(-fall * t)


def swell(sound, power=1.5):
    """Grows until the end."""
    return sound * np.linspace(0, 1, len(sound)) ** power


def mix(*layers):
    """Each layer is (sound, loudness) or (sound, loudness, start in seconds)."""
    starts = [int(RATE * (layer[2] if len(layer) > 2 else 0)) for layer in layers]
    out = np.zeros(max(s + len(layer[0]) for s, layer in zip(starts, layers, strict=True)))
    for start, layer in zip(starts, layers, strict=True):
        out[start : start + len(layer[0])] += layer[0] * layer[1]
    return out


def sounds() -> dict[str, tuple[np.ndarray, float]]:
    """Each sound and how loud its loudest moment is."""
    s = {}
    s["swing"] = fade(noise(0.12, 700, 3200), 0.03, 24), 0.22
    s["jump"] = fade(tone(0.14, 240, 420), 0.01, 18), 0.18
    s["dash"] = fade(noise(0.22, 400, 2400), 0.05, 12), 0.28
    s["land"] = fade(mix((tone(0.1, 120, 70), 1), (noise(0.06, 200, 900), 0.4)), 0.002, 30), 0.25
    s["hit_light"] = (
        mix(
            (fade(noise(0.10, 600, 5000), 0.001, 45), 0.9),
            (fade(tone(0.12, 260, 120), 0.001, 28), 0.8),
        ),
        0.60,
    )
    s["hit_medium"] = (
        mix(
            (fade(noise(0.14, 400, 4200), 0.001, 32), 0.9),
            (fade(tone(0.18, 200, 80), 0.001, 18), 1.0),
        ),
        0.70,
    )
    s["hit_heavy"] = (
        mix(
            (fade(noise(0.20, 200, 3800), 0.001, 22), 1.0),
            (fade(tone(0.32, 150, 45), 0.001, 10), 1.2),
            (fade(tone(0.05, 900, 300, "square"), 0.001, 50), 0.3),
        ),
        0.85,
    )
    s["block"] = (
        mix(
            (fade(tone(0.16, 620, 560), 0.001, 26), 0.6),
            (fade(tone(0.16, 930, 900), 0.001, 32), 0.4),
            (fade(noise(0.06, 1500, 6000), 0.001, 60), 0.4),
        ),
        0.42,
    )
    s["throw"] = (
        mix(
            (fade(noise(0.18, 300, 1800), 0.04, 14), 0.6),
            (fade(tone(0.34, 130, 42), 0.001, 9), 1.2, 0.10),
            (fade(noise(0.18, 150, 1500), 0.001, 20), 0.8, 0.10),
        ),
        0.75,
    )
    s["launch"] = (
        fade(mix((tone(0.32, 200, 760), 0.8), (noise(0.32, 800, 4000), 0.3)), 0.01, 8),
        0.4,
    )
    s["knockdown"] = (
        mix(
            (fade(tone(0.24, 95, 48), 0.001, 14), 1.0),
            (fade(noise(0.14, 100, 900), 0.001, 26), 0.6),
        ),
        0.5,
    )
    s["shatter"] = (
        mix(
            (fade(noise(0.4, 2500, 9000), 0.001, 12), 0.7),
            *[
                (fade(tone(0.25, pitch, pitch * 0.8), 0.001, 16), 0.35, 0.03 * i)
                for i, pitch in enumerate((2100, 1650, 2500, 1300))
            ],
        ),
        0.5,
    )
    # The windups last 45, 50 and 90 + 30 ticks, so these do too.
    s["restore_charge"] = (
        mix(
            (swell(tone(0.75, 220, 440), 0.8), 0.6),
            (swell(tone(0.75, 330, 660), 1.2), 0.35),
        ),
        0.34,
    )
    s["heal"] = (
        mix(
            *[
                (fade(tone(0.6, pitch), 0.01, 6), 0.4, 0.05 * i)
                for i, pitch in enumerate((440, 554, 659, 880))
            ]
        ),
        0.45,
    )
    s["beam_charge"] = (
        mix(
            (swell(tone(0.83, 110, 880, "saw"), 1.6), 0.35),
            (swell(noise(0.83, 500, 5000), 2.2), 0.5),
            (swell(tone(0.83, 55, 110), 1.0), 0.6),
        ),
        0.45,
    )
    # A brief hush as the orbs become one, just before it bursts.
    beam, loudest = s["beam_charge"]
    t = clock(0.83)
    s["beam_charge"] = beam * np.where((t > 0.57) & (t < 0.70), 0.04, 1.0), loudest
    s["beam_fire"] = (
        mix(
            (fade(noise(0.9, 60, 5200), 0.002, 4.5), 1.0),
            (fade(tone(0.9, 180, 38), 0.002, 4), 1.1),
            (fade(tone(0.6, 1500, 240, "saw"), 0.002, 7), 0.25),
        ),
        0.9,
    )
    s["domain_open"] = (
        mix(
            (fade(noise(0.35, 300, 7000), 0.002, 11), 1.0),  # the paint lands
            (fade(tone(0.5, 160, 40), 0.002, 6), 0.9),
            (swell(tone(1.45, 48, 96), 1.0), 0.8, 0.5),
            (swell(noise(1.45, 80, 900), 1.4), 0.6, 0.5),
            (swell(tone(1.45, 196, 185), 1.2), 0.25, 0.5),
        ),
        0.7,
    )
    s["domain_start"] = (
        mix(
            (fade(tone(1.4, 62, 41), 0.004, 2.6), 1.2),
            (fade(tone(1.4, 124, 123), 0.01, 3), 0.4),
            (fade(noise(0.8, 50, 600), 0.004, 5), 0.5),
        ),
        0.75,
    )
    s["domain_end"] = (
        fade(mix((tone(0.6, 300, 60), 0.8), (noise(0.6, 200, 2000), 0.4)), 0.02, 5),
        0.4,
    )
    s["round_start"] = (
        mix(
            (fade(tone(0.9, 392), 0.003, 4), 0.6),
            (fade(tone(0.9, 587), 0.003, 5), 0.4),
            (fade(tone(0.9, 98), 0.003, 5), 0.8),
        ),
        0.5,
    )
    s["round_end"] = (
        mix(
            *[
                (fade(tone(1.0, pitch), 0.004, 3.5), 0.5, 0.12 * i)
                for i, pitch in enumerate((587, 440, 294))
            ]
        ),
        0.5,
    )
    # The hit, then its light being sucked in, then the small black hole closing.
    s["beam_hit"] = (
        mix(
            (fade(noise(0.25, 200, 3800), 0.001, 18), 1.0),
            (fade(tone(0.4, 150, 40), 0.001, 8), 1.2),
            (swell(noise(0.49, 200, 2600), 2.0), 0.6, 0.46),
            (swell(tone(0.49, 520, 60), 1.4), 0.5, 0.46),
            (fade(tone(0.7, 90, 30), 0.002, 6), 1.3, 0.96),
            (fade(noise(0.5, 80, 2400), 0.002, 9), 0.7, 0.96),
        ),
        0.9,
    )
    return s


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    made = sounds()
    for name, (sound, loudest) in made.items():
        sound = sound / np.abs(sound).max() * loudest
        end = min(len(sound), int(RATE * 0.01))
        sound[-end:] *= np.linspace(1, 0, end)  # no click at the end
        with wave.open(str(FOLDER / f"{name}.wav"), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(f"{len(made)} sounds")


if __name__ == "__main__":
    main()
