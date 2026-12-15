"""Khayaal (Acoustic): a dance film drawn entirely by code.

Design: docs/superpowers/specs/2026-12-15-khayaal-animation-design.md

Run:  python khayaal_animation.py                       -> renders the mp4
      python khayaal_animation.py --stills DIR 6 24.5   -> saves stills at those song times
"""

import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONG = os.path.join(ROOT, "audio", "input", "MITRAZ, Anmol A - Khayaal (Acoustic).mp3")
OUT = os.path.join(ROOT, "audio", "output", "Khayaal animation 4K.mp4")

W, H, FPS = 1280, 720, 24                 # stage coordinates
SS = 4                                    # draw at 4x, then scale down to 4K for smooth lines
OW, OH = 3840, 2160
K = OW / W
Q = K / 1.5                               # for sizes first tuned at 1080p
END = 49.66                               # length of the song
BEAT = 60 / 87.2
FATHER_BEARD = False                       # an old white beard on the father (taken out by request)
PARTNER = "woman"                         # the white figure: "woman" or "father"
FIRST = 5.45                              # first sung line
GROUND, UNIT = 600, 3.3                   # floor line, stage px per figure unit

# times are the caption changes in the song video
CAPTIONS = [
    (5.45, 8.20, "Soone-soone khwaaboon mein", "In lonely, lonely dreams"),
    (8.20, 10.10, "khoye-khoye hum", "lost and adrift"),
    (10.85, 13.70, "Tere hi khayaalon se", "just thoughts of you"),
    (13.70, 15.85, "akhiyaan hain nam", "leave my eyes wet"),
    (16.45, 19.10, "Kaisa yeh khumaar hai", "What is this haze"),
    (19.10, 21.20, "jab se ho tum", "ever since you came?"),
    (21.20, 23.90, "Dil ko ik pal mile", "One moment my heart is found"),
    (23.90, 26.60, "aur ik pal mein gum", "the next it's lost"),
    (26.60, 30.35, "Rabba, mainu samjaavaan tu", "O God, make me understand."),
    (30.35, 33.15, "Chhadd teri baanhaan nu", "If I leave your arms,"),
    (33.15, 36.65, "Kitthe, oh, kitthe main phiraan?", "where, oh, where would I wander?"),
    (37.65, 41.35, "Ajj baarishaan de naal tu", "Today, along with the rains, you"),
    (41.35, 44.05, "Jag se faraar yoon", "run away from the world, just like that,"),
    (44.05, 48.20, "Hoke mujh mein barsa", "and pour yourself down into me."),
]

# ---------------------------------------------------------------- poses
# joint: (x, height above floor) in figure units; a standing figure is ~95 tall
J = ["head", "neck", "hip", "ea", "ha", "eb", "hb", "ka", "fa", "kb", "fb"]


def pose(*pts):
    return np.array(pts, float)


M_CURLED = pose((10, 39), (2, 37), (-8, 9), (13, 27), (21, 31), (10, 25), (19, 27), (15, 34), (23, 2), (18, 31), (29, 2))
M_LOOK   = pose((7, 50), (0, 39), (-8, 9), (13, 27), (22, 28), (8, 24), (16, 22), (15, 34), (23, 2), (18, 31), (29, 2))
M_RISE   = pose((11, 58), (6, 49), (-2, 21), (20, 42), (34, 46), (0, 33), (6, 20), (17, 27), (22, 2), (4, 2), (-18, 3))
M_REACH  = pose((17, 65), (11, 56), (2, 27), (27, 55), (45, 62), (4, 41), (-4, 29), (24, 27), (22, 2), (0, 2), (-22, 3))
M_GRIEF  = pose((15, 56), (8, 51), (2, 27), (22, 40), (34, 35), (3, 36), (0, 22), (24, 27), (22, 2), (0, 2), (-22, 3))

W_STAND  = pose((-1, 88), (0, 78), (0, 50), (-9, 64), (-12, 49), (9, 64), (12, 49), (-3, 26), (-4, 1), (4, 26), (6, 1))
W_SWAY   = pose((-5, 87), (-2, 78), (2, 50), (-15, 68), (-25, 60), (12, 68), (20, 76), (-2, 26), (-4, 2), (10, 28), (13, 8))
W_OPEN   = pose((2, 90), (1, 80), (0, 52), (-16, 79), (-31, 76), (16, 84), (29, 95), (-2, 27), (-3, 3), (15, 36), (30, 33))
W_REACH  = pose((-11, 85), (-7, 76), (1, 50), (-19, 67), (-30, 62), (10, 69), (23, 60), (-3, 26), (-6, 1), (11, 30), (22, 12))
W_DRIFT  = pose((8, 90), (5, 80), (-1, 53), (-8, 72), (-22, 64), (18, 92), (13, 108), (-4, 28), (-8, 6), (8, 30), (16, 14))

M_STAND  = pose((1, 89), (0, 79), (0, 49), (-8, 64), (-9, 49), (8, 64), (10, 49), (-3, 25), (-5, 1), (4, 25), (7, 1))
M_UNSTEADY = pose((8, 86), (5, 77), (0, 49), (-13, 68), (-22, 58), (17, 68), (27, 62), (-6, 26), (-11, 1), (7, 26), (10, 1))
M_OPEN   = pose((1, 89), (0, 79), (0, 49), (-18, 74), (-33, 72), (17, 78), (31, 85), (-4, 25), (-9, 1), (7, 27), (11, 5))
M_HOLD   = pose((6, 87), (3, 78), (0, 49), (10, 66), (24, 66), (17, 73), (31, 72), (-4, 25), (-9, 1), (7, 26), (11, 1))
M_LIFT   = pose((0, 90), (-3, 80), (0, 49), (10, 87), (20, 96), (17, 82), (28, 89), (-6, 25), (-13, 1), (9, 25), (15, 1))
M_EMPTY  = pose((11, 81), (6, 74), (0, 48), (15, 62), (24, 72), (19, 58), (22, 73), (-3, 25), (-6, 1), (6, 26), (9, 1))
M_PRAY   = pose((-2, 65), (-1, 54), (0, 25), (6, 40), (17, 36), (13, 42), (25, 40), (8, 2), (-16, 2), (12, 3), (-13, 3))
M_RIBBON = pose((5, 63), (2, 53), (0, 25), (10, 43), (24, 49), (18, 46), (30, 53), (8, 2), (-16, 2), (12, 3), (-13, 3))
M_BOW    = pose((13, 81), (7, 76), (0, 48), (4, 61), (8, 46), (11, 61), (14, 47), (-3, 25), (-5, 1), (4, 25), (6, 1))
M_EMBRACE = pose((6, 87), (2, 78), (0, 49), (15, 67), (27, 75), (19, 60), (30, 63), (-4, 25), (-6, 1), (5, 25), (8, 1))
M_CALM   = pose((-3, 89), (0, 79), (0, 49), (-10, 65), (-17, 52), (14, 66), (29, 68), (-3, 25), (-6, 1), (4, 25), (8, 1))

W_STAND  = pose((-1, 88), (0, 78), (0, 50), (-9, 64), (-12, 49), (9, 64), (12, 49), (-3, 26), (-4, 1), (4, 26), (6, 1))
W_SWAY   = pose((-5, 87), (-2, 78), (2, 50), (-15, 68), (-25, 60), (12, 68), (20, 76), (-2, 26), (-4, 2), (10, 28), (13, 8))
W_OPEN   = pose((2, 90), (1, 80), (0, 52), (-16, 79), (-31, 76), (16, 84), (29, 95), (-2, 27), (-3, 3), (15, 36), (30, 33))
W_REACH  = pose((-11, 85), (-7, 76), (1, 50), (-19, 67), (-30, 62), (10, 69), (23, 60), (-3, 26), (-6, 1), (11, 30), (22, 12))
W_DRIFT  = pose((8, 90), (5, 80), (-1, 53), (-8, 72), (-22, 64), (18, 92), (13, 108), (-4, 28), (-8, 6), (8, 30), (16, 14))
W_LIFT   = pose((-6, 92), (-2, 82), (3, 54), (-16, 92), (-22, 108), (10, 96), (20, 110), (2, 30), (17, 17), (13, 36), (30, 28))
W_LEAP   = pose((-7, 90), (-3, 80), (0, 52), (-20, 84), (-35, 95), (18, 74), (33, 65), (-18, 36), (-34, 24), (19, 39), (37, 33))
W_EMBRACE = pose((-9, 84), (-5, 76), (2, 50), (-17, 68), (-27, 78), (-13, 62), (-25, 66), (-3, 26), (-5, 1), (5, 27), (9, 6))


def walking(x_from, x_to, t0, t1):
    """A pose that depends on time: one step per beat while he travels."""
    def at(t):
        ph = np.pi * (t - t0) / BEAT
        sw = np.sin(ph)
        l1, l2 = max(0, np.cos(ph)) * 8, max(0, -np.cos(ph)) * 8
        bob = abs(np.cos(ph)) * 2
        return pose((7, 87 + bob), (4, 77 + bob), (0, 47 + bob),
                    (-3 - 7 * sw, 62), (-4 - 13 * sw, 49), (7 + 7 * sw, 62), (10 + 13 * sw, 50),
                    (7 * sw + 1, 25 + l1 / 2), (15 * sw, 1 + l1), (-7 * sw + 1, 25 + l2 / 2), (-15 * sw, 1 + l2))
    return at


WALK_R = walking(600, 850, 33.7, 35.4)
WALK_L = walking(850, 540, 35.8, 37.1)

# (song time, pose, x[, facing, lift]); facing 1 = as drawn, -1 = mirrored; lift = height off the floor
MAN = [(0, M_CURLED, 520), (7.4, M_CURLED, 520), (9.3, M_LOOK, 520), (11.0, M_LOOK, 520),
       (12.3, M_RISE, 535), (13.6, M_REACH, 546), (14.5, M_REACH, 548), (15.85, M_GRIEF, 545),
       (16.8, M_GRIEF, 545), (17.9, M_STAND, 560), (18.6, M_UNSTEADY, 575), (19.4, M_OPEN, 570, -1),
       (20.3, M_UNSTEADY, 565, 1), (21.2, M_HOLD, 590), (22.2, M_OPEN, 640, -1), (22.9, M_HOLD, 600),
       (23.7, M_LIFT, 605), (24.4, M_LIFT, 605), (25.3, M_EMPTY, 608), (26.6, M_EMPTY, 608),
       (27.8, M_PRAY, 600), (30.2, M_PRAY, 600), (31.0, M_RIBBON, 600), (32.3, M_RIBBON, 605),
       (33.1, M_PRAY, 600), (33.7, M_STAND, 600),
       (34.1, WALK_R, 650), (35.3, WALK_R, 850), (35.8, WALK_R, 855, -1), (36.9, WALK_L, 560, -1),
       (37.5, M_BOW, 545), (38.3, M_BOW, 545), (39.5, M_CALM, 545), (40.6, M_CALM, 545),
       (41.35, M_HOLD, 560), (41.9, M_OPEN, 650, -1, 10), (42.7, M_HOLD, 690, 1, 28),
       (43.5, M_OPEN, 640, -1, 18), (44.1, M_HOLD, 600), (45.2, M_EMBRACE, 615), (46.8, M_EMBRACE, 615),
       (48.1, M_CALM, 615), (55.2, M_CALM, 615)]

WOMAN = [(8.0, W_STAND, 970), (9.2, W_SWAY, 955), (10.4, W_STAND, 940), (11.4, W_OPEN, 890),
         (12.6, W_SWAY, 835), (13.7, W_REACH, 785), (14.5, W_REACH, 780), (15.85, W_DRIFT, 860),
         (18.9, W_STAND, 420, -1), (19.4, W_SWAY, 430, -1), (20.3, W_OPEN, 500, -1), (21.2, W_REACH, 705),
         (22.2, W_SWAY, 500, -1, 8), (22.9, W_REACH, 710), (23.7, W_LIFT, 665, 1, 34),
         (24.4, W_LIFT, 665, 1, 38), (25.4, W_LIFT, 665, 1, 38),
         (30.2, W_STAND, 1060), (31.6, W_SWAY, 1065), (33.2, W_STAND, 1075),
         (38.4, W_STAND, 740), (40.0, W_SWAY, 735), (40.9, W_REACH, 715), (41.35, W_REACH, 695),
         (41.9, W_LEAP, 500, -1, 30), (42.7, W_OPEN, 850, 1, 48), (43.5, W_LEAP, 520, -1, 30),
         (44.1, W_REACH, 718), (45.2, W_EMBRACE, 682), (46.8, W_EMBRACE, 675), (49.0, W_EMBRACE, 672)]

# when she is visible: (gather from, to, scatter from, to, mode, strength)
SHOWS = [(8.2, 9.7, 14.7, 15.85, "specks", 1.0), (19.2, 20.2, 24.3, 25.4, "specks", 1.0),
         (30.4, 31.3, 32.4, 33.2, "specks", 0.45), (38.6, 40.9, 46.6, 48.3, "rain", 1.0)]


# ---------------------------------------------------------------- the father-and-son version
# Figures are drawn in the same units. The father is shorter, stooped, and always keeps his stick in his far hand.
M_REACHUP = pose((8, 50), (1, 39), (-8, 9), (10, 30), (6, 42), (10, 25), (19, 27), (15, 34), (23, 2), (18, 31), (29, 2))
M_BOW2    = pose((19, 72), (10, 70), (0, 46), (5, 58), (9, 44), (12, 58), (15, 45), (-3, 24), (-5, 1), (4, 24), (6, 1))
M_HUG     = pose((9, 89), (4, 79), (0, 49), (13, 68), (22, 62), (12, 60), (21, 52), (-3, 25), (-6, 1), (4, 25), (8, 1))

F_STAND    = pose((-15, 76), (-9, 68), (2, 45), (-12, 56), (-14, 42), (11, 56), (14, 40), (-5, 23), (-8, 1), (5, 23), (7, 1))
F_HAND     = pose((-16, 76), (-10, 68), (2, 45), (-20, 56), (-30, 41), (10, 55), (13, 39), (-5, 23), (-8, 1), (5, 23), (7, 1))
F_SHOULDER = pose((-15, 76), (-9, 68), (2, 45), (-19, 64), (-30, 74), (11, 56), (14, 40), (-5, 23), (-8, 1), (5, 23), (7, 1))
F_BLESS    = pose((-14, 76), (-8, 68), (2, 45), (-19, 70), (-27, 82), (11, 56), (14, 40), (-5, 23), (-8, 1), (5, 23), (7, 1))
F_HUG      = pose((-10, 75), (-5, 68), (2, 45), (-14, 62), (-23, 56), (11, 56), (14, 40), (-5, 23), (-8, 1), (5, 23), (7, 1))


def fwalking(t0, per=1.35):
    """The father's slow walk, one step every 1.35 beats."""
    def at(t):
        ph = np.pi * (t - t0) / (BEAT * per)
        sw, c = np.sin(ph), np.cos(ph)
        l1, l2, bob = max(0, c) * 5, max(0, -c) * 5, abs(c)
        return pose((-15, 76 + bob), (-9, 68 + bob), (2, 45 + bob), (-12 - 4 * sw, 56), (-14 - 7 * sw, 42),
                    (11, 56), (14, 40), (-5 + 5 * sw, 23 + l1 / 2), (-8 + 11 * sw, 1 + l1),
                    (5 - 5 * sw, 23 + l2 / 2), (7 - 11 * sw, 1 + l2))
    return at


FW1, FW2, FW3 = fwalking(8.2), fwalking(40.0), fwalking(42.5)
SW = walking(0, 0, 42.6, 44.2)

MAN_F = [(0, M_CURLED, 520), (7.4, M_CURLED, 520), (9.3, M_LOOK, 520), (11.0, M_LOOK, 520),
         (12.2, M_REACHUP, 520), (14.4, M_REACHUP, 520), (15.4, M_CURLED, 520), (16.9, M_CURLED, 520),
         (17.6, M_RISE, 535), (18.4, M_STAND, 560), (19.0, M_UNSTEADY, 570), (21.0, M_UNSTEADY, 572),
         (21.9, M_HUG, 600, -1), (23.7, M_HUG, 600, -1), (24.5, M_EMPTY, 602, -1), (26.6, M_EMPTY, 606, -1),
         (27.8, M_PRAY, 600, 1), (30.2, M_PRAY, 600), (31.0, M_RIBBON, 600), (32.3, M_RIBBON, 605),
         (33.1, M_PRAY, 600), (33.7, M_STAND, 600),
         (34.1, WALK_R, 650), (35.3, WALK_R, 850), (35.8, WALK_R, 855, -1), (36.9, WALK_L, 560, -1),
         (37.5, M_BOW, 545), (38.3, M_BOW, 545), (39.5, M_CALM, 545), (40.6, M_CALM, 545),
         (41.1, M_BOW2, 548), (42.1, M_BOW2, 548), (42.5, M_STAND, 552),
         (42.6, SW, 560), (44.0, SW, 735), (44.5, M_STAND, 735), (44.9, M_HUG, 735), (46.8, M_HUG, 735),
         (48.1, M_CALM, 735), (55.2, M_CALM, 735)]

FATHER_F = [(8.0, FW1, 985), (12.0, FW1, 640), (12.6, F_HAND, 634), (14.5, F_HAND, 634), (15.85, F_HAND, 634),
            (18.9, F_STAND, 490, -1), (19.6, F_SHOULDER, 490, -1), (21.0, F_SHOULDER, 490, -1),
            (21.9, F_HUG, 545, -1), (25.4, F_HUG, 545, -1),
            (30.2, F_STAND, 1060), (31.6, F_STAND, 1065), (33.2, F_STAND, 1075),
            (38.4, F_STAND, 790), (40.0, FW2, 780), (40.9, FW2, 705), (41.2, F_BLESS, 697), (42.1, F_BLESS, 697),
            (42.5, F_STAND, 700, -1), (42.6, FW3, 705, -1), (44.0, FW3, 790, -1), (44.5, F_STAND, 790, 1),
            (44.9, F_HUG, 790), (49.0, F_HUG, 790)]

if os.environ.get("KHAYAAL_VERSION", "father") == "father":
    MAN, WOMAN, PARTNER = MAN_F, FATHER_F, "father"
    OUT = os.path.join(ROOT, "audio", "output", "Khayaal animation 4K - Father and Son.mp4")


def smooth(a):
    a = np.clip(a, 0, 1)
    return a * a * (3 - 2 * a)


def sample(keys, t):
    """Catmull-Rom through the key poses. Returns (joints, x, facing, lift)."""
    def vec(k):
        joints = k[1](t) if callable(k[1]) else k[1]
        return np.vstack([joints, [k[2], k[3] if len(k) > 3 else 1], [k[4] if len(k) > 4 else 0, 0]])

    def out(v):
        return v[:-2].copy(), v[-2, 0], v[-2, 1], v[-1, 0]

    ts = [k[0] for k in keys]
    if t <= ts[0]:
        return out(vec(keys[0]))
    if t >= ts[-1]:
        return out(vec(keys[-1]))
    i = int(np.searchsorted(ts, t, "right")) - 1
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    n = len(keys) - 1
    p0, p1, p2, p3 = (vec(keys[j]) for j in (max(i - 1, 0), i, i + 1, min(i + 2, n)))
    m1, m2 = 0.3 * (p2 - p0), 0.3 * (p3 - p1)
    if np.abs(p1 - p0).max() > 120:          # a jump made while invisible must not leak into the motion
        m1 = 0.3 * (p2 - p1)
    if np.abs(p3 - p2).max() > 120:
        m2 = 0.3 * (p2 - p1)
    u2, u3 = u * u, u * u * u
    return out((2 * u3 - 3 * u2 + 1) * p1 + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * p2 + (u3 - u2) * m2)


def place(joints, x, face, lift):
    """Figure joints -> stage pixels."""
    return np.c_[x + joints[:, 0] * face * UNIT, GROUND - (joints[:, 1] + lift) * UNIT]


# ---------------------------------------------------------------- drawing
def P(p):
    return [(float(x) * SS, float(y) * SS) for x, y in p]


def curve(a, b, c, n=16):
    """Smooth curve from a to c that passes through b."""
    a, b, c = map(np.asarray, (a, b, c))
    q = 2 * b - (a + c) / 2
    u = np.linspace(0, 1, n)[:, None]
    mid = (1 - u) ** 2 * a + 2 * (1 - u) * u * q + u ** 2 * c
    straight = np.where(u < 0.5, a + (b - a) * u * 2, b + (c - b) * (u * 2 - 1))
    return 0.55 * mid + 0.45 * straight


def sides(path, widths):
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    nrm = np.c_[-d[:, 1], d[:, 0]]
    w = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), widths)[:, None] / 2
    return path + nrm * w, path - nrm * w


def jitter(p, rng, amt):
    n = len(p)
    off = rng.normal(0, amt, (max(n // 4, 2) + 1, 2))
    x = np.linspace(0, 1, len(off))
    u = np.linspace(0, 1, n)
    return p + np.c_[np.interp(u, x, off[:, 0]), np.interp(u, x, off[:, 1])]


def stroke(d, p, color, width, rng, amt=0.9):
    d.line(P(jitter(p, rng, amt)), fill=color, width=max(1, int(width * SS)), joint="curve")


def limb(d, path, widths, fill, line, rng, lw=1.7):
    a, b = sides(path, widths)
    d.polygon(P(np.vstack([a, b[::-1]])), fill=fill)
    for s in (a, b):
        stroke(d, s, line, lw, rng)
    stroke(d, a, line[:3] + (line[3] // 3,), 1.0, rng, 2.0)   # loose pencil pass


def figure(layer, pts, face, woman, rng, t):
    kind = woman if isinstance(woman, str) else ("woman" if woman else "man")     # man, woman or father
    woman = kind != "man"
    d = ImageDraw.Draw(layer, "RGBA")
    pt = dict(zip(J, pts))
    neck, hip = pt["neck"], pt["hip"]
    spine = hip - neck
    spine /= np.linalg.norm(spine)
    side = np.array([spine[1], -spine[0]])                      # points to screen right
    chest = neck + spine * 9 * UNIT / 1.6
    waist = neck + (hip - neck) * 0.66

    if woman:
        fill, back, line = (255, 255, 255, 70), (255, 255, 255, 40), (255, 255, 255, 255)
        sw, arm, thigh, waistw, hipw = 6.0, [3.4, 2.6, 1.2], [6.2, 3.6, 1.5], 5.2, 10
    else:
        fill, back, line = (78, 76, 76, 215), (70, 68, 68, 235), (30, 28, 28, 255)
        sw, arm, thigh, waistw, hipw = 9.5, [5.4, 3.8, 1.9], [9.5, 6.0, 2.8], 8.0, 9.5
    if kind == "father":
        sw, arm, thigh, waistw, hipw = 8.2, [5.8, 4.8, 1.9], [8.4, 6.6, 3.0], 8.2, 9.6
    sw, waistw, hipw = sw * UNIT, waistw * UNIT, hipw * UNIT
    arm, thigh = np.array(arm) * UNIT, np.array(thigh) * UNIT

    sh_a, sh_b = chest - side * sw / 2, chest + side * sw / 2
    back_arm = lambda: limb(d, curve(sh_a, pt["ea"], pt["ha"]), arm, back, line, rng)
    front_arm = lambda: limb(d, curve(sh_b, pt["eb"], pt["hb"]), arm, fill, line, rng)

    back_arm()
    limb(d, curve(hip - side * hipw / 5, pt["ka"], pt["fa"]), thigh, back, line, rng)
    limb(d, curve(hip + side * hipw / 5, pt["kb"], pt["fb"]), thigh, fill, line, rng)

    # torso
    ls = curve(sh_a, waist - side * waistw / 2, hip - side * hipw / 2)
    rs = curve(sh_b, waist + side * waistw / 2, hip + side * hipw / 2)
    d.polygon(P(np.vstack([ls, rs[::-1], [neck]])), fill=fill)
    for s in (ls, rs):
        stroke(d, s, line, 2.0, rng)
    stroke(d, np.array([sh_a, neck + spine * 6, sh_b]), line, 1.4, rng)

    if kind == "woman":   # skirt that trails behind her movement
        lag = np.clip(place(*sample(WOMAN, t - 0.22))[2][0] - hip[0], -70, 70)
        knee_y = (pt["ka"][1] + pt["kb"][1]) / 2
        hem_y = min(max(knee_y, hip[1] + 40), GROUND - 4)
        u = np.linspace(0, 1, 22)
        spread = 62 + abs(lag) * 0.5
        hem = np.c_[hip[0] + lag + (u - 0.5) * spread * 2,
                    hem_y + np.sin(u * np.pi) * 12 + np.sin(u * 14 + t * 5) * 4]
        top_l, top_r = waist - side * waistw / 2, waist + side * waistw / 2
        e_l = curve(top_l, hip - side * hipw / 2, hem[0])
        e_r = curve(top_r, hip + side * hipw / 2, hem[-1])
        d.polygon(P(np.vstack([e_l, hem, e_r[::-1]])), fill=(255, 255, 255, 95))
        for s in (e_l, e_r, hem):
            stroke(d, s, line, 2.2, rng)
        for k in (7, 14):
            stroke(d, curve(waist, (waist + hem[k]) / 2 + 3, hem[k]), (255, 255, 255, 110), 1.2, rng)
    elif kind == "father":   # panjabi: a knee-length kurta with a collar band and buttons
        knee_y = (pt["ka"][1] + pt["kb"][1]) / 2
        hem_y = hip[1] + 0.78 * (knee_y - hip[1])
        hl, hr = np.array([hip[0] - hipw * 0.85, hem_y]), np.array([hip[0] + hipw * 0.85, hem_y])
        tl = curve(sh_a, waist - side * waistw / 2, hl)
        tr = curve(sh_b, waist + side * waistw / 2, hr)
        u = np.linspace(0, 1, 14)[:, None]
        hem = hl + (hr - hl) * u + np.c_[0 * u, np.sin(u * np.pi) * 5]
        d.polygon(P(np.vstack([tl, hem, tr[::-1]])), fill=(255, 255, 255, 110))
        for s_ in (tl, tr, hem):
            stroke(d, s_, line, 2.0, rng)
        centre = neck + spine * 4
        low = neck + (hip - neck) * 0.62
        stroke(d, np.array([centre, low]), line, 1.4, rng)                            # placket
        for k_ in (0.12, 0.3, 0.48):
            b_ = centre + (low - centre) * k_ * 1.6
            dot(d, b_[0], b_[1], 1.3, (255, 255, 255, 255))
        for sd in (-1, 1):                                                           # side slits
            e_ = np.array([hl, hr][sd > 0])
            stroke(d, np.array([e_, e_ - np.array([0, 20])]), line[:3] + (150,), 1.2, rng)
        stroke(d, np.array([neck - side * 7, neck + spine * 5, neck + side * 7]), line, 1.5, rng)   # collar
    else:       # waistband and chest lines
        w = curve(hip - side * hipw / 2, hip - spine * 5, hip + side * hipw / 2)
        stroke(d, w, line, 1.8, rng)
        stroke(d, np.array([neck + spine * 8, waist]), line[:3] + (120,), 1.0, rng)

    for ankle, col in ((pt["fa"], back), (pt["fb"], fill)):       # feet
        if ankle[1] > GROUND - 45:
            toe = ankle + {"woman": np.array([-7.0 * face, 9.0]), "father": np.array([-19.0 * face, 3.0])}.get(kind, np.array([22.0 * face, 3.0]))
            limb(d, curve(ankle, (ankle + toe) / 2 + [0, 2], toe), np.array([2.4, 2.0, 0.7]) * UNIT * (0.6 if woman else 1), col, line, rng, 1.4)

    front_arm()

    if kind == "father":     # a walking stick with a curved handle, held in the hand away from you
        grip = pt["hb"] + np.array([0.0, -1.5 * UNIT])
        floor = max(pt["fa"][1], pt["fb"][1]) + 3
        top = grip + np.array([0.0, -3.0 * UNIT])
        stroke(d, np.array([top, [grip[0] + 5, floor]]), (255, 255, 255, 255), 3.6, rng, 0.5)
        r_ = 3.2 * UNIT
        th = np.linspace(0, 1.2 * np.pi, 16)[:, None]
        crook = np.c_[top[0] - r_ * face + r_ * face * np.cos(th[:, 0]), top[1] - r_ * np.sin(th[:, 0])]
        stroke(d, crook, (255, 255, 255, 255), 3.6, rng, 0.5)
        stroke(d, np.array([grip + [-4, 0], grip + [5, 0]]), (255, 255, 255, 235), 4.4, rng, 0.3)   # his hand on it

    # head
    head, r = pt["head"], 5.6 * UNIT
    up = head - neck
    up /= np.linalg.norm(up)
    rt = np.array([-up[1], up[0]])
    stroke(d, np.array([neck - rt * 3, head - up * r * 0.6]), line, 2.0, rng)
    stroke(d, np.array([neck + rt * 8, head - up * r * 0.6 + rt * 7]), line, 2.0, rng)
    a = np.linspace(0, 2 * np.pi, 40)[:, None]
    oval = head + up * np.sin(a) * r * 1.1 + rt * np.cos(a) * r * 0.82
    d.polygon(P(oval), fill=(240, 240, 240, 150) if woman else (96, 94, 93, 245))
    stroke(d, oval, line, 1.8, rng)

    if kind == "woman":   # long hair streaming
        lag = np.clip(place(*sample(WOMAN, t - 0.3))[0][0] - head[0], -90, 90)
        for i in range(9):
            root = head + up * r * (1.05 - i * 0.04) + rt * (i - 4) * 2.2
            tip = head + np.array([lag + (26 + i * 5) * face + 8 * np.sin(t * 2.3 + i), 62 + i * 7 + 6 * np.sin(t * 3 + i * 2)])
            mid = head + np.array([r * 1.1 * face + lag * 0.4, 12 + i * 3])
            stroke(d, curve(root, mid, tip, 30), (255, 255, 255, 215), 2.6 - i * 0.17, rng, 0.7)
    elif kind == "father":   # thin white hair at the back and sides, bald on top
        for ring, a in ((1.05, 255), (1.14, 210), (1.23, 150), (1.32, 90)):
            ang = np.linspace(-1.25, 0.95, 14)[:, None]
            arc = head + up * np.sin(ang) * r * 1.1 * ring + rt * face * np.abs(np.cos(ang)) * r * 0.82 * ring - up * r * 0.1
            stroke(d, arc, (255, 255, 255, a), 2.2, rng, 1.1)
        if FATHER_BEARD:
            # a long white beard, from ear to ear and hanging below the chin
            ang = np.linspace(np.pi + 0.25, 2 * np.pi - 0.25, 20)[:, None]
            sn, cs = np.sin(ang), np.cos(ang)
            outer = head + up * (sn * r * 1.1 * (1 + 0.75 * -sn)) + rt * (cs * r * 0.92)
            tt = np.linspace(1, -1, 14)[:, None]
            inner = head + rt * (tt * r * 0.74) - up * (0.2 * r - 0.1 * r * (1 - tt ** 2))
            d.polygon(P(np.vstack([outer, inner])), fill=(255, 255, 255, 235))
            stroke(d, outer, (255, 255, 255, 255), 2.0, rng, 1.0)
            stroke(d, inner, (255, 255, 255, 190), 1.4, rng, 0.8)
            for k_ in range(1, 19, 2):                       # strands combed down through the beard
                a_, b_ = inner[int(round(13 - k_ * 13 / 19))], outer[k_]
                stroke(d, np.array([a_, (a_ + b_) / 2, b_]), (165, 165, 165, 150), 1.1, rng, 0.5)
            stroke(d, np.array([head - up * 0.12 * r - rt * r * 0.5, head - up * 0.2 * r, head - up * 0.12 * r + rt * r * 0.5]),
                   (255, 255, 255, 255), 2.4, rng, 0.5)      # moustache
            for k_ in range(2, 18, 2):
                root = outer[k_]
                stroke(d, np.array([root, root - up * (5 + 6 * (k_ % 3)) + rt * (k_ - 10) * 0.35]), (255, 255, 255, 200), 1.4, rng, 0.6)
    else:       # short sketched hair
        for i in range(7):
            k = (i - 3) / 3
            b = head + up * r * (1.08 - abs(k) * 0.35) + rt * k * r * 0.8
            stroke(d, curve(b, b + up * 6 + rt * 3, b + rt * 9 + up * 1), line, 1.6, rng)
    return pt


# ---------------------------------------------------------------- scenery
def paper():
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, OH)[:, None]
    base = 168 - 22 * (1 - y) + 8 * np.exp(-((y - 0.82) / 0.12) ** 2)
    grain = rng.normal(0, 4.5, (OH, OW))
    blot = np.array(Image.fromarray((rng.random((135, 240)) * 255).astype(np.uint8)).resize((OW, OH), Image.BICUBIC), float)
    img = base + grain + (blot - 128) * 0.025
    xx, yy = np.meshgrid(np.linspace(-1, 1, OW), np.linspace(-1, 1, OH))
    img -= 26 * np.clip(xx ** 2 + yy ** 2 - 0.4, 0, None)
    grey = np.repeat(img[..., None], 3, axis=2)
    blue = np.stack([img * 0.46 - 2, img * 0.55 + 2, img * 0.80 + 14], axis=2)
    return [Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA") for a in (grey, blue)]


def tree_layer():
    rng = np.random.default_rng(7)
    trees = Image.new("RGBA", (OW, OH))
    d = ImageDraw.Draw(trees)

    def branch(p, ang, length, width, depth):
        e = p + length * np.array([np.cos(ang), np.sin(ang)])
        d.line([tuple(p * K), tuple(((p + e) / 2 + rng.normal(0, length * 0.08, 2)) * K), tuple(e * K)],
               fill=(70, 70, 70, 85), width=max(int(width * K), 1), joint="curve")
        if depth == 0:
            for _ in range(26):
                c = (e + rng.normal(0, 17, 2)) * K
                d.ellipse([c[0] - 11 * Q, c[1] - 5 * Q, c[0] + 11 * Q, c[1] + 6 * Q], fill=(72, 72, 72, 75))
            return
        for k in (-1, 1):
            branch(e, ang + k * rng.uniform(0.25, 0.75), length * rng.uniform(0.66, 0.82), width * 0.62, depth - 1)

    branch(np.array([-20.0, 250.0]), -0.42, 135, 20, 4)
    branch(np.array([1305.0, 330.0]), -2.55, 100, 15, 3)
    return trees.filter(ImageFilter.GaussianBlur(2.4 * Q))


def light_shaft():
    small = Image.new("L", (320, 180))
    ImageDraw.Draw(small).polygon([(150, 0), (176, 0), (205, 152), (122, 152)], fill=95)
    ImageDraw.Draw(small).ellipse([122, 146, 205, 158], fill=110)
    a = small.filter(ImageFilter.GaussianBlur(6)).resize((OW, OH), Image.BICUBIC)
    img = Image.new("RGBA", (OW, OH), (255, 250, 232, 0))
    img.putalpha(a)
    return img


GREY, BLUE = paper()
TREES = tree_layer()
LIGHT = light_shaft()
rs = np.random.default_rng(3)
MOTES = rs.random((60, 4))
BURST = rs.random((230, 4))
DROPS = rs.random((520, 4))


def font(name, size):
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}.ttf", int(size * K))


FONT, SMALL = font("georgiai", 34), font("georgia", 22)
CREDIT = font("georgia", 30)


def scale_alpha(img, k):
    img.putalpha(img.getchannel("A").point(lambda v: int(v * k)))
    return img


def glow(img, radius, k):
    """Soft halo, worked out at low resolution for speed."""
    g = img.reduce(2 * SS).filter(ImageFilter.GaussianBlur(radius)).resize(img.size, Image.BILINEAR)
    return scale_alpha(g, k)


def dot(d, x, y, r, fill):
    d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=fill)


def shadow(d, x, width, alpha):
    d.ellipse([(x - width) * SS, (GROUND - 6) * SS, (x + width) * SS, (GROUND + 12) * SS], fill=(50, 48, 48, int(alpha)))


def aura(img, k, t):
    """A warm halo that follows the whole outline of the figure and breathes slowly."""
    sil = img.getchannel("A").point(lambda v: 255 if v > 15 else 0).reduce(2 * SS)
    pulse = 0.88 + 0.12 * np.sin(t * 2.0)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    for radius, alpha, colour in ((30, 0.55, (255, 232, 180)), (12, 0.8, (255, 244, 214)), (4, 0.9, (255, 252, 240))):
        a = sil.filter(ImageFilter.GaussianBlur(radius)).resize(img.size, Image.BILINEAR)
        a = a.point(lambda v: int(min(255, v * 1.5 * alpha * pulse * k)))
        halo = Image.new("RGBA", img.size, colour + (0,))
        halo.putalpha(a)
        out.alpha_composite(halo)
    return out


def sparks(layer, mask, k, t):
    """Tiny lights rising off the body."""
    ys, xs = np.nonzero(np.array(mask.resize((W, H))) > 120)
    if not len(xs):
        return
    glowing = Image.new("RGBA", layer.size, (255, 246, 215, 0))        # same colour underneath, so faint sparks stay light
    d = ImageDraw.Draw(glowing, "RGBA")
    for b in BURST[:70]:
        i = int(b[0] * (len(xs) - 1))
        phase = (t * (0.28 + 0.2 * b[1]) + b[2]) % 1
        px = xs[i] + 16 * np.sin(phase * 6 + b[3] * 9) + 24 * (b[3] - 0.5)
        py = ys[i] - 120 * phase
        dot(d, px, py, 1.1 + 2.2 * b[3], (255, 246, 215, int(235 * np.sin(phase * np.pi) * k)))
    layer.alpha_composite(glowing)


def presence(t):
    """(visibility 0..1, scatter amount 0..1, gathering?, mode, strength) or None."""
    for a, b, c, e, mode, strength in SHOWS:
        if a < t < e:
            come, go = float(smooth((t - a) / (b - a))), float(smooth((t - c) / (e - c)))
            return come * (1 - go), go if t > c else 1 - come, t <= c, mode, strength
    return None


def specks(layer, mask, amount, gathering, mode, strength, chest, t):
    ys, xs = np.nonzero(np.array(mask.resize((W, H))) > 120)
    if not len(xs) or amount <= 0:
        return
    d = ImageDraw.Draw(layer, "RGBA")
    for b in BURST:
        i = int(b[0] * (len(xs) - 1))
        x, y = xs[i], ys[i]
        if mode == "rain" and gathering:          # splashes rise from the floor into her shape
            px = x + amount * (b[1] - 0.5) * 220
            py = y + amount * (GROUND - y)
        elif mode == "rain":                      # she pours into him
            u = float(smooth(amount * 1.5 - b[1] * 0.5))
            px = x + (chest[0] - x) * u + 40 * np.sin(u * np.pi) * (b[2] - 0.5)
            py = y + (chest[1] - y) * u - 90 * np.sin(u * np.pi) * b[2]
        else:
            px = x + amount * (60 + 190 * b[1]) * (1 if b[3] < 0.75 else -0.6) + 14 * np.sin(t * 3 + b[2] * 9)
            py = y - amount * (30 + 150 * b[2])
        a = int(255 * strength * min(1, amount * 3) * (1 - amount * 0.8))
        dot(d, px, py, 1.2 + 2.6 * b[3], (255, 255, 255, a))


def haze(d, x, t):
    """Specks circling him: 'what is this haze'."""
    k = float(min(smooth((t - 16.45) / 1.0), smooth((21.0 - t) / 1.2)))
    for b in BURST[:120]:
        ang = b[0] * 6.28 + (t - 16) * (1.2 + b[1])
        px = x + np.cos(ang) * (55 + 90 * b[2])
        py = GROUND - 40 - 250 * b[3] + np.sin(ang) * 18
        dot(d, px, py, 1.0 + 2.0 * b[1], (255, 255, 255, int(k * (150 if np.sin(ang) > 0 else 70))))


def ribbon(d, hand_m, hand_w, t):
    k = float(min(smooth((t - 30.5) / 0.6), smooth((33.15 - t) / 0.7)))
    if k <= 0:
        return
    free = float(smooth((t - 31.9) / 1.1))        # it slips from his hand
    start = hand_m + (hand_w - hand_m) * free + np.array([0, -60 * np.sin(free * np.pi)])
    u = np.linspace(0, 1, 90)
    path = start + (hand_w - start) * u[:, None]
    path[:, 1] += np.sin(u * 11 - t * 4) * 34 * np.sin(u * np.pi) + np.sin(u * np.pi) * 45 * (1 - free)
    for i in range(len(u) - 1):
        width = (2 + 7 * np.sin(u[i] * np.pi)) * (0.55 + 0.45 * abs(np.cos(u[i] * 9 - t * 2)))
        d.line(P(path[i:i + 2]), fill=(255, 255, 255, int(225 * k)), width=int(width * SS))


def feather(d, x, y, angle, alpha):
    ax = np.array([np.cos(angle), np.sin(angle)])
    nx = np.array([-ax[1], ax[0]])
    u = np.linspace(0, 1, 18)
    spine = np.array([x, y]) + (u[:, None] - 0.5) * 46 * ax + (np.sin(u * np.pi) * 5)[:, None] * nx
    d.line(P(spine), fill=(255, 255, 255, int(255 * alpha)), width=2 * SS)
    for i in range(3, 17):
        for side in (-1, 1):
            tip = spine[i] + nx * side * 9 * np.sin(u[i] * np.pi) + ax * 6
            d.line(P([spine[i], tip]), fill=(255, 255, 255, int(190 * alpha)), width=SS)


def rain(d, t, man_head):
    k = float(smooth((t - 38.0) / 2.0) * (1 - 0.6 * smooth((t - 46.6) / 2.0)) * smooth((49.6 - t) / 1.0))
    if 37.65 <= t < 38.15:                        # the first drop, onto his head
        u = (t - 37.65) / 0.5
        x, y = man_head[0], man_head[1] * u * u
        d.line(P([(x, y - 30), (x, y)]), fill=(235, 242, 255, 255), width=3 * SS)
    if 38.15 <= t < 38.7:
        r = 8 + (t - 38.15) * 70
        d.ellipse([(man_head[0] - r) * SS, (man_head[1] - 20 - r / 3) * SS,
                   (man_head[0] + r) * SS, (man_head[1] - 20 + r / 3) * SS],
                  outline=(235, 242, 255, int(220 * (1 - (t - 38.15) / 0.55))), width=2 * SS)
    for i, (a, b, c, e) in enumerate(DROPS):
        if i > len(DROPS) * k:
            break
        fall = 560 + 320 * c
        span = H + 60
        y = (b * span + t * fall) % span - 30
        floor = GROUND - 8 + 90 * e                # drops land at different depths
        x = (a * (W + 200) - 100 - 0.12 * y) % W
        if y < floor:
            d.line(P([(x + 3, y - 16 - 14 * c), (x, y)]), fill=(222, 232, 252, int(70 + 90 * e)), width=SS + (e > 0.6))
        elif y < floor + 90:
            q = (y - floor) / 90
            r = 3 + 14 * q
            d.ellipse([(x - r) * SS, (floor - r / 4) * SS, (x + r) * SS, (floor + r / 4) * SS],
                      outline=(225, 235, 255, int(130 * (1 - q))), width=SS)


def caption(d, t):
    for a, b, orig, eng in CAPTIONS:
        k = float(min(smooth((t - a) / 0.3), smooth((b - t) / 0.25)))
        if k > 0:
            shade = int(34 + 216 * smooth((t - 37.8) / 1.2))          # dark on grey, light on blue
            d.text((OW / 2, 648 * K), orig, font=FONT, anchor="mm", fill=(shade, shade, shade, int(255 * k)))
            d.text((OW / 2, 688 * K), eng, font=SMALL, anchor="mm", fill=(250, 250, 250, int(255 * k)))


CREDIT_LINES = [("Singer : Akm Kawser", "georgiai", 50, 300, 0.5, 2.3),          # text, font, size, y, write from, to
                ("Animation Created by : Akm Kawser", "georgia", 22, 350, 2.1, 3.5)]
CREDIT_GREEN, LANDS = (16, 68, 42), 4.2
BOX = (int(250 * K), int(255 * K), int(1030 * K), int(385 * K))          # region the credit lives in


def credit_masks():
    out = []
    for text, name, size, y, a, b in CREDIT_LINES:
        m = Image.new("L", (BOX[2] - BOX[0], BOX[3] - BOX[1]))
        d = ImageDraw.Draw(m)
        at = (OW / 2 - BOX[0], y * K - BOX[1])
        d.text(at, text, font=font(name, size), anchor="mm", fill=255)
        out.append((m, d.textbbox(at, text, font=font(name, size), anchor="mm"), y * K - BOX[1], a, b))
    return out


MASKS = credit_masks()


def tint(out, mask, colour, alpha=1.0, blur=0):
    if blur:
        mask = mask.filter(ImageFilter.GaussianBlur(blur * Q))
    out.paste(colour, BOX, mask.point(lambda v: int(min(255, v * alpha))))


def credit(out, t):
    """The names write themselves on; light sweeps across as the feather lands on them."""
    fade = float(1 - smooth((t - 5.0) / 0.45))
    if t < 0.5 or fade <= 0:
        return
    w, h = BOX[2] - BOX[0], BOX[3] - BOX[1]
    for mask, box, cy, a, b in MASKS:
        if t <= a:
            continue
        u = (t - a) / (b - a)
        soft = 90 * Q
        front = box[0] + (box[2] - box[0] + soft) * min(u, 1)
        ramp = np.clip((front - np.arange(w)) / soft, 0, 1)
        shown = Image.fromarray((np.array(mask) * ramp).astype(np.uint8))
        tint(out, shown, (250, 250, 244), 0.65 * fade, 8)
        tint(out, shown, CREDIT_GREEN, fade)
        if u < 1:                                    # point of light leading the writing
            dot_mask = Image.new("L", (w, h))
            x, r = front - soft / 2, 5 * Q
            ImageDraw.Draw(dot_mask).ellipse([x - r, cy - r, x + r, cy + r], fill=255)
            tint(out, dot_mask, (255, 255, 250), 1.0, 2)
    if LANDS < t < LANDS + 0.8:
        centre = (100 + 1500 * smooth((t - LANDS) / 0.8)) * Q
        yy, xx = np.mgrid[0:h, 0:w]
        band = np.exp(-((xx + 0.5 * yy - centre) / (45.0 * Q)) ** 2)
        whole = sum(np.array(m[0], float) for m in MASKS).clip(0, 255)
        tint(out, Image.fromarray((whole * band).astype(np.uint8)), (225, 255, 230), fade)


def opening_feather(out, t):
    """Falls while the names are written, rests on them, then slips to the floor."""
    if t >= 6.5:
        return
    if t < LANDS:
        u = t / LANDS
        x = 800 - 100 * u + 75 * np.sin(u * 3 * np.pi) * (1 - u)
        y = 20 + 257 * u
        angle = 0.5 * np.cos(u * 3 * np.pi) * (1 - u) + 0.12 * u
    else:
        u = float(smooth((t - 5.1) / 1.2))
        x = 700 - 20 * u + 30 * np.sin(u * 2 * np.pi)
        y = 277 + 311 * u
        angle = 0.12 + 0.4 * np.sin(u * 2 * np.pi)
    alpha = float(min(smooth((t - 0.4) / 0.8), smooth((6.5 - t) / 0.4)))
    if alpha <= 0:
        return
    size = 80
    layer = Image.new("RGBA", (size * SS, size * SS))
    feather(ImageDraw.Draw(layer, "RGBA"), size / 2, size / 2, angle, alpha)
    small = layer.resize((int(size * K),) * 2, Image.LANCZOS)
    out.paste(small, (int((x - size / 2) * K), int((y - size / 2) * K)), small)


# ---------------------------------------------------------------- one frame
def frame(t):
    rng = np.random.default_rng(int(t * 12))          # line "boil" changes on twos
    layer = Image.new("RGBA", (W * SS, H * SS))
    d = ImageDraw.Draw(layer, "RGBA")
    sway = np.sin(np.pi * (t - FIRST) / BEAT)          # one swing per beat

    mj, mx, mf, ml = sample(MAN, t)
    mj[[0, 1], 1] += 0.7 * np.sin(2 * np.pi * (t - FIRST) / (BEAT * 4))       # breathing
    if 16.8 < t < 33 or 41.3 < t < 46.8:
        mj[[0, 1], 0] += sway * np.array([1.2, 0.8])
    man = place(mj, mx, mf, ml)
    shadow(d, mx + 20, 85, 55 * (1 - min(ml / 40, 0.8)))

    wom, wpts, here = None, None, presence(t)
    if here:
        wj, wx, wf, wl = sample(WOMAN, t)
        wj[:3, 0] += sway * np.array([1.3, 1.0, 0.4]) * (0.4 if PARTNER == "father" else 1.0)
        wj[[4, 6], 1] += sway * np.array([1.6, -1.6]) * (0.3 if PARTNER == "father" else 1.0)
        wpts = place(wj, wx, wf, wl)
        wom = Image.new("RGBA", layer.size)
        shadow(d, wx, 55, 35 * here[0] * here[4] * (1 - min(wl / 50, 0.8)))
        figure(wom, wpts, wf, PARTNER, rng, t)

    if 16.45 < t < 21.0:
        haze(d, mx, t)
    if 30.4 < t < 33.2 and wpts is not None:
        ribbon(d, man[6], wpts[4], t)

    mine = Image.new("RGBA", layer.size)
    figure(mine, man, mf, False, rng, t)
    filled = float(smooth((t - 46.6) / 1.6))           # she has poured into him: he glows
    if filled > 0:
        halo = glow(mine, 3.5, 1.0).getchannel("A").point(lambda v: int(min(255, v * 1.9) * filled))
        white = Image.new("RGBA", layer.size, (255, 255, 255, 0))
        white.putalpha(halo)
        layer.alpha_composite(white)
    layer.alpha_composite(mine)

    if wom is not None:
        vis, amount, gathering, mode, strength = here
        mask = wom.getchannel("A")
        fade = vis * strength
        if fade > 0.01:
            if PARTNER == "father":
                layer.alpha_composite(aura(wom, fade, t))
            layer.alpha_composite(scale_alpha(glow(wom, 3.0, 1.0), fade * 0.8))
            layer.alpha_composite(scale_alpha(wom, fade))
        specks(layer, mask, amount, gathering, mode, strength, man[1] + [0, 40], t)
        if PARTNER == "father" and fade > 0.01:
            sparks(layer, mask, fade, t)

    dust = Image.new("RGBA", layer.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(dust, "RGBA")
    for m in MOTES:                                    # drifting dream motes
        px = (m[0] * W + t * (6 + 14 * m[2])) % W
        py = (m[1] * 560 - t * (4 + 9 * m[3])) % 560 + 40
        dot(d, px, py, 0.8 + 1.8 * m[3], (255, 255, 255, int(90 * (0.5 + 0.5 * np.sin(t * 1.7 + m[2] * 30)))))
    layer.alpha_composite(dust)
    d = ImageDraw.Draw(layer, "RGBA")

    if 14.15 < t < 16.4:                               # one tear: "my eyes are wet"
        ex, ey = man[0] + [12, 2]
        fall = t - 14.15
        ty = ey + 320 * fall ** 2
        if ty < GROUND:
            d.ellipse([(ex - 3) * SS, (ty - 2) * SS, (ex + 3) * SS, (ty + 7) * SS], fill=(248, 250, 255, 255))
        else:
            rr = 6 + 60 * (fall - np.sqrt((GROUND - ey) / 320))
            d.ellipse([(ex - rr) * SS, (GROUND - rr / 4) * SS, (ex + rr) * SS, (GROUND + rr / 4) * SS],
                      outline=(255, 255, 255, int(max(0, 200 - rr * 4))), width=2 * SS)

    if t > 47.2:                                       # and returns to his open hand
        u = float(smooth((t - 47.2) / 2.0))
        hand = man[6] + [6, -6]
        feather(d, hand[0] + (1 - u) * 130 + (1 - u) * 60 * np.sin(t * 2.4), hand[1] - (1 - u) * 330,
                0.45 * np.cos(t * 2.4) * (1 - u), float(smooth((t - 47.2) / 0.5)))

    rain(d, t, man[0])

    blue = float(smooth((t - 37.9) / 2.6))
    out = Image.blend(GREY, BLUE, blue) if 0 < blue < 1 else (BLUE if blue else GREY).copy()
    trees = float(1 - smooth((t - 41.35) / 1.8))
    if trees > 0:
        out.alpha_composite(TREES if trees == 1 else scale_alpha(TREES.copy(), trees))
    light = float(min(smooth((t - 26.8) / 1.0), smooth((30.6 - t) / 0.8)))
    if light > 0:
        out.alpha_composite(scale_alpha(LIGHT.copy(), light))
    out.alpha_composite(layer.resize((OW, OH), Image.LANCZOS))

    text = Image.new("RGBA", (OW, OH))
    d = ImageDraw.Draw(text)
    caption(d, t)
    out.alpha_composite(text)
    out = out.convert("RGB")
    dark = float(max(1 - smooth(t / 1.2), smooth((t - 48.9) / (END - 48.9))))
    if dark > 0:
        out = Image.blend(out, Image.new("RGB", out.size, (22, 27, 42)), dark)
    credit(out, t)
    opening_feather(out, t)
    return out


def frame_bytes(i):
    return frame(i / FPS).tobytes()


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--stills":
        for i, t in enumerate(sys.argv[3:]):
            frame(float(t)).save(os.path.join(sys.argv[2], f"still{i:02d}.png"))
        sys.exit()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    ff = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-",
         "-i", SONG, "-af", "apad", "-t", str(END),
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", OUT],
        stdin=subprocess.PIPE)
    with Pool(8) as pool:
        for data in pool.imap(frame_bytes, range(int(END * FPS)), chunksize=2):
            ff.stdin.write(data)
    ff.stdin.close()
    sys.exit(ff.wait())
