"""Best-effort, local-only conversion of declarative scene XML to editable layers."""

import copy
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, unquote

from browser import names_for
from effects import FX, effect
from media import inspect
from model import PROPS, layer, project


def norm(s):
    return re.sub("[^a-z0-9]", "", s.lower())


LOOKUP = {norm(k): k for k in FX}
LOOKUP.update(
    {
        "brightcont": "Color correction",
        "brightcontrast": "Color correction",
        "hueshift": "Hue rotate",
        "hue": "Hue rotate",
        "gaussian": "Gaussian blur",
        "dblur": "Directional blur",
        "rgbsep": "RGB split",
        "wavewarp": "Wave",
        "swirl": "Twirl",
        "spinblur": "Spin blur",
        "streaksspin": "Spin Streaks",
        "streaks": "Linear Streaks",
        "streakszoom": "Zoom Streaks",
        "extrude": "Raster Extrude",
        "magnifybg": "Magnify Background",
        "transform": "Raster Transform",
        "echokf": "Echo Keyframes",
        "chromakeyadv": "Advanced Chroma Key",
        "counter": "Count Up/Down",
        "textrand": "Text Randomizer",
        "hexrotate": "Hexagon Tile Rotate",
        "hexshift": "Hexagon Tile Shift",
        "satvib": "Saturation / Vibrance",
        "progress": "Drawing Progress",
        "contour": "Contour Lines",
        "contourgrad": "Contour Gradient",
        "findedges": "Edges",
        "channelmap": "Channel Remap (RGB)",
        "channelmaphsv": "Channel Remap (HSV)",
        "halftonedots": "Halftone",
        "flip": "Flip Layer",
        "hexprism": "Hexagonal Prism",
        "lumakey": "Luma matte",
        "checkerdissolve": "Block Dissolve",
        "shake": "Auto-Shake",
        "pulsate": "Pulse Size",
        "randomdisplace": "Random Displacement",
        "stretch": "Stretch Axis",
        "ominoglass": "Prismatic Glass",
        "ominodiffusion": "Diffusion",
        "pinchbulgeinside": "Inner Pinch/Bulge",
        "hexarray": "Hexagon Array",
        "irridescence": "Iridescence",
        "noise": "Film grain",
        "voronoi": "Voronoi Cells",
        "ridges": "Fractal Ridges",
        "clouds": "Turbulence",
        "bendwarp": "Bend",
        "brightnesscontrast": "Color correction",
        "colorbalance": "Color Balance",
        "motionblur": "Motion Blur",
        "tiles": "Tiles",
        "repeatalongpath": "Repeat Along Path",
    }
)


def num(raw):
    n = float(raw)
    if not math.isfinite(n) or abs(n) > 1e10:
        raise ValueError("Invalid numeric value")
    return n


def read_track(node, obj, key, duration, convert, notes, limits=None):
    if node is None:
        return

    def parse(raw):
        v = convert(raw)
        if limits:
            target = max(limits[1], min(limits[2], v))
            if target != v:
                notes.add("Clamped " + key)
            v = target
        return v

    try:
        if node.get("value") is not None:
            obj[key] = parse(node.get("value"))
        frames = {}
        for k in node.findall("kf"):
            u = num(k.get("t", "0"))
            f = round(max(0, min(1, u)) * max(1, duration - 1))
            handles = [0.25, 0.25, 0.75, 0.75]
            mode = "Linear"
            ease = k.get("e", "").split()
            if len(ease) == 5 and ease[0] == "cubicBezier":
                handles = list(map(num, ease[1:]))
                mode = "Bezier"
            elif ease and ease[0].lower() in ("hold", "step"):
                mode = "Hold"
            elif ease:
                notes.add("Unknown easing replaced by linear")
            frames[f] = [f, parse(k.get("v", "0")), mode, handles]
        if frames:
            obj["keys"][key] = sorted(frames.values())
    except (ValueError, IndexError, TypeError, OverflowError):
        notes.add("Skipped invalid " + key)


def convert_effect(node, d, duration, notes):
    raw = node.get("id") or node.get("name", "")
    short = norm(raw.split(".")[-1])
    name = LOOKUP.get(short) or LOOKUP.get(short.rstrip("0123456789"))
    if not name:
        notes.add("Effect skipped • " + raw[:90])
        return
    e = effect(name)
    if name == "Count Up/Down":
        try:
            e["end"] = num(d["text"])
        except ValueError:
            pass
    keys = {norm(k): k for k in FX[name][1]}
    aliases = {
        "scale": "scale",
        "frequency": "frequency",
        "freq": "frequency",
        "rotation": "angle",
        "alpha": "opacity",
        "strength": "radius" if "radius" in keys else "amount",
        "intensity": "strength",
        "distance": "distance",
        "angle": "degrees",
        "amplitude": "amount",
        "offset": "phase",
        "speed": "frequency",
        "gamma": "gamma",
        "exposure": "stops",
    }
    ignored = []
    for prop in node.findall("property") + node.findall("param"):
        key = norm(prop.get("name", prop.get("id", "")))
        target = keys.get(key, keys.get(aliases.get(key, "")))
        if not target:
            ignored.append(key)
            continue

        def convert(raw):
            x = num(raw)
            if target == "progress" and FX[name][1][target][2] == 100 and abs(x) <= 1:
                x *= 100
            if key == "strength" and target == "radius" and abs(x) <= 1:
                x *= 40
            return x

        read_track(prop, e, target, duration, convert, notes, FX[name][1][target])
    if ignored:
        notes.add(
            name
            + " • ignored "
            + ", ".join(ignored[:6])
            + (" …" if len(ignored) > 6 else "")
        )
    d["fx"].append(e)


def parse(path):
    path = Path(path)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("XML exceeds 16 MiB.")
    raw = path.read_text(encoding="utf-8-sig")
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper() or "\0" in raw:
        raise ValueError("External definitions and entity declarations are disabled.")
    root = ET.fromstring(raw)
    for i, n in enumerate(root.iter()):
        if i >= 150000:
            raise ValueError("Too many XML elements")
        n.tag = n.tag.split("}")[-1]
    if root.tag not in ("scene", "project", "preset", "effects", "effect"):
        raise ValueError("Expected scene, project, preset, effects or effect XML.")
    if root.tag == "project" and root.find("scene") is not None:
        root = root.find("scene")
    fps = round(num(root.get("fps", "30")))
    w, h = [round(num(root.get(k, b))) for k, b in [("width", 1280), ("height", 720)]]
    if not (1 <= fps <= 240 and 1 <= w <= 8192 and 1 <= h <= 8192):
        raise ValueError("Unsupported frame rate or dimensions")

    def frames(ms):
        return round(num(ms) * fps / 1000)

    p = project(w, h, fps, max(1, frames(root.get("totalTime", "0"))))
    bg = root.get("bgcolor", "#171927")
    if re.fullmatch("#(?:[0-9a-fA-F]{2})?[0-9a-fA-F]{6}", bg):
        p["bg"] = "#" + bg[-6:]
    notes = set()
    files = {e.get("uri"): e for e in root.findall("media")}
    items = [
        e
        for e in root
        if e.tag in ("shape", "text", "drawing", "audio", "video", "image", "layer")
    ]
    if any(n.tag in ("group", "scene", "camera") for n in root):
        notes.add("Nested groups, scenes and cameras skipped")
    if not items and (root.tag == "effect" or root.find("effect") is not None):
        items = [root]
    if len(items) > 5000:
        raise ValueError("Too many layers.")
    for item in items:
        start = max(0, frames(item.get("startTime", "0")))
        end = max(start + 1, frames(item.get("endTime", root.get("totalTime", "3000"))))
        p["frames"] = max(p["frames"], end)
        if p["frames"] > 10000000:
            raise ValueError("Project duration exceeds limit")
        duration = end - start
        label = item.get("label", item.get("name", ""))
        uri = (
            item.get("fillImage")
            or item.get("src")
            or item.get("source")
            or item.get("uri")
        )
        kind = "Rectangle"
        tag = item.tag
        shape = norm(
            item.get("s", item.get("type", item.get("shape", ""))).split(".")[-1]
        )
        for k, v in [
            ("circle", "Ellipse"),
            ("ellipse", "Ellipse"),
            ("star", "Star"),
            ("triangle", "Triangle"),
            ("hexagon", "Hexagon"),
            ("text", "Text"),
        ]:
            if shape == k:
                kind = v
        if tag == "text":
            kind = "Text"
        d = layer(kind, p, start)
        if uri or tag in ("audio", "video", "image"):
            entry = files.get(uri)
            raw_name = (
                entry.get("filename", uri or "") if entry is not None else uri or ""
            )
            filename = unquote(raw_name).replace("\\", "/").split("/")[-1]
            if not filename or filename in (".", "..") or ":" in filename:
                filename = "unavailable"
            target = path.parent / filename
            if target.is_file() and target.resolve().parent == path.parent.resolve():
                try:
                    d = inspect(str(target), p, start)
                except Exception:
                    notes.add("Unreadable media • " + filename)
            if not d["path"]:
                notes.add("Relink media • " + filename)
                d.update(
                    missingSource=filename,
                    color="#424246",
                    width=w,
                    height=h,
                    visible=False,
                )
        elif kind == "Text":
            font = item.get("font", "Arial")
            if "?" in font:
                font = parse_qs(font.split("?", 1)[1]).get("name", ["Arial"])[0]
            d.update(
                text=item.findtext("content", item.get("text", "")),
                font=font,
                size=max(1, min(2000, num(item.get("size", "48")))),
            )
        elif item.find("path") is not None:
            data = item.find("path").get("d", "")
            coords = re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?", data)
            if (
                re.search("[^MLZ0-9.,+eE \t\r\n-]", data)
                or len(coords) % 2
                or len(coords) < 4
            ):
                notes.add("Complex path replaced with rectangle")
            else:
                nodes = [
                    [num(x), num(y), 0, 0] for x, y in zip(coords[::2], coords[1::2])
                ]
                d.update(
                    kind="Vector",
                    nodes=nodes,
                    closed="Z" in data,
                    filled=item.get("fillType") != "none",
                    stroke=0 if "Z" in data else 4,
                )
        elif tag == "drawing":
            notes.add("Drawing geometry unavailable")
        d.update(name=label or d.get("missingSource", d["kind"]), start=start, end=end)
        fill = item.find("fillColor")
        if fill is not None:
            c = fill.get("value", "")
            if re.fullmatch("#[a-fA-F0-9]{6,8}", c):
                d["color"] = "#" + c[-6:]
                if len(c) == 9:
                    d["opacity"] = 100 * int(c[1:3], 16) / 255
        g = item.find("gradient")
        if g is not None:
            d.update(
                gradient="Radial" if g.get("type") == "radial" else "Linear",
                color="#" + g.get("startColor", "ffffff")[-6:],
                color2="#" + g.get("endColor", "000000")[-6:],
            )
            notes.add("Gradient endpoints approximated")
        for prop in item.findall("property"):
            if prop.get("name") == "size":
                try:
                    x, y = map(num, prop.get("value", "").split(",")[:2])
                    d.update(
                        width=max(1, min(16384, x * 2)),
                        height=max(1, min(16384, y * 2)),
                    )
                except ValueError:
                    notes.add("Animated shape size skipped")
        transform = item.find("transform")
        if transform is not None:
            for key, tagname, fn in [
                ("x", "location", lambda v: num(v.split(",")[0]) - w / 2),
                ("y", "location", lambda v: num(v.split(",")[1]) - h / 2),
                ("rotation", "rotation", num),
                ("scale", "scale", lambda v: num(v.split(",")[0]) * 100),
                ("opacity", "opacity", lambda v: num(v) * 100),
            ]:
                read_track(
                    transform.find(tagname), d, key, duration, fn, notes, PROPS[key]
                )
            if transform.find("scale") is not None:
                notes.add("Uniform scale uses the X component")
        for fx in [item] if item.tag == "effect" else item.findall("effect"):
            convert_effect(fx, d, duration, notes)
        p["layers"].append(d)
    if not p["layers"]:
        raise ValueError("No supported layers or presets found.")
    return p, sorted(notes)


def retime(obj, ratio, offset=0):
    for prop, keys in obj["keys"].items():
        adjusted = {}
        for key in keys:
            k = round(key[0] * ratio) + offset
            adjusted[k] = [k, *key[1:]]
        obj["keys"][prop] = sorted(adjusted.values())


def apply_import(win, p, mode, index=0):
    p = copy.deepcopy(p)
    if mode == 0:
        if win.confirm():
            win.reset(p)
            win.mark()
        return
    if mode == 1:
        ratio = win.p["fps"] / p["fps"]
        spatial = min(win.p["w"] / p["w"], win.p["h"] / p["h"])
        for d in p["layers"]:
            d["start"] = win.f + round(d["start"] * ratio)
            d["end"] = max(d["start"] + 1, win.f + round(d["end"] * ratio))
            if d["end"] > 10000000:
                raise ValueError("Duration exceeds limit")
            for obj in [d, *d["fx"]]:
                retime(obj, ratio)
            for k in ["x", "y"] + ([] if d["path"] else ["scale"]):
                d[k] *= spatial
                for key in d["keys"].get(k, []):
                    key[1] *= spatial
        win.record()
        win.p["layers"].extend(p["layers"])
        win.p["frames"] = max(win.p["frames"], max(d["end"] for d in p["layers"]))
        win.idx = len(win.p["layers"]) - 1
        win.refresh()
        return
    d = win.selected()
    if not d or d["kind"] == "Audio":
        raise ValueError("Select a visual layer first.")
    src = p["layers"][index]
    ratio = max(1, d["end"] - d["start"] - 1) / max(1, src["end"] - src["start"] - 1)
    allowed = {name for _, name in names_for(d)}
    stack = [e for e in src["fx"] if e["type"] in allowed]
    if not stack:
        raise ValueError("No compatible effects on this source layer.")
    for e in stack:
        retime(e, ratio, d["offset"])
    win.record()
    win.show_new_fx = True
    d["fx"].extend(stack)
    win.refresh()


def show_import(win, path):
    from PySide6.QtWidgets import (
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QLabel,
        QMessageBox,
        QPlainTextEdit,
        QVBoxLayout,
    )

    win.stop()
    path = (
        path
        or QFileDialog.getOpenFileName(
            win, "Import XML", "", "XML project or preset (*.xml)"
        )[0]
    )
    if not path:
        return
    try:
        p, notes = parse(path)
        dlg = QDialog(win)
        dlg.setWindowTitle("Import XML")
        dlg.resize(520, 385)
        box = QVBoxLayout(dlg)
        box.addWidget(
            QLabel(
                f"{len(p['layers'])} layers   •   {p['w']} × {p['h']}   •   {p['fps']} fps"
            )
        )
        mode = QComboBox()
        mode.addItems(
            [
                "Open as a new project",
                "Insert layers at playhead",
                "Apply effects to selected layer",
            ]
        )
        if win.p["layers"]:
            mode.setCurrentIndex(1)
        box.addWidget(mode)
        source = QComboBox()
        for d in p["layers"]:
            source.addItem(f"{d['name']}   ({len(d['fx'])} effects)")
        source.setVisible(False)
        mode.currentIndexChanged.connect(lambda i: source.setVisible(i == 2))
        box.addWidget(source)
        report = QPlainTextEdit()
        report.setReadOnly(True)
        report.setPlainText(
            "Compatibility import. Controls and rendering may differ. Missing media become hidden placeholders.\n\n"
            + "\n".join(notes)
        )
        box.addWidget(report)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        box.addWidget(buttons)
        if dlg.exec():
            apply_import(win, p, mode.currentIndex(), source.currentIndex())
    except Exception as e:
        QMessageBox.warning(win, "XML import", str(e))
