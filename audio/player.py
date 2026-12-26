"""Plays a sound for what just happened. Reads the match's events and nothing else."""

from pathlib import Path

import pygame

from sim import columns as c

CHANNELS = 16
VOLUME = 0.6
# Looked up by event and move first, then by event alone.
NAMES = {
    c.EV_HIT: "hit_medium",
    (c.EV_HIT, c.LIGHT): "hit_light",
    (c.EV_HIT, c.LOW): "hit_light",
    (c.EV_HIT, c.HEAVY): "hit_heavy",
    (c.EV_HIT, c.LAUNCHER): "hit_heavy",
    (c.EV_HIT, c.BEAM): "hit_heavy",
    (c.EV_MOVE, c.RESTORE): "restore_charge",
    (c.EV_MOVE, c.BEAM): "beam_charge",
    (c.EV_MOVE, c.DOMAIN): "domain_open",
    c.EV_MOVE: "swing",
    c.EV_ROUND_START: "round_start",
    c.EV_ROUND_END: "round_end",
    c.EV_JUMP: "jump",
    c.EV_DASH: "dash",
    c.EV_LAND: "land",
    c.EV_BLOCK: "block",
    c.EV_THROW: "throw",
    c.EV_THROW_CLASH: "block",
    c.EV_LAUNCH: "launch",
    c.EV_KNOCKDOWN: "knockdown",
    c.EV_INTERRUPT: "shatter",
    c.EV_DOMAIN_START: "domain_start",
    c.EV_DOMAIN_END: "domain_end",
    c.EV_DOMAIN_CLASH: "shatter",
    c.EV_HEAL: "heal",
    c.EV_BEAM_FIRE: "beam_fire",
}
CHARGES = {c.RESTORE: "restore_charge", c.BEAM: "beam_charge", c.DOMAIN: "domain_open"}


def name_for(event) -> str:
    kind, move = int(event[c.E_KIND]), int(event[c.E_MOVE])
    return NAMES.get((kind, move)) or NAMES[kind]


class Sounds:
    """If the Mac has no sound output, everything here quietly does nothing."""

    def __init__(self, folder: Path, muted: bool = False, volume: float = VOLUME):
        self.muted = muted
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 2, 512)
            pygame.mixer.set_num_channels(CHANNELS)
            for path in sorted(folder.glob("*.wav")):
                self.sounds[path.stem] = pygame.mixer.Sound(path)
                self.sounds[path.stem].set_volume(volume)
        except pygame.error as error:
            self.sounds = {}
            print(f"no sound: {error}")

    def absorb(self, events) -> list[str]:
        """Play one tick's events, each sound at most once. Returns what was played."""
        played = []
        for event in events:
            if event[c.E_KIND] == c.NO_EVENT:
                break
            if event[c.E_KIND] == c.EV_INTERRUPT:  # a stopped power stops charging
                self._stop(CHARGES.get(int(event[c.E_MOVE]), ""))
            name = name_for(event)
            if name not in played:
                played.append(name)
        if self.muted:
            return []
        for name in played:
            if name in self.sounds:
                self.sounds[name].play()
        return played

    def _stop(self, name: str) -> None:
        if name in self.sounds:
            self.sounds[name].stop()

    def silence(self) -> None:
        for sound in self.sounds.values():
            sound.stop()

    def set_muted(self, muted: bool) -> None:
        self.muted = muted
        if muted:
            self.silence()
