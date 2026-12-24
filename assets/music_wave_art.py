#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seoul.night.code  #02  sound wave -> bloom  (피클 버전 · 60fps 3D 몰입형)

직접 합성한 로파이 뮤직박스 비트(저작권 0원, numpy 수학 합성)의 실제 오디오를
FFT로 분석해, 그 에너지에 프레임 단위로 반응하는 9:16 · 60fps 코드 아트 릴스를 만든다.

  대역 -> 시각 매핑
    저음  20 - 200 Hz  : 불꽃(ember) + 꽃 개화(radius)
    중음 200 - 2000 Hz : 꽃잎(petal) + 나선(spiral) + 흩날리는 꽃잎
    고음 2k - 12k Hz   : 눈송이(snow) + 반짝임(twinkle) + 오로라

  3 페이즈 (100 BPM · 3마디 = 7.2s + 0.3s 여운)
    0.0 - 2.5s  개화   : 잔잔한 파형 링 -> 꽃봉오리가 비트에 맞춰 피어나며 줌인
    2.5 - 5.0s  폭발   : 드롭 -> 방사형 불꽃 + 워프 스트리크 + 3D 파티클 터널
    5.0 - 7.5s  회오리 : 고음 눈송이 소용돌이 + 네온 오로라 잔상 -> 루프 연결

실행:
    python3 music_wave_art.py              # 전체: 합성 -> 분석 -> 렌더(60fps) -> mp4
    python3 music_wave_art.py --preview    # 대표 프레임 PNG만 미리보기

필요: python3, numpy, pillow, ffmpeg(libx264, aac)
출력: music_wave_audio_pickle.wav, music_wave_reel_pickle.mp4, music_wave_preview_pickle.png
"""
import os
import sys
import io
import math
import argparse
import subprocess
import tokenize
import glob
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_WAV = os.path.join(HERE, "music_wave_audio_pickle.wav")
OUT_MP4 = os.path.join(HERE, "music_wave_reel_pickle.mp4")
OUT_PNG = os.path.join(HERE, "music_wave_preview_pickle.png")
OUT_FRAME = os.path.join(HERE, "_work")

# ----------------------------------------------------------------------------
# 0. 공통 규격
# ----------------------------------------------------------------------------
W, H = 1080, 1920
FPS = 60
SR = 44100
BPM = 100.0
BEAT = 60.0 / BPM              # 0.6 s
BARS = 3
MUSIC_END = BARS * 4 * BEAT    # 7.2 s
DUR = 7.5                      # 7.2 s + 0.3 s 여운
N_FRAMES = int(round(DUR * FPS))  # 450

ART_Y0 = 96
ART_COLS, ART_ROWS = 90, 45
CELL_W, CELL_H = 12, 24
BLOOM_ROWS = 30                # rows 0..29
WAVE_UP_ROWS = 4               # rows 30..33
WAVE_DN_ROWS = 4               # rows 34..37
SPEC_ROWS = 7                  # rows 38..44
BCX, BCY = 540.0, 456.0        # bloom center (px)
BLOOM_Y0, BLOOM_Y1 = ART_Y0 + 4, ART_Y0 + BLOOM_ROWS * CELL_H - 2
ART_BOTTOM = ART_Y0 + ART_ROWS * CELL_H   # 1176

# 3D 카메라(터널) 상수
FOCAL = 560.0
Z_NEAR = 55.0
WORLD_L = 1250.0

WIN = (26, 1232, 1054, 1900)   # code window box
WIN_TITLE_H = 36
WIN_TAB_H = 28
WIN_STATUS_H = 28
CODE_LINE_H = 24
CODE_FONT_SIZE = 18


# ----------------------------------------------------------------------------
# 1. 폰트
# ----------------------------------------------------------------------------
def _first_existing(paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


def _matplotlib_font(name):
    pats = []
    for base in list(sys.path) + [sys.prefix]:
        if not base:
            continue
        pats += glob.glob(os.path.join(base, "matplotlib", "mpl-data", "fonts", "ttf", name))
        pats += glob.glob(os.path.join(base, "site-packages", "matplotlib", "mpl-data", "fonts", "ttf", name))
        pats += glob.glob(os.path.join(base, "lib", "python*", "site-packages", "matplotlib", "mpl-data", "fonts", "ttf", name))
    return pats


def find_fonts():
    mono = _first_existing(
        _matplotlib_font("DejaVuSansMono.ttf") + [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            "/System/Library/Fonts/Menlo.ttc",
            "C:/Windows/Fonts/consola.ttf",
        ])
    mono_b = _first_existing(
        _matplotlib_font("DejaVuSansMono-Bold.ttf") + [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
            "C:/Windows/Fonts/consolab.ttf",
        ]) or mono
    cjk = _first_existing([
        "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.otf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "C:/Windows/Fonts/malgun.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    ])
    if mono is None:
        raise RuntimeError("고정폭(monospace) TTF 폰트를 찾지 못했습니다.")
    return mono, mono_b, cjk


MONO_PATH, MONO_BOLD_PATH, CJK_PATH = find_fonts()
_font_cache = {}


def TTF(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


# ----------------------------------------------------------------------------
# 2. 오디오 합성 (0원 · 직접 수학 합성 · 외부 샘플/음원 없음)
# ----------------------------------------------------------------------------
def midi_hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def _smooth_env_in(n, attack):
    t = np.arange(n) / SR
    x = np.clip(t / attack, 0, 1)
    return x * x * (3 - 2 * x)


def add_at(buf, start_s, sig, gain=1.0, pan=0.0):
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 < 0:
        return
    seg = sig[: max(0, min(len(sig), len(buf) - i0))]
    if len(seg) == 0:
        return
    ang = (pan + 1.0) * 0.25 * math.pi
    buf[i0:i0 + len(seg), 0] += seg * (gain * math.cos(ang))
    buf[i0:i0 + len(seg), 1] += seg * (gain * math.sin(ang))


def s_kick(amp=1.0):
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 46.0 + 115.0 * np.exp(-t / 0.034)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.155)
    click = np.sin(2 * np.pi * 1750 * t) * np.exp(-t / 0.004) * 0.22
    s = np.tanh((body + click) * 1.7) / 1.25
    s *= np.minimum(1.0, t / 0.0018)
    s[-300:] *= np.linspace(1.0, 0.0, 300)
    return s * amp


def _fft_filter(x, h_fn):
    n = len(x)
    N = 1 << (2 * n - 1).bit_length()
    f = np.fft.rfftfreq(N, 1.0 / SR)
    y = np.fft.irfft(np.fft.rfft(x, N) * h_fn(f), N)
    return y[:n]


def s_snare(rng, amp=1.0):
    n = int(0.30 * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    nz = _fft_filter(nz, lambda f: (1.0 / (1.0 + (f / 6500.0) ** 6)) * (1.0 - 1.0 / (1.0 + (f / 900.0) ** 4)))
    env = np.exp(-t / 0.062)
    env = env + 0.55 * np.exp(-np.maximum(t - 0.020, 0) / 0.045) * (t > 0.020) + 0.38 * np.exp(-np.maximum(t - 0.040, 0) / 0.045) * (t > 0.040)
    tone = np.sin(2 * np.pi * 188 * t) * np.exp(-t / 0.038) * 0.55
    s = nz * env * 0.72 + tone
    s *= np.minimum(1.0, t / 0.001)
    s /= np.max(np.abs(s)) + 1e-9
    s[-400:] *= np.linspace(1.0, 0.0, 400)
    return s * amp


def s_hat(rng, amp=1.0, decay=0.03, length=0.16):
    n = int(length * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    nz = _fft_filter(nz, lambda f: 1.0 - 1.0 / (1.0 + (f / 6800.0) ** 4))
    s = nz * np.exp(-t / decay)
    s *= np.minimum(1.0, t / 0.0008)
    s /= np.max(np.abs(s)) + 1e-9
    return s * amp


def s_crash(rng, dur=0.9, decay=0.22, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    nz = _fft_filter(nz, lambda f: (1.0 / (1.0 + (f / 11000.0) ** 4)) * (1.0 - 1.0 / (1.0 + (f / 2600.0) ** 4)))
    s = nz * np.exp(-t / decay) * np.minimum(1.0, t / 0.002)
    s /= np.max(np.abs(s)) + 1e-9
    s[-800:] *= np.linspace(1.0, 0.0, 800)
    return s * amp


def s_boom(amp=1.0):
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    f = 34.0 + 70.0 * np.exp(-t / 0.09)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.tanh(np.sin(ph) * np.exp(-t / 0.26) * 1.8) / 1.2
    s *= np.minimum(1.0, t / 0.004)
    s[-500:] *= np.linspace(1.0, 0.0, 500)
    return s * amp


def s_bell(f, dur=1.15, amp=1.0):
    """FM 뮤직박스/벨: 짧고 밝은 타격 + 긴 배음 감쇠"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    idx = 1.55 * np.exp(-t / 0.045)
    car = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.01 * t))
    car += 0.30 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t / 0.10)
    car += 0.10 * np.sin(2 * np.pi * 4.02 * f * t) * np.exp(-t / 0.035)
    env = np.exp(-t / 0.42) * (1.0 - np.exp(-t / 0.0025))
    s = car * env
    s[-int(0.08 * SR):] *= np.linspace(1.0, 0.0, int(0.08 * SR))
    return s * amp


def s_ping(f, dur=0.25, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.0 * t)) * np.exp(-t / 0.07)
    s *= np.minimum(1.0, t / 0.0015)
    return s * amp


def s_pad(f, dur, attack=0.28, release=0.55):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for det, ph in ((-0.0055, 0.3), (0.0, 1.1), (0.0045, 2.4)):
        ff = f * (1 + det)
        s += (np.sin(2 * np.pi * ff * t + ph) + 0.34 * np.sin(2 * np.pi * 2 * ff * t + ph * 0.7)
              + 0.16 * np.sin(2 * np.pi * 3 * ff * t) + 0.06 * np.sin(2 * np.pi * 4 * ff * t))
    env = _smooth_env_in(n, attack)
    rel = np.clip((dur - t) / release, 0, 1)
    rel = rel * rel * (3 - 2 * rel)
    return s * env * rel / 3.0


def s_bass(f, dur, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * 2 * f * t) + 0.10 * np.sin(2 * np.pi * 3 * f * t)
    env = np.exp(-t / 0.60) * (1.0 - np.exp(-t / 0.006))
    rel = np.clip((dur - t) / 0.04, 0, 1)
    return np.tanh(s * env * rel * 1.25) * amp


def make_reverb_ir(rng, seconds=1.25, decay=0.30):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = []
    for _ in range(2):
        nz = rng.standard_normal(n) * np.exp(-t / decay)
        a = 0.42
        y = np.empty(n)
        acc = 0.0
        for i in range(n):
            acc = acc + a * (nz[i] - acc)
            y[i] = acc
        y[: int(0.012 * SR)] = 0.0
        out.append(y / (np.sqrt(np.sum(y * y)) + 1e-9))
    return np.stack(out, axis=1)


def fft_convolve(x, h):
    n = len(x) + len(h) - 1
    N = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(h, N), N)
    return y[:n]


def synth_track(verbose=True):
    rng = np.random.default_rng(20261224)
    n = int(round(DUR * SR))
    pad_bus = np.zeros((n, 2))
    bell_bus = np.zeros((n, 2))
    drum_bus = np.zeros((n, 2))
    bass_bus = np.zeros((n, 2))
    fx_bus = np.zeros((n, 2))

    bar_t = 4 * BEAT  # 2.4 s

    # --- 코드 진행: Am7 -> Fmaj7 -> G6 (3마디, 다음 루프의 Am으로 자연스럽게) ---
    chords = [
        (45, [57, 60, 64, 67]),  # Am7  (bass A2)
        (41, [53, 57, 60, 64]),  # Fmaj7
        (43, [55, 59, 62, 64]),  # G6
    ]
    pans = [-0.55, 0.5, -0.22, 0.62]
    for b, (root, notes) in enumerate(chords):
        t0 = b * bar_t
        gain_pad = 0.17 if b != 1 else 0.19
        for j, m in enumerate(notes):
            add_at(pad_bus, t0, s_pad(midi_hz(m), bar_t + 0.12), gain=gain_pad, pan=pans[j])

    # --- 베이스 ---
    for b, (root, _) in enumerate(chords):
        t0 = b * bar_t
        for bt, dur, octv, vel in ((0.0, 0.56, 0, 1.0), (1.5, 0.30, 0, 0.58), (2.0, 0.50, 0, 0.88),
                                   (3.0, 0.32, 0, 0.52), (3.5, 0.24, 12, 0.46)):
            add_at(bass_bus, t0 + bt * BEAT, s_bass(midi_hz(root + octv), dur * BEAT, vel), gain=0.46, pan=0.0)

    # --- 드럼 (스윙 8분) ---
    for b in range(BARS):
        t0 = b * bar_t
        dg = 1.0 if b != 1 else 1.12     # 2마디 드롭: 살짝 더 세게
        for bt, vel in ((0.0, 1.0), (2.5, 0.82)):
            add_at(drum_bus, t0 + bt * BEAT, s_kick(vel), gain=0.88 * dg, pan=0.0)
        if b == 2:
            add_at(drum_bus, t0 + 3.75 * BEAT, s_kick(0.5), gain=0.88, pan=0.0)
        for bt, vel in ((1.0, 0.80), (3.0, 0.95)):
            add_at(drum_bus, t0 + bt * BEAT, s_snare(rng, vel), gain=0.5 * dg, pan=0.04)
        hat_vel = (0.9, 0.42, 0.68, 0.48, 0.88, 0.42, 0.68, 0.55)
        for e in range(8):
            sw = 0.058 if e % 2 == 1 else 0.0
            dec = 0.030 if e % 2 else 0.042
            add_at(drum_bus, t0 + e * 0.5 * BEAT + sw, s_hat(rng, hat_vel[e], decay=dec), gain=0.30 * dg, pan=0.16)
        for bt, vel in ((1.75, 0.25), (3.25, 0.25)):
            add_at(drum_bus, t0 + bt * BEAT, s_hat(rng, vel, decay=0.018, length=0.08), gain=0.30, pan=-0.2)

    # --- 드롭 임팩트 (2.4s) : 크래시 + 서브 붐 ---
    add_at(drum_bus, 2.4, s_crash(rng, 0.95, 0.24, 1.0), gain=0.22, pan=0.0)
    add_at(drum_bus, 2.4, s_crash(rng, 0.8, 0.16, 1.0), gain=0.14, pan=-0.35)
    add_at(drum_bus, 2.4, s_crash(rng, 0.8, 0.16, 1.0), gain=0.14, pan=0.35)
    add_at(bass_bus, 2.4, s_boom(1.0), gain=0.38, pan=0.0)

    # --- 뮤직박스 멜로디 ---
    mel = [
        (0, 0, 76, .95), (0, 1, 81, .58), (0, 2, 84, .86), (0, 3, 81, .48),
        (0, 4, 79, .86), (0, 5, 76, .46), (0, 6, 72, .58), (0, 7, 76, .44),
        (1, 0, 77, .95), (1, 1, 81, .58), (1, 2, 84, .86), (1, 3, 84, .42),
        (1, 4, 81, .86), (1, 5, 79, .46), (1, 6, 77, .58), (1, 7, 72, .44),
        (2, 0, 79, .95), (2, 1, 83, .58), (2, 2, 86, .92), (2, 3, 83, .46),
        (2, 4, 86, .86), (2, 5, 91, .64), (2, 6, 93, .66), (2, 7, 95, .74),
    ]
    for (b, e, m, vel) in mel:
        sw = 0.058 if e % 2 == 1 else 0.0
        tt = b * bar_t + e * 0.5 * BEAT + sw
        add_at(bell_bus, tt, s_bell(midi_hz(m), 1.15, vel), gain=0.40, pan=-0.24 if (m % 2) else 0.24)
    for (b, m) in ((0, 69), (1, 65), (2, 67)):
        add_at(bell_bus, b * bar_t, s_bell(midi_hz(m), 1.3, 0.5), gain=0.30, pan=0.0)

    # --- 2마디(드롭) 16분 벨 아르페지오 (살짝) ---
    arp = [81, 84, 88, 84, 81, 84, 86, 84, 88, 84, 81, 84, 86, 88, 84, 81]
    for e16, m in enumerate(arp):
        add_at(bell_bus, 2.4 + e16 * 0.25 * BEAT, s_bell(midi_hz(m + 12), 0.5, 0.30), gain=0.26, pan=-0.4 if e16 % 2 else 0.4)

    # --- 3마디: 고음 반짝이 (눈송이 회오리 구간) ---
    for e8 in range(16):
        tt = 4.8 + e8 * 0.5 * BEAT + (0.058 if e8 % 2 else 0.0)
        f = rng.uniform(3200, 7600)
        add_at(fx_bus, tt, s_ping(f, 0.18, rng.uniform(0.3, 0.55)), gain=0.13, pan=rng.uniform(-0.7, 0.7))

    # --- 반짝이 벨 트리 (루프 포인트 직전) + 라이저 ---
    for k in range(11):
        tt = 6.50 + 0.048 * k + rng.uniform(0, 0.015)
        f = rng.uniform(2900, 7600)
        add_at(fx_bus, tt, s_ping(f, 0.22, rng.uniform(0.25, 0.5)), gain=0.16, pan=rng.uniform(-0.6, 0.6))
    rn = int(1.35 * SR)
    rt = np.arange(rn) / SR
    rnz = rng.standard_normal(rn)
    rnz = _fft_filter(rnz, lambda f: (1.0 - 1.0 / (1.0 + (f / 4500.0) ** 4)) * (1.0 / (1.0 + (f / 14000.0) ** 2)))
    renv = (rt / 1.35) ** 2.2 * np.clip((1.35 - rt) / 0.10, 0, 1)
    rnz = rnz * renv / (np.max(np.abs(rnz * renv)) + 1e-9)
    add_at(fx_bus, 5.9, rnz, gain=0.10, pan=0.0)

    # --- 빈티지 바이닐 바닥 + 크래클 ---
    for ch in range(2):
        nz = rng.standard_normal(n)
        nz = _fft_filter(nz, lambda f: 1.0 / (1.0 + (f / 900.0) ** 3))
        nz = nz / (np.sqrt(np.mean(nz * nz)) + 1e-9) * 0.0045
        fx_bus[:, ch] += nz
    for _ in range(85):
        tt = rng.uniform(0.05, DUR - 0.1)
        amp = rng.uniform(0.008, 0.03)
        m = int(0.004 * SR)
        pt = np.arange(m) / SR
        pop = rng.standard_normal(m) * np.exp(-pt / 0.0009) * amp
        add_at(fx_bus, tt, pop, gain=1.0, pan=rng.uniform(-0.7, 0.7))

    # --- 킥 사이드체인 덕킹 ---
    kick_times = []
    for b in range(BARS):
        kick_times += [b * bar_t + 0.0, b * bar_t + 2.5 * BEAT]
    kick_times.append(2 * bar_t + 3.75 * BEAT)
    kenv = np.zeros(n)
    for kt in kick_times:
        i0 = int(kt * SR)
        seg = np.exp(-np.arange(n - i0) / SR / 0.125)
        kenv[i0:] = np.maximum(kenv[i0:], seg)
    duck = (1.0 - 0.30 * kenv)[:, None]
    pad_bus *= duck
    bass_bus *= (1.0 - 0.20 * kenv)[:, None]
    bell_bus *= (1.0 - 0.10 * kenv)[:, None]

    # --- 리버브 ---
    ir = make_reverb_ir(rng)
    send = 0.95 * bell_bus + 0.25 * pad_bus + 0.45 * drum_bus
    wet = np.zeros((n, 2))
    for ch in range(2):
        y = fft_convolve(send[:, ch], ir[:, ch])
        wet[:, ch] = y[:n] * 0.42

    mix = 1.0 * drum_bus + 1.0 * bass_bus + 0.95 * pad_bus + 1.0 * bell_bus + 1.0 * fx_bus + wet

    # --- 마스터: 30Hz 하이패스 -> 소프트 클립 -> 노멀라이즈 -> 페이드 ---
    for ch in range(2):
        mix[:, ch] = _fft_filter(mix[:, ch], lambda f: (f / 30.0) ** 4 / (1.0 + (f / 30.0) ** 4))
    mix = np.tanh(mix * 1.05) / 1.05
    peak = np.max(np.abs(mix)) + 1e-9
    mix *= 0.91 / peak
    fi = int(0.004 * SR)
    fo = int(0.28 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5

    if verbose:
        for nm, bs in (("drum", drum_bus), ("bass", bass_bus), ("pad", pad_bus), ("bell", bell_bus), ("fx", fx_bus), ("wet", wet), ("mix", mix)):
            rms = float(np.sqrt(np.mean(bs ** 2)))
            print(f"  [audio] {nm:5s} rms={20 * np.log10(rms + 1e-9):6.1f} dB  peak={np.max(np.abs(bs)):.3f}")
    return mix.astype(np.float32)


def write_wav(path, stereo):
    x = np.clip(stereo, -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ----------------------------------------------------------------------------
# 3. 오디오 분석: 60fps 프레임별 대역 에너지 / 스펙트럼 90밴드 / 파형 / 3D 카메라
# ----------------------------------------------------------------------------
N_BARS = ART_COLS          # 90
N_FFT = 2048


def _rms_band(mag, freqs, lo, hi):
    idx = np.where((freqs >= lo) & (freqs < hi))[0]
    if len(idx) == 0:
        return 0.0
    return float(np.sqrt(np.mean(mag[idx] ** 2)))


def _smooth_tau(v, tau, dt):
    """즉시 어택 + 지수 감쇠 (프레임레이트 독립)"""
    k = math.exp(-dt / tau)
    out = np.empty_like(v)
    prev = 0.0
    for i in range(len(v)):
        prev = max(v[i], prev * k)
        out[i] = prev
    return out


def _ss(x, a, b):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def analyze(mono):
    dt = 1.0 / FPS
    win = np.hanning(N_FFT)
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / SR)
    band_edges = np.logspace(np.log10(40.0), np.log10(16000.0), N_BARS + 1)
    band_centers = np.sqrt(band_edges[:-1] * band_edges[1:])

    low = np.zeros(N_FRAMES); mid = np.zeros(N_FRAMES); high = np.zeros(N_FRAMES)
    spec_db = np.zeros((N_FRAMES, N_BARS))
    wave = np.zeros((N_FRAMES, ART_COLS))
    half = SR // FPS

    for i in range(N_FRAMES):
        t = i / FPS
        c = int(round(t * SR))
        i0 = c - N_FFT // 2
        i1 = i0 + N_FFT
        seg = np.zeros(N_FFT)
        a0 = max(0, i0); a1 = min(len(mono), i1)
        if a1 > a0:
            seg[a0 - i0:a1 - i0] = mono[a0:a1]
        mag = np.abs(np.fft.rfft(seg * win)) / (N_FFT * 0.25)
        low[i] = _rms_band(mag, freqs, 20.0, 200.0)
        mid[i] = _rms_band(mag, freqs, 200.0, 2000.0)
        high[i] = _rms_band(mag, freqs, 2000.0, 12000.0)
        spec_mag = np.interp(band_centers, freqs, mag)
        spec_db[i] = 20.0 * np.log10(spec_mag + 1e-7)
        w0 = int(t * SR); w1 = min(len(mono), w0 + half)
        segw = mono[w0:w1]
        if len(segw) < ART_COLS:
            segw = np.pad(segw, (0, ART_COLS - len(segw)))
        chunks = np.array_split(np.abs(segw), ART_COLS)
        wave[i] = np.array([cc.max() if len(cc) else 0.0 for cc in chunks])

    def _norm(v, p=97.0):
        s = np.percentile(v, p)
        return np.clip(v / (s + 1e-12), 0.0, 1.0)

    low_raw = _norm(low, 90.0)
    low_n = _smooth_tau(low_raw, 0.17, dt)
    mid_n = _smooth_tau(_norm(mid, 97.0), 0.24, dt)
    high_n = _smooth_tau(_norm(high, 93.0), 0.12, dt)

    # 비트 펄스: 저역 상승분(어택) 강조
    onset = np.maximum(0.0, np.diff(low_raw, prepend=low_raw[0]))
    beat = np.zeros(N_FRAMES)
    kb = math.exp(-dt / 0.085)
    prev = 0.0
    for i in range(N_FRAMES):
        prev = max(min(1.0, onset[i] * 5.0), prev * kb)
        beat[i] = prev

    # 스펙트럼 바: 밴드별 dB 자동 게인(AGC) + 감쇠 유지
    top_b = np.percentile(spec_db, 99.0, axis=0, keepdims=True)
    rng_b = 46.0
    sv = np.clip((spec_db - (top_b - rng_b)) / rng_b, 0.0, 1.0) ** 1.35
    tilt = np.linspace(1.02, 0.98, N_BARS)[None, :]
    sv = np.clip(sv * tilt, 0.0, 1.0)
    fb = math.exp(-dt / 0.21)
    bars = np.zeros_like(sv)
    for i in range(N_FRAMES):
        bars[i] = sv[i] if i == 0 else np.maximum(sv[i], bars[i - 1] * fb)
    peaks = np.zeros_like(sv)
    for i in range(N_FRAMES):
        peaks[i] = bars[i] if i == 0 else np.maximum(bars[i], peaks[i - 1] - 1.1 * dt)

    wave_n = np.clip(wave / (np.percentile(wave, 99.9) + 1e-12), 0.0, 1.0) ** 1.5

    # 회전각 (누적 적분)
    rot1 = np.zeros(N_FRAMES)
    for i in range(1, N_FRAMES):
        rot1[i] = rot1[i - 1] + (0.30 + 0.85 * mid_n[i]) * dt
    rot2 = rot1 * 1.45 + 0.5

    # ---------------- 3 페이즈 & 카메라 ----------------
    t = np.arange(N_FRAMES) / FPS
    w2 = _ss(t, 2.05, 2.80) * (1.0 - _ss(t, 4.45, 5.15))
    w1 = 1.0 - _ss(t, 2.05, 2.80)
    w3 = _ss(t, 4.45, 5.15)

    # 꽃 개화(openness): 봉오리(0.16) -> 만개(1.0)
    openness = np.clip(0.16 + 0.84 * _ss(t, 0.20, 2.30) + 0.12 * beat * w1, 0.0, 1.06)
    zoom = 0.86 + 0.30 * _ss(t, 0.0, 2.4) + 0.07 * w2 * beat + 0.12 * _ss(t, 4.8, 7.5)
    R_arr = np.clip((72.0 + 76.0 * openness + (88.0 * low_n + 14.0 * beat) * (0.42 + 0.58 * openness)) * zoom, 56.0, 278.0)
    k1_arr = np.clip(5 + (mid_n * 3.99).astype(int), 5, 8)

    # 카메라 전진(줌인): 시간이 갈수록 빨라지고 드롭/회오리에서 가속
    low_slow = _smooth_tau(low_n, 0.55, dt)
    high_slow = _smooth_tau(high_n, 0.5, dt)
    zspeed = 150.0 + 270.0 * (t / DUR) ** 1.25 + 90.0 * low_slow + 150.0 * w2 + 70.0 * w3
    zcam = np.zeros(N_FRAMES)
    for i in range(1, N_FRAMES):
        zcam[i] = zcam[i - 1] + 0.5 * (zspeed[i] + zspeed[i - 1]) * dt

    # 눈송이 회오리 회전각
    swirl_rate = 0.5 + 1.1 * high_slow + 1.8 * w3 + 0.4 * beat * w2
    swirl = np.zeros(N_FRAMES)
    for i in range(1, N_FRAMES):
        swirl[i] = swirl[i - 1] + 0.5 * (swirl_rate[i] + swirl_rate[i - 1]) * dt

    return {
        "low": low_n, "mid": mid_n, "high": high_n, "beat": beat,
        "bars": bars, "peaks": peaks, "wave": wave_n, "rot1": rot1, "rot2": rot2,
        "w1": w1, "w2": w2, "w3": w3, "open": openness, "R": R_arr, "k1": k1_arr,
        "zcam": zcam, "swirl": swirl,
    }


# ----------------------------------------------------------------------------
# 4. 색 유틸
# ----------------------------------------------------------------------------
def lerp3(a, b, t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def mix3(a, b, c, wb, wc):
    """a + b*wb + c*wc 가중 평균 (wb,wc 는 0..1)"""
    wb = max(0.0, min(1.0, wb)); wc = max(0.0, min(1.0, wc))
    wa = max(0.0, 1.0 - wb - wc)
    s = wa + wb + wc
    return (int((a[0] * wa + b[0] * wb + c[0] * wc) / s),
            int((a[1] * wa + b[1] * wb + c[1] * wc) / s),
            int((a[2] * wa + b[2] * wb + c[2] * wc) / s))


def scale3(c, k):
    return (min(255, int(c[0] * k)), min(255, int(c[1] * k)), min(255, int(c[2] * k)))


def hexc(s):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def rnd01(k, s):
    x = math.sin((k * 1.0 + s) * 12.9898) * 43758.5453
    return x - math.floor(x)


# ----------------------------------------------------------------------------
# 5. 정적 자산 및 기하/파티클 프리컴퓨트
# ----------------------------------------------------------------------------
ART_FONT_SIZE = 19

_ys = ART_Y0 + (np.arange(BLOOM_ROWS) * CELL_H + CELL_H / 2.0)
_xs = np.arange(ART_COLS) * CELL_W + CELL_W / 2.0
GX, GY = np.meshgrid(_xs, _ys)
GEOM_RR = np.hypot(GX - BCX, GY - BCY)
GEOM_TH = np.arctan2(GY - BCY, GX - BCX)
_rng_h = np.random.default_rng(77)
GEOM_HASH = _rng_h.random((BLOOM_ROWS, ART_COLS))

PETAL_GLYPHS = "✿❁✾✽❃"
EDGE_GLYPHS = "✻✼·"
CORE_GLYPHS = "@#&%✦◆"
SWIRL_MAP = "***++~·"
SNOW_GLYPHS = "❄❅❆✻✼"
SNOW_RX = "❀✿❁✾✽❃"
RING_GLYPHS = "·•◦○"

# 반짝임 별 위치 (블룸 영역)
TWINKLES = []
_r2 = np.random.default_rng(1234)
while len(TWINKLES) < 44:
    c = int(_r2.integers(2, ART_COLS - 2))
    r = int(_r2.integers(0, BLOOM_ROWS))
    rr = GEOM_RR[r, c]
    if 150 < rr < 520:
        TWINKLES.append((c, r, float(_r2.uniform(1.6, 4.2)), float(_r2.uniform(0, 6.28)), int(_r2.integers(0, 6))))

# ---------------- 3D 파티클 월드 ----------------
_r3 = np.random.default_rng(4242)

# 별(스타필드): 클래스 0=얼음(고음) 1=보라(중음) 2=핑크(중음) 3=골드(저음)
N_STARS = 250
STAR_R = _r3.uniform(60, 680, N_STARS)
STAR_TH = _r3.uniform(0, 2 * np.pi, N_STARS)
STAR_Z0 = _r3.uniform(0, WORLD_L, N_STARS)
STAR_CLS = _r3.integers(0, 4, N_STARS)
STAR_PH = _r3.uniform(0, 6.28, N_STARS)
STAR_GLYPHS = [["✦", "✧", "·", "+", "*"], ["✧", "·", "+", "✦"], ["✦", "·", "*", "✧"], ["✧", "·", "*", "+"]]
STAR_COLORS = [(190, 232, 255), (172, 132, 255), (255, 110, 184), (255, 206, 112)]
STAR_BAND = ["high", "mid", "mid", "low"]

# 터널 링
N_RINGS = 10
RING_SP = 165.0
RING_R = 440.0
RING_L = N_RINGS * RING_SP
RING_COLORS = [(80, 230, 255), (170, 120, 255), (255, 100, 190), (255, 170, 90)]
RING_DOTS = 46
RING_ANGLES = np.linspace(0, 2 * np.pi, RING_DOTS, endpoint=False)

# 불꽃 폭발(드롭)
_rb = np.random.default_rng(909)
BURST_TIMES = [(2.42, 1.0), (3.00, 0.72), (3.42, 0.62), (3.92, 0.92), (4.22, 0.78), (4.52, 0.66), (4.82, 1.0), (5.42, 0.55)]
BURSTS = []
for (tb, power) in BURST_TIMES:
    bn = int(58 + 58 * power)
    bd = _rb.normal(size=(bn, 3))
    bd /= np.linalg.norm(bd, axis=1, keepdims=True)
    BURSTS.append({
        "tb": tb, "power": power, "d": bd,
        "spd": _rb.uniform(330, 760, bn) * (0.8 + 0.4 * power),
        "z0": float(_rb.uniform(300, 540)),
        "ox": float(_rb.uniform(-90, 90)), "oy": float(_rb.uniform(-70, 70)),
        "life": float(0.90 + 0.25 * _rb.random()),
        "ph": _rb.uniform(0, 6.28, bn),
    })

# 눈송이 회오리 (3D 원통)
N_SNOW3 = 200
SNOW3_R = _r3.uniform(270, 760, N_SNOW3)
SNOW3_TH = _r3.uniform(0, 2 * np.pi, N_SNOW3)
SNOW3_Z0 = _r3.uniform(0, WORLD_L, N_SNOW3)
SNOW3_G = _r3.integers(0, len(SNOW_GLYPHS), N_SNOW3)
SNOW3_PH = _r3.uniform(0, 6.28, N_SNOW3)

CODE_TEXT = '''import numpy as np

def bloom(frame, t, sr=44100, n_fft=2048):
    """sound wave -> bloom, tunnel, snow (3D)"""
    mag = np.abs(np.fft.rfft(frame * np.hanning(n_fft)))
    freqs = np.fft.rfftfreq(n_fft, 1 / sr)

    low  = band(mag, freqs,   20,   200)   # bass  -> flame
    mid  = band(mag, freqs,  200,  2000)   # chord -> petals
    high = band(mag, freqs, 2000, 12000)   # bell  -> snowflake

    R = 90 + 240 * low                     # bloom radius
    k = 5 + int(mid * 4)                   # petal count
    spin = 0.35 * t + 1.2 * mid_acc        # spiral twist
    for r, theta in polar_grid(90, 30):
        petal = R * (0.62 + 0.38 * abs(cos(k * theta / 2 + spin)))
        if abs(r - petal) < 12:            # mid  -> flower petals
            ink(FLOWER, warm(low, r / R))
        if abs(r - spiral(theta)) < 9:     # mid  -> swirl
            ink(SWIRL, cool(mid))
        if r > R * 1.30 and high > 0.30:   # high -> snowflake
            ink(FLAKE, ice(high))
    embers(low); spectrum(mag, freqs)      # flame + eq bars'''

# VS Code Dark+ 계열 팔레트
C_DEFAULT = hexc("#D4D4D4")
C_COMMENT = hexc("#6A9955")
C_STRING = hexc("#CE9178")
C_NUMBER = hexc("#B5CEA8")
C_BLUE = hexc("#569CD6")
C_PURPLE = hexc("#C586C0")
C_FUNC = hexc("#DCDCAA")
C_VAR = hexc("#9CDCFE")
C_CONST = hexc("#4FC1FF")
C_OP = hexc("#D4D4D4")
BRACKET_COLORS = [hexc("#FFD700"), hexc("#DA70D6"), hexc("#179FFF")]
BLUE_KW = {"def", "class", "None", "True", "False", "self"}
PY_BUILTINS = {"print", "len", "range", "abs", "int", "float", "min", "max", "sum", "cos", "sin", "open"}
BR_OPEN = "([{"
BR_CLOSE = ")]}"
PY_KW = {"import", "from", "as", "for", "in", "if", "elif", "else", "while", "return", "and", "or", "not",
         "break", "continue", "with", "lambda", "yield", "pass", "raise"}


def highlight_code(code):
    lines = code.split("\n")
    styled = [[C_DEFAULT] * len(ln) for ln in lines]
    toks = list(tokenize.generate_tokens(io.StringIO(code).readline))
    depth = 0
    prev_tok = None
    for i, tok in enumerate(toks):
        typ, s, st, en, _ = tok
        color = None
        if typ == tokenize.COMMENT:
            color = C_COMMENT
        elif typ == tokenize.STRING:
            color = C_STRING
        elif typ == tokenize.NUMBER:
            color = C_NUMBER
        elif typ == tokenize.NAME:
            nxt = toks[i + 1][1] if i + 1 < len(toks) else ""
            if s in BLUE_KW:
                color = C_BLUE
            elif s in PY_KW:
                color = C_PURPLE
            elif prev_tok == "def":
                color = C_FUNC
            elif s.isupper() and len(s) > 1:
                color = C_CONST
            elif nxt == "(":
                color = C_FUNC
            elif s in PY_BUILTINS:
                color = C_FUNC
            else:
                color = C_VAR
        elif typ == tokenize.OP:
            if s in BR_OPEN:
                color = BRACKET_COLORS[depth % len(BRACKET_COLORS)]
                depth += 1
            elif s in BR_CLOSE:
                depth = max(0, depth - 1)
                color = BRACKET_COLORS[depth % len(BRACKET_COLORS)]
            else:
                color = C_OP
        if typ not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
            prev_tok = s
        if color is None:
            continue
        (r0, c0), (r1, c1) = st, en
        for r in range(r0 - 1, min(r1, len(lines))):
            a = c0 if r == r0 - 1 else 0
            b = c1 if r == r1 - 1 else len(lines[r])
            for cc in range(a, min(b, len(lines[r]))):
                styled[r][cc] = color
    return lines, styled


class StaticAssets:
    def __init__(self):
        self.art_font = TTF(MONO_PATH, ART_FONT_SIZE)
        self.burst_font = TTF(MONO_PATH, 24)
        self.mono_small = TTF(MONO_PATH, 16)
        self.mono_tiny = TTF(MONO_PATH, 14)
        self.mono_med = TTF(MONO_PATH, 15)
        self.mono_12 = TTF(MONO_PATH, 12)
        self.mono_13 = TTF(MONO_PATH, 13)
        self.mono_hdr = TTF(MONO_BOLD_PATH, 30)
        self.cjk18 = TTF(CJK_PATH, 18) if CJK_PATH else None
        self.cjk20 = TTF(CJK_PATH, 20) if CJK_PATH else None
        self.code_font = TTF(MONO_PATH, CODE_FONT_SIZE)
        self.uifont_s = TTF(MONO_PATH, 13)
        self._build_bg()
        self._build_glow()
        self._build_header()
        self._build_legend()
        self._build_window()
        self._build_bottom()

    # --- 배경 ---
    def _build_bg(self):
        top = np.array([5.0, 6.0, 16.0])
        bot = np.array([11.0, 7.0, 26.0])
        g = np.linspace(0, 1, H)[:, None, None]
        col = top[None, None, :] * (1 - g) + bot[None, None, :] * g
        img = np.broadcast_to(col, (H, W, 3)).copy()
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.hypot((xx - W / 2) / (W * 0.72), (yy - H * 0.42) / (H * 0.58))
        vig = np.clip(1.15 - 0.55 * d * d, 0.35, 1.0)
        img *= vig[..., None]
        rg = np.random.default_rng(5)
        noise = rg.random((H, W, 1))
        img *= (0.97 + 0.06 * noise)
        img = np.clip(img, 0, 255).astype(np.uint8)
        self.bg = Image.fromarray(img, "RGB").convert("RGBA")

    # --- 중앙 방사형 글로우 (양자화 캐시) ---
    def _build_glow(self):
        size = 1000
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
        c = size / 2.0
        d = np.hypot(xx - c, yy - c) / (size * 0.5)
        fall = np.clip(1.0 - d, 0, 1) ** 2.3
        base_alpha = (fall * 78).astype(np.float32)
        rgb = np.zeros((size, size, 3), dtype=np.float32)
        c_in = np.array([190.0, 70.0, 255.0])
        c_out = np.array([255.0, 60.0, 150.0])
        mixf = np.clip(d, 0, 1)[..., None]
        rgb[:] = c_in * (1 - mixf) + c_out * mixf
        self.glow_size = size
        self.glow_pos = (int(BCX - size / 2), int(BCY - size / 2))
        self.glow_rgb = rgb.astype(np.uint8)
        self.glow_alpha = base_alpha
        self.glow_cache = {}

    def get_glow(self, k, tint=None):
        """k: 세기(0..1.35), tint: None | 'fire' | 'ice'"""
        lvl = int(round(max(0.0, min(1.35, k)) * 20))
        key = (lvl, tint)
        if key in self.glow_cache:
            return self.glow_cache[key]
        a = np.clip(self.glow_alpha * (lvl / 20.0), 0, 255).astype(np.uint8)
        if tint == "fire":
            rgb = self.glow_rgb.copy()
            rgb[..., 0] = np.clip(rgb[..., 0].astype(np.int16) + 70, 0, 255).astype(np.uint8)
            rgb[..., 1] = np.clip(rgb[..., 1].astype(np.int16) + 30, 0, 255).astype(np.uint8)
        elif tint == "ice":
            rgb = self.glow_rgb.copy()
            rgb[..., 1] = np.clip(rgb[..., 1].astype(np.int16) + 60, 0, 255).astype(np.uint8)
            rgb[..., 2] = np.clip(rgb[..., 2].astype(np.int16) + 40, 0, 255).astype(np.uint8)
        else:
            rgb = self.glow_rgb
        img = Image.fromarray(np.dstack([rgb, a]), "RGBA")
        self.glow_cache[key] = img
        return img

    # --- 헤더 ---
    def _build_header(self):
        img = Image.new("RGBA", (W, ART_Y0), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((28, 44), "♪", font=TTF(MONO_BOLD_PATH, 30), fill=hexc("#FF5FA2") + (255,), anchor="lm")
        d.text((64, 44), "seoul.night.code", font=self.mono_hdr, fill=hexc("#F3F5FF") + (255,), anchor="lm")
        d.text((64 + 320, 46), "#02", font=TTF(MONO_PATH, 22), fill=hexc("#8C96BF") + (255,), anchor="lm")
        d.text((W - 26, 38), "numpy FFT 2048 · 44.1 kHz · 100 BPM · 60 fps", font=self.mono_small, fill=hexc("#8C96BF") + (255,), anchor="rm")
        d.text((W - 26, 62), "REAL SYNTH AUDIO → 3D SPECTRUM TUNNEL", font=self.mono_tiny, fill=hexc("#5F6A95") + (255,), anchor="rm")
        if self.cjk18 is not None:
            d.text((30, 76), "소리 파형이 꽃으로 피어난다", font=self.cjk18, fill=hexc("#9AA6D0") + (255,), anchor="lm")
        gw = W - 52
        line = np.zeros((3, gw, 4), dtype=np.uint8)
        for x in range(gw):
            u = x / (gw - 1)
            if u < 0.5:
                c = lerp3((255, 95, 162), (150, 100, 255), u * 2)
            else:
                c = lerp3((150, 100, 255), (60, 225, 255), (u - 0.5) * 2)
            a = int(255 * min(1.0, (1 - u) * 3.0) * min(1.0, u * 30 + 0.4))
            line[:, x] = (c[0], c[1], c[2], a)
        img.alpha_composite(Image.fromarray(line, "RGBA"), (26, ART_Y0 - 8))
        self.header = img

    # --- 범례 ---
    def _build_legend(self):
        img = Image.new("RGBA", (W, 44), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        items = [
            ("저음 20–200 Hz → 불꽃, 개화", (255, 150, 62)),
            ("중음 200–2 kHz → 꽃잎, 나선", (255, 92, 162)),
            ("고음 2–12 kHz → 눈송이, 반짝임", (86, 220, 255)),
        ]
        font = self.cjk20 if self.cjk20 is not None else self.mono_med
        if self.cjk20 is None:
            items = [("LOW 20-200Hz -> flame, bloom", items[0][1]), ("MID 200-2kHz -> petal, spiral", items[1][1]), ("HIGH 2-12kHz -> snowflake, twinkle", items[2][1])]
        gap = 30
        sq = 11
        widths = []
        for txt, _ in items:
            w = d.textlength(txt, font=font)
            widths.append(sq + 9 + w)
        total = sum(widths) + gap * (len(items) - 1)
        x = (W - total) / 2.0
        for (txt, col), w in zip(items, widths):
            d.rounded_rectangle([x, 17, x + sq, 17 + sq], radius=3, fill=col + (255,))
            d.text((x + sq + 9, 22), txt, font=font, fill=(226, 232, 252, 255), anchor="lm")
            x += w + gap
        self.legend = img

    # --- 코드 창 ---
    def _build_window(self):
        x0, y0, x1, y1 = WIN
        w, h = x1 - x0, y1 - y0
        chrome = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(chrome)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=hexc("#1e1e1e") + (255,))
        d.rounded_rectangle([0, 0, w - 1, 64], radius=16, fill=hexc("#323233") + (255,))
        d.rectangle([0, WIN_TITLE_H, w - 1, 64], fill=hexc("#323233") + (255,))
        for i, c in enumerate((hexc("#ff5f56"), hexc("#ffbd2e"), hexc("#27c93f"))):
            cx = 24 + i * 22
            cy = WIN_TITLE_H // 2
            d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=c + (255,))
        title = "music_wave_art.py — seoul.night.code"
        d.text((w // 2, WIN_TITLE_H // 2), title, font=TTF(MONO_PATH, 14), fill=hexc("#C9CCD1") + (255,), anchor="mm")
        ty0 = WIN_TITLE_H
        ty1 = WIN_TITLE_H + WIN_TAB_H
        d.rectangle([0, ty0, w - 1, ty1], fill=hexc("#252526") + (255,))
        tw = 232
        d.rounded_rectangle([0, ty0, tw, ty1 + 10], radius=10, fill=hexc("#1e1e1e") + (255,))
        d.rectangle([0, ty0 + 2, tw, ty1], fill=hexc("#1e1e1e") + (255,))
        d.rectangle([0, ty0, tw, ty0 + 2], fill=hexc("#007acc") + (255,))
        d.text((22, ty0 + WIN_TAB_H // 2 + 1), "music_wave_art.py", font=TTF(MONO_PATH, 15), fill=(255, 255, 255, 255), anchor="lm")
        d.text((tw + 20, ty0 + WIN_TAB_H // 2 + 1), "render_reel.py", font=TTF(MONO_PATH, 15), fill=hexc("#8b8b8b") + (255,), anchor="lm")
        d.line([0, ty1, w, ty1], fill=hexc("#2b2b2b") + (255,), width=1)

        code_top = WIN_TITLE_H + WIN_TAB_H
        lines, styled = highlight_code(CODE_TEXT)
        for i in range(len(lines)):
            yy = code_top + i * CODE_LINE_H + CODE_LINE_H // 2
            d.text((54, yy), str(i + 1), font=TTF(MONO_PATH, 14), fill=hexc("#6e7681") + (255,), anchor="rm")

        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        cf = self.code_font
        cw = cf.getlength("M")
        code_x = 66
        for i, cols in enumerate(styled):
            y = code_top + i * CODE_LINE_H + 4
            j = 0
            n = len(cols)
            while j < n:
                k = j + 1
                while k < n and cols[k] == cols[j]:
                    k += 1
                run = lines[i][j:k]
                if run.strip():
                    ld.text((code_x + j * cw, y), run, font=cf, fill=cols[j] + (255,), anchor="la")
                j = k
        self.code_layer = layer

        # --- WATCH 패널 (정적 라벨) ---
        self.watch_x = w - 228
        self.watch_y = code_top + 12
        wx, wy = self.watch_x, self.watch_y
        d.text((wx, wy), "WATCH", font=self.mono_12, fill=hexc("#C586C0") + (255,), anchor="lm")
        d.text((wx + 48, wy), "live FFT", font=self.mono_12, fill=hexc("#6a6a6a") + (255,), anchor="lm")
        d.line([wx, wy + 10, w - 14, wy + 10], fill=hexc("#333333") + (255,), width=1)
        self.watch_rows = {}
        for idx, (lab, col) in enumerate((("low", (255, 160, 80)), ("mid", (255, 110, 170)), ("high", (110, 220, 255)))):
            ry = wy + 26 + idx * 20
            d.text((wx, ry), lab, font=self.mono_13, fill=col + (255,), anchor="lm")
            self.watch_rows[lab] = ry
        self.watch_beat_y = wy + 26 + 3 * 20 + 6
        d.text((wx, self.watch_beat_y), "beat", font=self.mono_13, fill=hexc("#9CDCFE") + (255,), anchor="lm")
        self.watch_rk_y = self.watch_beat_y + 22

        # 상태 바
        sy0 = h - WIN_STATUS_H
        d.rounded_rectangle([0, sy0 - 14, w - 1, h - 1], radius=16, fill=hexc("#1e1e1e") + (255,))
        d.rounded_rectangle([0, sy0, w - 1, h - 1 + 16], radius=16, fill=hexc("#007acc") + (255,))
        self.status_left = " main   Python 3.12.16   numpy " + np.__version__
        d.text((16, sy0 + WIN_STATUS_H // 2), self.status_left, font=self.uifont_s, fill=(255, 255, 255, 240), anchor="lm")
        self.status_right_static = "Spaces: 4   UTF-8   LF   ♪ 100 BPM · 60fps"
        d.text((w - 16, sy0 + WIN_STATUS_H // 2), self.status_right_static, font=self.uifont_s, fill=(255, 255, 255, 240), anchor="rm")
        self.status_right_width = d.textlength(self.status_right_static, font=self.uifont_s)

        self.win_chrome = chrome
        self.inset = (x0, y0)
        self.win_size = (w, h)
        self.code_top = code_top
        self.code_lines = lines
        self.active_lines = [i for i in range(len(lines)) if i >= 12 and lines[i].strip()]

    def _build_bottom(self):
        img = Image.new("RGBA", (W, 22), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if CJK_PATH:
            txt = "seoul.night.code #02  |  sound wave → bloom  |  0원 직접 합성 오디오"
            font = TTF(CJK_PATH, 15)
        else:
            txt = "seoul.night.code #02  |  sound wave -> bloom  |  self-synthesized audio"
            font = self.mono_tiny
        d.text((W // 2, 10), txt, font=font, fill=hexc("#586195") + (255,), anchor="mm")
        self.bottom = img


# ----------------------------------------------------------------------------
# 6. 아트 레이어: 2D 꽃/파형/스펙트럼 + 3D 스타필드/터널/불꽃/눈 회오리 + 오로라
# ----------------------------------------------------------------------------
def gcell(c, r):
    return (c * CELL_W + CELL_W / 2.0, ART_Y0 + r * CELL_H + CELL_H / 2.0)


def px_to_cell(x, y):
    c = int(round((x - CELL_W / 2.0) / CELL_W))
    r = int(round((y - ART_Y0 - CELL_H / 2.0) / CELL_H))
    return c, r


def in_bloom(c, r):
    return 0 <= r < BLOOM_ROWS and 0 <= c < ART_COLS


def draw_bloom(drw, font, t, R, rot1, rot2, low, mid, high, beat, k1, k2, k3, openness, w2, w3):
    """소리 -> 만다라 꽃: 봉오리 개화(openness) + 3페이즈 팔레트(평온/불꽃/얼음)"""
    RR, TH, HSH = GEOM_RR, GEOM_TH, GEOM_HASH

    def petals(k, rot, r_in, r_out_f, width_k, power=0.68):
        u = (RR - r_in * R) / ((r_out_f - r_in) * R + 1e-6)
        frac = ((TH - rot) * k / (2 * np.pi)) % 1.0
        da = np.minimum(frac, 1.0 - frac) * (2 * np.pi / k)
        hw = (np.pi / k) * width_k * np.clip(np.sin(np.pi * np.clip(u, 0, 1)), 0, 1) ** power
        m = (u > 0.0) & (u < 1.0) & (da <= hw)
        return m, u, da, hw

    r_out_o = 0.42 + 0.58 * openness
    r_out_i = 0.20 + 0.36 * openness
    r_out_s = 0.10 + 0.14 * openness
    m_out, u_o, da_o, hw_o = petals(k1, rot1, 0.30 * openness + 0.04, r_out_o, 0.52 + 0.34 * openness)
    m_in, u_i, da_i, hw_i = petals(k2, rot2, 0.12, r_out_i, 0.58 + 0.32 * openness)
    m_small, u_s, da_s, hw_s = petals(k3, rot1 * 1.9 + 0.6, 0.04, r_out_s, 0.70 + 0.25 * openness, 0.5)
    rc = R * (0.05 + 0.03 * low + 0.02 * beat)
    m_core = RR < rc

    # 시안 나선 팔 (불꽃 페이즈에선 분홍빛으로)
    phi = TH - rot2 * 1.2 - 2.3 * np.log(RR / R + 0.05)
    dsp = np.abs(phi - np.pi * np.round(phi / np.pi)) * RR
    m_sp = (dsp < 4.0 + 2.0 * mid) & (RR > 0.20 * R) & (RR < 1.12 * R)
    spiral_base = (55, 228, 255)
    spiral_fire = (255, 120, 200)
    spiral_ice = (120, 255, 235)
    spiral_col = mix3(spiral_base, spiral_fire, spiral_ice, w2, w3)

    taken = m_core | m_in | m_out | m_small
    rows, cols = np.where(taken | m_sp)
    for r, c in zip(rows.tolist(), cols.tolist()):
        h = float(HSH[r, c])
        rr = float(RR[r, c])
        x, y = gcell(c, r)
        if m_core[r, c]:
            g = CORE_GLYPHS[int(h * 997) % len(CORE_GLYPHS)]
            col = lerp3((255, 226, 150), (255, 255, 255), min(1.0, 0.35 + 0.65 * low + 0.3 * beat))
            if w3 > 0.3:
                col = lerp3(col, (215, 245, 255), (w3 - 0.3) * 0.8)
            a = int(min(255, 210 + 45 * beat))
            drw.text((x, y), g, font=font, fill=col + (a,), anchor="mm")
        elif m_small[r, c]:
            uu = float(u_s[r, c])
            ff = float(da_s[r, c]) / (float(hw_s[r, c]) + 1e-6)
            g = "✦" if uu > 0.80 else ("✿" if ff < 0.72 else "·")
            base = lerp3((255, 240, 190), (255, 170, 230), uu)
            col = mix3(base, lerp3((255, 230, 140), (255, 130, 90), uu), lerp3((190, 245, 255), (255, 255, 255), uu), w2 * 0.85, w3 * 0.9)
            col = scale3(col, 0.86 + 0.22 * mid + 0.12 * beat)
            drw.text((x, y), g, font=font, fill=col + (245,), anchor="mm")
        elif m_in[r, c]:
            uu = float(u_i[r, c])
            ff = float(da_i[r, c]) / (float(hw_i[r, c]) + 1e-6)
            if uu > 0.88:
                g = "❀"
            elif ff > 0.70 or h < 0.44:
                g = "·"
            else:
                g = "✿" if h > 0.6 else "✾"
            base = lerp3((152, 108, 255), (255, 104, 200), uu)
            fire = lerp3((255, 70, 130), (255, 178, 70), uu)
            ice = lerp3((90, 150, 255), (150, 250, 240), uu)
            col = mix3(base, fire, ice, w2 * 0.85, w3 * 0.9)
            col = scale3(col, (0.72 + 0.30 * mid + 0.12 * beat + 0.34 * uu) * (0.88 + 0.12 * math.sin(t * 7.0 + rr * 0.05)))
            drw.text((x, y), g, font=font, fill=col + (245,), anchor="mm")
        elif m_out[r, c]:
            uu = float(u_o[r, c])
            ff = float(da_o[r, c]) / (float(hw_o[r, c]) + 1e-6)
            if uu > 0.90:
                g = "❀"
            elif ff > 0.76:
                g = "✻" if h < 0.45 else "·"
            elif h < 0.40:
                g = "·"
            else:
                g = "✾" if h > 0.55 else "✽"
            base = lerp3((255, 72, 156), (255, 196, 78), uu)
            fire = lerp3((255, 64, 70), (255, 226, 100), uu)
            ice = lerp3((80, 190, 255), (235, 252, 255), uu)
            col = mix3(base, fire, ice, w2 * 0.85, w3 * 0.9)
            col = scale3(col, (0.70 + 0.30 * low + 0.13 * beat + 0.40 * uu) * (0.88 + 0.12 * math.sin(t * 8.0 + rr * 0.04)))
            a = 250 if ff <= 0.76 else 185
            drw.text((x, y), g, font=font, fill=col + (a,), anchor="mm")
        elif m_sp[r, c]:
            g = SWIRL_MAP[int(h * 724) % len(SWIRL_MAP)]
            col = scale3(spiral_col, 0.86 + 0.28 * mid)
            drw.text((x, y), g, font=font, fill=col + (175,), anchor="mm")

    # 주변 스타더스트
    prob = (0.02 + 0.07 * mid) * np.clip(1.0 - RR / (1.20 * R), 0, 1)
    dust = (~taken) & (~m_sp) & (RR < 1.20 * R) & (HSH < prob)
    rows, cols = np.where(dust)
    for r, c in zip(rows.tolist(), cols.tolist()):
        h = float(HSH[r, c])
        x, y = gcell(c, r)
        col = scale3(mix3((118, 92, 235), (200, 100, 190), (90, 150, 255), w2 * 0.6, w3 * 0.7), 0.85 + 0.3 * mid)
        drw.text((x, y), "·" if h > 0.3 else ".", font=font, fill=col + (125,), anchor="mm")


def draw_wave_ring(drw, font, t, R, bars_row, beat, alpha_k, rot):
    """오디오 파형 링: 스펙트럼 90밴드를 원형으로 감아 3D 링처럼 회전"""
    n = 84
    r0 = R * 1.12 + 6 * math.sin(t * 2.0)
    pal = [(255, 170, 60), (255, 80, 150), (150, 110, 255), (80, 220, 255)]
    for j in range(n):
        ang = 2 * math.pi * j / n + rot
        v = float(bars_row[int(j * N_BARS / n) % N_BARS])
        L = 6.0 + 80.0 * v * (0.55 + 0.45 * beat)
        steps = int(L // 13) + 1
        ca, sa = math.cos(ang), math.sin(ang)
        u = (j / n) * 4.0
        i0 = int(u) % 4
        col = lerp3(pal[i0], pal[(i0 + 1) % 4], u - int(u))
        for s_ in range(steps):
            rr = r0 + s_ * 13.0
            x = BCX + rr * ca
            y = BCY + rr * sa
            c, r = px_to_cell(x, y)
            if not in_bloom(c, r):
                continue
            a = int((230 - s_ * 34) * alpha_k)
            if a < 18:
                break
            g = "•" if s_ == 0 else "·"
            drw.text(gcell(c, r), g, font=font, fill=scale3(col, 0.85 + 0.3 * v) + (a,), anchor="mm")


def draw_snow(drw, font, t, R, high, beat, w3):
    n = 18
    rf_base = min(R * 1.27, 340.0)
    fade = 1.0 - 0.55 * w3
    for j in range(n):
        ang = 2 * math.pi * j / n + 0.22 * t + 0.16 * math.sin(t * 0.9 + j * 1.3)
        rf = rf_base + 11 * math.sin(t * 2.4 + j * 1.7) + 12 * high
        x = BCX + rf * math.cos(ang)
        y = BCY + rf * math.sin(ang)
        b = high * (0.72 + 0.28 * math.sin(t * 6.0 + j * 2.1)) + 0.16 * beat + 0.04
        if b < 0.10:
            continue
        c, r = px_to_cell(x, y)
        if not in_bloom(c, r):
            continue
        g = SNOW_GLYPHS[j % len(SNOW_GLYPHS)]
        col = lerp3((110, 190, 255), (240, 250, 255), min(1.0, b * 1.15))
        a = int((60 + 195 * min(1.0, b * 1.6)) * fade)
        drw.text(gcell(c, r), g, font=font, fill=col + (a,), anchor="mm")


def draw_twinkles(drw, font, t, high):
    for (c, r, fq, ph, kind) in TWINKLES:
        b = high * (0.55 + 0.45 * math.sin(2 * math.pi * fq * t + ph)) + 0.07 * math.sin(2 * math.pi * 0.55 * t + ph)
        if b < 0.22:
            continue
        if b > 0.52:
            g = "✦✧+"[kind % 3]
        else:
            g = "·"
        a = int(255 * min(1.0, (b - 0.2) / 0.62))
        if kind % 3 == 0:
            col = (205, 235, 255)
        elif kind % 3 == 1:
            col = (255, 236, 180)
        else:
            col = (190, 150, 255)
        drw.text(gcell(c, r), g, font=font, fill=col + (a,), anchor="mm")


EMBER_RATE = 26.0
PETAL_RATE = 12.0


def draw_embers(drw, font, t, F):
    k0 = int(max(0, (t - 1.6) * EMBER_RATE))
    k1 = int(t * EMBER_RATE)
    lowf = F["low"]
    for k in range(k0, k1 + 1):
        t0 = k / EMBER_RATE
        age = t - t0
        if age < 0:
            continue
        if rnd01(k, 1.0) > 0.25 + 0.75 * float(lowf[min(N_FRAMES - 1, max(0, int(t0 * FPS)))]):
            continue
        life = 0.85 + 0.65 * rnd01(k, 2.0)
        if age > life:
            continue
        u = age / life
        x0 = BCX + (rnd01(k, 3.0) - 0.5) * 360
        y0 = ART_Y0 + BLOOM_ROWS * CELL_H + 4 + rnd01(k, 4.0) * 8.0
        vy = 150 + 200 * rnd01(k, 5.0)
        x = x0 + 22 * math.sin(age * 4.5 + rnd01(k, 6.0) * 6.28) + (rnd01(k, 7.0) - 0.5) * 70 * age
        y = y0 - vy * age - 22 * age * age
        c, r = px_to_cell(x, y)
        if not in_bloom(c, r):
            continue
        if u < 0.28:
            g = "*"
        elif u < 0.62:
            g = "•"
        else:
            g = "·"
        if u < 0.6:
            col = lerp3((255, 236, 160), (255, 122, 46), u / 0.6)
        else:
            col = lerp3((255, 122, 46), (168, 44, 30), (u - 0.6) / 0.4)
        a = int(255 * (1 - u) ** 1.15)
        if a < 10:
            continue
        drw.text(gcell(c, r), g, font=font, fill=col + (a,), anchor="mm")


def draw_petals(drw, font, t, F, R):
    k0 = int(max(0, (t - 2.2) * PETAL_RATE))
    k1 = int(t * PETAL_RATE)
    midf = F["mid"]
    for k in range(k0, k1 + 1):
        t0 = k / PETAL_RATE
        age = t - t0
        if age < 0:
            continue
        if rnd01(k, 11.0) > 0.16 + 0.84 * float(midf[min(N_FRAMES - 1, max(0, int(t0 * FPS)))]):
            continue
        life = 1.25 + 0.75 * rnd01(k, 12.0)
        if age > life:
            continue
        u = age / life
        ang0 = rnd01(k, 13.0) * 6.283
        r0 = R * (0.16 + 0.36 * rnd01(k, 14.0))
        vr = 90 + 150 * rnd01(k, 15.0)
        om = (rnd01(k, 16.0) - 0.5) * 2.2
        rr_ = r0 + vr * age
        ang = ang0 + om * age
        x = BCX + rr_ * math.cos(ang)
        y = BCY + rr_ * math.sin(ang) * 0.84
        c, r = px_to_cell(x, y)
        if not in_bloom(c, r):
            continue
        g = SNOW_RX[int(rnd01(k, 17.0) * 6) % 6]
        pal = [(255, 112, 172), (255, 172, 92), (190, 122, 255), (120, 222, 255), (255, 92, 140)]
        col = pal[int(rnd01(k, 18.0) * 5) % 5]
        a = int(235 * math.sin(math.pi * min(1.0, u)) ** 0.7)
        if a < 12:
            continue
        drw.text(gcell(c, r), g, font=font, fill=col + (a,), anchor="mm")


def draw_stars(layer, drw, font, t, F, i):
    """3D 스타필드 + 워프 스트리크(드롭 페이즈)"""
    zcam = float(F["zcam"][i])
    w2 = float(F["w2"][i]); beat = float(F["beat"][i])
    hi = float(F["high"][i]); md = float(F["mid"][i]); lo = float(F["low"][i])
    bands = {"high": hi, "mid": md, "low": lo}
    # 워프 스트리크 (0.5px~네온 라인)
    if w2 > 0.04:
        for k in range(N_STARS):
            Z = (STAR_Z0[k] - zcam) % WORLD_L + Z_NEAR
            if Z > 520:
                continue
            r = STAR_R[k]
            if r < 120:
                continue
            th = STAR_TH[k]
            X = r * math.cos(th); Y = r * math.sin(th)
            x1 = BCX + FOCAL * X / Z; y1 = BCY + FOCAL * Y / Z
            dz = 140.0 + 260.0 * beat * w2
            Z2 = Z + dz
            x2 = BCX + FOCAL * X / Z2; y2 = BCY + FOCAL * Y / Z2
            if not (BLOOM_Y0 <= y1 <= BLOOM_Y1 and 0 <= x1 <= W):
                continue
            cls = int(STAR_CLS[k])
            b = bands[STAR_BAND[cls]] * (0.55 + 0.45 * math.sin(t * 5.0 + STAR_PH[k]))
            if b < 0.22:
                continue
            col = STAR_COLORS[cls]
            a = int(170 * w2 * min(1.0, b * 1.4))
            if a < 14:
                continue
            drw.line([x1, y1, x2, y2], fill=col + (a,), width=2)

    for k in range(N_STARS):
        Z = (STAR_Z0[k] - zcam) % WORLD_L + Z_NEAR
        if Z < Z_NEAR * 1.05:
            continue
        r = STAR_R[k]
        th = STAR_TH[k] + 0.05 * t * (1.0 if k % 2 else -1.0)
        X = r * math.cos(th); Y = r * math.sin(th)
        x = BCX + FOCAL * X / Z; y = BCY + FOCAL * Y / Z
        if not (BLOOM_Y0 <= y <= BLOOM_Y1 and 6 <= x <= W - 6):
            continue
        cls = int(STAR_CLS[k])
        band = bands[STAR_BAND[cls]]
        b = band * (0.55 + 0.45 * math.sin(t * (3.5 + (k % 5)) + STAR_PH[k])) + 0.16
        depth = min(1.0, 260.0 / Z + 0.25)     # 가까울수록 밝게
        depth = min(depth, (1150.0) / max(Z, 1) if Z > 1150 else 1.0)
        a = int(min(255, (46 + 210 * b) * depth))
        if a < 16:
            continue
        g = STAR_GLYPHS[cls][k % len(STAR_GLYPHS[cls])]
        if b < 0.38 and Z > 500:
            g = "·"
        col = scale3(STAR_COLORS[cls], 0.75 + 0.45 * b)
        c, rr = px_to_cell(x, y)
        if not in_bloom(c, rr):
            continue
        drw.text(gcell(c, rr), g, font=font, fill=col + (a,), anchor="mm")


def draw_tunnel(drw, font, t, F, i):
    """3D 터널 링: 카메라 전진에 따라 커지며 지나가는 원형 링"""
    zcam = float(F["zcam"][i])
    w2 = float(F["w2"][i]); w3 = float(F["w3"][i]); beat = float(F["beat"][i])
    alpha_k = 0.20 * (1.0 - w2 - w3) + 1.0 * w2 + 0.35 * w3
    alpha_k = max(0.0, alpha_k)
    if alpha_k < 0.03:
        return
    for k in range(N_RINGS):
        Z = ((k * RING_SP - zcam + 400.0) % RING_L) + Z_NEAR
        Rp = FOCAL * RING_R / Z
        if Rp < 110 or Rp > 980:
            continue
        colk = RING_COLORS[k % len(RING_COLORS)]
        rotk = 0.22 * t * (1.0 if k % 2 else -1.0) + k * 0.35
        depthk = min(1.0, (980.0 - Rp) / 420.0 + 0.25)
        for m in range(RING_DOTS):
            ang = RING_ANGLES[m] + rotk
            x = BCX + Rp * math.cos(ang)
            y = BCY + Rp * math.sin(ang)
            c, r = px_to_cell(x, y)
            if not in_bloom(c, r):
                continue
            g = RING_GLYPHS[(k + m) % 3]
            a = int(alpha_k * (0.45 + 0.55 * beat * w2 + 0.25 * (1 - w2)) * 150 * depthk)
            if a < 12:
                continue
            drw.text(gcell(c, r), g, font=font, fill=scale3(colk, 0.8 + 0.4 * depthk) + (min(255, a),), anchor="mm")


def draw_bursts(drw, font, t, font_big=None):
    """드롭 방사형 불꽃: 3D 방향으로 퍼지는 파티클 폭발"""
    use_font = font_big if font_big is not None else font
    for bd in BURSTS:
        age = t - bd["tb"]
        if age < 0 or age > bd["life"]:
            continue
        # 충격파 링 (폭발 직후 0.5초): 빠르게 퍼지며 사라지는 네온 링
        if age < 0.50:
            sw_r = 40.0 + 1500.0 * age
            sw_a = int(250 * (1 - age / 0.50) ** 1.15)
            if sw_a > 16 and sw_r < 770:
                col = lerp3((255, 246, 200), (255, 110, 90), age / 0.50)
                prev_pt = None
                for m in range(97):
                    ang = 2 * math.pi * m / 96 + age * 1.6
                    pt = (BCX + sw_r * math.cos(ang), BCY + sw_r * math.sin(ang) - ART_Y0)
                    if prev_pt is not None:
                        drw.line([prev_pt, pt], fill=col + (sw_a,), width=4)
                    prev_pt = pt
                # 링 위 반짝 스파크
                for m in range(0, 96, 4):
                    ang = 2 * math.pi * m / 96 + age * 1.6
                    x = BCX + sw_r * math.cos(ang); y = BCY + sw_r * math.sin(ang)
                    c, r = px_to_cell(x, y)
                    if in_bloom(c, r):
                        drw.text(gcell(c, r), "*", font=use_font, fill=col + (min(255, sw_a + 40),), anchor="mm")
        u = age / bd["life"]
        d = bd["d"]; spd = bd["spd"]; ph = bd["ph"]
        damp = 1.0 - 0.30 * u
        dist = spd * age * damp
        X = bd["ox"] + d[:, 0] * dist
        Y = bd["oy"] + d[:, 1] * dist + 90.0 * age * age
        Z = bd["z0"] + d[:, 2] * dist * 0.85
        ok = Z > Z_NEAR * 0.7
        if not np.any(ok):
            continue
        px = BCX + FOCAL * X[ok] / Z[ok]
        py = BCY + FOCAL * Y[ok] / Z[ok]
        zz = Z[ok]
        phv = ph[ok]
        if u < 0.16:
            col = (255, 252, 224); gl = "✦"; f_use = use_font
        elif u < 0.45:
            col = (255, 206, 96); gl = "*"; f_use = use_font
        elif u < 0.72:
            col = (255, 136, 74); gl = "•"; f_use = font
        else:
            col = (236, 76, 136); gl = "·"; f_use = font
        a0 = int(255 * (1 - u) ** 1.15)
        if a0 < 14:
            continue
        for j in range(len(px)):
            x = float(px[j]); y = float(py[j])
            if not (BLOOM_Y0 <= y <= BLOOM_Y1 and 4 <= x <= W - 4):
                continue
            c, r = px_to_cell(x, y)
            if not in_bloom(c, r):
                continue
            depth = min(1.0, 420.0 / max(float(zz[j]), 1.0) * 0.7 + 0.35)
            tw = 0.75 + 0.25 * math.sin(t * 24.0 + float(phv[j]))
            a = int(min(255, a0 * min(1.0, 1.3 * depth) * tw))
            drw.text(gcell(c, r), gl, font=f_use, fill=col + (a,), anchor="mm")


def draw_snow_vortex(drw, font, t, F, i):
    """3페이즈: 고음 눈송이 3D 회오리 (원통 좌표 + 카메라 전진 + 소용돌이)"""
    w3 = float(F["w3"][i])
    if w3 < 0.03:
        return
    zcam = float(F["zcam"][i])
    swirl = float(F["swirl"][i])
    high = float(F["high"][i])
    for k in range(N_SNOW3):
        Z = (SNOW3_Z0[k] - zcam * 1.05) % WORLD_L + Z_NEAR
        if Z < Z_NEAR * 1.05 or Z > 820.0:
            continue
        r = SNOW3_R[k]
        th = SNOW3_TH[k] + swirl * (520.0 / (r + 260.0))
        X = r * math.cos(th); Y = r * math.sin(th)
        x = BCX + FOCAL * X / Z; y = BCY + FOCAL * Y / Z
        if not (BLOOM_Y0 <= y <= BLOOM_Y1 and 4 <= x <= W - 4):
            continue
        b = high * (0.60 + 0.40 * math.sin(t * 5.0 + SNOW3_PH[k])) + 0.14
        if b < 0.10:
            continue
        depth = min(1.0, 300.0 / Z + 0.22)
        a = int(min(255, 245 * w3 * min(1.0, b * 1.35) * depth))
        if a < 14:
            continue
        g = SNOW_GLYPHS[int(SNOW3_G[k])]
        col = lerp3((120, 196, 255), (240, 252, 255), min(1.0, b * 1.15))
        c, r_ = px_to_cell(x, y)
        if not in_bloom(c, r_):
            continue
        drw.text(gcell(c, r_), g, font=font, fill=col + (a,), anchor="mm")


def aurora_image(t, high, w3):
    """3페이즈 네온 오로라 커튼 (저해상도에서 계산 후 업스케일 + 가벼운 블러)"""
    gw, gh = 135, 135
    u = (np.arange(gw)[None, :] / gw).astype(np.float32)
    v = (np.arange(gh)[:, None] / gh).astype(np.float32)
    alpha = np.zeros((gh, gw), dtype=np.float32)
    acc = np.zeros((gh, gw, 3), dtype=np.float32)
    layers = [
        (0.34, 0.13, 0.85, 1.15, 0.055, (60, 255, 190)),
        (0.48, 0.16, 1.35, -0.85, 0.050, (60, 200, 255)),
        (0.60, 0.14, 0.70, 1.65, 0.048, (180, 110, 255)),
        (0.44, 0.18, 1.80, 0.55, 0.042, (255, 90, 200)),
        (0.72, 0.12, 1.10, -1.35, 0.045, (90, 255, 220)),
    ]
    for li, (cy, amp, fx, fw, thick, col) in enumerate(layers):
        base = cy + amp * np.sin(u * 2 * np.pi * fx + t * fw + li * 1.7) + 0.04 * np.sin(u * 2 * np.pi * fx * 2.3 - t * fw * 1.3)
        dy = base - v
        dyp = np.clip(dy, 0, 9)
        band = (np.exp(-dyp / thick) * 0.82 + np.exp(-dyp / (thick * 3.2)) * 0.30) * (dy > 0)
        rays = 0.45 + 0.55 * np.sin(u * 2 * np.pi * (7 + li * 2.5) + t * (2.6 + li * 0.9) + v * 14.0) ** 2
        a = band * rays
        alpha += a
        acc += a[..., None] * np.array(col, dtype=np.float32)
    rgb = acc / (alpha[..., None] + 1e-5)
    A = np.clip(alpha * (0.50 + 0.50 * high) * w3 * 170.0, 0, 255).astype(np.uint8)
    arr = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), A])
    img = Image.fromarray(arr, "RGBA").resize((W, BLOOM_ROWS * CELL_H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    return img


def draw_wave(font, wave_row):
    """단면(SoundCloud식) 블록 파형을 띠 이미지로 그려 반환 (위쪽 절반)"""
    strip = Image.new("RGBA", (W, WAVE_UP_ROWS * CELL_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(strip)
    maxh = WAVE_UP_ROWS - 0.22
    blocks = "▁▂▃▄▅▆▇█"
    for c in range(ART_COLS):
        v = float(wave_row[c])
        h = min(maxh, v * maxh)
        if h < 0.05:
            y_local = (WAVE_UP_ROWS - 1) * CELL_H + CELL_H / 2.0
            sd.text((c * CELL_W + CELL_W / 2.0, y_local), "·", font=TTF(MONO_PATH, 14), fill=(70, 96, 150, 130), anchor="mm")
            continue
        for j in range(WAVE_UP_ROWS):
            if h <= j + 1e-4:
                break
            frac = min(1.0, h - j)
            g = blocks[max(0, min(7, int(round(frac * 8)) - 1))]
            y_local = (WAVE_UP_ROWS - 1 - j) * CELL_H + CELL_H / 2.0
            col = lerp3((52, 228, 255), (255, 92, 170), j / max(1.0, (WAVE_UP_ROWS - 1)))
            col = scale3(col, 0.82 + 0.3 * min(1.0, v))
            a = int(150 + 105 * min(1.0, v * 1.3))
            sd.text((c * CELL_W + CELL_W / 2.0, y_local), g, font=font, fill=col + (a,), anchor="mm")
    return strip


def draw_spectrum(drw, font, bars_row, peaks_row):
    rows = SPEC_ROWS
    blocks = "▁▂▃▄▅▆▇█"
    for c in range(ART_COLS):
        v = float(bars_row[c])
        pk = float(peaks_row[c])
        h = min(rows, v * rows)
        u = c / (ART_COLS - 1)
        if u < 0.30:
            base = lerp3((255, 96, 62), (255, 160, 60), u / 0.30)
        elif u < 0.58:
            base = lerp3((255, 160, 60), (255, 70, 160), (u - 0.30) / 0.28)
        elif u < 0.82:
            base = lerp3((255, 70, 160), (150, 110, 255), (u - 0.58) / 0.24)
        else:
            base = lerp3((150, 110, 255), (90, 230, 255), (u - 0.82) / 0.18)
        for j in range(rows):
            if h <= j + 1e-4:
                break
            frac = min(1.0, h - j)
            g = blocks[max(0, min(7, int(round(frac * 8)) - 1))]
            r = 38 + SPEC_ROWS - 1 - j
            k_bri = 0.72 + 0.42 * (j / max(1, rows - 1))
            col = scale3(base, k_bri)
            a = int(190 + 65 * (j / max(1, rows - 1)))
            drw.text(gcell(c, r), g, font=font, fill=col + (a,), anchor="mm")
        if pk > 0.06:
            hpk = min(rows - 0.15, pk * rows)
            y_pk = ART_Y0 + ART_ROWS * CELL_H - hpk * CELL_H
            col = scale3(base, 1.15)
            drw.rectangle([c * CELL_W + 3, y_pk - 2, c * CELL_W + CELL_W - 3, y_pk + 1], fill=col + (220,))


def draw_telemetry(drw, t, F, i):
    low = float(F["low"][i]); mid = float(F["mid"][i]); high = float(F["high"][i])
    font = TTF(MONO_PATH, 15)
    x = 14
    y = ART_Y0 + 16
    parts = [("low ", (255, 150, 62), low), ("mid ", (255, 92, 162), mid), ("high ", (86, 220, 255), high)]
    for label, col, v in parts:
        drw.text((x, y), label, font=font, fill=scale3(col, 0.85) + (200,), anchor="lm")
        x += drw.textlength(label, font=font) + 2
        drw.text((x, y), f"{v:.2f}", font=font, fill=(230, 236, 255, 210), anchor="lm")
        x += drw.textlength("0.00", font=font) + 14
    ph = int(F["w3"][i] > 0.5) * 2 + int(F["w2"][i] > 0.5)
    ph_name = ("1 open", "2 burst", "3 vortex")[ph]
    drw.text((x + 6, y), f"phase {ph_name}", font=font, fill=(150, 160, 205, 190), anchor="lm")
    tt = f"t={t:05.2f}s  f{i + 1:03d}/{N_FRAMES}"
    drw.text((W - 14, y), tt, font=font, fill=(150, 160, 205, 190), anchor="rm")


def draw_watch(wd, assets, t, F, i):
    """코드 창 안 WATCH 패널: 실시간 FFT 수치 + 비트 미터"""
    w = assets.win_size[0]
    wx = assets.watch_x
    right = w - 14
    # 미터 블록
    nb = 8
    bx0 = wx + 38
    bw, bgap = 9, 4
    for lab, fk, col in (("low", "low", (255, 160, 80)), ("mid", "mid", (255, 110, 170)), ("high", "high", (110, 220, 255))):
        v = float(F[fk][i])
        ry = assets.watch_rows[lab]
        wd.text((right, ry), f"{v:.2f}", font=assets.mono_13, fill=(212, 212, 212, 255), anchor="rm")
        for b in range(nb):
            x0b = bx0 + b * (bw + bgap)
            filled = (b + 0.5) / nb <= v
            fill = scale3(col, 0.95) + (255,) if filled else (52, 56, 62, 255)
            wd.rectangle([x0b, ry - 4, x0b + bw, ry + 4], fill=fill)
    # 비트 미터 (4분음표 4칸)
    by = assets.watch_beat_y
    cur = int((t / BEAT) % 4)
    beat = float(F["beat"][i])
    for b in range(4):
        cx = bx0 + 10 + b * 28
        if b == cur:
            col = scale3((255, 210, 110), 0.65 + 0.55 * beat) + (255,)
            r_ = 6
        else:
            col = (64, 68, 76, 255)
            r_ = 4
        wd.ellipse([cx - r_, by - r_, cx + r_, by + r_], fill=col)
    bar_idx = int(t / (4 * BEAT)) + 1
    wd.text((right, by), f"bar {min(bar_idx, 3)}/3", font=assets.mono_12, fill=(140, 150, 180, 255), anchor="rm")
    # R / k / open 수치
    ry2 = assets.watch_rk_y
    R = float(F["R"][i]); k1 = int(F["k1"][i]); op = float(F["open"][i])
    wd.text((wx + 38, ry2), f"R={R:3.0f}  k={k1}  open={op:.2f}", font=assets.mono_13, fill=(156, 220, 254, 255), anchor="lm")


def render_frame(i, F, assets, draw_telemetry_on=True):
    t = i / FPS
    low = float(F["low"][i]); mid = float(F["mid"][i]); high = float(F["high"][i]); beat = float(F["beat"][i])
    rot1 = float(F["rot1"][i]); rot2 = float(F["rot2"][i])
    w2 = float(F["w2"][i]); w3 = float(F["w3"][i])
    R = float(F["R"][i]); openness = float(F["open"][i])
    k1 = int(F["k1"][i])
    k2 = 9 - (k1 - 5)
    k3 = 3 + (k1 % 3)

    frame = assets.bg.copy()

    # 방사형 글로우 (페이즈별 색조)
    gk = 0.28 + 0.78 * low + 0.30 * beat
    tint = "fire" if w2 > 0.5 else ("ice" if w3 > 0.5 else None)
    frame.alpha_composite(assets.get_glow(gk, tint), assets.glow_pos)

    # 오로라 (3페이즈, 글리프 뒤)
    if w3 > 0.02:
        aur = aurora_image(t, high, w3)
        frame.alpha_composite(aur, (0, ART_Y0))

    # --- 아트 레이어 (발광용) ---
    layer = Image.new("RGBA", (W, ART_ROWS * CELL_H), (0, 0, 0, 0))
    drw = ImageDraw.Draw(layer)
    font = assets.art_font

    # 3D: 별 + 워프 스트리크 (뒤 레이어)
    draw_stars(layer, drw, font, t, F, i)
    # 3D: 터널 링
    draw_tunnel(drw, font, t, F, i)

    # 2D: 반짝임 -> 꽃 -> 파형 링 -> 눈꽃 링 -> 불티 -> 흩날리는 꽃잎
    draw_twinkles(drw, font, t, high)
    draw_bloom(drw, font, t, R, rot1, rot2, low, mid, high, beat, k1, k2, k3, openness, w2, w3)
    ring_alpha = 0.95 * (1.0 - w2 - w3) + 0.65 * w2 + 0.22 * w3
    if ring_alpha > 0.05:
        draw_wave_ring(drw, font, t, R, F["bars"][i], beat, ring_alpha, rot1 * 0.55)
    draw_snow(drw, font, t, R, high, beat, w3)
    draw_embers(drw, font, t, F)
    draw_petals(drw, font, t, F, R)

    # 3D: 드롭 불꽃 폭발 + 눈송이 회오리
    if w2 > 0.02 or w3 < 0.98:
        draw_bursts(drw, font, t, assets.burst_font)
    draw_snow_vortex(drw, font, t, F, i)

    # 하단 파형(미러) + 스펙트럼
    draw_spectrum(drw, font, F["bars"][i], F["peaks"][i])
    wtop = draw_wave(font, F["wave"][i])
    wy = ART_Y0 + BLOOM_ROWS * CELL_H
    layer.alpha_composite(wtop, (0, wy))
    wbot = wtop.transpose(Image.FLIP_TOP_BOTTOM)
    r_, g_, b_, a_ = wbot.split()
    a_ = a_.point(lambda v: int(v * 0.55))
    wbot = Image.merge("RGBA", (r_, g_, b_, a_))
    layer.alpha_composite(wbot, (0, wy + WAVE_UP_ROWS * CELL_H))

    # 글로우 합성 + 선명 레이어
    glow = layer.filter(ImageFilter.GaussianBlur(5.5))
    gr, gg, gb, ga = glow.split()
    ga = ga.point(lambda v: min(255, int(v * 1.85)))
    glow = Image.merge("RGBA", (gr, gg, gb, ga))
    frame.alpha_composite(glow, (0, ART_Y0))
    frame.alpha_composite(layer, (0, ART_Y0))

    # 오로라 잔상 (글리프 위, 아주 옅게)
    if w3 > 0.30:
        ar_, ag_, ab_, aa_ = aur.split()
        aa_ = aa_.point(lambda v: int(v * 0.42))
        frame.alpha_composite(Image.merge("RGBA", (ar_, ag_, ab_, aa_)), (0, ART_Y0))

    # --- 헤더 / 범례 ---
    frame.alpha_composite(assets.header, (0, 0))
    frame.alpha_composite(assets.legend, (0, ART_Y0 + ART_ROWS * CELL_H + 6))

    if draw_telemetry_on:
        d0 = ImageDraw.Draw(frame)
        draw_telemetry(d0, t, F, i)

    # --- 코드 창 ---
    wb = assets.win_chrome.copy()
    wd = ImageDraw.Draw(wb)
    slot = int(t / (0.5 * BEAT))
    al = assets.active_lines[slot % len(assets.active_lines)]
    y_a = assets.code_top + al * CODE_LINE_H
    wd.rectangle([2, y_a, assets.win_size[0] - 3, y_a + CODE_LINE_H], fill=hexc("#2a2d2e") + (255,))
    wd.text((54, y_a + CODE_LINE_H // 2), str(al + 1), font=TTF(MONO_PATH, 14), fill=hexc("#d4d4d4") + (255,), anchor="rm")
    wb.alpha_composite(assets.code_layer, (0, 0))
    draw_watch(wd, assets, t, F, i)
    col_txt = f"Ln {al + 1}, Col 1"
    right_prefix = f"{col_txt}   {t:04.2f}s   "
    wd.text((assets.win_size[0] - 16 - assets.status_right_width, assets.win_size[1] - WIN_STATUS_H // 2),
            right_prefix, font=assets.uifont_s, fill=(255, 255, 255, 240), anchor="rm")
    frame.alpha_composite(wb, assets.inset)

    frame.alpha_composite(assets.bottom, (0, H - 22))
    return frame.convert("RGB")


# ----------------------------------------------------------------------------
# 7. 대표 프레임 선택 & 렌더링 & 인코딩
# ----------------------------------------------------------------------------
def choose_peak(F):
    """가장 화려한 프레임: 2~3페이즈(불꽃+터널 또는 회오리) 구간에서 종합 점수 최대"""
    score = 0.36 * F["low"] + 0.24 * F["mid"] + 0.30 * F["high"] + 0.26 * F["beat"] + 0.35 * F["w2"] + 0.25 * F["w3"]
    # 드롭 직후(불꽃 폭발 순간)나 3페이즈 회오리 정점을 선호
    lo = int(2.60 * FPS)
    hi = int(7.10 * FPS)
    idx = lo + int(np.argmax(score[lo:hi]))
    return idx


def render_video(F, assets, peak_idx, audio_wav):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", audio_wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        OUT_MP4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    os.makedirs(OUT_FRAME, exist_ok=True)
    for i in range(N_FRAMES):
        img = render_frame(i, F, assets)
        if i == peak_idx:
            img.save(OUT_PNG)
            print(f"  [preview] peak frame {i} (t={i / FPS:.2f}s) -> {OUT_PNG}")
        proc.stdin.write(img.tobytes())
        if i % 30 == 0:
            print(f"  [render] {i + 1}/{N_FRAMES} frames", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg 인코딩 실패 (exit {rc})")
    print(f"  [video] -> {OUT_MP4}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="대표 프레임 PNG만 렌더")
    ap.add_argument("--peak-t", type=float, default=None, help="미리보기 프레임 시각(초) 강제 지정")
    ap.add_argument("--reuse-audio", action="store_true", help="이미 만든 wav 재사용")
    ap.add_argument("--out", type=str, default=None, help="--preview 출력 PNG 경로 지정")
    args = ap.parse_args()

    print("[1/4] 오디오 합성 (직접 수학 합성, 0원)")
    if args.reuse_audio and os.path.exists(OUT_WAV):
        with wave.open(OUT_WAV, "rb") as w:
            raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
            stereo = raw.reshape(-1, 2)
        print("  기존 wav 재사용")
    else:
        stereo = synth_track(verbose=True)
        write_wav(OUT_WAV, stereo)
        print(f"  [wav] -> {OUT_WAV}")

    print("[2/4] 프레임별 FFT 분석 (60fps)")
    mono = stereo.mean(axis=1).astype(np.float64)
    F = analyze(mono)
    peak_idx = choose_peak(F)
    if args.peak_t is not None:
        peak_idx = int(round(max(0, min(DUR - 1e-3, args.peak_t)) * FPS))
    print(f"  peak frame: {peak_idx} (t={peak_idx / FPS:.2f}s)  low={F['low'][peak_idx]:.2f} mid={F['mid'][peak_idx]:.2f} high={F['high'][peak_idx]:.2f} beat={F['beat'][peak_idx]:.2f} w2={F['w2'][peak_idx]:.2f} w3={F['w3'][peak_idx]:.2f}")
    for nm in ("low", "mid", "high", "beat"):
        v = F[nm]
        print(f"  [{nm}] mean={v.mean():.2f} p90={np.percentile(v, 90):.2f} max={v.max():.2f}")

    print("[3/4] 정적 자산 준비")
    assets = StaticAssets()

    if args.preview:
        img = render_frame(peak_idx, F, assets)
        outp = args.out if args.out else OUT_PNG
        img.save(outp)
        print(f"  [preview] -> {outp}")
        return

    print("[4/4] 렌더 + 인코딩 (h264/aac 60fps)")
    render_video(F, assets, peak_idx, OUT_WAV)
    print("완료:", OUT_MP4)


if __name__ == "__main__":
    main()
