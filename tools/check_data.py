"""Check the move data with Pydantic. Development only: not part of the shipped game.

Run with: uv run python -m tools.check_data
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game.data_files import load_config
from sim.tables import build

Count = Annotated[int, Field(gt=0)]
Length = Annotated[float, Field(gt=0)]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Stage(Strict):
    width: Count
    max_separation: Count
    start_gap: Count


class Match(Strict):
    health: Count
    round_ticks: Count
    wins_needed: Count
    max_rounds: Count
    intermission_ticks: Count


class Movement(Strict):
    walk_forward: Length
    walk_back: Length
    dash_speed: Length
    dash_ticks: Count
    jump_speed: Length
    gravity_units: Count
    jump_sideways: Length


class Body(Strict):
    width: Count
    stand_height: Count
    crouch_height: Count


class Attack(Strict):
    startup: Count
    active: Count
    recovery: Count
    damage: Count
    reach: Count
    bottom: Annotated[int, Field(ge=0)]
    top: Count
    hit_stun: Count
    block_stun: Count
    push: Count
    must_crouch_block: bool

    @model_validator(mode="after")
    def box_has_height(self):
        if self.top <= self.bottom:
            raise ValueError("top must be above bottom")
        return self


class Attacks(Strict):
    light: Attack
    heavy: Attack
    low: Attack


class Combat(Strict):
    stage: Stage
    match: Match
    movement: Movement
    body: Body
    attacks: Attacks

    @model_validator(mode="after")
    def stage_fits(self):
        if not self.body.width < self.stage.start_gap <= self.stage.max_separation:
            raise ValueError("start gap must be wider than a body and within the separation limit")
        if self.stage.max_separation + self.body.width > min(self.stage.width, 480):
            raise ValueError("both fighters must fit on one screen")
        return self


def check(config: dict) -> None:
    """Raise if the data is wrong."""
    Combat.model_validate(config)
    build(config)


if __name__ == "__main__":
    check(load_config())
    print("combat.json is valid")
