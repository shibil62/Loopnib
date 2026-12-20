"""Registry of premultiplied RGBA operations. Spatial parameters use project pixels."""

import cv2 as cv
import numpy as np

from model import value

cv.setNumThreads(2)
FX = {}


def register(name, **spec):
    def bind(fn):
        FX[name] = (fn, spec)
        return fn

    return bind


def effect(name):
    return dict(
        type=name, enabled=True, keys={}, **{k: v[0] for k, v in FX[name][1].items()}
    )


def run(a, stack, t, s):
    for e in stack:
        if not e["enabled"]:
            continue
        fn, spec = FX[e["type"]]
        args = {k: min(hi, max(lo, value(e, k, t))) for k, (_, lo, hi) in spec.items()}
        if fn is not None:
            a = fn(a, s, **args)
    return a


def blur(a, r):
    if r < 0.25:
        return a
    if r > 6:
        h, w = a.shape[:2]
        factor = min(32, r / 4)
        small = cv.resize(
            a,
            (max(1, int(w / factor)), max(1, int(h / factor))),
            interpolation=cv.INTER_AREA,
        )
        return cv.resize(blur(small, r / factor), (w, h))
    return cv.GaussianBlur(a, (0, 0), r)


@register("Gaussian blur", radius=(8, 0, 250))
def gaussian(a, s, radius):
    return blur(a, s * radius)


@register("Glow", radius=(24, 0, 250), strength=(1.2, 0, 5))
def glow(a, s, radius, strength):
    return cv.addWeighted(a, 1, blur(a, radius * s), strength, 0)


@register(
    "Drop shadow",
    radius=(14, 0, 200),
    dx=(12, -500, 500),
    dy=(20, -500, 500),
    strength=(0.8, 0, 1),
)
def shadow(a, s, radius, dx, dy, strength):
    h, w = a.shape[:2]
    alpha = a[:, :, 3]
    b = cv.warpAffine(
        blur(alpha, radius * s), np.float32([[1, 0, dx * s], [0, 1, dy * s]]), (w, h)
    )
    a[:, :, 3] = cv.add(alpha, cv.multiply(b, 255 - alpha, scale=strength / 255))
    return a


@register(
    "Color correction",
    brightness=(0.08, -1, 1),
    contrast=(1.1, 0, 4),
    saturation=(1.15, 0, 4),
)
def grade(a, s, brightness, contrast, saturation):
    mat = np.eye(4, dtype="f")
    mat[:3, :3] = (
        mat[:3, :3] * saturation + (1 - saturation) * np.array([0.2126, 0.7152, 0.0722])
    ) * contrast
    mat[:3, 3] = brightness + (1 - contrast) * 0.5
    b = cv.transform(a, mat)
    np.minimum(b[:, :, :3], b[:, :, 3:], out=b[:, :, :3])
    return b


@register("Hue rotate", angle=(80, -360, 360))
def hue(a, s, angle):
    b = cv.cvtColor(a[:, :, :3], cv.COLOR_RGB2HSV_FULL)
    b[:, :, 0] = (b[:, :, 0].astype("i") + round(angle * 256 / 360)) % 256
    a[:, :, :3] = cv.cvtColor(b, cv.COLOR_HSV2RGB_FULL)
    return a


@register("Invert", amount=(1, 0, 1))
def invert(a, s, amount):
    a[:, :, :3] = cv.addWeighted(
        a[:, :, :3], 1 - amount, a[:, :, 3:] - a[:, :, :3], amount, 0
    )
    return a


@register("Posterize", levels=(5, 2, 128))
def poster(a, s, levels):
    n = round(levels) - 1
    b = cv.LUT(a, np.rint(np.rint(np.arange(256) * n / 255) * 255 / n).astype("uint8"))
    b[:, :, 3] = a[:, :, 3]
    np.minimum(b[:, :, :3], b[:, :, 3:], out=b[:, :, :3])
    return b


@register("Pixelate", block=(14, 1, 300))
def pixelate(a, s, block):
    h, w = a.shape[:2]
    r = max(1, s * block)
    return cv.resize(
        cv.resize(
            a, (max(1, round(w / r)), max(1, round(h / r))), interpolation=cv.INTER_AREA
        ),
        (w, h),
        interpolation=cv.INTER_NEAREST,
    )


@register(
    "Wave", amplitude=(20, 0, 500), period=(150, 1, 1000), phase=(0, -36000, 36000)
)
def wave(a, s, amplitude, period, phase):
    y, x = np.indices(a.shape[:2], dtype="f")
    x += amplitude * s * np.sin(y * (6.283185 / (s * period)) + np.deg2rad(phase))
    return cv.remap(a, x, y, cv.INTER_LINEAR)


@register("Twirl", angle=(100, -1440, 1440), radius=(300, 1, 5000))
def twirl(a, s, angle, radius):
    h, w = a.shape[:2]
    y, x = np.indices((h, w), dtype="f")
    x -= w / 2
    y -= h / 2
    r, u = cv.cartToPolar(x, y)
    u += np.maximum(0, 1 - r / (radius * s)) ** 2 * np.deg2rad(angle)
    x, y = cv.polarToCart(r, u)
    return cv.remap(a, x + w / 2, y + h / 2, cv.INTER_LINEAR)


@register("RGB split", distance=(9, -300, 300))
def rgb(a, s, distance):
    b = a.copy()
    for i, sign in [(0, -1), (2, 1)]:
        c = cv.warpAffine(
            a,
            np.float32([[1, 0, sign * distance * s], [0, 1, 0]]),
            (a.shape[1], a.shape[0]),
        )
        b[:, :, i] = c[:, :, i]
        b[:, :, 3] = cv.max(b[:, :, 3], c[:, :, 3])
    return b


@register(
    "Chroma key",
    red=(0, 0, 255),
    green=(255, 0, 255),
    blue=(0, 0, 255),
    tolerance=(80, 0, 440),
    softness=(25, 1, 200),
)
def chroma(a, s, red, green, blue, tolerance, softness):
    diff = a[:, :, :3].astype("f") - np.float32([red, green, blue]) * (
        a[:, :, 3:] / np.float32(255)
    )
    k = np.clip((np.sqrt(np.sum(diff * diff, axis=2)) - tolerance) / softness, 0, 1)
    return np.rint(a * k[:, :, None]).astype("uint8")


@register("Directional blur", length=(20, 0, 100), angle=(30, -360, 360))
def direction(a, s, length, angle):
    r = round(s * length / 2)
    if not r:
        return a
    kernel = np.zeros((2 * r + 1, 2 * r + 1), "f")
    x, y = np.rint(
        r * np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
    ).astype(int)
    cv.line(kernel, (r - x, r - y), (r + x, r + y), 1)
    return cv.filter2D(a, -1, kernel / kernel.sum())


@register("Sharpen", strength=(1, 0, 6), radius=(2, 0, 30))
def sharpen(a, s, strength, radius):
    b = cv.addWeighted(a, 1 + strength, blur(a, s * radius), -strength, 0)
    b[:, :, 3] = a[:, :, 3]
    np.minimum(b[:, :, :3], b[:, :, 3:], out=b[:, :, :3])
    return b


@register("Wipe", progress=(50, 0, 100), feather=(30, 0, 500))
def wipe(a, s, progress, feather):
    w = a.shape[1]
    f = max(1, feather * s)
    k = np.clip(((w + f) * progress / 100 - np.arange(w, dtype="f")) / f, 0, 1)
    return np.rint(a * k[None, :, None]).astype("uint8")


@register("Zoom blur", strength=(0.12, -0.8, 1), samples=(8, 2, 32))
def zoom(a, s, strength, samples):
    h, w = a.shape[:2]
    n = round(samples)
    out = a.copy()
    for i in range(1, n):
        transform = cv.getRotationMatrix2D(
            (w / 2, h / 2), 0, 1 + strength * i / (n - 1)
        )
        sample = cv.warpAffine(a, transform, (w, h))
        out = cv.addWeighted(out, i / (i + 1), sample, 1 / (i + 1), 0)
    return out


@register("Spin blur", angle=(12, -180, 180), samples=(8, 2, 32))
def spin(a, s, angle, samples):
    h, w = a.shape[:2]
    out = np.zeros_like(a)
    for i, u in enumerate(np.linspace(-angle / 2, angle / 2, round(samples))):
        sample = cv.warpAffine(a, cv.getRotationMatrix2D((w / 2, h / 2), u, 1), (w, h))
        out = cv.addWeighted(out, i / (i + 1), sample, 1 / (i + 1), 0)
    return out


@register("Lens distortion", power=(0.45, -2, 3))
def lens(a, s, power):
    h, w = a.shape[:2]
    y, x = np.indices((h, w), dtype="f")
    x -= w / 2
    y -= h / 2
    z = 1 + power * ((x / w) ** 2 + (y / h) ** 2)
    return cv.remap(a, x * z + w / 2, y * z + h / 2, cv.INTER_LINEAR)


@register("Film grain", amount=(14, 0, 128), seed=(12, 0, 999999))
def grain(a, s, amount, seed):
    noise = (
        np.random.default_rng(round(seed)).standard_normal(a.shape[:2], dtype="f")
        * amount
    )
    a[:, :, :3] = np.minimum(
        np.maximum(a[:, :, :3] + noise[:, :, None], 0), a[:, :, 3:]
    )
    return a


@register("Edges", low=(45, 0, 255), high=(120, 0, 255))
def edges(a, s, low, high):
    edge = cv.Canny(cv.cvtColor(a, cv.COLOR_RGBA2GRAY), low, high)
    return cv.merge([edge] * 4)


@register("Mirror tiles", columns=(3, 1, 20), rows=(3, 1, 20))
def tiles(a, s, columns, rows):
    h, w = a.shape[:2]
    small = cv.resize(
        a,
        (max(1, round(w / columns)), max(1, round(h / rows))),
        interpolation=cv.INTER_AREA,
    )
    return cv.copyMakeBorder(
        small, 0, h - small.shape[0], 0, w - small.shape[1], cv.BORDER_REFLECT
    )


@register("Vignette", amount=(0.7, 0, 1), inner=(0.35, 0, 0.99))
def vignette(a, s, amount, inner):
    h, w = a.shape[:2]
    r = np.sqrt(
        np.linspace(-1, 1, h, dtype="f")[:, None] ** 2
        + np.linspace(-1, 1, w, dtype="f")[None, :] ** 2
    )
    a[:, :, :3] = (
        a[:, :, :3]
        * (1 - amount * np.clip((r - inner) / (1 - inner), 0, 1))[:, :, None]
    )
    return a


@register("Luma matte", threshold=(0.5, 0, 1), softness=(0.1, 0.001, 1))
def luma(a, s, threshold, softness):
    gray = cv.cvtColor(a, cv.COLOR_RGBA2GRAY).astype("f") / 255
    k = np.clip((gray - threshold) / softness + 0.5, 0, 1)
    return np.rint(a * k[:, :, None]).astype("uint8")


@register("Radial reveal", progress=(50, 0, 100), feather=(10, 0, 500))
def radial(a, s, progress, feather):
    h, w = a.shape[:2]
    y, x = np.ogrid[:h, :w]
    dist = np.hypot((x - w / 2).astype("f"), (y - h / 2).astype("f"))
    f = max(1, feather * s)
    k = np.clip(((np.hypot(w, h) / 2 + f) * progress / 100 - dist) / f, 0, 1).astype(
        "f"
    )
    return np.rint(a * k[:, :, None]).astype("uint8")


@register("Halftone", pitch=(12, 2, 120), angle=(30, -360, 360))
def halftone(a, s, pitch, angle):
    y, x = np.indices(a.shape[:2], dtype="f")
    r = np.deg2rad(angle)
    u, v = np.float32(np.cos(r)), np.float32(np.sin(r))
    k = 2 * np.pi / max(1, pitch * s)
    dots = np.cos((x * u + y * v) * k) + np.cos((y * u - x * v) * k)
    gray = cv.cvtColor(a, cv.COLOR_RGBA2GRAY).astype("f") / 255
    a[:, :, :3] = (gray * 4 > dots + 2)[:, :, None] * a[:, :, 3:]
    return a


@register("Exposure", stops=(0.5, -8, 8), gamma=(1, 0.1, 5))
def exposure(a, s, stops, gamma):
    """Adjust linearized sRGB with a lookup table, retaining coverage."""
    c = np.arange(256, dtype="f") / 255
    linear = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    x = (linear * (2**stops)).clip(0, 1) ** (1 / gamma)
    encoded = np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)
    lut = np.rint(encoded * 255).astype("uint8")
    alpha = a[:, :, 3:].astype("f")
    rgb = (
        np.rint(a[:, :, :3] * (255 / np.maximum(1, alpha))).clip(0, 255).astype("uint8")
    )
    a[:, :, :3] = np.rint(cv.LUT(rgb, lut) * (alpha / 255))
    return a


# Register the additional desktop filters after the common operations.
import filters as _filters  # noqa: F401
