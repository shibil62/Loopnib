"""Create the self-contained example title sequence."""

import math
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from effects import effect
from model import layer, project, put, save

p = project(1280, 720, 30, 150)
p["bg"] = "#111821"


def add(kind, name, **settings):
    d = layer(kind, p)
    d.update(name=name, **settings)
    p["layers"].append(d)
    return d


def animate(d, k, a, b):
    put(d, k, 0, a, "Bezier", [0.25, 0.75, 0.15, 1])
    put(d, k, 48, b, "Smooth")
    put(d, k, 116, b, "Ease in")
    put(d, k, 149, a)


add(
    "Ellipse",
    "Planet",
    width=610,
    height=610,
    x=395,
    y=32,
    color="#ffdb85",
    color2="#f55631",
    gradient="Linear",
)
for i in range(12):
    y = 34 + i * 23
    add(
        "Rectangle",
        "Scan %02d" % i,
        color=p["bg"],
        x=377,
        y=y,
        width=704,
        height=2 + i * 1.75,
    )
orbit = add("Drawing", "Orbit", color="#ffefd1", stroke=2, x=338, y=18, rotation=-27)
orbit["points"] = [
    [
        [452 * math.cos(i * math.pi / 180), 139 * math.sin(i * math.pi / 180)]
        for i in range(361)
    ]
]
animate(orbit, "rotation", 30, -27)
dot = add(
    "Ellipse", "Satellite", width=44, height=44, color="#81f5d2", y=176, x=98, samples=4
)
animate(dot, "x", 570, 98)
add("Rectangle", "Rule", x=-299, y=-193, width=448, height=3, color="#87f7cf")
add(
    "Text",
    "Header",
    text="S T U D I O    /    0 1",
    x=-409,
    y=-225,
    size=24,
    color="#87f7cf",
)
title = add(
    "Text",
    "Main title",
    text="ORBIT",
    font="Arial Black",
    size=179,
    x=-250,
    y=-12,
    color="#f9f4e8",
    samples=4,
)
animate(title, "x", -920, -250)
title["fx"] = [effect("Gaussian blur")]
animate(title["fx"][0], "radius", 17, 0)
caption = add(
    "Text",
    "Subtitle",
    text="A   S T U D Y   I N   M O T I O N",
    size=23,
    x=-319,
    y=135,
    color="#ecedea",
    fadeIn=35,
    fadeOut=21,
)
save(p, root / "examples/Orbit.mforge")
