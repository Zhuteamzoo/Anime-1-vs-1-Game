"""Search cancel routes and follow-ups for the strongest combo, using the real rules.

1. Ground pass. From each starting place player 1 tries every choice at every tick where one
   matters, until the opponent can act again or is launched. Each launch gets a ceiling: the
   damage so far, plus the strongest strike for every air hit still allowed, always landing.
   This part leaves nothing out, so no combo can beat the highest ceiling.
2. Air pass. The strongest launches are played on to find real combos. Waiting goes in steps of
   2 ticks and walking in steps of 4, and each launch has a limit on positions, because trying
   every tick would take hours. A real combo could be a little stronger than the one it finds,
   but never above the ceiling.

Run with: uv run python -m tools.search_combos
"""

import os
import time
from dataclasses import dataclass
from multiprocessing import Pool, Value

import numpy as np

from game.data_files import load_config
from sim import columns as c
from sim.combat import can_be_struck
from sim.movement import advance_timers, is_free
from sim.state import new_events, new_state
from sim.step import step
from sim.tables import build

DAMAGE_LIMIT = 500  # half of full health
ENDLESS_HITS = 30
UNIT = c.UNITS_PER_PIXEL
RIGHT, LEFT, UP, DOWN = c.IN_RIGHT, c.IN_LEFT, c.IN_UP, c.IN_DOWN

# The last choice is tried first, so put the quickest attack last to find loops early.
ATTACKS = {
    "Throw": c.IN_THROW,
    "Launcher": DOWN | c.IN_HEAVY,
    "Heavy": c.IN_HEAVY,
    "Low": DOWN | c.IN_LIGHT,
    "Light": c.IN_LIGHT,
}
JUMPS = {"jump": UP, "jump forward": UP | RIGHT, "jump back": UP | LEFT}
MOVEMENT = {"walk": RIGHT, "walk back": LEFT, "dash": RIGHT | c.IN_DASH}
AIR = {"Air attack": c.IN_LIGHT}
WAIT = {"": 0}
# A throw misses anyone who is stunned or airborne, so it can only open a combo.
STARTED = WAIT | MOVEMENT | JUMPS | {k: v for k, v in ATTACKS.items() if k != "Throw"}
JUGGLE = {k: v for k, v in STARTED.items() if k not in ("walk back", "jump back")}
JUGGLE_TICKS = {"walk": 4, "": 2}
AIR_LAUNCHES = 200
AIR_POSITIONS = 2_000
WALL_MARGIN = 80 * UNIT  # further than anyone moves back between the hits of a ground combo


def mirrored(buttons: int) -> int:
    if buttons & (LEFT | RIGHT):
        buttons ^= LEFT | RIGHT
    return buttons


class Endless(Exception):
    pass


@dataclass(frozen=True)
class Start:
    name: str
    x: int  # player 1, pixels
    gap: int
    height: int = 0  # player 2's feet, pixels
    crouch: bool = False


def starts() -> list[Start]:
    """Touching to just out of reach, in the open and with either fighter at a wall."""
    result = []
    for place in ("opponent at wall", "open", "attacker at wall"):
        for gap in (28, 34, 40, 46, 52, 58, 64, 80):
            x = {"open": 400, "opponent at wall": 946 - gap, "attacker at wall": 14}[place]
            result.append(Start(f"{place}, {gap} apart", x, gap))
            if gap <= 46:
                result.append(Start(f"{place}, {gap} apart, crouching", x, gap, crouch=True))
                for height in (10, 30, 50):
                    label = f"{place}, {gap} apart, opponent {height} up"
                    result.append(Start(label, x, gap, height))
    return result


class Search:
    def __init__(self, config: dict, shared_best=None):
        self.shared_best = shared_best  # the strongest found by any process
        self.rules, self.moves = build(config)
        self.events = new_events(1)
        step_size, floor = self.rules[c.R_SCALE_STEP], self.rules[c.R_SCALE_FLOOR]
        self.floor_hits = -(-(100 - floor) // step_size)  # scaling stops changing here
        self.most_damage_at: dict[bytes, int] = {}
        self.damage, self.route, self.ceiling = 0, (), 0
        self.in_air_pass = False
        self.opponent_input = 0
        self.airborne_start = False
        self.launches: dict[bytes, tuple] = {}

    def begin(self, start: Start):
        match, fighter = new_state(self.rules, [0])
        a, b = fighter[0]
        a[c.X], b[c.X] = start.x * UNIT, (start.x + start.gap) * UNIT
        a[c.METER] = self.rules[c.R_METER_MAX]
        if start.height:
            b[c.Y], b[c.STATE] = start.height * UNIT, c.JUMP
        b[c.CROUCHING] = int(start.crouch)
        return match, fighter

    def choices(self, fighter) -> dict[str, int]:
        a, b = fighter[0]
        started = b[c.COMBO_HITS] > 0
        if is_free(a):
            if not started:
                return JUMPS | ATTACKS
            return JUGGLE if b[c.STATE] == c.LAUNCHED else STARTED
        if a[c.STATE] == c.JUMP:
            return WAIT | AIR
        if a[c.STATE] == c.ATTACK and a[c.CONTACT] == c.TOUCHED_HIT:
            allowed = int(self.moves[a[c.TYPE], a[c.MOVE], c.M_CANCELS])
            result = dict(WAIT)
            for bit, options in (
                (c.LIGHT, ["Light"]),
                (c.LOW, ["Low"]),
                (c.HEAVY, ["Heavy"]),
                (c.LAUNCHER, ["Launcher"]),
                (c.THROW, ["Throw"]),
            ):
                if allowed >> bit & 1:
                    result |= {name: ATTACKS[name] for name in options}
            if allowed >> c.CANCEL_JUMP & 1:
                result |= JUMPS
            return result
        return WAIT

    def key(self, match, fighter) -> bytes:
        """What can still happen. Anything that cannot change the future is left out, such as
        damage so far, so equal futures are searched once."""
        state = fighter[0].copy()
        a, b = state
        state[:, [c.HEALTH, c.METER, c.COMBO_DAMAGE, c.PREV_INPUT]] = 0
        for f in state:
            if f[c.PUSH_TICKS] == 0:
                f[[c.PUSH, c.PUSH_DONE]] = 0
            if f[c.STATE] != c.ATTACK:
                f[[c.MOVE, c.CONTACT]] = 0
        if is_free(a):
            a[c.STATE] = c.IDLE
            a[[c.STATE_TICK, c.VX, c.FACING, c.CROUCHING]] = 0
        elif a[c.STATE] == c.JUMP:
            a[c.STATE_TICK] = 0
        if b[c.STATE] in (c.HIT_STUN, c.LAUNCHED):
            b[c.STATE_TICK] = 0
        b[c.COMBO_HITS] = min(b[c.COMBO_HITS], self.floor_hits)
        # Far from both walls, only the distance between the fighters matters.
        x = state[:, c.X]
        if x.min() > WALL_MARGIN and x.max() < self.rules[c.R_STAGE_WIDTH] - WALL_MARGIN:
            x -= x.min()
        return state.astype(np.int32).tobytes() + bytes([int(match[0, c.FREEZE])])

    def ground_pass(self, start: Start) -> None:
        self.opponent_input = DOWN if start.crouch else 0
        self.airborne_start = start.height > 0
        self.explore([(*self.begin(start), ())])

    def air_pass(self, launch: tuple, limit: int) -> None:
        self.in_air_pass = True
        self.most_damage_at.clear()
        _, match, fighter, route = launch
        self.explore([(match.copy(), fighter.copy(), route)], limit)

    def explore(self, waiting: list[tuple], limit: int | None = None) -> None:
        while waiting and (limit is None or len(self.most_damage_at) < limit):
            match, fighter, route = waiting.pop()
            options = self.run_to_choice(match, fighter, route)
            damage = self.dealt(fighter)
            if options is None:
                continue
            key = self.key(match, fighter)
            if self.most_damage_at.get(key, -1) >= damage:
                continue  # already been here with at least as much
            self.most_damage_at[key] = damage
            on_the_right = fighter[0, 0, c.SIDE] > 0
            for name, buttons in options.items():
                if on_the_right:  # options are written for facing right
                    buttons = mirrored(buttons)
                m, f = match.copy(), fighter.copy()
                was_launched = f[0, 1, c.STATE] == c.LAUNCHED
                ticks = JUGGLE_TICKS.get(name, 1) if was_launched else 1
                alive = all(self.advance(m, f, buttons) for _ in range(ticks))
                path = (*route, name) if name else route
                self.note(f, path)
                if alive and not self.too_late(f):
                    waiting.append((m, f, path))

    def run_to_choice(self, match, fighter, route):
        """Play on until there is a choice. Returns None if the combo ended or cannot win."""
        while True:
            b = fighter[0, 1]
            if b[c.COMBO_HITS] >= ENDLESS_HITS:
                raise Endless
            if b[c.STATE] == c.LAUNCHED:
                most = self.dealt(fighter) + self.most_air_damage(b)
                self.ceiling = max(self.ceiling, most)
                if not self.in_air_pass:
                    key, dealt = self.key(match, fighter), self.dealt(fighter)
                    if key not in self.launches or self.launches[key][0] < dealt:
                        self.launches[key] = (dealt, match.copy(), fighter.copy(), route)
                    return None
                if most <= self.best_so_far():
                    return None
            if self.too_late(fighter):
                return None
            if match[0, c.FREEZE] == 0:
                options = self.upcoming(fighter, bool(route))
                if not options:
                    return None
                if len(options) > 1:
                    return options
            alive = self.advance(match, fighter, 0)
            self.note(fighter, route)
            if not alive:
                return None

    def note(self, fighter, route) -> None:
        damage = self.dealt(fighter)
        if damage > self.damage:
            self.damage, self.route = damage, route
            if self.shared_best:
                with self.shared_best.get_lock():
                    self.shared_best.value = max(self.shared_best.value, damage)

    def ticks_to_land(self, f) -> int:
        y, vy, ticks = int(f[c.Y]), int(f[c.VY]), 0
        while y > 0 or vy > 0:
            y, vy, ticks = y + vy, vy - int(self.rules[c.R_GRAVITY]), ticks + 1
        return ticks

    def ticks_left(self, b) -> int:
        """How much longer the opponent can be hit in this combo."""
        if b[c.STATE] == c.LAUNCHED:
            return self.ticks_to_land(b)
        return int(b[c.STUN]) + 1

    def soonest_hit(self, a) -> int:
        """At best, how many ticks before player 1 can hit again. Never an overestimate."""
        moves = self.moves[a[c.TYPE]]
        fastest = int(moves[:, c.M_STARTUP].min())
        state, tick = a[c.STATE], int(a[c.STATE_TICK])
        if state == c.JUMP:
            return min(int(moves[c.AIR, c.M_STARTUP]), self.ticks_to_land(a) + fastest)
        if state == c.LANDING:
            return int(self.rules[c.R_LANDING_TICKS]) - tick + fastest
        if state == c.DASH:
            return int(self.rules[c.R_DASH_TICKS]) - tick + fastest
        if state != c.ATTACK:
            return fastest
        move = moves[a[c.MOVE]]
        startup, active_end = int(move[c.M_STARTUP]), int(move[c.M_STARTUP] + move[c.M_ACTIVE])
        if a[c.CONTACT] == c.NO_CONTACT and tick < active_end:
            return max(startup - tick, 0)
        if a[c.CONTACT] == c.TOUCHED_HIT and move[c.M_CANCELS]:
            return fastest
        if a[c.MOVE] == c.AIR:
            return self.ticks_to_land(a) + int(self.rules[c.R_LANDING_TICKS]) + fastest
        return active_end + int(move[c.M_RECOVERY]) - tick + fastest

    def too_late(self, fighter) -> bool:
        a, b = fighter[0]
        return b[c.COMBO_HITS] > 0 and self.soonest_hit(a) > self.ticks_left(b)

    def most_air_damage(self, b) -> int:
        """More than any real follow-up: every air hit left is the strongest move."""
        strikes = [i for i in range(c.MOVE_COUNT) if i != c.THROW]  # throws miss in the air
        strongest = int(self.moves[0, strikes, c.M_DAMAGE].max())
        total = 0
        for i in range(int(self.rules[c.R_AIR_LIMIT] - b[c.AIR_HITS])):
            hits = int(b[c.COMBO_HITS]) + i
            percent = max(100 - self.rules[c.R_SCALE_STEP] * hits, self.rules[c.R_SCALE_FLOOR])
            total += strongest * int(percent) // 100
        return total

    def upcoming(self, fighter, opened: bool) -> dict[str, int]:
        """Choices for the next tick, when a move that is ending has already ended."""
        ahead = fighter.copy()
        advance_timers(ahead[0, 0], self.rules, self.moves)
        if opened and ahead[0, 1, c.COMBO_HITS] == 0 and is_free(ahead[0, 0]):
            return {}  # the opening attack missed; other starts cover trying again
        return self.choices(ahead)

    def dealt(self, fighter) -> int:
        return int(fighter[0, 1, c.COMBO_DAMAGE])

    def best_so_far(self) -> int:
        return max(self.damage, self.shared_best.value if self.shared_best else 0)

    def advance(self, match, fighter, buttons: int) -> bool:
        """One tick. Returns whether the combo can still go on."""
        a, b = fighter[0]
        b[c.HEALTH] = self.rules[c.R_HEALTH]  # never let a knockout cut the search short
        match[0, c.TIMER] = self.rules[c.R_ROUND_TICKS]
        a[c.PREV_INPUT] = 0  # every press is a new one
        in_combo = b[c.COMBO_HITS] > 0
        step(
            match,
            fighter,
            self.events,
            np.array([[buttons, self.opponent_input]]),
            self.rules,
            self.moves,
        )
        if b[c.COMBO_HITS] == 0:
            # An opponent who lands before being hit is the same as a standing start.
            landed = self.airborne_start and b[c.Y] == 0
            return not in_combo and not landed
        return bool(can_be_struck(b, self.rules))


shared = None


def share(value) -> None:
    global shared
    shared = value


def search_ground(group: list[Start]):
    """These starts lead into each other's positions, so they share one search."""
    search = Search(load_config(), shared)
    endless, launches, began = [], {}, time.perf_counter()
    for start in group:
        before = search.damage
        search.launches = {}
        try:
            search.ground_pass(start)
        except Endless:
            endless.append(start.name)
        if search.damage > before:
            best_start = start.name
        for key, launch in search.launches.items():
            if key not in launches or launches[key][1][0] < launch[0]:
                launches[key] = (start.name, launch)
    seconds = time.perf_counter() - began
    print(f"{group[0].name}: {len(search.most_damage_at)} positions, {seconds:.0f} s", flush=True)
    return endless, search.damage, best_start, search.route, search.ceiling, launches


def search_air(job):
    name, launch = job
    search = Search(load_config(), shared)
    search.air_pass(launch, AIR_POSITIONS)
    return search.damage, name, search.route


def groups() -> list[list[Start]]:
    found = {}
    for start in starts():
        found.setdefault((start.x == 14, start.x == 400, start.crouch, start.height), []).append(
            start
        )
    return sorted(found.values(), key=lambda group: group[0].height)


def strongest_launches(results) -> list[tuple]:
    """Equal launches reached from different starts are only played on once."""
    best = {}
    for *_, launches in results:
        for key, (name, launch) in launches.items():
            if key not in best or best[key][1][0] < launch[0]:
                best[key] = (name, launch)
    return sorted(best.values(), key=lambda item: -item[1][0])


def main() -> int:
    processes = max((os.cpu_count() or 4) - 2, 1)
    with Pool(processes, initializer=share, initargs=(Value("q", 0),)) as pool:
        ground = pool.map(search_ground, groups(), chunksize=1)
        launches = strongest_launches(ground)
        air = pool.map(search_air, launches[:AIR_LAUNCHES], chunksize=1)
    endless = [name for result in ground for name in result[0]]
    ceiling = max(result[4] for result in ground)
    damage, name, route = max([(r[1], r[2], r[3]) for r in ground] + air)
    print(f"{len(starts())} starts, {len(launches)} different launches, {len(air)} played on")
    print(f"strongest combo found: {damage}, {name}: {' > '.join(route)}")
    print(f"ceiling: {ceiling}")
    for start in endless:
        print(f"ENDLESS: {start}")
    failed = bool(endless) or max(ceiling, damage) > DAMAGE_LIMIT
    print("FAILED" if failed else f"no combo over {DAMAGE_LIMIT}, none endless")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
