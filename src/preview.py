"""Preview-only quality policy and bounded rendered frame reuse."""

import hashlib
import json
from collections import OrderedDict
from pathlib import Path

import art
from filters import heavy
from media import proxy
from render import image


def scale_for(mode, adaptive, p):
    if mode.endswith("%"):
        return int(mode[:-1]) / 100
    eco = mode == "Eco"
    expensive = any(
        e["enabled"] and e["type"] in heavy for d in p["layers"] for e in d["fx"]
    )
    pixels = (
        (230400 if expensive else 409920)
        if eco
        else (2073600 if expensive else 8294400)
    )
    return min(0.5 if eco else 1, adaptive, (pixels / (p["w"] * p["h"])) ** 0.5)


def paused_scale(mode, fast, p, display_scale):
    """At least 720p detail for HD projects, bounded on large displays."""
    area = p["w"] * p["h"]
    floor = (921600 / area) ** 0.5
    ceiling = ((921600 if mode == "Eco" else 2073600) / area) ** 0.5
    return max(fast, min(1.0, ceiling, max(floor, display_scale * 1.25)))


def signature(p, f, s, gpu, detail=False):
    sources = []
    static = True
    for d in p["layers"]:
        if (
            d["kind"] == "Video"
            or d.get("matte", "None") != "None"
            or d["keys"]
            or d["fadeIn"]
            or d["fadeOut"]
            or any(e["enabled"] for e in d["fx"])
        ):
            static = False
        if d["path"]:
            file = Path(d["path"])
            st = file.stat()
            sources.append((st.st_size, st.st_mtime_ns))
            if d["kind"] == "Video" and not detail:
                small = proxy(d["path"])
                sources.append(small.stat().st_mtime_ns if small.is_file() else None)
    # Snapshots contain only active tracks, so a still frame can span a hold.
    digest = hashlib.blake2b(
        json.dumps((p, sources), separators=(",", ":")).encode(), digest_size=16
    ).digest()
    return digest, None if static else f, s, gpu, art.font_revision


class FrameCache:
    def __init__(self):
        self.items = OrderedDict()
        self.used = 0
        self.hits = 0

    def render(self, renderer, p, f, s, gpu, budget, detail=False):
        key = signature(p, f, s, gpu, detail)
        while self.items and self.used > budget:
            self.drop()
        if key in self.items and not renderer.thumb_requests:
            self.hits += 1
            self.items.move_to_end(key)
            return self.items[key], True
        # Keep preview motion sample limits. Only decode from originals for a settled frame.
        renderer.media.allow_proxy = not detail
        try:
            img = image(renderer.frame(p, f, s, True)).copy()
        finally:
            renderer.media.allow_proxy = True
        if img.sizeInBytes() <= budget and key not in self.items:
            self.items[key] = img
            self.used += img.sizeInBytes()
            while self.used > budget or len(self.items) > 96:
                self.drop()
        return img, False

    def drop(self):
        self.used -= self.items.popitem(last=False)[1].sizeInBytes()
