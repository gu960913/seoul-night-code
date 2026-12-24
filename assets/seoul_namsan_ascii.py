#!/usr/bin/env python3
"""Seoul Namsan Night Sky - an animated ASCII postcard for your terminal.

Pure Python standard library. Best in any modern truecolor ANSI terminal.

    python3 seoul_namsan_ascii.py            # loop forever (Ctrl+C to stop)
    python3 seoul_namsan_ascii.py --fps 12   # lighter on slow terminals
    python3 seoul_namsan_ascii.py --once     # print a single frame and exit

The frame is a 72 x 40 character grid. Every cell stores (glyph, fg, bg) so
the same picture can be printed to a terminal or drawn by another renderer.
"""

from __future__ import annotations

import argparse
import math
import random
import shutil
import signal
import sys
import time

TAU = 2.0 * math.pi
COLS, ROWS = 72, 40
SUB = ROWS * 2          # half-block rows: every cell holds a top and a bottom color
HORIZON = 24            # first cell row of the Han River
LOOP = 7.0              # seconds; every motion repeats after this

WHITE = (255, 255, 255)
DARK = (10, 10, 30)

SKY_STOPS = [
    (0.00, (4, 5, 14)),
    (0.38, (8, 10, 30)),
    (0.68, (22, 16, 54)),
    (0.88, (48, 26, 76)),
    (1.00, (88, 48, 88)),
]
RIVER_STOPS = [
    (0.00, (44, 44, 90)),
    (0.12, (24, 32, 74)),
    (0.45, (11, 20, 50)),
    (1.00, (4, 7, 18)),
]
NEON = [(64, 226, 255), (166, 118, 255), (255, 108, 190), (255, 198, 92)]
WINDOWS = [
    (255, 206, 112), (255, 232, 186), (196, 218, 255),
    (110, 205, 255), (255, 128, 184), (120, 224, 206), (255, 170, 90),
]
WATER_CHARS = " .~≈≋"   # quiet -> bright reflection
WATER_CUTS = (0.08, 0.19, 0.34, 0.54)


# ---------------------------------------------------------------- helpers

def _mix(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)


def _mul(c, k):
    return (min(255.0, c[0] * k), min(255.0, c[1] * k), min(255.0, c[2] * k))


def _ramp(stops, u):
    u = min(1.0, max(0.0, u))
    for i in range(1, len(stops)):
        if u <= stops[i][0]:
            u0, c0 = stops[i - 1]
            u1, c1 = stops[i]
            f = (u - u0) / (u1 - u0)
            f = f * f * (3.0 - 2.0 * f)
            return _mix(c0, c1, f)
    return stops[-1][1]


def _clampi(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _level(L):
    level = 0
    for cut in WATER_CUTS:
        if L > cut:
            level += 1
    return level


def neon_color(t):
    """Tower lights drift through cyan, violet, pink and gold."""
    p = (t / LOOP % 1.0) * len(NEON)
    i = int(p) % len(NEON)
    f = p - int(p)
    f = f * f * (3.0 - 2.0 * f)
    return _mix(NEON[i], NEON[(i + 1) % len(NEON)], f)


class Scene:
    """Builds the static city once, then paints each frame at time t."""

    def __init__(self):
        rng = random.Random(20261224)
        self.n = SUB * COLS
        self.solid = [[False] * COLS for _ in range(SUB)]
        self.front_mask = [[False] * COLS for _ in range(SUB)]
        self.front_paints: list[tuple[int, float, float, float]] = []  # hill, towers, moon
        self.city_paints: list[tuple[int, float, float, float]] = []   # skyline
        self.lights: list[tuple] = []                             # twinkling pixels
        self.emis_w = [0.0] * COLS                                # static light per column
        self.emis_c = [[0.0, 0.0, 0.0] for _ in range(COLS)]

        self._build_base()
        self._build_moon()
        self._build_hill()
        self._build_tower()
        self._build_lotte()
        self._build_city(rng)
        self.paints = self.city_paints + self.front_paints
        self._build_lights(rng)
        self._build_sky(rng)

    # ------------------------------------------------------------ static

    def _build_base(self):
        self.base_r = [0.0] * self.n
        self.base_g = [0.0] * self.n
        self.base_b = [0.0] * self.n
        for sr in range(SUB):
            if sr < 2 * HORIZON:
                col = _ramp(SKY_STOPS, sr / (2 * HORIZON - 1))
            else:
                col = _ramp(RIVER_STOPS, (sr - 2 * HORIZON) / (2 * (ROWS - HORIZON) - 1))
            for c in range(COLS):
                i = sr * COLS + c
                self.base_r[i], self.base_g[i], self.base_b[i] = col
        self.river_bg = [
            tuple(int(v) for v in _ramp(RIVER_STOPS, (r - HORIZON) / (ROWS - 1 - HORIZON)))
            for r in range(ROWS)
        ]

    def _add_emis(self, c, color, w):
        self.emis_w[c] += w
        e = self.emis_c[c]
        e[0] += color[0] * w
        e[1] += color[1] * w
        e[2] += color[2] * w

    def _solid_paint(self, sr, c, color):
        self.solid[sr][c] = True
        self.city_paints.append((sr * COLS + c, float(color[0]), float(color[1]), float(color[2])))

    def _front_paint(self, sr, c, color):
        self.solid[sr][c] = True
        self.front_mask[sr][c] = True
        self.front_paints.append((sr * COLS + c, float(color[0]), float(color[1]), float(color[2])))

    def _build_moon(self):
        # Crescent moon, cut from the upper right.
        cx, cy, rad = 52.0, 9.0, 4.3
        kx, ky, kr = cx + 2.0, cy - 1.0, rad * 0.94
        cream = (247, 241, 215)
        for sr in range(SUB):
            for c in range(COLS):
                dx, dy = c + 0.5 - cx, sr + 0.5 - cy
                if dx * dx + dy * dy <= rad * rad and (c + 0.5 - kx) ** 2 + (sr + 0.5 - ky) ** 2 > kr * kr:
                    self._front_paint(sr, c, cream)
                    self._add_emis(c, cream, 0.5)
        # Soft halo baked into the sky.
        for sr in range(2 * HORIZON):
            for c in range(COLS):
                d = math.hypot(c + 0.5 - cx, sr + 0.5 - cy)
                h = max(0.0, 1.0 - max(0.0, d - rad) / 8.0) ** 2 * 0.20
                if h > 0.002:
                    i = sr * COLS + c
                    self.base_r[i] = min(255.0, self.base_r[i] + 255 * h * 0.8)
                    self.base_g[i] = min(255.0, self.base_g[i] + 238 * h * 0.8)
                    self.base_b[i] = min(255.0, self.base_b[i] + 205 * h * 0.75)

    def _build_hill(self):
        # Namsan: a broad dark hill between the river and the tower.
        base = 2 * HORIZON - 1                      # subrow 47 = ground line
        self.hill_top = []
        for c in range(COLS):
            d = abs(c - 25)
            h = 7.2 * math.exp(-(d / 9.5) ** 2) + 1.3 * math.exp(-(d / 23.0) ** 2)
            top = base + 1 - int(round(h))
            self.hill_top.append(min(top, base))
            if top > base:
                continue
            for sr in range(top, base + 1):
                f = (sr - top) / max(1, base - top)
                col = _mix((13, 26, 40), (23, 20, 43), f)
                if sr == top:
                    col = (34, 56, 80)              # ridge line catching city light
                self._front_paint(sr, c, col)

    def _build_tower(self):
        cx = 25
        base = 2 * HORIZON - 1
        # Plaza / base station at the foot of the tower.
        for sr in range(36, base + 1):
            for c in range(23, 28):
                edge = c in (23, 27) or sr == 36
                self._front_paint(sr, c, (56, 50, 86) if edge else (18, 16, 34))
        for c in range(23, 28):                     # warm roofline
            self._front_paint(36, c, (208, 152, 100))
            self._add_emis(c, (208, 152, 100), 0.35)
        for sr, c, col in [(37, 24, (255, 214, 140)), (37, 26, (255, 214, 140)),
                           (38, 25, (255, 236, 190))]:
            self._front_paint(sr, c, col)
            self._add_emis(c, col, 0.7)
        # Shaft: one column of cool white light.
        for sr in range(14, 36):
            f = (sr - 14) / 21.0
            col = _mix((214, 230, 255), (150, 172, 224), f)
            self._front_paint(sr, cx, col)
            self._add_emis(cx, col, 0.22)
        # Mast and rings.
        for sr in range(4, 10):
            col = (152, 168, 212)
            self._front_paint(sr, cx, col)
            self._add_emis(cx, col, 0.22)
        for c in (24, 26):
            self._front_paint(8, c, (120, 136, 184))
            self._add_emis(c, (120, 136, 184), 0.22)
        # The neon pod and beacon are painted every frame; mark their cells.
        for sr, c0, c1 in ((2, cx, cx), (3, cx, cx), (9, 23, 27), (10, 22, 28), (11, 22, 28),
                           (12, 23, 27), (13, 24, 26)):
            for c in range(c0, c1 + 1):
                self.solid[sr][c] = True
                self.front_mask[sr][c] = True

    def _build_lotte(self):
        # Lotte World Tower: a slim tapered glass spire far on the right.
        cx, top, base = 61, 19, 2 * HORIZON - 1
        lrng = random.Random(555)
        for sr in range(top, base + 1):
            hw = 0.115 * (sr - top) + 0.5
            c0, c1 = int(round(cx - hw)), int(round(cx + hw))
            for c in range(c0, c1 + 1):
                edge = c in (c0, c1)
                if edge and sr % 3:
                    col = (52, 68, 128)
                    self._add_emis(c, col, 0.16)
                else:
                    col = (18, 20, 50)
                self._front_paint(sr, c, col)
            for c in range(c0 + 1, c1):
                if lrng.random() < 0.15:
                    col = lrng.choice([(180, 205, 255), (150, 200, 255), (120, 185, 255),
                                       (210, 190, 255), (255, 190, 220)])
                    col = _mul(col, lrng.uniform(0.45, 0.9))
                    self._front_paint(sr, c, col)
                    self._add_emis(c, col, 0.5)
        for sr in range(13, top):                   # spire
            self._front_paint(sr, cx, (116, 138, 214))
            self._add_emis(cx, (116, 138, 214), 0.22)

    def _build_city(self, rng):
        # Two rows of buildings: a hazy back row and a darker front row.
        layers = [
            dict(body=(18, 18, 46), roof=(48, 44, 96), w=(4, 9), top=(15, 21),
                 dens=0.34, weight=0.45, bright=0.66, tw=0.08),
            dict(body=(9, 10, 26), roof=(30, 30, 62), w=(5, 10), top=(14, 20),
                 dens=0.46, weight=0.8, bright=0.92, tw=0.16),
        ]
        base = 2 * HORIZON - 1
        for layer in layers:
            x = 0
            while x < COLS:
                w = rng.randint(*layer["w"])
                if x + w > COLS:
                    w = COLS - x
                top = rng.randint(*layer["top"])
                top_sub = min(base - 6, top * 2 + rng.choice((0, 1)))
                for sr in range(top_sub, base + 1):
                    for c in range(x, x + w):
                        if self.front_mask[sr][c]:
                            continue
                        self._solid_paint(sr, c, layer["roof"] if sr == top_sub else layer["body"])
                # Neon crown on some rooftops.
                if rng.random() < 0.30:
                    crown_col = rng.choice([(255, 110, 180), (90, 220, 255), (170, 130, 255), (255, 196, 96)])
                    for c in range(x + 1, x + w - 1):
                        if not self.front_mask[top_sub][c] and (c - x) % 2 == 0:
                            self._solid_paint(top_sub, c, crown_col)
                            self._add_emis(c, crown_col, 0.8)
                # Rooftop antenna with a red tip.
                if w >= 4 and rng.random() < 0.3 and top_sub > 12:
                    ac = x + rng.randint(1, w - 2)
                    for sr in range(top_sub - 3, top_sub):
                        if not self.front_mask[sr][ac]:
                            self._solid_paint(sr, ac, (44, 48, 92))
                    if not self.front_mask[top_sub - 3][ac]:
                        self._solid_paint(top_sub - 3, ac, (255, 90, 110))
                        self._add_emis(ac, (255, 90, 110), 0.6)
                # Windows: dots on a loose grid.
                for sr in range(top_sub + 2, base - 1, 2):
                    for c in range(x + 1, x + w - 1, 2):
                        if self.front_mask[sr][c] or rng.random() > layer["dens"]:
                            continue
                        col = _mul(rng.choice(WINDOWS), layer["bright"] * rng.uniform(0.55, 1.0))
                        if rng.random() < layer["tw"]:
                            self.lights.append((sr, c, col, layer["weight"], rng.random(),
                                                rng.choice((1, 2, 2, 3)), 0.35))
                        else:
                            self._solid_paint(sr, c, col)
                            self._add_emis(c, col, layer["weight"])
                x += w + rng.choice((0, 0, 1))

    def _build_lights(self, rng):
        # Warm houses and road lamps scattered over Namsan.
        base = 2 * HORIZON - 1
        placed = 0
        while placed < 18:
            c = rng.randint(3, 46)
            if 22 <= c <= 28:
                continue
            top = self.hill_top[c]
            if top > base - 3:
                continue
            sr = rng.randint(top + 1, base - 1)
            col = rng.choice([(255, 186, 104), (255, 214, 150), (255, 150, 110)])
            self.lights.append((sr, c, col, 0.5, rng.random(), rng.choice((1, 2)), 0.3))
            placed += 1

    def _build_sky(self, rng):
        # Stars that twinkle on whole cycles, so the loop stays seamless.
        self.stars = []
        tries = 0
        while len(self.stars) < 92 and tries < 4000:
            tries += 1
            c = rng.randrange(COLS)
            r = rng.randrange(0, HORIZON - 2)
            if self.solid[2 * r][c] or self.solid[2 * r + 1][c]:
                continue
            tint = rng.choice([(225, 235, 255), (255, 250, 235), (190, 220, 255), (255, 220, 235), (255, 236, 190)])
            big, small = rng.choice([("✦", "·"), ("✧", "·"), ("*", "·"), ("✦", "*"), ("⋆", "·")])
            self.stars.append((c, r, big, small, tint, rng.random(), rng.choice((1, 1, 2, 2, 3)),
                               rng.uniform(0.45, 0.8), rng.uniform(0.25, 0.45)))

        # Clouds: soft wave-shaped wisps that drift in whole cycles.
        # (row, thickness, waves across the sky, cycles per loop, phase, strength)
        self.clouds = [
            (5.0, 1.5, 2, 1, 0.15, 0.50),
            (9.5, 1.7, 3, -1, 0.62, 0.42),
            (15.0, 1.9, 2, 1, 0.40, 0.38),
        ]

        # Petals drifting down the frame.
        self.petals = []
        for _ in range(16):
            self.petals.append((
                rng.uniform(0, COLS), rng.uniform(0, SUB),
                rng.uniform(1.0, 3.0), rng.random(), float(SUB),
                0.0, rng.choice(("❀", "✿", "·", "*")),
                rng.uniform(0.55, 1.0),
            ))

        # Two shooting stars per loop.
        self.meteors = [
            (0.55, 0.85, 36.0, 1.0, 13.0, 8.5, (230, 240, 255)),
            (3.55, 0.75, 67.0, 0.5, -12.0, 7.0, (255, 240, 220)),
        ]

        # Fireworks over the river: (burst time, x, y, radius, colors, seed)
        self.fireworks = [
            (1.7, 42.5, 10.0, 7.2, [(255, 120, 190), (255, 214, 130)], 3),
            (4.35, 12.5, 9.5, 6.4, [(110, 220, 255), (190, 160, 255)], 5),
            (6.05, 66.5, 12.5, 5.0, [(255, 190, 110), (255, 130, 160)], 8),
        ]
        self.water_phase = [rng.random() for _ in range(COLS)]

    # ------------------------------------------------------------ frame

    def frame(self, t):
        """Render one frame. Returns ROWS lists of (glyph, fg, bg) cells."""
        R = self.base_r[:]
        G = self.base_g[:]
        B = self.base_b[:]
        cw = self.emis_w[:]
        cc = [[e[0], e[1], e[2]] for e in self.emis_c]

        # 1) clouds tint the sky behind everything else
        cloud = [[0.0] * COLS for _ in range(2 * HORIZON)]
        for cy, th, waves, cycles, ph, strength in self.clouds:
            cy_s = cy * 2.0
            for sr in range(max(0, int(cy_s - 5 * th)), min(2 * HORIZON, int(cy_s + 5 * th) + 1)):
                vy = (sr + 0.5 - cy_s) / (th * 2.0)
                if abs(vy) > 2.6:
                    continue
                gy = math.exp(-vy * vy)
                row = cloud[sr]
                for c in range(COLS):
                    u = waves * (c + 0.5) / COLS - cycles * t / LOOP + ph
                    gx = (0.5 + 0.5 * math.cos(TAU * u)) ** 2.0
                    row[c] = min(1.0, row[c] + strength * gx * gy)
        for sr in range(2 * HORIZON):
            row = cloud[sr]
            for c in range(COLS):
                d = row[c]
                if d > 0.02:
                    i = sr * COLS + c
                    R[i] += 52 * d; G[i] += 54 * d; B[i] += 104 * d

        # 2) static silhouettes and steady lights
        for idx, r, g, b in self.paints:
            R[idx] = r; G[idx] = g; B[idx] = b

        # 3) twinkling lights
        for sr, c, col, w, ph, freq, amp in self.lights:
            k = 0.72 + amp * math.sin(TAU * (freq * t / LOOP + ph))
            r, g, b = col[0] * k, col[1] * k, col[2] * k
            i = sr * COLS + c
            R[i] = r; G[i] = g; B[i] = b
            cw[c] += w * k
            cc[c][0] += r * w * k; cc[c][1] += g * w * k; cc[c][2] += b * w * k

        # 4) N Seoul Tower pod, beacon and its neon hue
        neon = neon_color(t)
        pod = [
            (9, 23, 27, _mix(neon, WHITE, 0.50), 1.3),
            (10, 22, 28, _mix(neon, WHITE, 0.15), 1.3),
            (11, 22, 28, neon, 1.3),
            (12, 23, 27, _mix(neon, DARK, 0.22), 0.8),
            (13, 24, 26, _mix(neon, DARK, 0.50), 0.5),
        ]
        for sr, c0, c1, col, w in pod:
            for c in range(c0, c1 + 1):
                i = sr * COLS + c
                R[i] = col[0]; G[i] = col[1]; B[i] = col[2]
                cw[c] += w
                cc[c][0] += col[0] * w; cc[c][1] += col[1] * w; cc[c][2] += col[2] * w
        for c in (22, 24, 26, 28):                  # lit windows on the deck
            i = 10 * COLS + c
            R[i] = 255; G[i] = 245; B[i] = 225
        pulse = 0.15 + 0.85 * (0.5 + 0.5 * math.sin(TAU * 3 * t / LOOP - 1.2)) ** 4
        for sr, k in ((2, 1.0), (3, 0.45)):
            i = sr * COLS + 25
            R[i] = 255 * pulse * k; G[i] = 64 * pulse * k; B[i] = 86 * pulse * k
            cw[25] += 0.5 * pulse * k
            cc[25][0] += R[i] * 0.5 * pulse * k; cc[25][1] += G[i] * 0.5 * pulse * k; cc[25][2] += B[i] * 0.5 * pulse * k
        lb = (0.5 + 0.5 * math.sin(TAU * 2 * t / LOOP)) ** 2
        i = 13 * COLS + 61
        R[i] = 190 + 65 * lb; G[i] = 215 + 40 * lb; B[i] = 255
        cw[61] += 0.5 * lb
        cc[61][0] += R[i] * 0.5 * lb; cc[61][1] += G[i] * 0.5 * lb; cc[61][2] += B[i] * 0.5 * lb

        # 5) fireworks add a glow to the water columns below them
        glyph = [[None] * COLS for _ in range(ROWS)]
        for t0, fx, fy, rad, cols, seed in self.fireworks:
            self._draw_firework(glyph, t, t0, fx, fy, rad, cols, seed, cw, cc, cloud)

        # 6) column energy: how much light each column sends down the river
        energy = [0.0] * COLS
        ecol = [[0.0, 0.0, 0.0] for _ in range(COLS)]
        for c in range(COLS):
            w = cw[c]
            if w > 0.01:
                energy[c] = min(1.0, (w / 8.0) ** 0.78)
                ecol[c][0] = cc[c][0] / w
                ecol[c][1] = cc[c][1] / w
                ecol[c][2] = cc[c][2] / w
        # widen the reflection as it comes closer to the viewer
        esp, csp = [energy], [ecol]
        for rad in (1, 2, 4, 6, 8):
            ne, nc = [0.0] * COLS, [[0.0, 0.0, 0.0] for _ in range(COLS)]
            for c in range(COLS):
                a, b = max(0, c - rad), min(COLS - 1, c + rad)
                n = b - a + 1
                se = sw = sr_ = sg_ = sb_ = 0.0
                for x in range(a, b + 1):
                    w = energy[x]
                    se += w
                    sw += w
                    sr_ += ecol[x][0] * w; sg_ += ecol[x][1] * w; sb_ += ecol[x][2] * w
                ne[c] = se / n
                if sw > 0.0:
                    nc[c] = [sr_ / sw, sg_ / sw, sb_ / sw]
            esp.append(ne)
            csp.append(nc)

        # 7) the Han River
        self._paint_river(t, glyph, esp, csp)

        # 8) stars
        for c, r, big, small, tint, ph, freq, base, amp in self.stars:
            b = base + amp * math.sin(TAU * (freq * t / LOOP + ph))
            b *= 1.0 - 0.85 * max(cloud[2 * r][c], cloud[2 * r + 1][c])
            if b < 0.12:
                continue
            ch = big if b > 0.62 else small
            k = min(1.0, 0.25 + b)
            glyph[r][c] = (ch, _mul(tint, k), (int(R[2 * r * COLS + c]), int(G[2 * r * COLS + c]), int(B[2 * r * COLS + c])))

        # 9) shooting stars
        for t0, dur, x0, y0, dx, dy, tint in self.meteors:
            p = (t - t0) / dur
            if not 0.0 <= p <= 1.25:
                continue
            for k in range(9):
                q = p - k * 0.055
                if not 0.0 <= q <= 1.0:
                    continue
                x = int(x0 + dx * q)
                y = int((y0 + dy * q) / 2)
                if not (0 <= x < COLS and 0 <= y < HORIZON) or self.solid[2 * y][x] or self.solid[2 * y + 1][x]:
                    continue
                fade = (1.0 - k / 9.0) * (1.0 if q <= 1.0 else 0.0)
                if k == 0:
                    glyph[y][x] = ("✦", tint, (int(R[2 * y * COLS + x]), int(G[2 * y * COLS + x]), int(B[2 * y * COLS + x])))
                else:
                    glyph[y][x] = ("·" if k > 3 else "⋆", _mul(tint, 0.15 + 0.75 * fade),
                                   (int(R[2 * y * COLS + x]), int(G[2 * y * COLS + x]), int(B[2 * y * COLS + x])))

        # 10) petals in front of everything
        for x0, y0, amp, ph, fall, drift, petal_ch, bright in self.petals:
            y = (y0 + fall * t / LOOP) % SUB
            x = (x0 + drift * t / LOOP + amp * math.sin(TAU * t / LOOP + ph * TAU)) % COLS
            r, c = int(y / 2) % ROWS, int(x) % COLS
            base_bg = self.river_bg[r] if r >= HORIZON else (int(R[2 * r * COLS + c]), int(G[2 * r * COLS + c]), int(B[2 * r * COLS + c]))
            col = _mul((255, 150, 200), bright * (0.75 + 0.25 * math.sin(TAU * (t / LOOP + ph))))
            glyph[r][c] = (petal_ch, (int(col[0]), int(col[1]), int(col[2])), base_bg)

        # 11) fold everything into (glyph, fg, bg) cells
        cells = []
        for r in range(ROWS):
            row = []
            for c in range(COLS):
                g = glyph[r][c]
                if g is not None:
                    f, b = g[1], g[2]
                    row.append((g[0], (int(min(255, f[0])), int(min(255, f[1])), int(min(255, f[2]))),
                                (int(min(255, b[0])), int(min(255, b[1])), int(min(255, b[2])))))
                    continue
                i0 = 2 * r * COLS + c
                i1 = i0 + COLS
                c0 = (int(R[i0]), int(G[i0]), int(B[i0]))
                c1 = (int(R[i1]), int(G[i1]), int(B[i1]))
                if c0 == c1:
                    row.append((" ", c0, c0))
                else:
                    row.append(("▀", c0, c1))
            cells.append(row)
        return cells

    def _paint_river(self, t, glyph, esp, csp):
        """The Han River: a softened mirror of every light above."""
        for r in range(HORIZON, ROWS):
            d = r - HORIZON + 1
            k = 0 if d < 3 else 1 if d < 5 else 2 if d < 8 else 3 if d < 11 else 4 if d < 14 else 5
            ek, ck = esp[k], csp[k]
            fall = 0.95 ** d
            bg = self.river_bg[r]
            shore = 0.22 if d == 1 else 0.10 if d == 2 else 0.04 if d == 3 else 0.0
            for c in range(COLS):
                wob = (0.35 + 0.10 * d) * math.sin(
                    TAU * (d * 0.31 + t / 3.5) + c * 0.23)
                src = _clampi(c + int(round(wob)), 0, COLS - 1)
                e = ek[src] * fall
                wave = TAU * (d * 0.62 + self.water_phase[c] - 2.0 * t / LOOP)
                streak = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(wave))
                L = e * streak + shore
                L += 0.03 + 0.02 * (0.5 + 0.5 * math.sin(
                    TAU * (c * 0.19 + d * 0.47 - 2 * t / LOOP)))
                ch = WATER_CHARS[_level(L)]
                if ch == " ":
                    glyph[r][c] = (" ", bg, bg)
                    continue
                fg = _mix((70, 120, 175), ck[src], min(1.0, e * 3.4))
                fg = _mul(fg, min(1.4, 0.55 + 1.25 * L))
                glyph[r][c] = (ch, fg, bg)

    def _draw_firework(self, glyph, t, t0, fx, fy, rad, cols, seed, cw, cc, cloud):
        rng = random.Random(seed * 1000 + 7)
        n = 34
        parts = []
        for i in range(n):
            ang = TAU * i / n + rng.uniform(-0.18, 0.18)
            spd = rad * rng.uniform(0.62, 1.05)
            parts.append((ang, spd, cols[i % len(cols)], rng.random()))

        # rising rocket, 0.42 s before the burst
        lead = 0.42
        age = (t - (t0 - lead)) % LOOP
        if 0 <= age < lead and t >= t0 - lead:
            p = age / lead
            rx, ry = fx, 47.0 + (fy - 47.0) * p
            r, c = int(ry / 2), int(rx)
            if 0 <= r < HORIZON and 0 <= c < COLS and not self.solid[2 * r][c]:
                glyph[r][c] = ("⋆", (255, 235, 200), (int(self.base_r[2 * r * COLS + c]), int(self.base_g[2 * r * COLS + c]), int(self.base_b[2 * r * COLS + c])))

        age = (t - t0) % LOOP
        dur = 1.45
        if age >= dur:
            return
        p = age / dur
        alive = (1.0 - p) ** 1.25
        expand = 1.0 - math.exp(-5.5 * age)
        if age < 0.28:                               # white flash at the burst
            cy_, cx_ = int(fy / 2), int(fx)
            if 0 <= cy_ < HORIZON and 0 <= cx_ < COLS:
                glyph[cy_][cx_] = ("✧", (255, 250, 235), (int(self.base_r[2 * cy_ * COLS + cx_]),
                                                           int(self.base_g[2 * cy_ * COLS + cx_]),
                                                           int(self.base_b[2 * cy_ * COLS + cx_])))
        for c in range(COLS):
            g = alive * math.exp(-((c - fx) / 6.5) ** 2) * 0.55
            if g > 0.01:
                cw[c] += g
                cc[c][0] += cols[0][0] * g; cc[c][1] += cols[0][1] * g; cc[c][2] += cols[0][2] * g
        for ang, spd, col, jit in parts:
            m = spd * expand
            x = fx + math.cos(ang) * m
            y = fy + math.sin(ang) * m + 5.0 * age * age       # gravity
            r, c = int(y / 2), int(x)
            if not (0 <= r < HORIZON - 1 and 0 <= c < COLS):
                continue
            if self.solid[2 * r][c] or self.solid[2 * r + 1][c]:
                continue
            a = alive * (0.75 + 0.25 * math.sin(TAU * (age * 9 + jit)))
            if a < 0.12:
                continue
            ch = "✦" if a > 0.62 else "*" if a > 0.36 else "·"
            cc_ = _mul(col, min(1.0, 0.35 + 0.9 * a))
            cg = cloud[2 * r][c]
            bg = (int(self.base_r[2 * r * COLS + c] + 40 * cg),
                  int(self.base_g[2 * r * COLS + c] + 40 * cg),
                  int(self.base_b[2 * r * COLS + c] + 70 * cg))
            glyph[r][c] = (ch, (int(cc_[0]), int(cc_[1]), int(cc_[2])), bg)


# ---------------------------------------------------------------- terminal

def ansi_frame(cells):
    """Turn a frame into one truecolor ANSI string (cursor home, no scroll)."""
    out = ["\x1b[H"]
    for r, row in enumerate(cells):
        parts = []
        last_fg = last_bg = None
        for ch, fg, bg in row:
            f = (int(fg[0]), int(fg[1]), int(fg[2]))
            b = (int(bg[0]), int(bg[1]), int(bg[2]))
            if b != last_bg:
                parts.append(f"\x1b[48;2;{b[0]};{b[1]};{b[2]}m")
                last_bg = b
            if f != last_fg:
                parts.append(f"\x1b[38;2;{f[0]};{f[1]};{f[2]}m")
                last_fg = f
            parts.append(ch)
        out.append("".join(parts))
        out.append("\x1b[0m\r\n" if r < ROWS - 1 else "\x1b[0m")
    return "".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Seoul Namsan Night Sky: an animated ASCII postcard.")
    ap.add_argument("--fps", type=float, default=15.0, help="frames per second (default: 15)")
    ap.add_argument("--once", action="store_true", help="print one frame and exit")
    ap.add_argument("--time", type=float, default=2.4, help="time in seconds for --once (default: 2.4)")
    args = ap.parse_args(argv)

    scene = Scene()
    if args.once or not sys.stdout.isatty():
        sys.stdout.write(ansi_frame(scene.frame(args.time)) + "\n")
        return 0

    size = shutil.get_terminal_size()
    if size.columns < COLS or size.lines < ROWS:
        print(f"This postcard needs a terminal of at least {COLS} x {ROWS} characters "
              f"(yours is {size.columns} x {size.lines}). Resize and run again.")
        return 1

    fps = max(1.0, args.fps)

    def _stop(*_):
        raise KeyboardInterrupt
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _stop)
    sys.stdout.write("\x1b[?25l\x1b[2J")
    start = time.perf_counter()
    try:
        n = 0
        while True:
            t = ((time.perf_counter() - start) % LOOP)
            sys.stdout.write(ansi_frame(scene.frame(t)))
            sys.stdout.flush()
            n += 1
            time.sleep(max(0.0, start + n / fps - time.perf_counter()))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
