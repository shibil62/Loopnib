"""Original effect implementations. All surfaces use premultiplied RGBA."""

import math
from contextvars import ContextVar

import cv2 as cv
import numpy as np

from effects import FX, blur, register, zoom

clock = ContextVar("clock", default=(0, 1, None))
categories = {
    "Color & Light": "Color correction|Hue rotate|Exposure|Invert|Posterize|RGB split|Drop shadow",
    "Drawing & Edge": "Glow|Edges|Halftone",
    "Blur": "Gaussian blur|Directional blur|Zoom blur|Spin blur|Sharpen",
    "Distortion / Warp": "Pixelate|Twirl|Wave|Mirror tiles|Lens distortion",
    "Procedural": "Film grain",
    "3D": "",
    "Move / Transform": "",
    "Repeat": "",
    "Matte / Mask / Key": "Chroma key|Luma matte|Vignette|Wipe|Radial reveal",
    "Opacity / Visibility": "",
    "Text": "",
    "Other": "",
}
groups = {k: v.split("|") if v else [] for k, v in categories.items()}
heavy = set(
    [
        "Spin blur",
        "Zoom blur",
        "Twirl",
        "Directional blur",
        "Lens distortion",
        "Wave",
        "Film grain",
        "Chroma key",
        "Exposure",
        "Halftone",
    ]
)


def fx(name, expensive=False, **opts):
    groups[group].append(name)
    if expensive:
        heavy.add(name)
    return register(name, **opts)


amount = (0.8, 0, 1)
angle = (25, -360, 360)
radius = (14, 0, 200)
phase = (0, -36000, 36000)
seed = (12, 0, 99999)
freq = (1, 0.01, 25)
size = (40, 1, 1200)
count = (6, 1, 32)
hue = (200, 0, 360)


def byte(x):
    return np.clip(x, 0, 255).astype("uint8")


def gray(a):
    return cv.cvtColor(a, cv.COLOR_RGBA2GRAY)


def rgb(a):
    return a[:, :, :3]


def straight(a):
    return byte(rgb(a).astype("f") * (255 / np.maximum(1, a[:, :, 3:].astype("f"))))


def paint(a, c, opacity=1):
    alpha = a[:, :, 3:].astype("f") / 255
    rgb(a)[:] = byte(rgb(a) * (1 - opacity) + c * alpha * opacity)
    return a


def color(h, s=0.85, v=1):
    import colorsys

    return np.float32(colorsys.hsv_to_rgb(h / 360, s, v)) * 255


def matte(a, k):
    return byte(a * k[:, :, None])


def over(a, b):
    return cv.add(a, cv.multiply(b, cv.merge([255 - a[:, :, 3]] * 4), scale=1 / 255))


def ink(k, c):
    b = np.empty((*k.shape, 4), "u1")
    b[:, :, 3] = byte(k)
    b[:, :, :3] = byte(k[:, :, None] * (np.float32(c) / 255))
    return b


def grid(a):
    h, w = a.shape[:2]
    return np.arange(w, dtype="f")[None, :], np.arange(h, dtype="f")[:, None]


def warp(a, x, y, border=cv.BORDER_REFLECT_101):
    return cv.remap(
        a,
        np.ascontiguousarray(np.broadcast_to(x, a.shape[:2]), dtype="f"),
        np.ascontiguousarray(np.broadcast_to(y, a.shape[:2]), dtype="f"),
        cv.INTER_LINEAR,
        borderMode=border,
    )


def field(a, pitch, seed):
    h, w = a.shape[:2]
    return cv.resize(
        np.random.default_rng(round(seed)).random(
            (max(2, round(h / pitch)), max(2, round(w / pitch))), dtype="f"
        ),
        (w, h),
        interpolation=cv.INTER_CUBIC,
    )


def affine(a, dx=0, dy=0, rot=0, z=1, border=cv.BORDER_CONSTANT):
    h, w = a.shape[:2]
    m = cv.getRotationMatrix2D((w * 0.5, h * 0.5), -rot, z)
    m[:, 2] += [dx, dy]
    return cv.warpAffine(a, m, (w, h), borderMode=border)


group = "Color & Light"


@fx("Color Balance", red=(1.15, 0, 3), green=(1, 0, 3), blue=(0.9, 0, 3))
def balance(a, s, red, green, blue):
    rgb(a)[:] = np.minimum(rgb(a) * np.float32([red, green, blue]), a[:, :, 3:])
    return a


@fx("Color Temperature", warmth=(0.35, -1, 1), tint=(0, -1, 1))
def temperature(a, s, warmth, tint):
    return balance(a, s, 1 + warmth * 0.45, 1 + tint * 0.35, 1 - warmth * 0.45)


@fx("Colorize", hue=hue, strength=amount)
def colorize(a, s, hue, strength):
    lum = gray(a)
    toned = lum[:, :, None] * (color(hue, 0.7) / 180)
    rgb(a)[:] = np.minimum(rgb(a) * (1 - strength) + toned * strength, a[:, :, 3:])
    return a


@fx(
    "Solid Color",
    red=(50, 0, 255),
    green=(180, 0, 255),
    blue=(220, 0, 255),
    opacity=(1, 0, 1),
)
def solid(a, s, red, green, blue, opacity):
    return paint(a, np.float32([red, green, blue]), opacity)


@fx("Threshold", cutoff=(0.5, 0, 1))
def threshold(a, s, cutoff):
    rgb(a)[:] = np.where(
        gray(a)[:, :, None] >= a[:, :, 3:] * np.float32(cutoff), a[:, :, 3:], 0
    )
    return a


@fx("Highlights and Shadows", highlights=(-0.3, -1, 1), shadows=(0.35, -1, 1))
def tone(a, s, highlights, shadows):
    c = straight(a)
    l = cv.cvtColor(c, cv.COLOR_RGB2GRAY).astype("f") / 255
    return paint(
        a, byte(c + 100 * (l * l * highlights + (1 - l) ** 2 * shadows)[:, :, None])
    )


@fx("Saturation / Vibrance", saturation=(1, 0, 3), vibrance=(0.7, -1, 2))
def vibrance(a, s, saturation, vibrance):
    b = cv.cvtColor(rgb(a), cv.COLOR_RGB2HSV_FULL)
    sat = b[:, :, 1].astype("f")
    b[:, :, 1] = byte(sat * (saturation + vibrance * (1 - sat / 255)))
    rgb(a)[:] = cv.cvtColor(b, cv.COLOR_HSV2RGB_FULL)
    return a


def select(a, target, width):
    b = cv.cvtColor(rgb(a), cv.COLOR_RGB2HSV_FULL)
    diff = np.abs(b[:, :, 0].astype("f") * 360 / 256 - target)
    return b, np.minimum(diff, 360 - diff) < width


@fx("Spot Color", target=(0, 0, 360), width=(30, 1, 180))
def spot(a, s, target, width):
    b, k = select(a, target, width)
    rgb(a)[~k] = gray(a)[~k, None]
    return a


@fx("Replace Color", target=(0, 0, 360), width=(35, 1, 180), replacement=hue)
def replace(a, s, target, width, replacement):
    b, k = select(a, target, width)
    b[:, :, 0][k] = round(replacement * 255 / 360)
    rgb(a)[:] = cv.cvtColor(b, cv.COLOR_HSV2RGB_FULL)
    return a


@fx("Color Tune", target=(30, 0, 360), width=(65, 1, 180), gain=(1.3, 0, 3))
def tune(a, s, target, width, gain):
    b, k = select(a, target, width)
    b[:, :, 2][k] = np.minimum(a[:, :, 3][k], b[:, :, 2][k] * gain)
    rgb(a)[:] = cv.cvtColor(b, cv.COLOR_HSV2RGB_FULL)
    return a


@fx("Gradient Map", low=(260, 0, 360), high=(32, 0, 360), mix=amount)
def gradient(a, s, low, high, mix):
    k = cv.cvtColor(straight(a), cv.COLOR_RGB2GRAY).astype("f")[:, :, None] / 255
    return paint(a, color(low, 0.95, 0.3) * (1 - k) + color(high, 0.5) * k, mix)


@fx(
    "Gradient Overlay",
    low=(270, 0, 360),
    high=(25, 0, 360),
    angle=angle,
    mix=(0.5, 0, 1),
)
def overlay(a, s, low, high, angle, mix):
    x, y = grid(a)
    h, w = a.shape[:2]
    u = math.radians(angle)
    k = np.clip(0.5 + (x / w - 0.5) * math.cos(u) + (y / h - 0.5) * math.sin(u), 0, 1)[
        :, :, None
    ]
    return paint(a, color(low) * (1 - k) + color(high) * k, mix)


@fx(
    "Four-color Gradient",
    True,
    topLeft=(220, 0, 360),
    topRight=(30, 0, 360),
    bottomLeft=(140, 0, 360),
    bottomRight=(310, 0, 360),
    mix=amount,
)
def four(a, s, topLeft, topRight, bottomLeft, bottomRight, mix):
    h, w = a.shape[:2]
    return paint(
        a,
        cv.resize(
            np.float32(
                [
                    [color(topLeft), color(topRight)],
                    [color(bottomLeft), color(bottomRight)],
                ]
            ),
            (w, h),
            interpolation=cv.INTER_LINEAR,
        ),
        mix,
    )


def mapping(name, mapid):
    @fx(name, mix=amount)
    def fn(a, s, mix):
        c = cv.applyColorMap(cv.cvtColor(straight(a), cv.COLOR_RGB2GRAY), mapid)
        return paint(a, c[:, :, ::-1], mix)


for name, m in [
    ("Hot Color", cv.COLORMAP_HOT),
    ("Spectral Map", cv.COLORMAP_RAINBOW),
    ("Palette Map", cv.COLORMAP_VIRIDIS),
]:
    mapping(name, m)


@fx("Dark Glow", radius=radius, strength=amount)
def dark(a, s, radius, strength):
    k = blur(a[:, :, 3] - gray(a), radius * s)
    rgb(a)[:] = byte(rgb(a) * (1 - k.astype("f")[:, :, None] * strength / 255))
    return a


@fx("Light Glow", True, radius=radius, cutoff=(140, 0, 255), gain=(1.6, 0, 6))
def light(a, s, radius, cutoff, gain):
    return cv.addWeighted(
        a,
        1,
        blur(cv.bitwise_and(a, a, mask=byte(gray(a) > cutoff)), radius * s),
        gain,
        0,
    )


@fx("Soft Glow", radius=radius, mix=amount)
def soft(a, s, radius, mix):
    b = blur(a, radius * s)
    return cv.add(
        a, cv.convertScaleAbs(cv.multiply(255 - a, b, scale=1 / 255), alpha=mix)
    )


@fx("Long Shadow", True, angle=(45, -360, 360), length=(75, 0, 1500), strength=amount)
def shadow(a, s, angle, length, strength):
    axis = np.float32([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
    mask = a[:, :, 3]
    distance = round(length * s)
    step = 1
    while step * 2 - 1 <= distance:
        mask = cv.max(mask, affine(mask, *(axis * step)))
        step *= 2

    if distance > step - 1:
        mask = cv.max(mask, affine(mask, *(axis * (distance - step + 1))))
    return over(a, ink(mask.astype("f") * strength, [10, 10, 16]))


@fx("Radial Shadow", True, spread=(0.3, 0, 2), strength=amount)
def radialshadow(a, s, spread, strength):
    return over(
        a, ink(zoom(a, s, spread, 12)[:, :, 3].astype("f") * strength, [10, 8, 20])
    )


@fx("Rays", True, spread=(0.55, 0, 2), strength=amount)
def rays(a, s, spread, strength):
    b = zoom(a, s, spread, 15)
    return cv.addWeighted(a, 1, b, strength, 0)


@fx("Bump Map", True, angle=angle, depth=(1, 0, 5))
def bump(a, s, angle, depth):
    g = gray(a)
    u = math.radians(angle)
    k = cv.Sobel(g, cv.CV_32F, 1, 0) * math.cos(u) + cv.Sobel(
        g, cv.CV_32F, 0, 1
    ) * math.sin(u)
    return paint(a, byte(128 + k[:, :, None] * depth * 0.4 + np.zeros(3, "f")))


group = "Blur"


@fx("Box Blur", radius=radius)
def box(a, s, radius):
    n = 2 * round(radius * s) + 1
    return cv.blur(a, (n, n))


@fx("Inner Blur", radius=radius)
def inner(a, s, radius):
    return paint(a, straight(blur(a, radius * s)))


@fx("Lens Blur", True, radius=(9, 1, 60), blades=(6, 3, 12))
def lens(a, s, radius, blades):
    n = max(1, round(radius * s))
    kernel = np.zeros((2 * n + 1, 2 * n + 1), "f")
    theta = np.arange(round(blades)) * math.tau / round(blades)
    cv.fillConvexPoly(
        kernel,
        np.rint(n * (1 + np.stack((np.cos(theta), np.sin(theta)), axis=1))).astype("i"),
        1,
    )
    return cv.filter2D(a, -1, kernel / kernel.sum())


@fx("Mask Blur", True, radius=radius, focus=(0.22, 0, 1), falloff=(0.12, 0.01, 1))
def focusblur(a, s, radius, focus, falloff):
    x, y = grid(a)
    h, w = a.shape[:2]
    k = np.clip((np.hypot(x - w / 2, y - h / 2) / min(h, w) - focus) / falloff, 0, 1)
    return cv.add(matte(a, 1 - k), matte(blur(a, s * radius), k))


@fx("Chromatic Zoom Blur", True, amount=(0.2, 0, 0.9), shift=(0.04, 0, 0.3))
def chromatic(a, s, amount, shift):
    b = zoom(a, s, amount, 7)
    for i, offset in [(0, shift), (2, -shift)]:
        c = zoom(a, s, amount + offset, 7)
        b[:, :, i] = c[:, :, i]
        b[:, :, 3] = cv.max(b[:, :, 3], c[:, :, 3])
    return b


@fx("Mosaic", block=(24, 2, 500))
def mosaic(a, s, block):
    h, w = a.shape[:2]
    x, y = grid(a)
    n = max(1, block * s)
    return warp(a, (x // n + 0.5) * n, (y // n + 0.5) * n)


@fx("Unsharp Mask", radius=radius, amount=(1, 0, 5), threshold=(8, 0, 255))
def unsharp(a, s, radius, amount, threshold):
    b = blur(a, radius * s)
    k = gray(cv.absdiff(a, b)) >= threshold
    out = cv.addWeighted(a, 1 + amount, b, -amount, 0)
    rgb(a)[k] = np.minimum(rgb(out)[k], a[:, :, 3:][k])
    return a


def streak(name, style):
    @fx(name, True, length=(40, 1, 250), samples=(8, 2, 24), gain=(0.8, 0, 2))
    def fn(a, s, length, samples, gain):
        n = round(samples)
        out = a.copy()
        for u in np.linspace(0, 1, n)[1:]:
            if style == "spin":
                b = affine(a, rot=u * length)
            elif style == "zoom":
                b = affine(a, z=1 + u * length / 100)
            else:
                b = affine(a, u * length * s, -u * length * s)
            out = cv.max(out, cv.convertScaleAbs(b, alpha=gain * (1 - 0.65 * u)))
        return out


for style in ["spin", "zoom", "linear"]:
    streak(style.title() + " Streaks", style)


@fx("Streak Strips", True, width=(14, 2, 300), length=(30, 1, 250))
def strips(a, s, width, length):
    x, y = grid(a)
    return warp(a, x + np.sin((y // max(1, width * s)) * 17) * length * s, y)


@fx("Warp Blur", True, radius=radius, amount=(24, 0, 150))
def warpblur(a, s, radius, amount):
    x, y = grid(a)
    b = warp(a, x + amount * s * np.sin(y / (20 * s)), y)
    return cv.addWeighted(a, 0.35, blur(b, radius * s), 0.65, 0)


group = "Distortion / Warp"


@fx("Bend", True, amount=(80, -1000, 1000), origin=(0.5, 0, 1))
def bend(a, s, amount, origin):
    x, y = grid(a)
    return warp(
        a, x, y - amount * s * ((x / a.shape[1] - origin) * 2) ** 2, cv.BORDER_CONSTANT
    )


@fx("Circular Ripple", True, amount=(12, 0, 300), period=(60, 1, 1000), phase=phase)
def ripple(a, s, amount, period, phase):
    h, w = a.shape[:2]
    x, y = grid(a)
    r = np.hypot(x - w / 2, y - h / 2)
    z = 1 + amount * s * np.sin(
        math.tau * r / (period * s) + math.radians(phase)
    ) / np.maximum(1, r)
    return warp(a, (x - w / 2) * z + w / 2, (y - h / 2) * z + h / 2)


@fx("Displacement Map", True, dx=(36, -1000, 1000), dy=(0, -1000, 1000))
def displace(a, s, dx, dy):
    x, y = grid(a)
    k = gray(a).astype("f") / 255 - 0.5
    return warp(a, x + dx * s * k, y + dy * s * k)


@fx("Polar Displacement Map", True, angle=angle, amount=(50, -300, 300))
def polar_shift(a, s, angle, amount):
    h, w = a.shape[:2]
    x, y = grid(a)
    k = gray(a).astype("f") / 255 - 0.5
    u = np.arctan2(y - h / 2, x - w / 2) + k * math.radians(angle)
    r = np.hypot(x - w / 2, y - h / 2) + k * amount * s
    return warp(a, w / 2 + r * np.cos(u), h / 2 + r * np.sin(u))


@fx("Turbulent Displace", True, amount=(25, 0, 500), size=size, seed=seed)
def turbulent(a, s, amount, size, seed):
    x, y = grid(a)
    return warp(
        a,
        x + amount * s * (field(a, size * s, seed) - 0.5),
        y + amount * s * (field(a, size * s, seed + 1) - 0.5),
    )


@fx("Fractal Warp", True, amount=(60, 0, 600), size=(135, 5, 1500), seed=seed)
def fractal(a, s, amount, size, seed):
    x, y = grid(a)
    for i in range(4):
        pitch = max(1, size * s / 2**i)
        x = x + (field(a, pitch, seed + i) - 0.5) * amount * s / 2**i
        y = y + (field(a, pitch, seed + 10 + i) - 0.5) * amount * s / 2**i
    return warp(a, x, y)


@fx(
    "Glass",
    True,
    radius=(160, 5, 1400),
    zoom=(1.5, 0.2, 6),
    cx=(0.5, 0, 1),
    cy=(0.5, 0, 1),
)
def glass(a, s, radius, zoom, cx, cy):
    h, w = a.shape[:2]
    x, y = grid(a)
    z = np.where(
        np.hypot(x - w * cx, y - h * cy) < radius * s,
        np.float32(1 / zoom),
        np.float32(1),
    )
    return warp(a, (x - w * cx) * z + w * cx, (y - h * cy) * z + h * cy)


@fx("Mirror", axis=(0, 0, 1), position=(0.5, 0, 1))
def mirror(a, s, axis, position):
    h, w = a.shape[:2]
    x, y = grid(a)
    if axis < 0.5:
        x = w * position - np.abs(x - w * position)
    else:
        y = h * position - np.abs(y - h * position)
    return warp(a, x, y)


@fx("Kaleidoscope", True, segments=(7, 2, 40), angle=angle)
def kaleido(a, s, segments, angle):
    h, w = a.shape[:2]
    x, y = grid(a)
    theta = math.pi / round(segments)
    u = np.abs(
        (np.arctan2(y - h / 2, x - w / 2) + math.radians(angle)) % (2 * theta) - theta
    )
    r = np.hypot(x - w / 2, y - h / 2)
    return warp(a, w / 2 + r * np.cos(u), h / 2 + r * np.sin(u))


@fx("Polar Coordinates", True, angle=phase, scale=(1, 0.05, 5))
def polar(a, s, angle, scale):
    h, w = a.shape[:2]
    x, y = grid(a)
    u = np.arctan2(y - h / 2, x - w / 2)
    return warp(
        a,
        w * ((u / math.tau + angle / 360) % 1),
        2 * np.hypot(y - h / 2, x - w / 2) * scale,
    )


@fx(
    "Pinch / Bulge",
    True,
    amount=(0.7, -3, 0.99),
    radius=(270, 1, 3000),
    cx=(0.5, 0, 1),
    cy=(0.5, 0, 1),
)
def pinch(a, s, amount, radius, cx, cy):
    h, w = a.shape[:2]
    x, y = grid(a)
    x = x - w * cx
    y = y - h * cy
    k = 1 - amount * np.maximum(0, 1 - np.hypot(x, y) / (radius * s)) ** 2
    return warp(a, w * cx + x * k, h * cy + y * k)


@fx("Squeeze", True, amount=(0.55, -0.8, 0.95))
def squeeze(a, s, amount):
    h, w = a.shape[:2]
    x, y = grid(a)
    return warp(
        a,
        x,
        h / 2 + (y - h / 2) / (1 - amount * np.sin(x * math.pi / w)),
        cv.BORDER_CONSTANT,
    )


@fx("Stretch Segment", position=(0.5, 0, 1), extent=(0.2, 0, 0.95))
def segment(a, s, position, extent):
    x, y = grid(a)
    u = x / a.shape[1] - position
    return warp(
        a,
        a.shape[1]
        * (
            np.sign(u) * np.maximum(0, np.abs(u) - extent / 2) / (1 - extent) + position
        ),
        y,
    )


@fx("Tiles", columns=(3, 1, 25), rows=(3, 1, 25))
def tiles(a, s, columns, rows):
    h, w = a.shape[:2]
    return cv.resize(
        np.tile(
            cv.resize(a, (max(1, w // round(columns)), max(1, h // round(rows)))),
            (round(rows), round(columns), 1),
        ),
        (w, h),
    )


@fx("Tile Shift", size=size, shift=(25, -500, 500))
def tile_shift(a, s, size, shift):
    x, y = grid(a)
    return warp(a, x + (y // (size * s) % 2) * shift * s, y, cv.BORDER_WRAP)


@fx("Tile Rotate", True, size=(100, 2, 900), angle=angle)
def tile_rotate(a, s, size, angle):
    x, y = grid(a)
    n = size * s
    u = x % n - n / 2
    v = y % n - n / 2
    b = math.sin(math.radians(angle))
    c = math.cos(math.radians(angle))
    return warp(a, x - u + c * u - b * v, y - v + b * u + c * v)


def hex_centers(a, n):
    x, y = grid(a)
    row = np.round(y / (1.5 * n))
    width = math.sqrt(3) * n
    cx = (np.round(x / width - (row % 2) / 2) + (row % 2) / 2) * width
    cy = row * n * 1.5
    alt = cy + np.sign(y - cy) * n * 1.5
    other = cx + np.sign(x - cx) * width / 2
    k = (x - other) ** 2 + (y - alt) ** 2 < (x - cx) ** 2 + (y - cy) ** 2
    return x, y, np.where(k, other, cx), np.where(k, alt, cy)


def hexwarp(name, style):
    @fx(name, True, size=(65, 2, 800), amount=(35, -360, 360))
    def fn(a, s, size, amount):
        x, y, cx, cy = hex_centers(a, size * s)
        if style == 0:
            return warp(
                a, x - cx + a.shape[1] / 2 + amount * s, y - cy + a.shape[0] / 2
            )
        if style == 1:
            return warp(a, x + np.sin(cy) * amount * s, y + np.cos(cx) * amount * s)
        u = math.radians(amount)
        return warp(
            a,
            cx + (x - cx) * math.cos(u) - (y - cy) * math.sin(u),
            cy + (x - cx) * math.sin(u) + (y - cy) * math.cos(u),
        )


for i, name in enumerate(
    ["Hexagon Tiling", "Hexagon Tile Shift", "Hexagon Tile Rotate"]
):
    hexwarp(name, i)


@fx("360° Viewer", True, yaw=phase, pitch=(0, -90, 90), fov=(90, 10, 170))
def viewer(a, s, yaw, pitch, fov):
    h, w = a.shape[:2]
    x, y = grid(a)
    z = w / (2 * math.tan(math.radians(fov) / 2))
    u = x - w / 2
    v = y - h / 2
    b = math.radians(pitch)
    zz = z * math.cos(b) - v * math.sin(b)
    return warp(
        a,
        w * ((np.arctan2(u, zz) / math.tau + yaw / 360 + 0.5) % 1),
        h
        * (
            0.5
            + np.arctan2(v * math.cos(b) + z * math.sin(b), np.hypot(u, zz)) / math.pi
        ),
    )


@fx("360° Reorient Sphere", True, yaw=(45, -360, 360), pitch=angle)
def reorient(a, s, yaw, pitch):
    h, w = a.shape[:2]
    x, y = grid(a)
    u = (x / w - 0.5) * math.tau
    v = (y / h - 0.5) * math.pi
    X = np.cos(v) * np.sin(u)
    Y = np.sin(v)
    Z = np.cos(v) * np.cos(u)
    b = math.radians(pitch)
    return warp(
        a,
        w
        * (
            (
                np.arctan2(X, Z * math.cos(b) - Y * math.sin(b)) / math.tau
                + yaw / 360
                + 0.5
            )
            % 1
        ),
        h
        * (
            0.5 + np.arcsin(np.clip(Y * math.cos(b) + Z * math.sin(b), -1, 1)) / math.pi
        ),
    )


group = "Move / Transform"


@fx("Offset", x=(50, -5000, 5000), y=(0, -5000, 5000))
def offset(a, s, x, y):
    return affine(a, x * s, y * s, border=cv.BORDER_WRAP)


@fx(
    "Raster Transform",
    x=(0, -5000, 5000),
    y=(0, -5000, 5000),
    degrees=angle,
    scale=(0.8, 0.01, 8),
)
def raster(a, s, x, y, degrees, scale):
    return affine(a, x * s, y * s, degrees, scale)


@fx("Spin", speed=(90, -2000, 2000), phase=phase)
def rotate(a, s, speed, phase):
    return affine(a, rot=phase + speed * clock.get()[0])


@fx("Swing", frequency=freq, angle=angle, phase=phase)
def swing(a, s, frequency, angle, phase):
    return affine(
        a,
        rot=angle
        * math.sin(math.tau * frequency * clock.get()[0] + math.radians(phase)),
    )


@fx("Oscillate", frequency=freq, distance=(40, 0, 1000), angle=angle, phase=phase)
def oscillate(a, s, frequency, distance, angle, phase):
    d = (
        distance
        * s
        * math.sin(math.tau * frequency * clock.get()[0] + math.radians(phase))
    )
    return affine(
        a, d * math.cos(math.radians(angle)), d * math.sin(math.radians(angle))
    )


@fx("Pulse Size", frequency=freq, amount=(0.15, 0, 0.99), phase=phase)
def pulse(a, s, frequency, amount, phase):
    return affine(
        a,
        z=1
        + amount
        * math.sin(math.tau * frequency * clock.get()[0] + math.radians(phase)),
    )


@fx("Auto-Shake", frequency=(7, 0.1, 60), amount=(12, 0, 500), rotation=(3, 0, 90))
def shake(a, s, frequency, amount, rotation):
    t = clock.get()[0] * math.tau * frequency
    return affine(
        a,
        s * amount * math.sin(t + 0.3),
        s * amount * math.cos(t * 1.39),
        rotation * math.sin(t * 0.73),
    )


@fx("Random Jitter", frequency=(10, 0.1, 60), amount=(15, 0, 400), seed=seed)
def jitter(a, s, frequency, amount, seed):
    xy = np.random.default_rng(
        (round(seed) + math.floor(clock.get()[0] * frequency)) % 2**32
    ).uniform(-1, 1, 2)
    return affine(a, *xy * amount * s)


@fx("Random Displacement", amount=(65, 0, 1000), seed=seed)
def random_shift(a, s, amount, seed):
    xy = np.random.default_rng(round(seed)).uniform(-1, 1, 2)
    return affine(a, *xy * amount * s)


@fx("Scale Assist", width=(1.2, 0.01, 5), height=(0.8, 0.01, 5))
def scale_xy(a, s, width, height):
    h, w = a.shape[:2]
    return cv.warpAffine(
        a,
        np.float32(
            [[width, 0, w * (1 - width) / 2], [0, height, h * (1 - height) / 2]]
        ),
        (w, h),
    )


@fx("Stretch Axis", angle=angle, scale=(1.4, 0.05, 5))
def stretch(a, s, angle, scale):
    u = math.radians(angle)
    v = np.float32([math.cos(u), math.sin(u)])
    m = np.eye(2) + (scale - 1) * np.outer(v, v)
    h, w = a.shape[:2]
    return cv.warpAffine(
        a, np.column_stack([m, (np.eye(2) - m) @ [w / 2, h / 2]]), (w, h)
    )


@fx(
    "Move Along Path",
    progress=(0.25, 0, 1),
    width=(350, 0, 4000),
    height=(130, -3000, 3000),
)
def pathmove(a, s, progress, width, height):
    return affine(
        a, (progress - 0.5) * width * s, math.sin(progress * math.tau) * height * s
    )


group = "Repeat"


def repeat(name, style):
    @fx(
        name,
        True,
        copies=count,
        spacing=(90, 0, 1500),
        scale=(0.22, 0.01, 2),
        angle=(0, -360, 360),
        fade=(0.1, 0, 1),
    )
    def fn(a, s, copies, spacing, scale, angle, fade):
        n = round(copies)
        out = np.zeros_like(a)
        for i in range(n):
            t = i / max(1, n - 1)
            if style == "ring":
                x, y = math.cos(math.tau * i / n), math.sin(math.tau * i / n)
            elif style == "path":
                x, y = 4 * (t - 0.5), math.sin(math.tau * t)
            elif style == "scatter":
                x, y = np.random.default_rng(i).uniform(-2, 2, 2)
            elif style == "trail":
                x, y = 0, i
            else:
                x, y = i - (n - 1) / 2, 0
            u = math.radians(angle)
            b = affine(
                a,
                (x * math.cos(u) - y * math.sin(u)) * spacing * s,
                (y * math.cos(u) + x * math.sin(u)) * spacing * s,
                z=scale,
            )
            out = over(cv.convertScaleAbs(b, alpha=1 - t * fade), out)
        return out


for name, style in [
    ("Radial Repeat", "ring"),
    ("Linear Repeat", "line"),
    ("Repeat Along Path", "path"),
    ("Scatter Repeat", "scatter"),
    ("Repeat", "trail"),
]:
    repeat(name, style)


@fx("Grid Repeat", True, columns=(3, 1, 20), rows=(3, 1, 20), gap=(0.1, 0, 0.9))
def gridrepeat(a, s, columns, rows, gap):
    h, w = a.shape[:2]
    x, y = grid(a)
    u = (x * round(columns) % w - w / 2) / (1 - gap) + w / 2
    v = (y * round(rows) % h - h / 2) / (1 - gap) + h / 2
    return warp(a, u, v, cv.BORDER_CONSTANT)


@fx("Scatter Field", True, size=(22, 1, 400), amount=(32, 0, 500), seed=seed)
def scatter(a, s, size, amount, seed):
    x, y = grid(a)
    u = np.sin(x // (s * size) * 4 + y // (s * size) * 33 + seed)
    return warp(a, x + u * s * amount, y + np.sin(u * 7) * s * amount)


group = "Matte / Mask / Key"


@fx(
    "Shape Mask",
    exclude=(1, 0, 1),
    red=(0, 0, 255),
    green=(0, 0, 255),
    blue=(0, 0, 255),
    feather=(0, 0, 250),
    strength=(100, 0, 100),
)
def shape_mask(a, s, exclude, red, green, blue, feather, strength):
    alpha = blur(a[:, :, 3], feather * s)
    if exclude >= 0.5:
        alpha = cv.bitwise_not(alpha)
    out = np.empty_like(a)
    out[:, :, 3] = cv.convertScaleAbs(alpha, alpha=strength / 100)
    for channel, color in enumerate((red, green, blue)):
        out[:, :, channel] = cv.convertScaleAbs(out[:, :, 3], alpha=color / 255)
    return out


@fx(
    "Advanced Chroma Key",
    True,
    target=(120, 0, 360),
    width=(38, 1, 150),
    softness=(12, 1, 90),
    saturation=(0.25, 0, 1),
)
def advanced(a, s, target, width, softness, saturation):
    b = cv.cvtColor(rgb(a), cv.COLOR_RGB2HSV_FULL)
    diff = np.abs(b[:, :, 0].astype("f") * 360 / 256 - target)
    k = np.clip((np.minimum(diff, 360 - diff) - width) / softness + 0.5, 0, 1)
    k[b[:, :, 1] < 255 * saturation] = 1
    return matte(a, k)


@fx("Key Spill Cleaner", strength=amount)
def spill(a, s, strength):
    g = a[:, :, 1]
    g[:] = cv.addWeighted(
        g, 1 - strength, np.minimum(g, np.maximum(a[:, :, 0], a[:, :, 2])), strength, 0
    )
    return a


@fx("Luma Stamper", low=(40, 0, 255), high=(200, 1, 255))
def stamp(a, s, low, high):
    k = np.clip((gray(a).astype("f") - low) / max(1, high - low), 0, 1)
    return matte(a, k)


@fx("Matte Choker", radius=(4, 0, 100))
def choke(a, s, radius):
    n = 2 * round(radius * s) + 1
    b = cv.erode(a[:, :, 3], np.ones((n, n), "u1"))
    return matte(a, b.astype("f") / np.maximum(1, a[:, :, 3]))


@fx("Matte Fringe", radius=(5, 0, 100), hue=hue)
def fringe(a, s, radius, hue):
    n = 2 * round(radius * s) + 1
    k = cv.dilate(a[:, :, 3], np.ones((n, n), "u1"))
    return over(a, ink(k, color(hue)))


@fx("Radial Wipe", True, progress=(50, 0, 100), angle=phase)
def radialwipe(a, s, progress, angle):
    x, y = grid(a)
    h, w = a.shape[:2]
    return matte(
        a,
        (np.arctan2(x - w / 2, h / 2 - y) / math.tau - angle / 360) % 1
        < progress / 100,
    )


@fx("Solid Matte", hue=hue, opacity=amount)
def solidmatte(a, s, hue, opacity):
    return over(a, ink(np.full(a.shape[:2], 255 * opacity, "f"), color(hue)))


group = "Opacity / Visibility"


@fx("Blink", frequency=freq, duty=(0.5, 0, 1))
def blink(a, s, frequency, duty):
    return a if clock.get()[0] * frequency % 1 < duty else np.zeros_like(a)


@fx("Flicker", amount=amount, frequency=(12, 0.1, 60), seed=seed)
def flicker(a, s, amount, frequency, seed):
    u = math.sin((math.floor(clock.get()[0] * frequency) + seed) * 123.34) * 4356
    return cv.convertScaleAbs(a, alpha=1 - amount * (u % 1))


@fx("Pulse Opacity", frequency=freq, depth=amount)
def opacity(a, s, frequency, depth):
    return cv.convertScaleAbs(
        a, alpha=1 - depth * (1 + math.sin(clock.get()[0] * frequency * math.tau)) / 2
    )


@fx("Fade In/Out", fadeIn=(0.4, 0, 30), fadeOut=(0.4, 0, 30))
def fades(a, s, fadeIn, fadeOut):
    t, total, _ = clock.get()
    return cv.convertScaleAbs(
        a,
        alpha=max(
            0,
            min(
                1, t / fadeIn if fadeIn else 1, (total - t) / fadeOut if fadeOut else 1
            ),
        ),
    )


@fx("Feather", radius=radius)
def feather(a, s, radius):
    return matte(a, blur(a[:, :, 3], s * radius).astype("f") / 255)


@fx("Dissolve", progress=(0.4, 0, 1), seed=seed)
def dissolve(a, s, progress, seed):
    return matte(
        a, np.random.default_rng(round(seed)).random(a.shape[:2], dtype="f") >= progress
    )


@fx("Block Dissolve", progress=(0.45, 0, 1), size=size, seed=seed)
def blocks(a, s, progress, size, seed):
    h, w = a.shape[:2]
    n = max(1, s * size)
    k = np.random.default_rng(round(seed)).random(
        (max(1, round(h / n)), max(1, round(w / n))), dtype="f"
    )
    return matte(a, cv.resize(k, (w, h), interpolation=cv.INTER_NEAREST) >= progress)


group = "Drawing & Edge"


@fx("Halftone Lines", pitch=(9, 1, 120), angle=angle)
def lines(a, s, pitch, angle):
    x, y = grid(a)
    u = math.radians(angle)
    m = np.cos((x * math.cos(u) + y * math.sin(u)) * math.tau / (pitch * s))
    return paint(a, 255 * (gray(a) > 127 * (1 + m))[:, :, None].astype("f"))


@fx("CMYK Halftone Dots", True, pitch=(9, 1, 150))
def cmyk(a, s, pitch):
    x, y = grid(a)
    c = straight(a)
    for i, u in enumerate([0.26, 1.3, 0.0]):
        t = math.tau / (pitch * s)
        z = np.cos(t * (x * math.cos(u) + y * math.sin(u))) + np.cos(
            t * (x * math.sin(u) - y * math.cos(u))
        )
        c[:, :, i] = (c[:, :, i] > 63.75 * (2 + z)) * 255
    return paint(a, c)


@fx("Edge Glow", True, radius=radius, hue=hue, strength=(2, 0, 10))
def edgeglow(a, s, radius, hue, strength):
    mask = cv.Canny(gray(a), 35, 105)
    b = cv.addWeighted(mask, 0.8, blur(mask, radius * s), strength, 0)
    return cv.add(a, ink(b, color(hue)))


@fx("Electric Edges", True, size=(20, 1, 200), seed=seed, hue=hue)
def electric(a, s, size, seed, hue):
    mask = cv.Canny(gray(a), 50, 150)
    k = turbulent(ink(mask, color(hue)), s, 9, size, seed)
    return cv.addWeighted(a, 1, cv.addWeighted(k, 1, blur(k, 4 * s), 4, 0), 1, 0)


@fx("Glow Scan", True, position=(0.5, 0, 1), width=(0.1, 0.01, 1), hue=hue)
def scan(a, s, position, width, hue):
    x, y = grid(a)
    k = gray(a) * np.exp(-(((y / a.shape[0] - position) / width) ** 2))
    return cv.add(a, ink(k, color(hue)))


@fx("Inner Glow", radius=radius, hue=hue, strength=amount)
def innerglow(a, s, radius, hue, strength):
    k = (1 - blur(a[:, :, 3], radius * s).astype("f") / 255) * strength
    return paint(a, color(hue), k[:, :, None])


@fx("Smooth Edges", radius=(3, 0, 60))
def smooth(a, s, radius):
    b = blur(a, radius * s)
    alpha = byte((b[:, :, 3].astype("f") - 64) * 2)
    return ink(alpha, straight(b))


@fx("Smooth Bevel", True, radius=radius, angle=angle, depth=(1, 0, 5))
def bevel(a, s, radius, angle, depth):
    g = blur(a[:, :, 3], radius * s)
    u = math.radians(angle)
    k = cv.Sobel(g, cv.CV_32F, 1, 0) * math.cos(u) + cv.Sobel(
        g, cv.CV_32F, 0, 1
    ) * math.sin(u)
    return paint(a, byte(straight(a) + depth * k[:, :, None]))


@fx("Roughen Edges", True, amount=(18, 0, 400), size=(7, 1, 500), seed=seed)
def rough(a, s, amount, size, seed):
    b = turbulent(a, s, amount, size, seed)
    k = max(1, round(amount * s))
    inside = cv.erode(a[:, :, 3], np.ones((k, k), "u1"))
    return np.where(inside[:, :, None] == 255, a, b)


@fx("Contour Lines", True, spacing=(7, 1, 200), rings=(3, 1, 12), hue=hue)
def contour(a, s, spacing, rings, hue):
    dist = cv.distanceTransform(byte(a[:, :, 3] < 32), cv.DIST_L2, 3) / max(
        0.5, s * spacing
    )
    return over(
        a, ink(255 * ((dist <= rings) & (dist % 1 > 0.7)).astype("f"), color(hue))
    )


@fx("Contour Gradient", True, radius=(40, 1, 500), hue=(35, 0, 360))
def halo(a, s, radius, hue):
    d = np.clip(
        cv.distanceTransform(byte(a[:, :, 3] < 32), cv.DIST_L2, 3) / (radius * s), 0, 1
    )
    return over(
        a,
        ink(
            (1 - d) * 255,
            color(hue) * (1 - d[:, :, None]) + color((hue + 55) % 360) * d[:, :, None],
        ),
    )


@fx("Stroke Color", hue=hue, width=(3, 1, 60))
def stroke(a, s, hue, width):
    k = a[:, :, 3] - choke(a, s, width)[:, :, 3]
    return over(ink(k, color(hue)), a)


group = "Procedural"


def pattern(name, style):
    @fx(
        name,
        style in ("hex", "sun", "rings"),
        size=size,
        angle=angle,
        mix=amount,
        hue=hue,
    )
    def fn(a, s, size, angle, mix, hue):
        h, w = a.shape[:2]
        x, y = grid(a)
        n = max(1, size * s)
        theta = math.radians(angle)
        u = (x - w / 2) * math.cos(theta) + (y - h / 2) * math.sin(theta)
        v = (y - h / 2) * math.cos(theta) - (x - w / 2) * math.sin(theta)
        if style == "dots":
            k = (u % n - n / 2) ** 2 + (v % n - n / 2) ** 2 < (n * 0.27) ** 2
        elif style == "grid":
            k = (u % n < n * 0.07) | (v % n < n * 0.07)
        elif style == "sun":
            k = np.sin(np.arctan2(v, u) * max(1, round(size / 3))) > 0
        elif style == "hex":
            X, Y, cx, cy = hex_centers(a, n)
            k = (
                np.maximum(
                    np.abs(X - cx) * 1.155, np.abs(X - cx) * 0.5774 + np.abs(Y - cy)
                )
                < n * 0.9
            )
        elif style == "rings":
            k = np.hypot(u, v) % n < n * 0.35
        else:
            k = u % n < n * 0.5
        return paint(a, np.where(k[:, :, None], color(hue), np.float32(245)), mix)


for name, key in [
    ("Dots", "dots"),
    ("Grid", "grid"),
    ("Radial Rays", "sun"),
    ("Hexagon Array", "hex"),
    ("Stripes", "stripe"),
    ("Concentric Rings", "rings"),
]:
    pattern(name, key)


@fx("Contour Strips", True, size=size, amount=(18, 0, 200), mix=amount)
def strips2(a, s, size, amount, mix):
    x, y = grid(a)
    u = (y + gray(a) * np.float32(amount * s / 255)) / max(size * s, 1)
    return paint(a, ((u % 1) * 255)[:, :, None], mix)


def noise_field(name, style):
    @fx(name, True, size=(140, 5, 1200), seed=seed, mix=amount)
    def fn(a, s, size, seed, mix):
        g = np.zeros(a.shape[:2], "f")
        for i in range(5):
            v = field(a, max(1, s * size / (2**i)), seed + i)
            if style == "ridge":
                v = 1 - np.abs(v * 2 - 1)
            g += v / (2 ** (i + 1))
        if style == "grunge":
            c = byte(straight(a) * (0.4 + g[:, :, None]))
        elif style == "rainbow":
            c = cv.applyColorMap(byte(g * 255), cv.COLORMAP_HSV)[:, :, ::-1]
        else:
            c = byte(g * 255)[:, :, None]
        return paint(a, c, mix)


for name, style in [
    ("Turbulence", "cloud"),
    ("Fractal Ridges", "ridge"),
    ("Grunge", "grunge"),
    ("Iridescence", "rainbow"),
]:
    noise_field(name, style)


@fx("Voronoi Cells", True, size=(60, 4, 500), seed=seed, mix=amount)
def voronoi(a, s, size, seed, mix):
    h, w = a.shape[:2]
    n = min(100000, max(2, round(h * w / max(1, size * s) ** 2)))
    rng = np.random.default_rng(round(seed))
    mask = np.ones((h, w), "u1")
    mask[rng.integers(0, h, n), rng.integers(0, w, n)] = 0
    _, labels = cv.distanceTransformWithLabels(
        mask, cv.DIST_L2, 5, labelType=cv.DIST_LABEL_PIXEL
    )
    return paint(a, rng.integers(0, 256, (n + 1, 1), dtype="u1")[labels], mix)


@fx("Simple Starfield", stars=(250, 1, 5000), seed=seed, speed=(0.04, -1, 1))
def stars(a, s, stars, seed, speed):
    h, w = a.shape[:2]
    rng = np.random.default_rng(round(seed))
    b = np.zeros_like(a)
    for x, y, z in rng.random((round(stars), 3)):
        cv.circle(
            b,
            (int(x * w), int(((y + clock.get()[0] * speed * z) % 1) * h)),
            max(0, round(z * z * s * 2)),
            (255, 255, 255, 255),
            -1,
            cv.LINE_AA,
        )
    return over(b, a)


@fx("Starfield", True, density=(400, 5, 4000), seed=seed, speed=(0.2, -1, 1))
def starfield(a, s, density, seed, speed):
    h, w = a.shape[:2]
    b = np.zeros_like(a)
    for x, y, z in np.random.default_rng(round(seed)).random((round(density), 3)):
        k = 0.05 + ((z - clock.get()[0] * speed) % 1)
        pt = (int(w * (0.5 + (x - 0.5) / k)), int(h * (0.5 + (y - 0.5) / k)))
        cv.circle(b, pt, round(s / k), (220, 235, 255, 255), -1, cv.LINE_AA)
    return cv.add(a, cv.addWeighted(b, 1, blur(b, 3 * s), 1.5, 0))


@fx("Star", True, size=(120, 2, 1200), rays=(6, 2, 24), hue=hue)
def star(a, s, size, rays, hue):
    h, w = a.shape[:2]
    x, y = grid(a)
    x = x - w / 2
    y = y - h / 2
    r = np.hypot(x, y) / (size * s)
    u = np.cos(np.arctan2(y, x) * round(rays)) * 0.5 + 0.5
    k = np.exp(-r * 5) + np.exp(-r * 2) * u**32
    return cv.add(a, ink(byte(255 * k), color(hue, 0.4)))


@fx("Lens Flare", True, cx=(0.25, 0, 1), cy=(0.3, 0, 1), size=(70, 1, 1000), hue=hue)
def flare(a, s, cx, cy, size, hue):
    h, w = a.shape[:2]
    x, y = grid(a)
    k = np.zeros((h, w), "f")
    for i, u in enumerate([1, 0.35, -0.2, -0.45, -0.9]):
        r = np.hypot(x - w * (0.5 + (cx - 0.5) * u), y - h * (0.5 + (cy - 0.5) * u)) / (
            size * s
        )
        k += (
            np.exp(-r * 3) * 2 if not i else np.exp(-(((r - 0.12 * i) * 10) ** 2)) * 0.3
        )
    return cv.add(a, ink(byte(k * 255), color(hue, 0.45)))


@fx("Energy Beam", True, angle=angle, width=(4, 1, 90), hue=hue)
def beam(a, s, angle, width, hue):
    h, w = a.shape[:2]
    x, y = grid(a)
    u = math.radians(angle)
    k = np.exp(
        -np.abs((y - h / 2) * math.cos(u) - (x - w / 2) * math.sin(u)) / (s * width)
    )
    return cv.add(a, ink(byte(400 * k), color(hue, 0.65)))


@fx("Lightning", True, amount=(45, 0, 300), seed=seed, hue=hue)
def lightning(a, s, amount, seed, hue):
    h, w = a.shape[:2]
    b = np.zeros_like(a)
    rng = np.random.default_rng((round(seed) + int(clock.get()[0] * 12)) % 2**32)
    pts = np.stack(
        (np.linspace(0, w, 60), rng.normal(h / 2, amount * s, 60)), axis=1
    ).astype("i")
    cv.polylines(
        b,
        [pts],
        False,
        (*map(float, color(hue, 0.35)), 255),
        max(1, round(2 * s)),
        cv.LINE_AA,
    )
    return cv.add(a, cv.addWeighted(b, 1, blur(b, 8 * s), 3, 0))


@fx("Ribbon", width=(26, 1, 400), frequency=freq, hue=hue)
def ribbon(a, s, width, frequency, hue):
    h, w = a.shape[:2]
    x, y = grid(a)
    u = x / w * math.tau * frequency + clock.get()[0]
    k = np.abs(y - h / 2 - h * 0.2 * np.sin(u)) < s * width * np.abs(np.cos(u))
    return over(ink(byte(k * 255), color(hue)), a)


group = "Other"


def remap(name, hsv):
    @fx(name, first=(2, 0, 2), second=(0, 0, 2), third=(1, 0, 2))
    def fn(a, s, first, second, third):
        b = cv.cvtColor(straight(a), cv.COLOR_RGB2HSV_FULL) if hsv else straight(a)
        c = np.ascontiguousarray(b[:, :, [round(first), round(second), round(third)]])
        return paint(a, cv.cvtColor(c, cv.COLOR_HSV2RGB_FULL) if hsv else c)


remap("Channel Remap (RGB)", False)
remap("Channel Remap (HSV)", True)


@fx("Fill Behind", True, radius=radius, scale=(1.6, 1, 5))
def fill(a, s, radius, scale):
    return over(a, blur(affine(a, z=scale), radius * s))


@fx("Copy Background", mix=(1, 0, 1))
def background(a, s, mix):
    b = clock.get()[2]
    return paint(a, rgb(b), mix) if b is not None else a


@fx("Magnify Background", True, scale=(1.8, 1, 10))
def magnify(a, s, scale):
    b = clock.get()[2]
    return paint(a, rgb(affine(b, z=scale))) if b is not None else a


group = "Distortion / Warp"


@fx("Curl", True, bend=(175, 1, 355), thickness=(0.4, 0.01, 1))
def curl(a, s, bend, thickness):
    h, w = a.shape[:2]
    x, y = grid(a)
    r = min(w, h) * 0.31
    u = x - w / 2
    v = r - y + h * 0.5
    theta = np.arctan2(u, v)
    return warp(
        a,
        (theta / math.radians(bend) + 0.5) * w,
        (0.5 + (r - np.hypot(u, v)) / (thickness * min(w, h))) * h,
        cv.BORDER_CONSTANT,
    )


@fx("Inner Pinch/Bulge", True, strength=(0.55, -1, 1), radius=(0.84, 0.05, 1))
def innerpinch(a, s, strength, radius):
    h, w = a.shape[:2]
    x, y = grid(a)
    x = x - w / 2
    y = y - h / 2
    r = np.hypot(x, y) / (min(w, h) * radius * 0.5)
    k = 1 + strength * np.maximum(0, 1 - r * r) ** 2
    return warp(a, x * k + w / 2, y * k + h / 2)


@fx("Prismatic Glass", True, radius=(0.72, 0.1, 1.5), dispersion=(0.08, 0, 0.5))
def prismglass(a, s, radius, dispersion):
    h, w = a.shape[:2]
    x, y = grid(a)
    x = x - w / 2
    y = y - h / 2
    k = np.sqrt(np.maximum(0, 1 - (x * x + y * y) / (min(w, h) * radius * 0.5) ** 2))
    out = np.empty_like(a)
    for i, d in enumerate([dispersion, 0, -dispersion, 0]):
        z = 1 - (0.35 + d) * k
        out[:, :, i] = warp(a, x * z + w / 2, y * z + h / 2)[:, :, i]
    rgb(out)[:] = np.minimum(rgb(out), out[:, :, 3:])
    return out


group = "Procedural"


@fx("Diffusion", True, radius=(14, 1, 256), seed=seed, amount=(0.85, 0, 1))
def diffusion(a, s, radius, seed, amount):
    x, y = grid(a)
    gen = np.random.default_rng(round(seed))

    def offset():
        return (gen.random(a.shape[:2], dtype="f") - 0.5) * radius * s * 2

    return cv.addWeighted(a, 1 - amount, warp(a, x + offset(), y + offset()), amount, 0)


group = "3D"


@fx("Page Curl", True, progress=(0.35, 0, 1), radius=(65, 1, 500))
def pagecurl(a, s, progress, radius):
    h, w = a.shape[:2]
    x, y = grid(a)
    r = max(1, radius * s)
    dist = (x + y - (w + h) * (1 - progress)) / math.sqrt(2)
    fold = np.maximum(0, r - dist)
    delta = (fold - r * np.arccos(np.clip(1 - fold / r, -1, 1))) / math.sqrt(2)
    face = warp(a, x + delta, y + delta, cv.BORDER_CONSTANT)
    shadow = 0.55 + 0.45 * np.minimum(1, fold / r)
    rgb(face)[:] = byte(rgb(face) * shadow[:, :, None])
    reverse = warp(
        a, x + math.sqrt(2) * fold, y + math.sqrt(2) * fold, cv.BORDER_CONSTANT
    )
    rgb(reverse)[:] = byte(0.5 * rgb(reverse) + 0.36 * reverse[:, :, 3:])
    out = over(reverse, face)
    out[dist > r] = 0
    return out


def surface(name, kind):
    @fx(name, True, angle=angle, scale=(0.85, 0.1, 2))
    def fn(a, s, angle, scale):
        h, w = a.shape[:2]
        X, Y = grid(a)
        x = (X - w / 2) / (min(w, h) * scale / 2)
        y = (Y - h / 2) / (min(w, h) * scale / 2)
        if kind == "ellipsoid":
            y = y * 1.9
        if kind == "cylinder":
            k = (np.abs(x) <= 0.85) & (np.abs(y) <= 1)
            z = np.sqrt(np.maximum(0, 1 - (x / 0.85) ** 2))
            u = np.arctan2(x, z)
            v = y * 0.5 + 0.5
        elif kind in ("torus", "ring", "tunnel"):
            r = np.hypot(x, y)
            u = np.arctan2(y, x)
            z = np.sqrt(np.maximum(0, 1 - ((r - 0.68) / 0.3) ** 2))
            k = (r > 0.38) & (r < 0.98)
            v = np.arccos(np.clip((r - 0.68) / 0.3, -1, 1)) / math.pi
            if kind == "ring":
                v = (r - 0.38) / 0.6
                z = np.ones_like(r)
            if kind == "tunnel":
                v = (0.5 / np.maximum(0.001, r)) % 1
                k = r > 0.02
                z = np.minimum(1, r)
        else:
            k = x * x + y * y <= 1
            z = np.sqrt(np.maximum(0, 1 - x * x - y * y))
            u = np.arctan2(x, z)
            v = np.arcsin(np.clip(y, -1, 1)) / math.pi + 0.5
        b = warp(a, ((u / math.tau + 0.5 + angle / 360) % 1) * w, v * h)
        b[~k] = 0
        rgb(b)[:] = byte(rgb(b) * (0.35 + 0.65 * z)[:, :, None])
        return b


for label, kind in [
    ("Spherize", "sphere"),
    ("Cylinder", "cylinder"),
    ("Ellipsoid", "ellipsoid"),
    ("Ring", "ring"),
    ("Torus", "torus"),
    ("Tunnel", "tunnel"),
]:
    surface(label, kind)


def mesh(name, kind):
    @fx(name, True, yaw=(32, -360, 360), pitch=(-21, -360, 360), size=(0.7, 0.1, 1.5))
    def fn(a, s, yaw, pitch, size):
        h, w = a.shape[:2]
        if min(h, w) < 2:
            return a
        u, v = map(math.radians, [yaw, pitch])
        c, b = math.cos(u), math.sin(u)
        d, f = math.cos(v), math.sin(v)
        R = np.float32([[c, 0, b], [b * f, d, -c * f], [-b * d, f, c * d]])
        n = {"hex": 6, "star": 10, "poly": 10, "heart": 48}.get(kind, 4)
        ts = np.arange(n) * math.tau / n + (math.pi / 4 if n == 4 else -math.pi / 2)
        radii = np.ones(n)
        if kind in ("star", "poly"):
            radii[1::2] = 0.45
        xy = np.stack((radii * np.cos(ts), radii * np.sin(ts)), axis=1)
        if kind == "heart":
            xy = np.stack(
                (
                    np.sin(ts) ** 3,
                    -(
                        13 * np.cos(ts)
                        - 5 * np.cos(2 * ts)
                        - 2 * np.cos(3 * ts)
                        - np.cos(4 * ts)
                    )
                    / 17,
                ),
                axis=1,
            )
        depth = {"flat": 0, "box": 0.3, "cube": 0.707, "open": 0.6}.get(kind, 0.36)
        faces = []
        if kind == "cross":
            for axis in range(3):
                vertices = (
                    np.float32(
                        [[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
                    )
                    * 0.16
                )
                vertices[:, axis] *= 6
                for indices in [
                    [0, 1, 3, 2],
                    [4, 5, 7, 6],
                    [0, 1, 5, 4],
                    [2, 3, 7, 6],
                    [0, 2, 6, 4],
                    [1, 3, 7, 5],
                ]:
                    faces.append(vertices[indices])
        elif kind in ("pyramid", "oct", "poly"):
            base = np.column_stack((xy, np.zeros(n)))
            for i in range(n):
                for tip in [1, -1] if kind != "pyramid" else [1]:
                    faces.append([base[i - 1], base[i], [0, 0, tip]])
            if kind == "pyramid":
                faces.append(base)
        else:
            front = np.column_stack((xy, np.full(n, depth)))
            back = front.copy()
            back[:, 2] *= -1
            if kind != "open":
                faces.append(front)
            if depth:
                if kind != "open":
                    faces.append(back)
                for i in range(n):
                    faces.append([front[i - 1], front[i], back[i], back[i - 1]])
        out = np.zeros_like(a)
        world = [np.float32(face) @ R.T for face in faces]
        for face in sorted(world, key=lambda q: q[:, 2].mean()):
            normal = np.cross(face[1] - face[0], face[2] - face[0])
            light = 0.38 + 0.62 * abs(normal[2]) / max(0.00001, np.linalg.norm(normal))
            dst = np.float32(
                face[:, :2] * size * min(w, h) * 0.48 / (1 - face[:, 2:] * 0.22)
                + [w / 2, h / 2]
            )
            if abs(cv.contourArea(dst)) < 0.1:
                continue
            x, y, r, t = cv.boundingRect(dst)
            X, Y = max(0, x), max(0, y)
            W, H = min(w, x + r) - X, min(h, y + t) - Y
            if min(W, H) < 1:
                continue
            dst -= np.float32([X, Y])
            src = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
            if len(face) == 4:
                tex = cv.warpPerspective(
                    a,
                    cv.getPerspectiveTransform(src, dst),
                    (W, H),
                    borderMode=cv.BORDER_REPLICATE,
                )
            elif len(face) == 3:
                tex = cv.warpAffine(
                    a,
                    cv.getAffineTransform(src[:3], dst),
                    (W, H),
                    borderMode=cv.BORDER_REPLICATE,
                )
            else:
                tex = cv.resize(a, (W, H))
            mask = cv.fillPoly(np.zeros((H, W), "u1"), [np.rint(dst).astype("i")], 255)
            tex[:, :, :3] = byte(tex[:, :, :3] * light)
            area = out[Y : Y + H, X : X + W]
            cv.copyTo(over(tex, area), mask, area)
        return out


for label, kind in [
    ("Heart", "heart"),
    ("Three-axis Cross", "cross"),
    ("Star Polyhedron", "poly"),
    ("Cube", "cube"),
    ("Box", "box"),
    ("Flip Layer", "flat"),
    ("Hollow Box", "open"),
    ("Hexagonal Prism", "hex"),
    ("Star Prism", "star"),
    ("Pyramid", "pyramid"),
    ("Octahedron", "oct"),
]:
    mesh(label, kind)


@fx("Raster Extrude", True, depth=(24, 1, 128), angle=angle)
def extrude(a, s, depth, angle):
    b = a.copy()
    rgb(b)[:] = byte(rgb(b) * 0.55)
    out = np.zeros_like(a)
    for i in range(round(depth * s), 0, -1):
        out = over(
            affine(
                b, i * math.cos(math.radians(angle)), i * math.sin(math.radians(angle))
            ),
            out,
        )
    return over(a, out)


# Non-raster operations are dispatched by the renderer at source or time evaluation.
source_ops = set()


def source(name, expensive=False, **spec):
    groups[group].append(name)
    if expensive:
        heavy.add(name)
    FX[name] = (None, spec)
    source_ops.add(name)


group = "Text"
source("Count Up/Down", start=(0, -1e8, 1e8), end=(100, -1e8, 1e8), decimals=(0, 0, 6))
source("Text Progress", progress=(50, 0, 100))
source("Text Randomizer", amount=(0.45, 0, 1), seed=seed)
source("Text Spacing", tracking=(12, -150, 500), leading=(1.18, 0.1, 8))
source("Text Transform", angle=angle, rise=(8, -500, 500))
source("Timecode", offset=(0, -100000, 100000))
group = "Drawing & Edge"
source(
    "Stroke Taper", startWidth=(0.12, 0, 3), endWidth=(0.12, 0, 3), middle=(1.6, 0, 5)
)
source("Drawing Progress", progress=(50, 0, 100))
group = "Blur"
source("Motion Blur", True, samples=(6, 2, 32), shutter=(0.6, 0, 2))
group = "Other"
source(
    "Echo Keyframes", True, copies=(5, 1, 24), interval=(3, 1, 100), decay=(0.7, 0, 1)
)
source("Time Quantization", step=(4, 1, 120))


def options(d, t):
    params = {}
    from model import value

    for e in d["fx"]:
        if e["enabled"] and e["type"] in source_ops:
            params[e["type"]] = {
                k: max(lo, min(hi, value(e, k, t)))
                for k, (_, lo, hi) in FX[e["type"]][1].items()
            }
    return params


heavy.update(
    [
        "Colorize",
        "Highlights and Shadows",
        "Gradient Map",
        "Gradient Overlay",
        "Hot Color",
        "Spectral Map",
        "Palette Map",
        "Inner Blur",
        "Dots",
        "Grid",
        "Stripes",
    ]
)
