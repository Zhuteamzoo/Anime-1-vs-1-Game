"""Search cancel routes and follow-ups for the strongest combo, using the real rules.

1. Ground pass. From each starting place player 1 tries every choice at every tick where one
   matters, until the opponent can act again or is launched. Each game state is played once, and
   damage is added up afterwards along every route through it. Each launch gets a ceiling: the
   damage so far, plus the strongest strike for every air hit still allowed, always landing.
   This part leaves nothing out, so no combo can beat the highest ceiling. A route that comes
   back to a state it has already been through is an endless combo.
2. Air pass. The strongest launches are played on to find real combos. Waiting goes in steps of
   2 ticks and walking in steps of 4, and each launch has a limit on positions, because trying
   every tick would take hours. A real combo could be a little stronger than the one it finds,
   but never above the ceiling.

Run with: uv run python -m tools.search_combos
"""

import os
import time
from dataclasses import dataclass
from functools import cache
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
UNIT = c.UNITS_PER_PIXEL
RIGHT, LEFT, UP, DOWN = c.IN_RIGHT, c.IN_LEFT, c.IN_UP, c.IN_DOWN

# The last choice is tried first, so put the quickest attack last to find loops early.
ATTACKS = {
    "Throw": c.IN_THROW,
    "Beam": DOWN | c.IN_SPECIAL,
    "Pull": c.IN_SPECIAL,
    "Launcher": DOWN | c.IN_HEAVY,
    "Heavy": c.IN_HEAVY,
    "Low": DOWN | c.IN_LIGHT,
    "Light": c.IN_LIGHT,
}
NUMBERS = {
    "Throw": c.THROW,
    "Beam": c.BEAM,
    "Pull": c.PULL,
    "Launcher": c.LAUNCHER,
    "Heavy": c.HEAVY,
    "Low": c.LOW,
    "Light": c.LIGHT,
}
JUMPS = {"jump": UP, "jump forward": UP | RIGHT, "jump back": UP | LEFT}
MOVEMENT = {"walk": RIGHT, "walk back": LEFT, "dash": RIGHT | c.IN_DASH}
AIR = {"Air attack": c.IN_LIGHT}
AIR_JUMPS = {f"double {name}": buttons for name, buttons in JUMPS.items()}
WAIT = {"": 0}
# A throw misses anyone who is stunned or airborne, so it can only open a combo.
STARTED = WAIT | MOVEMENT | JUMPS | {k: v for k, v in ATTACKS.items() if k != "Throw"}
JUGGLE = {k: v for k, v in STARTED.items() if k not in ("walk back", "jump back")}
JUGGLE_TICKS = {"walk": 4, "": 2}
AIR_LAUNCHES = 200
AIR_POSITIONS = 2_000
# How far from a wall it stops mattering while player 1 is in the air or no hit has landed yet.
WALL_BEHIND_ATTACKER = 100 * UNIT
WALL_BEHIND_OPPONENT = 200 * UNIT
# The furthest player 1 can still back off inside a ground combo, in pixels: 9 while free after a
# Pull and 26 in a last jump. Both come from the stun left over after recovery, so check them
# again if stun, recovery or movement values change.
BACK_OFF_AFTER_PULL = 26 * UNIT
BACK_OFF_BEFORE_PULL = 35 * UNIT
PROGRESS_SECONDS = 20


def mirrored(buttons: int) -> int:
    if buttons & (LEFT | RIGHT):
        buttons ^= LEFT | RIGHT
    return buttons


@cache
def peak(speed: int, gravity: int) -> int:
    """How much higher something moving up at this speed still goes."""
    height = 0
    while speed > 0:
        height, speed = height + speed, speed - gravity
    return height


@cache
def fall_ticks(height: int, speed: int, gravity: int) -> int:
    """Ticks until it is back on the floor."""
    ticks = 0
    while height > 0 or speed > 0:
        height, speed, ticks = height + speed, speed - gravity, ticks + 1
    return ticks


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
        for gap in (28, 34, 40, 46, 52, 58, 64, 80, 110, 140, 170, 186):
            x = {"open": 400, "opponent at wall": 946 - gap, "attacker at wall": 14}[place]
            result.append(Start(f"{place}, {gap} apart", x, gap))
            if gap <= 46:
                result.append(Start(f"{place}, {gap} apart, crouching", x, gap, crouch=True))
                for height in (10, 30, 50, 100):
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
        self.most_damage_at: dict[tuple, int] = {}
        self.damage, self.route, self.ceiling = 0, (), 0
        self.second_pull = (0, ())  # the strongest combo with two Pulls in it
        self.last_hit_repeated = False
        self.opponent_input = 0
        self.airborne_start = False
        moves = self.moves[0]
        self.cancels = [int(v) for v in moves[:, c.M_CANCELS]]
        self.length = [
            int(v) for v in moves[:, c.M_STARTUP] + moves[:, c.M_ACTIVE] + moves[:, c.M_RECOVERY]
        ]
        self.startup = {name: int(moves[number, c.M_STARTUP]) for name, number in NUMBERS.items()}
        # The ground pass: every state, what each choice there leads to, and where it began.
        self.index: dict[tuple, int] = {}
        self.edges: list[list[tuple]] = []  # (choice, damage, next state or -1, second Pull)
        self.roots: list[tuple[str, int]] = []
        self.on_route: set[int] = set()
        self.finished: list[int] = []
        self.launched: dict[int, tuple] = {}
        self.launches: dict[int, tuple] = {}
        self.start_name, self.label, self.last_report = "", "", time.perf_counter()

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
            if a[c.AIR_JUMPS] >= self.rules[c.R_AIR_JUMPS] or a[c.PREV_INPUT] & UP:
                return WAIT | AIR
            if b[c.STATE] == c.LAUNCHED:
                return WAIT | AIR | {k: v for k, v in AIR_JUMPS.items() if "back" not in k}
            return WAIT | AIR | AIR_JUMPS
        if a[c.STATE] == c.ATTACK and a[c.CONTACT] == c.TOUCHED_HIT:
            allowed = int(self.moves[a[c.TYPE], a[c.MOVE], c.M_CANCELS])
            result = dict(WAIT)
            result |= {k: v for k, v in ATTACKS.items() if allowed >> NUMBERS[k] & 1}
            if allowed >> c.CANCEL_JUMP & 1:
                result |= JUMPS
            return result
        return WAIT

    def key(self, match, fighter) -> tuple:
        """What can still happen. Whatever cannot change the future is left out or made equal,
        such as damage so far, mirror images, and walls too far away to matter."""
        a, b = fighter[0].tolist()
        flip = -a[c.SIDE]  # as if player 1 were always on the left
        half = int(self.rules[c.R_BODY_WIDTH]) // 2
        width = int(self.rules[c.R_STAGE_WIDTH])
        behind_a = a[c.X] - half if flip > 0 else width - half - a[c.X]
        behind_b = width - half - b[c.X] if flip > 0 else b[c.X] - half

        state, tick, move = a[c.STATE], a[c.STATE_TICK], a[c.MOVE]
        contact, facing, speed = a[c.CONTACT], a[c.FACING] * flip, a[c.VX] * flip
        if state in (c.IDLE, c.WALK, c.CROUCH):
            state, tick, move, contact, facing, speed = c.IDLE, 0, 0, 0, 0, 0
        elif state == c.JUMP:
            tick = move = contact = facing = 0
        elif state != c.ATTACK:
            move = contact = 0
        elif contact != c.NO_CONTACT and move == c.AIR:
            tick = 0  # only landing is left
        elif contact != c.NO_CONTACT and not self.cancels[move]:
            move, tick = -2, self.length[move] - tick  # only recovery is left

        near_a, near_b = self.walls_that_matter(a, b)

        def push(f):
            if f[c.PUSH_TICKS] == 0:
                return 0, 0, 0, 0
            return f[c.PUSH] * flip, f[c.PUSH_TICKS], f[c.PUSH_DONE], f[c.PULLED]

        return (
            state,
            tick,
            move,
            contact,
            facing,
            speed,
            a[c.Y],
            a[c.VY],
            a[c.CROUCHING],
            (a[c.AIR_JUMPS], a[c.PREV_INPUT] & UP) if state == c.JUMP else 0,
            a[c.BUFFER_BUTTON],
            *push(a),
            abs(b[c.X] - a[c.X]),
            min(behind_a, near_a),
            min(behind_b, near_b),
            b[c.STATE],
            b[c.STUN],
            b[c.Y],
            b[c.VY],
            b[c.VX] * flip,
            b[c.CROUCHING],
            *push(b),
            min(b[c.COMBO_HITS], self.floor_hits),
            b[c.COMBO_MOVES] >> c.PULL & 1,
            b[c.AIR_HITS],
            int(match[0, c.FREEZE]),
        )

    def walls_that_matter(self, a, b) -> tuple[int, int]:
        """How close each fighter must be to the wall behind them for it to change anything.

        Push that a wall stops is handed to the other fighter, so the distance between them
        changes in the same way with or without a wall (to within 1/256 pixel). The wall behind
        the opponent then matters only if player 1 could jump past them, and nobody can do that
        between two hits. The wall behind player 1 matters only if they can still back off."""
        if b[c.STATE] != c.HIT_STUN:
            return WALL_BEHIND_ATTACKER, WALL_BEHIND_OPPONENT
        pulled = b[c.COMBO_MOVES] >> c.PULL & 1
        # Until the next hit they can go back no longer than the stun lasts.
        drift = int(self.rules[c.R_JUMP_SIDEWAYS]) * (b[c.STUN] + 1)
        if a[c.Y] > 0 or a[c.STATE] == c.JUMP:
            if a[c.STATE] == c.ATTACK and a[c.VX] * a[c.SIDE] <= 0:
                drift = 0  # an air attack keeps its direction, and this one is not going back
            later = BACK_OFF_AFTER_PULL if pulled else BACK_OFF_BEFORE_PULL
            return min(later + drift, WALL_BEHIND_ATTACKER), WALL_BEHIND_OPPONENT
        attacking = a[c.STATE] == c.ATTACK and a[c.MOVE] != c.PULL
        if pulled:
            return (0 if attacking else BACK_OFF_AFTER_PULL), 0
        if attacking:
            return BACK_OFF_BEFORE_PULL, 0
        return min(BACK_OFF_BEFORE_PULL + drift, WALL_BEHIND_ATTACKER), 0

    def ground_pass(self, group: list[Start]) -> None:
        for start in group:
            self.opponent_input = DOWN if start.crouch else 0
            self.airborne_start = start.height > 0
            self.play_all(start)
        self.add_up_damage()

    def play_all(self, start: Start) -> None:
        """Play every state reachable from here once, deepest first."""
        match, fighter = self.begin(start)
        root = self.add_state(("start", start), match, fighter)
        self.roots.append((start.name, root))
        stack = [(root, match, fighter, iter(self.useful(fighter, JUMPS | ATTACKS).items()))]
        self.on_route.add(root)
        while stack:
            here, match, fighter, options = stack[-1]
            choice = next(options, None)
            if choice is None:
                stack.pop()
                self.on_route.remove(here)
                self.finished.append(here)  # everything it leads to is already in this list
                continue
            name, buttons = choice
            if fighter[0, 0, c.SIDE] > 0:  # options are written for facing right
                buttons = mirrored(buttons)
            m, f = match.copy(), fighter.copy()
            alive = self.advance(m, f, buttons)
            repeated = self.last_hit_repeated
            before = self.dealt(fighter)
            gain = max(self.dealt(f) - before, 0)
            options = None
            while alive:
                if f[0, 1, c.STATE] == c.LAUNCHED or self.too_late(f):
                    break
                if m[0, c.FREEZE] == 0:
                    options = self.upcoming(f, True)
                    if len(options) != 1:
                        break
                alive = self.advance(m, f, 0)
                repeated |= self.last_hit_repeated
                gain = max(self.dealt(f) - before, gain)  # it reads 0 once a combo is over
            launched = alive and f[0, 1, c.STATE] == c.LAUNCHED
            goes_on = alive and not launched and options and not self.too_late(f)
            child = -1
            if launched or goes_on:
                key = self.key(m, f)
                child = self.index.get(key, -1)
                if child in self.on_route:
                    raise Endless
                if child == -1:
                    child = self.add_state(key, m, f)
                    if launched:
                        self.launched[child] = (m, f)
                        self.finished.append(child)
                    else:
                        stack.append((child, m, f, iter(self.useful(f, options).items())))
                        self.on_route.add(child)
            self.edges[here].append((name, gain, child, repeated))

    def add_state(self, key, match, fighter) -> int:
        self.index[key] = len(self.edges)
        self.edges.append([])
        if time.perf_counter() - self.last_report > PROGRESS_SECONDS:
            self.last_report = time.perf_counter()
            print(f"  {self.label}: {len(self.edges)} states so far", flush=True)
        return len(self.edges) - 1

    def useful(self, fighter, options: dict[str, int]) -> dict[str, int]:
        """Leave out attacks that could not land before the opponent recovers."""
        b = fighter[0, 1]
        if b[c.COMBO_HITS] == 0:
            return options
        last = self.last_hittable(b)
        return {k: v for k, v in options.items() if self.startup.get(k, 0) + 1 <= last}

    def add_up_damage(self) -> None:
        """Every state comes after all states leading to it, so one pass is enough."""
        dealt = [-1] * len(self.edges)
        came_from: list = [None] * len(self.edges)
        for name, root in self.roots:
            dealt[root], came_from[root] = 0, (name, None)

        def route(state, last):
            names = [last] if last else []
            while came_from[state][1] is not None:
                state, name = came_from[state]
                if name:
                    names.append(name)
            return came_from[state][0], tuple(reversed(names))

        best = repeated_best = (0, 0, "")
        for state in reversed(self.finished):
            for name, gain, child, repeated in self.edges[state]:
                total = dealt[state] + gain
                best = max(best, (total, state, name))
                if repeated:
                    repeated_best = max(repeated_best, (total, state, name))
                if child >= 0 and total > dealt[child]:
                    dealt[child], came_from[child] = total, (state, name)
        self.damage, (self.start_name, self.route) = best[0], route(best[1], best[2])
        self.second_pull = (repeated_best[0], route(repeated_best[1], repeated_best[2])[1])
        for state, (match, fighter) in self.launched.items():
            most = dealt[state] + self.most_air_damage(fighter[0, 1])
            self.ceiling = max(self.ceiling, most)
            fighter[0, 1, c.COMBO_DAMAGE] = dealt[state]
            self.launches[state] = (dealt[state], match, fighter, *route(state, ""))

    def air_pass(self, launch: tuple, limit: int) -> None:
        _, match, fighter, _, route = launch
        self.explore([(match.copy(), fighter.copy(), route)], limit)

    def explore(self, waiting: list[tuple], limit: int) -> None:
        while waiting and len(self.most_damage_at) < limit:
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
            if b[c.STATE] == c.LAUNCHED:
                most = self.dealt(fighter) + self.most_air_damage(b)
                self.ceiling = max(self.ceiling, most)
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
        return fall_ticks(int(f[c.Y]), int(f[c.VY]), int(self.rules[c.R_GRAVITY]))

    def longest_fall(self, b) -> int:
        """At most how many ticks can pass between two hits before this opponent lands. Every
        pop is taken to start from the top of the one before."""
        gravity, pop = int(self.rules[c.R_GRAVITY]), int(self.rules[c.R_AIR_POP])
        top = int(b[c.Y]) + peak(abs(int(b[c.VY])), gravity)  # rising, or where it fell from
        top += peak(pop, gravity) * int(self.rules[c.R_AIR_LIMIT] - b[c.AIR_HITS])
        launch = int(self.moves[..., c.M_LAUNCH].max())
        return max(fall_ticks(top, pop, gravity), fall_ticks(0, launch, gravity))

    def last_hittable(self, b) -> int:
        """The last tick from now on which the opponent can still be hit in this combo."""
        if b[c.STATE] == c.LAUNCHED:
            return self.ticks_to_land(b) - 1
        return int(b[c.STUN])

    def soonest_hit(self, a) -> int:
        """At best, how many ticks from now player 1 can hit again. Never an overestimate."""
        startup = self.moves[a[c.TYPE], :, c.M_STARTUP]
        fastest = int(startup.min())
        state, tick = a[c.STATE], int(a[c.STATE_TICK])
        if state == c.JUMP:
            return min(1 + int(startup[c.AIR]), self.ticks_to_land(a) + 1 + fastest)
        if state == c.LANDING:
            return max(int(self.rules[c.R_LANDING_TICKS]) - tick, 1) + fastest
        if state == c.DASH:
            return max(int(self.rules[c.R_DASH_TICKS]) - tick, 1) + fastest
        if state != c.ATTACK:
            return 1 + fastest
        move = int(a[c.MOVE])
        last_active = int(startup[move]) + int(self.moves[a[c.TYPE], move, c.M_ACTIVE]) - 1
        if a[c.CONTACT] == c.NO_CONTACT and tick < last_active:
            return max(int(startup[move]) - tick, 1)
        if a[c.CONTACT] == c.TOUCHED_HIT and self.cancels[move]:
            return 1 + fastest
        if move == c.AIR:
            return self.ticks_to_land(a) + int(self.rules[c.R_LANDING_TICKS]) + fastest
        return max(self.length[move] - tick, 1) + fastest

    def too_late(self, fighter) -> bool:
        a, b = fighter[0]
        return b[c.COMBO_HITS] > 0 and self.soonest_hit(a) > self.last_hittable(b)

    def most_air_damage(self, b) -> int:
        """More than any real follow-up: every air hit left is the strongest move."""
        # Throws miss in the air, and a windup longer than any fall cannot finish in time.
        quick = self.moves[0, :, c.M_STARTUP] < self.longest_fall(b)
        strikes = [i for i in range(c.MOVE_COUNT) if i != c.THROW and quick[i]]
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
        match[0, c.TIMER] = self.rules[c.R_ROUND_TICKS] - 1  # time never runs out
        a[c.PREV_INPUT] &= UP  # every press is a new one, but a double jump needs a release
        in_combo = b[c.COMBO_HITS] > 0
        pulled_before = b[c.COMBO_MOVES] >> c.PULL & 1
        step(
            match,
            fighter,
            self.events,
            np.array([[buttons, self.opponent_input]]),
            self.rules,
            self.moves,
        )
        first = self.events[0, 0]
        self.last_hit_repeated = bool(
            pulled_before and first[c.E_KIND] == c.EV_HIT and first[c.E_MOVE] == c.PULL
        )
        if in_combo and b[c.COMBO_HITS] == 1 and first[c.E_KIND] == c.EV_HIT:
            # The opponent recovered on this very tick, so this hit starts a new combo.
            b[c.COMBO_DAMAGE] = 0
            return False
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
    began = time.perf_counter()
    search = Search(load_config(), shared)
    search.label = group[0].name
    try:
        search.ground_pass(group)
    except Endless:
        return True, group[0].name, 0, "", (), 0, (0, ()), []
    seconds = time.perf_counter() - began
    print(f"{search.label}: done, {len(search.edges)} states, {seconds:.0f} s", flush=True)
    launches = sorted(search.launches.values(), key=lambda launch: -launch[0])
    return (
        False,
        group[0].name,
        search.damage,
        search.start_name,
        search.route,
        search.ceiling,
        search.second_pull,
        launches[:AIR_LAUNCHES],
    )


def search_air(launch):
    search = Search(load_config(), shared)
    search.air_pass(launch, AIR_POSITIONS)
    return search.damage, launch[3], search.route


def groups() -> list[list[Start]]:
    """Starts that share positions are searched together. With the attacker at the wall they
    share few, because the room behind them matters, so those run side by side instead."""
    found = {}
    for start in starts():
        at_wall = start.x == 14
        alone = start.gap if at_wall else 0
        key = (at_wall, alone, start.x == 400, start.crouch, start.height)
        found.setdefault(key, []).append(start)
    return sorted(found.values(), key=lambda group: group[0].height)


def main() -> int:
    processes = max((os.cpu_count() or 4) - 2, 1)
    with Pool(processes, initializer=share, initargs=(Value("q", 0),)) as pool:
        ground = pool.map(search_ground, groups(), chunksize=1)
        launches = sorted((x for r in ground for x in r[7]), key=lambda launch: -launch[0])
        air = pool.map(search_air, launches[:AIR_LAUNCHES], chunksize=1)
    endless = [result[1] for result in ground if result[0]]
    ceiling = max(result[5] for result in ground)
    pulls, pull_route = max(result[6] for result in ground)
    damage, name, route = max([(r[2], r[3], r[4]) for r in ground] + air)
    print(f"{len(starts())} starts, {len(air)} launches played on")
    print(f"strongest combo found: {damage}, {name}: {' > '.join(route)}")
    print(f"ceiling: {ceiling}")
    print(f"strongest ground combo with a second Pull: {pulls}, {' > '.join(pull_route)}")
    for name in endless:
        print(f"ENDLESS, from the group starting with: {name}")
    failed = bool(endless) or max(ceiling, damage) > DAMAGE_LIMIT
    print("FAILED" if failed else f"no combo over {DAMAGE_LIMIT}, none endless")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
