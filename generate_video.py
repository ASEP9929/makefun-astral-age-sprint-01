#!/usr/bin/env python3
"""Astral Age Sprint — original 80s New Age space-magic pilot (60 s, 1080x1920).

All visuals are generated programmatically (numpy + PIL); all audio is
synthesised from sine partials (numpy). No borrowed art, music, footage,
characters, logos or real people. Renders 8 shots x 7.5 s at 30 fps and
pipes raw RGB frames straight to ffmpeg, which upscales to 1080x1920 and
muxes the synth-pad track into video.mp4.
"""
import math
import os
import random
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 540, 960
BW, BH = 607, 1080  # overscan base, for slow zoom / pan crops
FPS = 24
SHOT_LEN = 7.5
N_SHOTS = 8
DUR = SHOT_LEN * N_SHOTS
N_FRAMES = int(DUR * FPS)

# ---------------------------------------------------------------- palette
STOPS = np.array([0.0, 0.30, 0.55, 0.78, 1.0])
PAL = np.array([
    [10, 4, 26],     # deep indigo
    [52, 20, 96],    # violet
    [134, 34, 152],  # magenta violet
    [222, 56, 138],  # hot magenta
    [46, 216, 240],  # cyan
], dtype=np.float32)


def palette_map(v):
    out = np.zeros((*v.shape, 3), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(v, STOPS, PAL[:, c])
    return out.astype(np.uint8)


def nebula_base(seed, warm=False):
    """Smooth magenta / violet / cyan nebula sky, 810x1440."""
    rng = np.random.default_rng(seed)
    w, h = 360, 640
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    acc = np.zeros((h, w), dtype=np.float32)
    for _ in range(16):
        cx = rng.uniform(-0.1 * w, 1.1 * w)
        cy = rng.uniform(-0.1 * h, 1.1 * h)
        sx = rng.uniform(0.10 * w, 0.42 * w)
        sy = rng.uniform(0.10 * h, 0.42 * h)
        acc += rng.uniform(0.35, 1.0) * np.exp(
            -(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
    acc /= acc.max()
    acc = np.power(acc, 1.15)
    img = Image.fromarray((acc * 255).astype(np.uint8))
    img = img.filter(ImageFilter.GaussianBlur(16))
    acc = np.asarray(img, dtype=np.float32) / 255.0
    im = Image.fromarray(palette_map(acc))
    im = im.resize((BW, BH), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    if warm:
        yy2 = np.linspace(0, 1, BH)[:, None]
        t = np.clip((yy2 - 0.55) / 0.45, 0, 1) ** 2
        warm_add = np.zeros((BH, BW, 3), dtype=np.float32)
        warm_add[..., 0] = 110 * t
        warm_add[..., 1] = 48 * t
        warm_add[..., 2] = 8 * t
        arr = np.asarray(im, dtype=np.float32) + warm_add
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    return add_vignette(im)


def add_vignette(im, strength=0.32):
    arr = np.asarray(im, dtype=np.float32)
    yy, xx = np.mgrid[0:im.height, 0:im.width].astype(np.float32)
    cx, cy = im.width / 2, im.height / 2
    d = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    mask = np.clip(1.0 - strength * np.clip(d - 0.55, 0, 1) ** 1.5, 0, 1)[..., None]
    return Image.fromarray((arr * mask).astype(np.uint8))


def add_glow_band(im, y, color, height=300):
    """Soft horizontal glow band centred at height y."""
    glow = Image.new("RGB", im.size, (0, 0, 0))
    band = np.zeros((height, im.width, 3), dtype=np.float32)
    yy = np.linspace(0, 1, height)[:, None]
    fall = np.exp(-((yy - 0.5) * 2.8) ** 2)
    for c in range(3):
        band[..., c] = color[c] * fall
    band_im = Image.fromarray(band.astype(np.uint8))
    band_im = band_im.filter(ImageFilter.GaussianBlur(14))
    glow.paste(band_im, (0, max(0, y - height // 2)))
    arr = np.asarray(im, dtype=np.int16) + np.asarray(glow, dtype=np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def add_ridge(im, seed, base_y=820, color=(8, 3, 18)):
    rng = random.Random(seed)
    pts = [(0, BH)]
    x = 0
    while x < BW:
        pts.append((x, base_y + rng.uniform(-70, 60)))
        x += rng.uniform(40, 110)
    pts.append((BW, base_y + rng.uniform(-40, 40)))
    pts.append((BW, BH))
    d = ImageDraw.Draw(im)
    d.polygon(pts, fill=color)
    return im


def make_stars(seed, n=90):
    rng = random.Random(seed)
    stars = []
    for _ in range(n):
        stars.append((
            rng.uniform(0, W), rng.uniform(0, H),
            rng.choice([0.7, 0.9, 1.2, 1.6, 2.1]),
            rng.uniform(0.35, 1.0),
            rng.uniform(0, 2 * math.pi),
            rng.uniform(0.2, 1.1),
        ))
    return stars


def star_overlay(stars, t_abs):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for (x, y, r, b, ph, sp) in stars:
        a = b * (0.55 + 0.45 * math.sin(2 * math.pi * sp * t_abs + ph))
        if a < 0.06:
            continue
        v = int(255 * min(1.0, a))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, v))
        if r >= 1.8:
            d.line([x - r * 3, y, x + r * 3, y],
                   fill=(255, 255, 255, int(v * 0.6)), width=1)
            d.line([x, y - r * 3, x, y + r * 3],
                   fill=(255, 255, 255, int(v * 0.6)), width=1)
    return ov


def crop_zoom(base, t01, zin=True, pan=(0, 0)):
    """Slow zoom (and slight pan) crop of the overscan base to 540x960."""
    z = 1.0 + 0.125 * t01 if zin else 1.125 - 0.125 * t01
    w = int(540 * z)
    h = int(960 * z)
    im = base.resize((w, h), Image.BILINEAR)
    dx = int(pan[0] * t01)
    dy = int(pan[1] * t01)
    x0 = (w - 540) // 2 + dx
    y0 = (h - 960) // 2 + dy
    return im.crop((x0, y0, x0 + 540, y0 + 960))


# ---------------------------------------------------------------- sigil
def make_sigil(size, seed, color=(255, 210, 120)):
    rng = random.Random(seed)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = size // 2
    R = size // 2 - 12
    for r, wdt in ((R, 6), (int(R * 0.86), 3), (int(R * 0.62), 4)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  outline=color + (255,), width=wdt)
    for k in range(24):
        a = 2 * math.pi * k / 24
        x1 = cx + math.cos(a) * R * 0.90
        y1 = cy + math.sin(a) * R * 0.90
        x2 = cx + math.cos(a) * R * 0.98
        y2 = cy + math.sin(a) * R * 0.98
        d.line([x1, y1, x2, y2], fill=color + (255,), width=3)
    n = rng.choice([5, 6, 7])
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n - math.pi / 2
        pts.append((cx + math.cos(a) * R * 0.55,
                    cy + math.sin(a) * R * 0.55))
    d.line(pts + [pts[0]], fill=color + (255,), width=3, joint="curve")
    for k in range(12):
        a = 2 * math.pi * k / 12 + rng.uniform(-0.15, 0.15)
        r = R * 0.74
        x = cx + math.cos(a) * r
        y = cy + math.sin(a) * r
        if rng.random() < 0.6:
            d.arc([x - 14, y - 14, x + 14, y + 14],
                  rng.uniform(0, 180), rng.uniform(180, 360),
                  fill=color + (230,), width=3)
        else:
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=color + (255,))
    # centre star
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        d.line([cx - math.cos(a) * R * 0.30, cy - math.sin(a) * R * 0.30,
                cx + math.cos(a) * R * 0.30, cy + math.sin(a) * R * 0.30],
               fill=color + (255,), width=4)
    glow = img.filter(ImageFilter.GaussianBlur(12))
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out = Image.alpha_composite(out, glow)
    out = Image.alpha_composite(out, img)
    return out


# ---------------------------------------------------------------- traveller
def make_traveller():
    """Hooded traveller: pointed hood, dark face void, glowing eyes,
    flared cloak with folds and a gold amulet, cyan/magenta rim light."""
    w, h = 440, 780
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    ink = (9, 4, 20, 255)
    # pointed hood
    hood = [(cx, 26), (cx + 42, 58), (cx + 72, 108), (cx + 86, 178),
            (cx + 88, 242), (cx - 88, 242), (cx - 86, 178),
            (cx - 72, 108), (cx - 42, 58)]
    d.polygon(hood, fill=ink)
    # cloak with curved, flaring sides
    cloak = [(cx - 88, 242), (cx + 88, 242), (cx + 118, 420),
             (cx + 152, 774), (cx - 152, 774), (cx - 118, 420)]
    d.polygon(cloak, fill=ink)
    # folds
    d.line([(cx - 34, 300), (cx - 62, 770)], fill=(42, 22, 72, 200), width=4)
    d.line([(cx + 34, 300), (cx + 62, 770)], fill=(42, 22, 72, 200), width=4)
    d.line([(cx, 320), (cx, 770)], fill=(30, 14, 52, 160), width=3)
    # face void + glowing eyes
    d.ellipse([cx - 36, 100, cx + 36, 182], fill=(4, 2, 10, 255))
    d.ellipse([cx - 20, 136, cx - 9, 147], fill=(255, 205, 130, 255))
    d.ellipse([cx + 9, 136, cx + 20, 147], fill=(255, 205, 130, 255))
    # gold amulet
    d.ellipse([cx - 9, 296, cx + 9, 314], fill=(255, 210, 120, 255))
    # rim light: cyan on the right, magenta on the left
    d.line([(cx + 86, 178), (cx + 88, 242), (cx + 118, 420),
            (cx + 152, 774)], fill=(110, 235, 255, 220), width=5,
           joint="curve")
    d.line([(cx - 86, 178), (cx - 88, 242), (cx - 118, 420),
            (cx - 152, 774)], fill=(255, 120, 200, 130), width=4,
           joint="curve")
    d.arc([cx - 88, 40, cx + 88, 250], -60, 50,
          fill=(110, 235, 255, 200), width=5)
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse([cx - 190, 40, cx + 190, 430], fill=(255, 180, 90, 70))
    halo = halo.filter(ImageFilter.GaussianBlur(40))
    return Image.alpha_composite(halo, img)


# ---------------------------------------------------------------- pyramid
def make_pyramid():
    w, h = 700, 560
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    apex = (w // 2, 16)
    bl = (24, h - 8)
    br = (w - 24, h - 8)
    mid = (w // 2, h - 8)
    d.polygon([apex, bl, mid], fill=(198, 208, 236, 255))   # lit face
    d.polygon([apex, mid, br], fill=(104, 114, 148, 255))   # shade face
    # chrome highlight strips on the lit face
    d.polygon([(w // 2 - 118, 190), (w // 2 - 88, 190),
               (w // 2 - 150, h - 8), (w // 2 - 176, h - 8)],
              fill=(255, 255, 255, 120))
    d.polygon([(w // 2 - 30, 330), (w // 2 - 8, 330),
               (w // 2 - 52, h - 8), (w // 2 - 74, h - 8)],
              fill=(255, 255, 255, 90))
    # horizontal courses
    for s in (0.35, 0.62, 0.85):
        y = int(16 + (h - 24) * s)
        xl = int(w // 2 - (w // 2 - 24) * s)
        xr = int(w // 2 + (w // 2 - 24) * s)
        d.line([(xl, y), (xr, y)], fill=(255, 255, 255, 70), width=3)
    # bright silhouette edges
    d.line([apex, bl], fill=(235, 245, 255, 255), width=5)
    d.line([apex, br], fill=(160, 190, 235, 220), width=4)
    d.line([bl, br], fill=(140, 200, 255, 180), width=4)
    # apex glow
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w // 2 - 60, -30, w // 2 + 60, 90],
               fill=(190, 240, 255, 160))
    glow = glow.filter(ImageFilter.GaussianBlur(24))
    out = Image.alpha_composite(glow, img)
    return out


# ---------------------------------------------------------------- orb
def make_orb(size=640):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2
    dx = (xx - cx) / (size / 2)
    dy = (yy - cy) / (size / 2)
    r = np.sqrt(dx * dx + dy * dy)
    hx, hy = -0.35, -0.40
    hl = np.exp(-(((dx - hx) ** 2 + (dy - hy) ** 2) / 0.12))
    bright = np.clip(0.18 + 0.9 * hl + 0.35 * (1 - r), 0, 1)
    bright = np.where(r > 1, 0, bright)
    mag = np.clip(0.5 - dx, 0, 1) * np.clip(dy, 0, 1) * (1 - r)
    cyn = np.clip(0.5 + dx, 0, 1) * np.clip(-dy, 0, 1) * (1 - r)
    R = np.clip(bright * 225 + 110 * mag, 0, 255)
    G = np.clip(bright * 230 + 12 * mag + 30 * cyn, 0, 255)
    B = np.clip(bright * 255 + 45 * cyn, 0, 255)
    rgb = np.stack([R, G, B], axis=-1).astype(np.uint8)
    im = Image.fromarray(rgb, "RGB").convert("RGBA")
    alpha = np.where(r > 1, 0, 255).astype(np.uint8)
    im.putalpha(Image.fromarray(alpha))
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([16, size // 2 - 64, size - 16, size // 2 + 64],
               outline=(255, 200, 110, 235), width=10)
    rd.ellipse([16, size // 2 - 64, size - 16, size // 2 + 64],
               outline=(255, 240, 200, 160), width=3)
    ring = ring.filter(ImageFilter.GaussianBlur(2))
    return Image.alpha_composite(im, ring)


# ---------------------------------------------------------------- crystals
def make_crystal(w, h, seed, tint):
    rng = random.Random(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    pts = [(cx, 4), (w - 6, h * 0.42), (cx + rng.uniform(-8, 8), h - 4),
           (6, h * 0.42)]
    d.polygon(pts, fill=tint + (235,))
    d.polygon([(cx, 4), (w - 6, h * 0.42), (cx, h - 4)],
              fill=(255, 255, 255, 90))
    d.line([(cx, 4), (cx, h - 4)], fill=(255, 255, 255, 160), width=3)
    d.line([pts[0], pts[1]], fill=(255, 255, 255, 200), width=3)
    glow = img.filter(ImageFilter.GaussianBlur(10))
    return Image.alpha_composite(glow, img)


# ---------------------------------------------------------------- audio
def make_audio(path, dur=DUR, sr=44100):
    t = np.arange(int(dur * sr), dtype=np.float64) / sr
    chords = [
        [110.00, 164.81, 196.00, 246.94, 329.63],  # Am9
        [87.31, 130.81, 174.61, 220.00, 261.63],   # Fmaj7
        [130.81, 164.81, 196.00, 246.94, 293.66],  # Cmaj7
        [98.00, 146.83, 196.00, 246.94, 293.66],   # G6
    ]
    sig = np.zeros_like(t)
    seg = dur / len(chords)
    for i, ch in enumerate(chords):
        c0 = i * seg
        c1 = (i + 1) * seg
        env = np.clip(np.minimum((t - c0) / 2.0, (c1 - t) / 2.0), 0, 1)
        env = np.where((t >= c0) & (t < c1), env, 0.0)
        for f in ch:
            sig += 0.085 * np.sin(2 * np.pi * f * t) * env
            sig += 0.040 * np.sin(2 * np.pi * f * 2 * t) * env
        sig += 0.055 * np.sin(2 * np.pi * 55.0 * t) * env
    sig *= (0.85 + 0.15 * np.sin(2 * np.pi * t / 15.0))
    sig *= np.clip(np.minimum(t / 1.5, (dur - t) / 2.0), 0, 1)
    sig = np.clip(sig, -0.9, 0.9)
    pcm = (sig * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    print("audio written:", path)


# ---------------------------------------------------------------- shots
def build_assets():
    A = {}
    A["sky1"] = add_glow_band(add_ridge(nebula_base(11), 21, base_y=820),
                              765, (214, 51, 132), 240)
    A["sky2"] = add_glow_band(nebula_base(23), 810, (34, 211, 238), 225)
    A["sky3"] = nebula_base(37)
    A["sky4"] = nebula_base(41)
    A["sky5"] = add_glow_band(nebula_base(53), 330, (120, 220, 255), 130)
    A["sky6"] = add_glow_band(nebula_base(67), 420, (255, 200, 110), 255)
    A["sky7"] = nebula_base(71)
    A["sky8"] = add_glow_band(
        add_ridge(nebula_base(83, warm=True), 91, base_y=820),
        765, (255, 190, 90), 255)
    A["traveller"] = make_traveller()
    A["traveller_s"] = A["traveller"].resize((352, 624), Image.BILINEAR)
    A["traveller_xs"] = A["traveller"].resize((185, 328), Image.BILINEAR)
    A["sigil_big"] = make_sigil(880, 5, (255, 210, 120))
    A["sigil_small"] = [make_sigil(200, 100 + k, c) for k, c in enumerate([
        (255, 210, 120), (120, 230, 255), (255, 120, 200),
        (200, 160, 255), (120, 255, 210), (255, 190, 90)])]
    A["pyramid"] = make_pyramid()
    A["orb"] = make_orb(640)
    A["crystals"] = [
        make_crystal(140, 390, 201, (120, 230, 255)),
        make_crystal(100, 300, 202, (255, 120, 200)),
        make_crystal(165, 460, 203, (200, 160, 255)),
    ]
    A["stars"] = [make_stars(300 + i * 7) for i in range(N_SHOTS)]
    return A


def draw_bridge(im):
    d = ImageDraw.Draw(im, "RGBA")
    vx, vy = W // 2, 350
    for x0 in (110, W - 110):
        d.line([(x0, H), (vx, vy)], fill=(60, 220, 255, 90), width=20)
    d.line([(110, H), (vx, vy)], fill=(180, 245, 255, 255), width=4)
    d.line([(W - 110, H), (vx, vy)], fill=(180, 245, 255, 255), width=4)
    for k in range(14):
        s = k / 13
        y = int(vy + (H - vy) * s * s)
        half = int(22 + 145 * s * s)
        d.line([(vx - half, y), (vx + half, y)],
               fill=(120, 220, 255, int(60 + 160 * s)),
               width=max(2, int(2 + 6 * s)))
    return im


def warp_overlay(t01, seed=500):
    rng = random.Random(seed)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = W // 2, H // 2 - 60
    # bright warp core: soft halo + small hot centre
    d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42],
              fill=(120, 220, 255, 70))
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18],
              fill=(210, 245, 255, 235))
    for _ in range(64):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(30, 130) * (0.4 + 0.6 * t01)
        r1 = r0 + rng.uniform(120, 520)
        x0 = cx + math.cos(a) * r0
        y0 = cy + math.sin(a) * r0
        x1 = cx + math.cos(a) * r1
        y1 = cy + math.sin(a) * r1
        col = rng.choice([(255, 120, 200), (120, 230, 255),
                          (255, 220, 140), (200, 160, 255)])
        d.line([(x0, y0), (x1, y1)], fill=col + (int(rng.uniform(50, 140)),),
               width=rng.choice([1, 2, 3]))
    return ov


def render_frame(A, shot, t01, t_abs):
    stars = A["stars"][shot]
    trav = A["traveller_s"]
    if shot == 0:
        # 1 — hooded traveller under a nebula sky
        im = crop_zoom(A["sky1"], t01, zin=True, pan=(0, -10))
        im.paste(trav, (W // 2 - 176, H - 624), trav)
    elif shot == 1:
        # 2 — chrome pyramid rising
        im = crop_zoom(A["sky2"], t01, zin=True, pan=(0, 8))
        pyr = A["pyramid"].resize((490, 392), Image.BILINEAR)
        rise = int(90 * t01)
        px, py = W // 2 - 245, 480 - rise
        im.paste(pyr, (px, py), pyr)
    elif shot == 2:
        # 3 — glowing sigil circle
        im = crop_zoom(A["sky3"], t01, zin=True)
        ang = 90 * t01
        pulse = 1.0 + 0.03 * math.sin(2 * math.pi * t01)
        sg = A["sigil_big"].rotate(ang, resample=Image.BILINEAR)
        sg = sg.resize((int(660 * pulse), int(660 * pulse)), Image.BILINEAR)
        im.paste(sg, ((W - sg.width) // 2, (H - sg.height) // 2 - 30), sg)
        # orbiting sparks
        d = ImageDraw.Draw(im, "RGBA")
        for k in range(8):
            a = 2 * math.pi * k / 8 + 2 * math.pi * t01 * 0.5
            x = W // 2 + math.cos(a) * 248
            y = H // 2 - 30 + math.sin(a) * 248
            d.ellipse([x - 5, y - 5, x + 5, y + 5],
                      fill=(255, 230, 160, 230))
    elif shot == 3:
        # 4 — starfield warp / crystal cavern
        im = crop_zoom(A["sky4"], t01, zin=True, pan=(0, -15))
        wo = warp_overlay(t01)
        im.paste(wo, (0, 0), wo)
        for k, cr in enumerate(A["crystals"]):
            x = (60 + 160 * k)
            y = 620 - int(30 * t01) - 45 * (k % 2)
            im.paste(cr, (x, y), cr)
    elif shot == 4:
        # 5 — traveller crossing a light bridge
        im = crop_zoom(A["sky5"], t01, zin=True, pan=(0, -8))
        im = draw_bridge(im)
        bob = int(5 * math.sin(2 * math.pi * t01 * 3))
        small = A["traveller_xs"]
        tx = W // 2 - 92 + int(18 * math.sin(2 * math.pi * t01))
        ty = 650 - int(68 * t01) + bob
        im.paste(small, (tx, ty), small)
    elif shot == 5:
        # 6 — chrome orb / portal
        im = crop_zoom(A["sky6"], t01, zin=True)
        pulse = 1.0 + 0.04 * math.sin(2 * math.pi * t01)
        orb = A["orb"].resize((int(480 * pulse), int(480 * pulse)),
                              Image.BILINEAR)
        im.paste(orb, ((W - orb.width) // 2, 225), orb)
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([W // 2 - 225, 735, W // 2 + 225, 780],
                  fill=(255, 200, 110, 40))
    elif shot == 6:
        # 7 — sigil storm
        im = crop_zoom(A["sky7"], t01, zin=True, pan=(10, 0))
        wo = warp_overlay(t01, seed=600)
        im.paste(wo, (0, 0), wo)
        spots = [(70, 135), (320, 90), (135, 420), (350, 465),
                 (70, 710), (320, 735)]
        for k, sg in enumerate(A["sigil_small"]):
            x0, y0 = spots[k]
            drift = int(20 * math.sin(2 * math.pi * t01 + k))
            rot = sg.rotate(140 * t01 * (1 if k % 2 == 0 else -1),
                            resample=Image.BILINEAR)
            im.paste(rot, (x0 + drift, y0), rot)
    else:
        # 8 — traveller returns, dawn over the nebula
        im = crop_zoom(A["sky8"], t01, zin=False, pan=(0, 10))
        im.paste(trav, (W // 2 - 176, H - 624), trav)
    # twinkling stars over every shot
    so = star_overlay(stars, t_abs)
    im.paste(so, (0, 0), so)
    return im.convert("RGB")


# ---------------------------------------------------------------- main
def main():
    wav_path = os.path.join(HERE, "pad.wav")
    make_audio(wav_path)
    A = build_assets()
    print("assets built")
    out_path = os.path.join(HERE, "video.mp4")
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "%dx%d" % (W, H), "-r", str(FPS),
        "-i", "pipe:0",
        "-i", wav_path,
        "-vf", "scale=1080:1920",
        "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(N_FRAMES):
        shot = min(N_SHOTS - 1, int(f // (SHOT_LEN * FPS)))
        t01 = (f - shot * SHOT_LEN * FPS) / (SHOT_LEN * FPS)
        t_abs = f / FPS
        img = render_frame(A, shot, t01, t_abs)
        proc.stdin.write(img.tobytes())
        if f % 180 == 0:
            print("frame %d/%d" % (f, N_FRAMES), flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("ffmpeg rc:", rc)
    if rc != 0:
        raise SystemExit("ffmpeg failed")
    print("wrote", out_path)


if __name__ == "__main__":
    main()
