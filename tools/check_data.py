"""Check the move data with Pydantic. Development only: not part of the shipped game.

Run with: uv run python -m tools.check_data
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game.data_files import load_config
from sim.tables import build

Count = Annotated[int, Field(gt=0)]
Whole = Annotated[int, Field(ge=0)]
Percent = Annotated[int, Field(gt=0, le=100)]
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
    air_jumps: Whole
    air_jump_speed: Length
    landing_ticks: Count


class Body(Strict):
    width: Count
    stand_height: Count
    crouch_height: Count


class Combo(Strict):
    scale_step_percent: Percent
    scale_floor_percent: Percent
    air_pop_speed: Length
    air_hit_limit: Count


class Knockdown(Strict):
    down_ticks: Count
    get_up_ticks: Count
    push_ticks: Count


class Meter(Strict):
    max: Count
    damage_dealt_per_point: Count
    damage_taken_per_point: Count


class Move(Strict):
    startup: Count
    active: Count
    recovery: Whole  # 0 for the air attack, which recovers by landing
    damage: Whole
    reach: Whole
    bottom: int
    top: Count
    hit_stun: Whole  # 0 for launches and throws, which knock down instead
    block_stun: Whole
    push: int  # negative drags toward the attacker
    hitstop: Whole
    launch_speed: Annotated[float, Field(ge=0)]
    guard: Literal["any", "crouch", "stand", "none"]
    cancels: list[
        Literal["light", "heavy", "low", "launcher", "throw", "pull", "beam", "domain", "jump"]
    ]
    repeat_hit_stun: Count | None = None  # if it has already hit in this combo
    block_push: Whole | None = None
    meter_cost: Count | None = None
    start_freeze: Count | None = None

    @model_validator(mode="after")
    def makes_sense(self):
        if self.top <= self.bottom:
            raise ValueError("top must be above bottom")
        if (self.block_stun == 0) != (self.guard == "none"):
            raise ValueError("only a move that cannot be blocked has no block stun")
        return self


class Moves(Strict):
    light: Move
    heavy: Move
    low: Move
    launcher: Move
    air: Move
    throw: Move
    pull: Move
    beam: Move
    domain: Move

    @model_validator(mode="after")
    def hits_do_something(self):
        for name in ("light", "heavy", "low", "launcher", "air", "pull", "beam"):
            move = getattr(self, name)
            if (move.hit_stun == 0) != (move.launch_speed > 0):
                raise ValueError(f"{name} must either stun or launch")
        return self


class Fighter(Strict):
    moves: Moves


class Combat(Strict):
    stage: Stage
    match: Match
    movement: Movement
    body: Body
    input_buffer_ticks: Count
    blocked_hitstop_percent: Percent
    combo: Combo
    knockdown: Knockdown
    throw_clash_push: Count
    meter: Meter
    domain_ticks: Count
    fighters: Annotated[list[Fighter], Field(min_length=1)]

    @model_validator(mode="after")
    def stage_fits(self):
        if not self.body.width < self.stage.start_gap <= self.stage.max_separation:
            raise ValueError("start gap must be wider than a body and within the separation limit")
        if self.stage.max_separation + self.body.width > min(self.stage.width, 480):
            raise ValueError("both fighters must fit on one screen")
        for fighter in self.fighters:
            for move in vars(fighter.moves).values():
                if (move.meter_cost or 0) > self.meter.max:
                    raise ValueError("a move cannot cost more than a full meter")
        return self


def check(config: dict) -> None:
    """Raise if the data is wrong."""
    Combat.model_validate(config)
    build(config)


if __name__ == "__main__":
    check(load_config())
    print("combat.json is valid")
