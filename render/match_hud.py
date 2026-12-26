"""Health bars, round wins, timer and messages, all read from the match state."""

from render.boxes import PLAYER_COLORS
from render.viewport import GAME_WIDTH
from sim import columns as c

BAR_WIDTH = 196
METER_WIDTH = 100
METER_COLOR = (0.15, 0.7, 0.7, 1.0)
METER_FULL = (1.0, 0.75, 0.25, 1.0)
NAMES = {c.PLAYER_1: "PLAYER 1", c.PLAYER_2: "PLAYER 2"}


def bars(match, fighter, rules, health):
    """Rectangles in game pixels. Bars drain toward the middle of the screen. health is what to
    show, which can trail the real value for a moment after healing."""
    result = []
    for p in range(2):
        left = 8 if p == 0 else GAME_WIDTH - 8 - BAR_WIDTH
        fill = round(BAR_WIDTH * health[p] / int(rules[c.R_HEALTH]))
        start = left + BAR_WIDTH - fill if p == 0 else left
        result.append(((left - 1, 7, BAR_WIDTH + 2, 12), (0.85, 0.85, 0.9, 1.0)))
        result.append(((left, 8, BAR_WIDTH, 10), (0.16, 0.08, 0.12, 1.0)))
        result.append(((start, 8, fill, 10), (*PLAYER_COLORS[p], 1.0)))
        full = int(fighter[p, c.METER]) == int(rules[c.R_METER_MAX])
        fill = METER_WIDTH * int(fighter[p, c.METER]) // int(rules[c.R_METER_MAX])
        meter_left = left if p == 0 else left + BAR_WIDTH - METER_WIDTH
        start = meter_left if p == 0 else meter_left + METER_WIDTH - fill
        result.append(((meter_left, 22, METER_WIDTH, 5), (0.16, 0.12, 0.2, 1.0)))
        result.append(((start, 22, fill, 5), METER_FULL if full else METER_COLOR))
        half = meter_left + METER_WIDTH // 2  # enough for the beam
        result.append(((half, 21, 1, 7), (1.0, 1.0, 1.0, 0.8)))
        wins = int(match[c.WINS_1 + p])
        for i in range(int(rules[c.R_WINS_NEEDED])):
            x = left + BAR_WIDTH - 8 - i * 11 if p == 0 else left + i * 11
            color = (1.0, 0.82, 0.3, 1.0) if i < wins else (0.3, 0.28, 0.4, 1.0)
            result.append(((x, 22, 8, 5), color))
    return result


def texts(match, fighter, rules, paused: bool, note: str = ""):
    """(text, centre x, top y, size) in game pixels."""
    seconds = -(-int(match[c.TIMER]) // c.TICKS_PER_SECOND)  # round up
    result = [(str(seconds), GAME_WIDTH // 2, 7, 22)]
    for p in range(2):  # the hits player p is landing are counted on the opponent
        hits = int(fighter[1 - p, c.COMBO_HITS])
        if hits > 1:
            label = f"{hits} hits  {int(fighter[1 - p, c.COMBO_DAMAGE])}"
            result.append((label, 60 if p == 0 else GAME_WIDTH - 60, 40, 16))
    owner = int(match[c.DOMAIN_OWNER])
    if owner != c.NOBODY:
        left = int(match[c.DOMAIN_LEFT]) / c.TICKS_PER_SECOND
        result.append((f"{NAMES[owner]} DOMAIN  {left:.1f}", GAME_WIDTH // 2, 46, 16))
    phase, last = int(match[c.PHASE]), int(match[c.ROUND_RESULT])
    message = ""
    if phase == c.PAUSE:
        message = f"{NAMES[last]} WINS THE ROUND" if last != c.DRAW else "DRAW - REPLAY ROUND"
    elif phase == c.OVER:
        winner = int(match[c.WINNER])
        message = f"{NAMES[winner]} WINS THE MATCH" if winner != c.DRAW else "THE MATCH IS A DRAW"
        result.append(("Press R for a new match", GAME_WIDTH // 2, 92, 14))
        if note:
            result.append((note, GAME_WIDTH // 2, 130, 12))
    elif int(match[c.TIMER]) > int(rules[c.R_ROUND_TICKS]) - c.TICKS_PER_SECOND:
        message = f"ROUND {int(match[c.ROUND])}"
    if message:
        result.append((message, GAME_WIDTH // 2, 66, 24))
    if paused:
        result.append(("PAUSED - P to resume, O to step", GAME_WIDTH // 2, 112, 14))
    return result
