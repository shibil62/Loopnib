"""Frame-based edit model. Keys live in clip source time so splits preserve curves."""

import copy
import json
import math
import os
import tempfile
from pathlib import Path


def project(w=1280, h=720, fps=30, frames=180):
    return dict(version=1, w=w, h=h, fps=fps, frames=frames, bg="#171927", layers=[])


PROPS = {
    "x": (0, -12000, 12000),
    "y": (0, -12000, 12000),
    "scale": (100, 0, 2000),
    "rotation": (0, -36000, 36000),
    "opacity": (100, 0, 100),
    "width": (420, 1, 16384),
    "height": (280, 1, 16384),
    "stroke": (0, 0, 500),
    "size": (86, 1, 2000),
    "volume": (100, 0, 400),
    "fadeIn": (0, 0, 100000),
    "fadeOut": (0, 0, 100000),
}
CURVES = [
    "Linear",
    "Hold",
    "Smooth",
    "Ease in",
    "Ease out",
    "Bounce",
    "Elastic",
    "Bezier",
]


def layer(kind, p, start=0):
    d = {k: v[0] for k, v in PROPS.items()}
    d.update(
        name=kind,
        kind=kind,
        start=start,
        end=p["frames"],
        offset=0,
        keys={},
        fx=[],
        visible=True,
        matte="None",
        samples=1,
        blend="Normal",
        color="#74ead4",
        color2="#6868fa",
        gradient="Solid",
        text="Loopnib",
        font="Arial",
        mask="None",
        points=[],
        path="",
        audio=False,
    )
    return d


def ease(t, mode, handles=(0.25, 0.1, 0.25, 1)):
    if mode == "Hold":
        return 0
    if mode == "Smooth":
        return t * t * (3 - 2 * t)
    if mode == "Ease in":
        return t * t
    if mode == "Ease out":
        return 1 - (1 - t) ** 2
    if mode == "Bounce":
        for edge, center, height in [
            (1, 0, 0),
            (2, 1.5, 0.75),
            (2.5, 2.25, 0.9375),
            (3, 2.625, 0.984375),
        ]:
            if t * 2.75 < edge:
                return (2.75 * t - center) ** 2 + height
    if mode == "Elastic":
        return 1 - 2 ** (-10 * t) * math.cos(t * math.pi * 4.5)
    if mode == "Bezier":

        def cubic(x, a, b):
            return 3 * x * (1 - x) * ((1 - x) * a + x * b) + x**3

        a, b, c, d = handles
        lo, hi = 0.0, 1.0
        for _ in range(24):
            x = (lo + hi) / 2
            if cubic(x, a, c) < t:
                lo = x
            else:
                hi = x
        return cubic(x, b, d)
    return t


def value(obj, name, t):
    keys = obj.get("keys", {}).get(name, [])
    if not keys:
        return obj[name]
    if t <= keys[0][0]:
        return keys[0][1]
    for a, b in zip(keys, keys[1:]):
        if t == b[0]:
            return b[1]
        if t < b[0]:
            f = ease((t - a[0]) / (b[0] - a[0]), *a[2:])
            return a[1] + (b[1] - a[1]) * f
    return keys[-1][1]


def put(obj, name, t, v, curve="Linear", handles=(0.25, 0.1, 0.25, 1), remove=False):
    keys = [k for k in obj["keys"].get(name, []) if k[0] != t]
    if not remove:
        keys.append([t, v, curve, list(handles)])
    if not keys:
        obj[name] = v
    obj["keys"][name] = sorted(keys)


def split(d, f):
    if not d["start"] < f < d["end"]:
        raise ValueError("Place cursor inside clip")
    d.setdefault("fadeOrigin", d["offset"])
    d.setdefault("fadeLimit", d["offset"] + d["end"] - d["start"] - 1)
    b = copy.deepcopy(d)
    b["offset"] += f - d["start"]
    d["end"] = b["start"] = f
    return b


def save(p, path):
    path = Path(path)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf8"
    ) as f:
        tmp = f.name
        try:
            json.dump(p, f, ensure_ascii=False, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            os.unlink(tmp)
            raise
    try:
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def finite(n):
    if type(n) not in (int, float) or not math.isfinite(n):
        raise ValueError("Invalid numeric value")
    return n


def check_curves(obj, spec):
    for k in spec:
        finite(obj[k])
    for k, keys in obj["keys"].items():
        if k not in spec:
            raise ValueError("Unknown animated property " + k)
        previous = None
        for key in keys:
            t, v, mode, handles = key
            if (
                type(t) != int
                or (previous is not None and previous >= t)
                or mode not in CURVES
            ):
                raise ValueError("Invalid animation keys")
            previous = t
            finite(v)
            if len(handles) != 4:
                raise ValueError("Missing curve handles")
            for h in handles:
                finite(h)


def check_stack(stack):
    from effects import FX

    if type(stack) != list:
        raise ValueError("Expected an effects list")
    for fx in stack:
        if fx["type"] not in FX or type(fx["enabled"]) != bool:
            raise ValueError("Unsupported effect")
        check_curves(fx, FX[fx["type"]][1])


def load(path):
    from blend import MODES

    p = json.loads(Path(path).read_text(encoding="utf8"))
    if p["version"] != 1:
        raise ValueError("Unsupported project version")
    for k, limit in [("w", 8192), ("h", 8192), ("fps", 240), ("frames", 10000000)]:
        if type(p[k]) != int or not 1 <= p[k] <= limit:
            raise ValueError(k)
    if not isinstance(p["bg"], str) or type(p["layers"]) != list:
        raise ValueError("Invalid composition")
    previous = -1
    if not isinstance(p.get("markers", []), list):
        raise ValueError("Invalid marker list")
    for marker in p.get("markers", []):
        if (
            not isinstance(marker, list)
            or len(marker) != 2
            or type(marker[0]) is not int
            or not previous < marker[0] < p["frames"]
            or not isinstance(marker[1], str)
        ):
            raise ValueError("Invalid timeline marker")
        previous = marker[0]
    for d in p["layers"]:
        for k, v in layer("", p).items():
            if k not in PROPS and type(d[k]) != type(v):
                raise ValueError("Invalid field " + k)
        if not 0 <= d["start"] < d["end"] <= p["frames"]:
            raise ValueError("Invalid clip")
        if (
            d["kind"]
            not in [
                "Audio",
                "Video",
                "Image",
                "Rectangle",
                "Ellipse",
                "Star",
                "Hexagon",
                "Triangle",
                "Drawing",
                "Vector",
                "Text",
            ]
            or d["blend"] not in MODES
        ):
            raise ValueError("Unknown layer or blend mode")
        if d["path"] and not Path(d["path"]).is_absolute():
            d["path"] = str((Path(path).parent / d["path"]).resolve())
        if d["kind"] == "Vector":
            for node in d["nodes"]:
                if len(node) != 4:
                    raise ValueError("Invalid vector node")
                for n in node:
                    finite(n)
        check_curves(d, PROPS)
        check_stack(d["fx"])
        for stroke in d["points"]:
            for x, y in stroke:
                finite(x)
                finite(y)
    return p


def transition(d, kind, frames):
    """Attach a nondestructive animated transition at one end of a clip."""
    from effects import effect

    outgoing = kind.endswith("out")
    n = min(frames, d["end"] - d["start"] - 1)
    if n < 1:
        raise ValueError("Transition needs at least two frames")
    if kind.startswith("Fade"):
        d.pop("fadeLimit" if outgoing else "fadeOrigin", None)
        d["fadeOut" if outgoing else "fadeIn"] = n
        return
    name, param, left, right = {
        "Wipe": ("Wipe", "progress", 0, 100),
        "Iris": ("Radial reveal", "progress", 0, 100),
        "Defocus": ("Gaussian blur", "radius", 46, 0),
        "Zoom": ("Zoom blur", "strength", 0.85, 0),
    }[kind.split()[0]]
    e = effect(name)
    start = d["offset"]
    if outgoing:
        start += d["end"] - d["start"] - 1 - n
        left, right = right, left
    put(e, param, start, left, "Smooth")
    put(e, param, start + n, right)
    d["fx"].append(e)
