"""Draw Big Orb Guy: an original character, about 56 pixels tall on 96 x 96 canvases.

Each pose is a small skeleton. Limbs are shaded capsules, and the head is a hand-placed pixel map.
Writes one sprite sheet per player color and a file naming each frame.

Run with: uv run python -m tools.draw_big_orb_guy
"""

import json
import math
from pathlib import Path

import numpy as np
import pygame

FOLDER = Path(__file__).resolve().parent.parent / "skins" / "big_orb_guy"
CELL = 96
FLOOR = 92  # canvas row of the floor
COLUMNS = 10
YY, XX = np.mgrid[0:CELL, 0:CELL] + 0.5

OUTLINE = (14, 10, 22)
SKIN = ((186, 124, 98), (236, 180, 144), (250, 208, 174))  # dark, middle, light
HAIR = ((92, 10, 34), (150, 20, 46), (206, 48, 62))
TROUSERS = ((44, 44, 66), (70, 70, 98), (100, 102, 132))
BOOTS = ((104, 78, 56), (158, 122, 80), (212, 176, 112))
GOLD = (255, 208, 64)
BLACK_JACKET = ((30, 28, 42), (54, 52, 72), (108, 106, 138))
WHITE_JACKET = ((142, 146, 172), (212, 216, 230), (252, 252, 255))
WHITE_SHIRT = ((158, 160, 184), (222, 224, 236), (255, 255, 255))
BLACK_SHIRT = ((22, 20, 30), (42, 40, 56), (84, 82, 108))
LOOKS = {
    "player_1": {"jacket": BLACK_JACKET, "shirt": WHITE_SHIRT},
    "player_2": {"jacket": WHITE_JACKET, "shirt": BLACK_SHIRT},
}
ORBS = {
    "orb_green": ((18, 110, 62), (58, 214, 112), (206, 255, 214)),
    "orb_blue": ((26, 62, 158), (66, 140, 255), (208, 232, 255)),
    "orb_red": ((142, 18, 34), (244, 62, 62), (255, 208, 196)),
}

# K outline, d h l hair, s S t skin, e eye, w teeth, . nothing. All face right.
HEADS = {
    "calm": """
.......KKKKKK....
..KK.KKhhhllhKK..
.KhhKhhhhllllhhK.
..KdhhhhllllhhhhK
KKdhhhhhhhhhhhhhK
KhddhhhhhdhhhdhhK
.KdddhhhdShhdSdhK
KKdhhhhdSSSdSSSK.
KhddhhdSKKKSSKKK.
.KKddhsSSeKSSeKK.
..KdddsSSSSSStSK.
...KKKsSSSSSSStK.
.....KssSSSKKSK..
......KssSSSSK...
.......KKKKKK....
""",
    "hurt": """
.....KKKKKKK.....
..KKKhhhhllhKK...
.KhhhhhhllllhhK..
KhdhhhhllllhhhhK.
.KdhhhhhhhhhhhhhK
KhddhhhhhdhhhdhhK
KKdddhhhdShhdSdhK
.KdhhhhdSSSdSSSK.
KhddhhdKKSSSSKKK.
.KKddhsSKKSSKKSK.
..KdddsSSSSSStSK.
...KKKsSSSKKKKtK.
.....KssSSKwwKK..
......KssSSKKK...
.......KKKKKK....
""",
    "back": """
....KKKKKKK......
..KKhhllhhhKKKK..
.KhhllllhhhhhhhK.
KhhlllhhhhhhhhKK.
KhhhhhhhhhhhhdhK.
KhhhhhhhhdhhhddhK
KhhdhhhhhdhhhddK.
KhhdhhhdhhhhdddhK
.KhddhhdhhhhdddK.
.KhddhhdhhdhddhK.
..KdddhddhdddKK..
...KKdddddddK....
.....KsssssK.....
.....KssSSsK.....
......KKKKK......
""",
    "up": """
...KKKKKKK.......
.KKhhhllhhKK.....
KhhhhllllhhhKK...
KhhhhllhhhhShhK..
KhdhhhhhhhSSSSKK.
KhddhhhhdSSeKSSK.
.KdddhhdSSKKSSeK.
KhdddhdsSSSSSSKK.
.KKddddsSSSSStSK.
...KdddssSSSSSK..
....KKKssSSKKK...
......KsssSSK....
.......KKKKK.....
""",
}


class Canvas:
    def __init__(self, look, anchor):
        self.image = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        self.look = look
        self.anchor = anchor
        self.side = 1  # -1 mirrors the body, but not the head

    def point(self, at):
        """Forward and up from the feet, to canvas x and y."""
        return self.anchor + at[0] * self.side, FLOOR - at[1]

    def paint(self, mask, tones, light):
        """Outline a shape, then fill it. light is -1 for shaded to 1 for lit."""
        edge = mask.copy()
        edge[1:] |= mask[:-1]
        edge[:-1] |= mask[1:]
        edge[:, 1:] |= mask[:, :-1]
        edge[:, :-1] |= mask[:, 1:]
        self.image[edge] = (*OUTLINE, 255)
        self.fill(mask, tones, light)

    def fill(self, mask, tones, light):
        for tone, chosen in zip(
            tones, (light < -0.25, (light >= -0.25) & (light <= 0.5), light > 0.5), strict=True
        ):
            self.image[mask & chosen] = (*tone, 255)

    def limb(self, points, widths, tones):
        """Capsules joined end to end, sharing one outline."""
        mask = np.zeros((CELL, CELL), dtype=bool)
        light = np.zeros((CELL, CELL))
        nearest = np.full((CELL, CELL), np.inf)
        for i in range(len(points) - 1):
            ax, ay = self.point(points[i])
            bx, by = self.point(points[i + 1])
            dx, dy = bx - ax, by - ay
            along = np.clip(((XX - ax) * dx + (YY - ay) * dy) / max(dx * dx + dy * dy, 0.01), 0, 1)
            radius = widths[i] + (widths[i + 1] - widths[i]) * along
            ox, oy = XX - (ax + dx * along), YY - (ay + dy * along)
            out = np.hypot(ox, oy) / radius
            closer = out < nearest
            nearest = np.where(closer, out, nearest)
            light = np.where(closer, (ox * 0.55 - oy * 0.85) / radius, light)
            mask |= out <= 1
        self.paint(mask, tones, light)

    def shape(self, points, tones, light=0.0, outline=True):
        """A filled polygon, lit more toward its front edge."""
        corners = [self.point(p) for p in points]
        mask = np.zeros((CELL, CELL), dtype=bool)
        for i, (ax, ay) in enumerate(corners):
            bx, by = corners[i - 1]
            crosses = (ay > YY) != (by > YY)
            with np.errstate(divide="ignore", invalid="ignore"):
                mask ^= crosses & (XX < (bx - ax) * (YY - ay) / (by - ay) + ax)
        if not mask.any():
            return mask
        left, right = XX[mask].min(), XX[mask].max()
        across = (XX - left) / max(right - left, 1) * 1.6 - 0.8 + light
        if outline:
            self.paint(mask, tones, across)
        else:
            self.fill(mask, tones, across)
        return mask

    def head(self, kind, centre, turn):
        rows = HEADS[kind].strip("\n").split("\n")
        height, width = len(rows), len(rows[0])
        colors = {
            "K": OUTLINE,
            "d": HAIR[0],
            "h": HAIR[1],
            "l": HAIR[2],
            "s": SKIN[0],
            "S": SKIN[1],
            "t": SKIN[2],
            "e": GOLD,
            "w": (244, 240, 236),
        }
        cx, cy = self.point(centre)
        angle = math.radians(turn)  # clockwise, so a positive turn nods forward
        ox, oy = XX - round(cx), YY - round(cy)
        u = np.floor(ox * math.cos(angle) + oy * math.sin(angle) + width / 2).astype(int)
        v = np.floor(-ox * math.sin(angle) + oy * math.cos(angle) + height / 2).astype(int)
        for y, x in zip(*np.nonzero((u >= 0) & (u < width) & (v >= 0) & (v < height)), strict=True):
            color = colors.get(rows[v[y, x]][u[y, x]])
            if color:
                self.image[y, x] = (*color, 255)


def joint(start, end, upper, lower, bend):
    """Where the elbow or knee goes. Limbs stretch a little when the target is far."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    distance = max(math.hypot(dx, dy), 0.01)
    scale = max(distance / (upper + lower) * 1.001, 1.0)
    upper, lower = upper * scale, lower * scale
    along = (upper**2 - lower**2 + distance**2) / (2 * distance)
    side = math.sqrt(max(upper**2 - along**2, 0)) * bend
    ux, uy = dx / distance, dy / distance
    # Knees and elbows rest on the floor, never under it.
    return start[0] + ux * along + uy * side, max(start[1] + uy * along - ux * side, 3.6)


def draw(
    look,
    hip=(0, 25),
    lean=0,  # degrees forward
    near_hand=None,  # None keeps the hand in its pocket
    far_hand=None,
    near_foot=(5, 0),
    far_foot=(-5, 0),
    near_toe=0,  # degrees the foot points up
    far_toe=0,
    head="calm",
    nod=0,
    neck=(0, 0),
    tail=(-3, 0),  # how far the coat tails swing back and lift
    back=False,  # seen from behind
    elbow=1,
    far_elbow=None,
    turned=False,  # the body faces away while the head does not
    knee=1,
    near_open=False,
    far_open=False,
    anchor=48,
    leg_first=False,  # the near leg in front of the coat, for kicks
):
    c = Canvas(look, anchor)
    c.side = -1 if turned else 1
    jacket, shirt = look["jacket"], look["shirt"]
    angle = math.radians(lean)
    up, forward = (math.sin(angle), math.cos(angle)), (math.cos(angle), -math.sin(angle))

    def body(u, f):
        return hip[0] + up[0] * u + forward[0] * f, hip[1] + up[1] * u + forward[1] * f

    def leg(foot, toe, root):
        ankle = (foot[0], foot[1] + 3)
        bent = joint(root, ankle, 12, 11.5, -knee)
        c.limb([root, bent, ankle], [4.3, 3.5, 2.6], TROUSERS)
        turn = math.radians(toe)
        tip = (foot[0] + 5.5 * math.cos(turn), foot[1] + 2 + 5.5 * math.sin(turn))
        c.limb([(foot[0] - 1, foot[1] + 2.4), tip], [2.6, 2.0], BOOTS)

    def arm(hand, shoulder, is_open, elbow):
        if hand is None:
            pocket = body(1, 4 if shoulder is near_shoulder else 7)
            bent = joint(shoulder, pocket, 10, 9.5, elbow)
            c.limb([shoulder, bent, pocket], [3.6, 3.1, 2.8], jacket)
            return
        bent = joint(shoulder, hand, 9.5, 9.5, elbow)
        dx, dy = hand[0] - bent[0], hand[1] - bent[1]
        size = max(math.hypot(dx, dy), 0.01)
        cuff = (hand[0] - dx / size * 3, hand[1] - dy / size * 3)
        c.limb([shoulder, bent, cuff], [3.6, 3.1, 2.9], jacket)
        c.limb([hand, hand], [2.7, 2.7], SKIN)
        if is_open:
            tip = (hand[0] + dx / size * 3, hand[1] + dy / size * 3 + 1)
            c.limb([hand, tip], [2.2, 1.3], SKIN)

    near_shoulder, far_shoulder = body(16, -1), body(16, 4)
    near_hip, far_hip = body(0, -1), body(0, 2)
    tail_x, tail_y = tail
    # Back to front.
    arm(far_hand, far_shoulder, far_open, elbow if far_elbow is None else far_elbow)
    c.shape(
        [
            body(4, -5),
            body(4, 3),
            body(-9, 2 + tail_x * 0.5),
            (body(-12, -5)[0] + tail_x * 1.6, body(-12, -5)[1] + tail_y),
        ],
        [jacket[0], jacket[0], jacket[1]],
    )
    leg(far_foot, far_toe, far_hip)
    if not leg_first:
        leg(near_foot, near_toe, near_hip)
    c.shape(
        [
            body(18, -5),
            body(19, 1),
            body(18, 6),
            body(9, 7),
            body(-1, 6),
            body(-1, -5),
            body(9, -5),
        ],
        jacket,
    )
    if not back:  # an open front with a shirt, and a gold clasp
        c.shape(
            [body(18, 2), body(17, 6), body(8, 7), body(0, 6), body(0, 4), body(10, 3)],
            shirt,
            0.4,
            outline=False,
        )
        c.shape([body(1, 2), body(1, 7), body(-1, 7), body(-1, 2)], [GOLD] * 3, outline=False)
    c.shape(
        [
            body(3, -6),
            body(3, 2),
            body(-8, 1 + tail_x * 0.3),
            (body(-10, -6)[0] + tail_x, body(-10, -6)[1] + tail_y),
        ],
        jacket,
        -0.2,
    )
    if leg_first:
        leg(near_foot, near_toe, near_hip)
    # A tall collar behind the jaw.
    c.shape([body(16, -5), body(22, -6), body(20, 1), body(16, 4)], jacket, 0.3)
    top = body(25.5, 1.5)
    c.head(head, (top[0] + neck[0], top[1] + neck[1]), lean * 0.4 + nod)
    arm(near_hand, near_shoulder, near_open, elbow)
    c.image[FLOOR + 1 :] = 0
    return c.image


def orb(tones):
    """5 pixels across, with a bright spot."""
    image = np.zeros((CELL, CELL, 4), dtype=np.uint8)
    out = np.hypot(XX - 48.5, YY - 48.5)
    light = ((XX - 48.5) - (YY - 48.5)) / 5
    image[out <= 2.7] = (*tones[0], 255)
    image[(out <= 2.7) & (light > -0.35)] = (*tones[1], 255)
    image[(out <= 1.9) & (light > 0.25)] = (*tones[2], 255)
    return image


# fmt: off
def poses() -> dict[str, dict]:
    p = {}
    for i, sink in enumerate((0, 0.5, 1, 0.5)):  # slow breathing, weight on the back leg
        p[f"idle_{i}"] = dict(
            hip=(-1, 25 - sink), lean=-3, near_foot=(6, 0), far_foot=(-5, 0), tail=(-3 - sink, 0)
        )
    for i in range(6):  # an unhurried stroll
        t = i / 6 * math.tau
        p[f"walk_{i}"] = dict(
            hip=(0, 25 - 0.8 * abs(math.sin(t))),
            lean=-2,
            near_foot=(9 * math.cos(t), max(0, 4 * math.sin(-t))),
            far_foot=(-9 * math.cos(t), max(0, 4 * math.sin(t))),
            near_toe=12 if math.cos(t) > 0.6 else 0,
            tail=(-4 + 1.5 * math.sin(t), 1),
        )
    p["crouch"] = dict(hip=(-3, 12), lean=8, near_foot=(7, 0), far_foot=(-7, 0), tail=(-5, 8),
                       neck=(0, -4))
    p["block"] = dict(hip=(-3, 24), lean=-8, near_hand=(11, 44), near_open=True, near_foot=(7, 0),
                      far_foot=(-9, 0))
    p["block_low"] = dict(hip=(-5, 12), lean=2, near_hand=(11, 27), near_open=True,
                          near_foot=(7, 0), far_foot=(-9, 0), tail=(-5, 8), neck=(0, -4))
    p["jump_up"] = dict(hip=(0, 28), lean=4, near_foot=(6, 11), far_foot=(-4, 2), far_toe=-50,
                        near_toe=-15, tail=(-3, -3))
    p["jump_down"] = dict(hip=(0, 27), lean=-4, near_foot=(5, 4), far_foot=(-5, 9), far_toe=-30,
                          near_toe=-15, tail=(-5, 9))
    p["double_0"] = dict(hip=(0, 26), lean=6, near_foot=(7, 7), far_foot=(-2, 0), near_toe=0,
                         near_hand=(-12, 38), tail=(-3, 2))
    p["double_1"] = dict(hip=(0, 28), lean=-6, near_foot=(9, 12), far_foot=(-5, 1), far_toe=-60,
                         near_hand=(-15, 44), near_open=True, tail=(-4, -4))
    for i in range(2):  # an upright glide, barely lifting his feet
        p[f"dash_{i}"] = dict(hip=(1, 25), lean=10, near_foot=(-6, 1), far_foot=(-12, 3),
                              far_toe=-35, near_toe=-15, nod=-8, tail=(-9 - 2 * i, 5 + 2 * i),
                              far_hand=(13, 30) if i else None)
        p[f"dash_back_{i}"] = dict(hip=(-2, 25), lean=-14, near_foot=(10, 1), far_foot=(5, 0),
                                   near_toe=20, nod=10, tail=(4 + i, 3 + i))
        p[f"air_dash_{i}"] = dict(  # leaning back as if in an armchair
            hip=(-2, 22), lean=-38, near_foot=(18, 18 + i), far_foot=(14, 11), near_toe=35,
            far_toe=20, nod=22, near_hand=(-20, 26 - i), near_open=True, tail=(-7, 4 + i),
        )
        p[f"air_dash_back_{i}"] = dict(
            hip=(0, 25), lean=20, near_foot=(12, 12), far_foot=(6, 7 + i), near_toe=10,
            nod=-14, tail=(6, 6 + i),
        )
    p["land"] = dict(hip=(-1, 19), lean=8, near_foot=(7, 0), far_foot=(-7, 0), tail=(-4, 7),
                     neck=(0, -1))
    # Light: a quick jab
    p["light_startup"] = dict(hip=(0, 25), lean=2, near_hand=(4, 37), near_foot=(7, 0),
                              far_foot=(-7, 0), elbow=1)
    p["light_active"] = dict(hip=(4, 24), lean=12, near_hand=(37, 35), near_foot=(13, 0),
                             far_foot=(-9, 0), nod=-6, tail=(-7, 2), anchor=40)
    p["light_recovery"] = dict(hip=(2, 25), lean=5, near_hand=(17, 36), near_foot=(9, 0),
                               far_foot=(-7, 0), tail=(-5, 1))
    # Heavy: a lazy spinning kick, hands in pockets throughout
    p["heavy_startup_0"] = dict(hip=(-2, 24), lean=6, near_foot=(3, 0), far_foot=(-4, 0),
                                head="calm", tail=(5, 3))
    p["heavy_startup_1"] = dict(hip=(0, 25), lean=-4, near_foot=(-9, 8), far_foot=(2, 0),
                                near_toe=-30, head="back", back=True, tail=(-8, 6))
    p["heavy_active"] = dict(hip=(5, 28), lean=-26, near_foot=(44, 33), far_foot=(-1, 0),
                             near_toe=65, nod=16, tail=(-9, 9), leg_first=True, anchor=36)
    p["heavy_recovery_0"] = dict(hip=(2, 26), lean=-14, near_foot=(24, 17), far_foot=(-2, 0),
                                 near_toe=30, nod=8, tail=(-7, 5), leg_first=True)
    p["heavy_recovery_1"] = dict(hip=(0, 25), lean=-2, near_foot=(11, 2), far_foot=(-4, 0),
                                 near_toe=10, tail=(-5, 2))
    # Low: a leg sweep
    p["low_startup"] = dict(hip=(-5, 13), lean=16, near_foot=(-10, 1), far_foot=(3, 0),
                            far_hand=(8, 5), tail=(-6, 8), neck=(0, -3))
    p["low_active"] = dict(hip=(0, 12), lean=-22, near_foot=(38, 3), far_foot=(3, 0), near_toe=50,
                           near_hand=(-15, 5), tail=(-9, 8), neck=(0, -3), nod=14, leg_first=True,
                           anchor=40)
    p["low_recovery"] = dict(hip=(-2, 13), lean=2, near_foot=(16, 1), far_foot=(-3, 0),
                             tail=(-6, 8), neck=(0, -3), near_toe=10)
    # Launcher: an uppercut
    p["launcher_startup"] = dict(hip=(0, 17), lean=24, near_hand=(-4, 18), near_foot=(9, 0),
                                 far_foot=(-8, 0), tail=(-6, 6), nod=-10, elbow=1)
    p["launcher_active"] = dict(hip=(6, 28), lean=12, far_hand=(32, 62), near_foot=(9, 0),
                                far_foot=(-5, 6), far_toe=-40, near_toe=0, tail=(-5, -4),
                                head="up", far_elbow=-1, neck=(-3, 0))
    p["launcher_recovery_0"] = dict(hip=(4, 27), lean=2, far_hand=(23, 57), near_foot=(8, 0),
                                    far_foot=(-6, 1), tail=(-4, 6), head="up", far_elbow=-1,
                                    neck=(-2, 0))
    p["launcher_recovery_1"] = dict(hip=(1, 24), lean=0, near_hand=(13, 36), near_foot=(7, 0),
                                    far_foot=(-6, 0), tail=(-4, 3))
    # Air attack: both fists smashed down toward the ground
    p["air_startup"] = dict(hip=(-2, 26), lean=-26, near_hand=(-24, 55), far_hand=(-20, 59),
                            near_foot=(7, 13), far_foot=(-6, 9), far_toe=-40, tail=(-5, 6),
                            elbow=-1, nod=8)
    p["air_active"] = dict(hip=(0, 27), lean=48, near_hand=(33, 6), far_hand=(35, 11),
                           near_foot=(-9, 15), far_foot=(-15, 20), far_toe=-50, near_toe=-60,
                           tail=(-9, 14), nod=-16, anchor=40)
    p["air_recovery"] = dict(hip=(0, 26), lean=26, near_hand=(17, 14), far_hand=(20, 18),
                             near_foot=(-2, 8), far_foot=(-9, 12), far_toe=-40, near_toe=-30,
                             tail=(-7, 10), nod=-6)
    # Throw: reach, grab, toss over
    p["throw_startup"] = dict(hip=(2, 24), lean=10, far_hand=(18, 38), far_open=True,
                              near_hand=(6, 31), near_open=True, near_foot=(9, 0),
                              far_foot=(-7, 0), tail=(-5, 2))
    p["throw_active"] = dict(hip=(5, 24), lean=14, far_hand=(30, 42), far_open=True,
                             near_hand=(30, 35), near_open=True, near_foot=(13, 0),
                             far_foot=(-8, 0), tail=(-7, 3), nod=-8, anchor=42)
    p["throw_toss"] = dict(hip=(3, 25), lean=-10, near_hand=(27, 50), near_open=True,
                           near_foot=(11, 0), far_foot=(-7, 0), tail=(-3, 5), elbow=-1)
    p["throw_recovery"] = dict(hip=(0, 25), lean=-3, near_hand=(13, 30), near_open=True,
                               near_foot=(7, 0), far_foot=(-6, 0), tail=(-4, 1))
    # Powers
    p["restore_windup_0"] = dict(hip=(-1, 25), lean=-6, head="up", near_foot=(6, 0),
                                 far_foot=(-6, 0), far_hand=(15, 46), far_open=True)
    p["restore_windup_1"] = dict(hip=(-1, 25), lean=-10, head="up", near_foot=(6, 0),
                                 far_foot=(-6, 0), far_hand=(15, 56), far_open=True, far_elbow=-1,
                                 tail=(-4, 4))
    p["restore_recovery"] = dict(hip=(-1, 25), lean=-2, near_foot=(6, 0), far_foot=(-6, 0),
                                 near_hand=(9, 38), near_open=True, tail=(-5, 5), nod=8)
    p["beam_windup_0"] = dict(hip=(-2, 25), lean=-6, near_hand=(12, 33), near_open=True,
                              near_foot=(8, 0), far_foot=(-8, 0), tail=(-5, 3))
    p["beam_windup_1"] = dict(hip=(-4, 24), lean=-12, near_hand=(9, 35), near_open=True,
                              near_foot=(9, 0), far_foot=(-10, 0), tail=(-8, 7))
    p["beam_active"] = dict(hip=(-1, 24), lean=2, near_hand=(21, 32), near_open=True,
                            near_foot=(9, 0), far_foot=(-11, 0), tail=(-11, 10))
    p["beam_recovery"] = dict(hip=(-1, 25), lean=-3, near_hand=(15, 27), near_open=True,
                              near_foot=(8, 0), far_foot=(-7, 0), tail=(-5, 3))
    p["domain_raise"] = dict(hip=(-1, 25), lean=-4, far_hand=(13, 55), near_foot=(6, 0),
                             far_foot=(-6, 0), tail=(-4, 2), far_elbow=-1)
    p["domain_snap"] = dict(hip=(-1, 25), lean=-6, far_hand=(14, 61), far_open=True,
                            near_foot=(6, 0), far_foot=(-6, 0), tail=(-9, 9), far_elbow=-1)
    p["domain_recovery"] = dict(hip=(-1, 25), lean=-4, near_hand=(12, 40), near_open=True,
                                near_foot=(6, 0), far_foot=(-6, 0), tail=(-6, 5))
    # Hurt
    p["hurt_0"] = dict(hip=(-4, 23), lean=-22, near_hand=(-17, 33), far_hand=(12, 47),
                       near_foot=(7, 0), far_foot=(-9, 0), head="hurt", nod=-14, tail=(5, 4))
    p["hurt_1"] = dict(hip=(-3, 23), lean=14, near_hand=(5, 25), far_hand=(8, 27),
                       near_foot=(6, 0), far_foot=(-9, 0), head="hurt", nod=12, tail=(-3, 2))
    p["launched_0"] = dict(hip=(0, 24), lean=-62, near_hand=(-6, 50), far_hand=(-2, 52),
                           near_foot=(20, 33), far_foot=(17, 24), near_toe=70, far_toe=60,
                           head="hurt", nod=-10, tail=(2, -4), elbow=-1)
    p["launched_1"] = dict(hip=(3, 30), lean=-108, near_hand=(-24, 40), far_hand=(-21, 42),
                           near_foot=(18, 42), far_foot=(20, 33), near_toe=80, far_toe=70,
                           head="hurt", nod=-12, tail=(4, -6), elbow=-1)
    p["down"] = dict(hip=(5, 6), lean=-86, near_hand=(3, 3), far_hand=(-22, 4),
                     near_foot=(27, 3), far_foot=(26, 1), near_toe=70, far_toe=60, head="hurt",
                     nod=-6, tail=(5, 8), elbow=-1)
    p["defeated"] = dict(hip=(5, 6), lean=-88, near_hand=(-26, 3), far_hand=(-6, 2),
                         near_foot=(28, 1), far_foot=(17, 0), near_toe=75, head="hurt", nod=-6,
                         tail=(5, 8), elbow=-1)
    p["get_up_0"] = dict(hip=(-3, 9), lean=-20, near_hand=(-17, 2), near_foot=(14, 0),
                         far_foot=(8, 0), tail=(-4, 9), neck=(0, -2))
    p["get_up_1"] = dict(hip=(-2, 18), lean=16, near_foot=(7, 0), far_foot=(-6, 0),
                         near_hand=(9, 21), tail=(-4, 7), neck=(0, -2))
    # Win: turns away, then glances back
    p["win_0"] = dict(hip=(0, 25), lean=-2, near_foot=(4, 0), far_foot=(-4, 0), head="back",
                      turned=True, back=True, tail=(-5, 3))
    p["win_1"] = dict(hip=(0, 25), lean=-7, near_foot=(6, 0), far_foot=(-4, 0), turned=True,
                      tail=(-7, 4), nod=6)
    return p
# fmt: on


def save(pixels: np.ndarray, path: Path) -> None:
    height, width = pixels.shape[:2]
    pygame.image.save(pygame.image.frombytes(pixels.tobytes(), (width, height), "RGBA"), path)


def main() -> None:
    chosen = poses()
    names = [*chosen, *ORBS]
    rows = -(-len(names) // COLUMNS)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for player, look in LOOKS.items():
        sheet = np.zeros((rows * CELL, COLUMNS * CELL, 4), dtype=np.uint8)
        for i, name in enumerate(names):
            cell = orb(ORBS[name]) if name in ORBS else draw(look, **chosen[name])
            y, x = divmod(i, COLUMNS)
            sheet[y * CELL : (y + 1) * CELL, x * CELL : (x + 1) * CELL] = cell
        save(sheet, FOLDER / f"{player}.png")
    frames = {
        name: {
            "x": i % COLUMNS * CELL,
            "y": i // COLUMNS * CELL,
            "anchor": chosen.get(name, {}).get("anchor", 48),  # canvas column of his middle
        }
        | ({"base": 48} if name in ORBS else {})  # orbs are placed by their centre
        for i, name in enumerate(names)
    }
    skin = {"name": "Big Orb Guy", "cell": CELL, "floor": FLOOR, "frames": frames}
    (FOLDER / "skin.json").write_text(json.dumps(skin, indent=1) + "\n")
    print(f"{len(names)} frames")


if __name__ == "__main__":
    main()
