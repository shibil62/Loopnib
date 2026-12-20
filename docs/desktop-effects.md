# Loopnib effect reference

186 entries in 12 categories. The red exclamation mark is a qualitative estimate based on operations such as repeated sampling, full frame maps and temporary surfaces, with small CPU timing checks at 320 × 180. Stack depth, resolution and hardware affect actual lag. Try lower preview quality or a video proxy before changing the final render.

Raster effects run in stack order on the layer in composition space. Source and timing controls act before the pixel stack. When those controls repeat, the last enabled instance of that type wins. Text controls require text. Drawing Progress and Stroke Taper require a drawing or vector. 3D effects use projected textures and shaded meshes, without a scene camera. Move Along Path and Repeat Along Path use procedural paths. Third party parameters and rendering can differ substantially. Parenting Helper remains unavailable.

The control list below gives default values.

## Color & Light (30)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Color correction |  | Pixels | brightness = 0.08, contrast = 1.1, saturation = 1.15 |
| Hue rotate |  | Pixels | angle = 80 |
| Exposure | ! | Pixels | stops = 0.5, gamma = 1 |
| Invert |  | Pixels | amount = 1 |
| Posterize |  | Pixels | levels = 5 |
| RGB split |  | Pixels | distance = 9 |
| Drop shadow |  | Pixels | radius = 14, dx = 12, dy = 20, strength = 0.8 |
| Color Balance |  | Pixels | red = 1.15, green = 1, blue = 0.9 |
| Color Temperature |  | Pixels | warmth = 0.35, tint = 0 |
| Colorize | ! | Pixels | hue = 200, strength = 0.8 |
| Solid Color |  | Pixels | red = 50, green = 180, blue = 220, opacity = 1 |
| Threshold |  | Pixels | cutoff = 0.5 |
| Highlights and Shadows | ! | Pixels | highlights = -0.3, shadows = 0.35 |
| Saturation / Vibrance |  | Pixels | saturation = 1, vibrance = 0.7 |
| Spot Color |  | Pixels | target = 0, width = 30 |
| Replace Color |  | Pixels | target = 0, width = 35, replacement = 200 |
| Color Tune |  | Pixels | target = 30, width = 65, gain = 1.3 |
| Gradient Map | ! | Pixels | low = 260, high = 32, mix = 0.8 |
| Gradient Overlay | ! | Pixels | low = 270, high = 25, angle = 25, mix = 0.5 |
| Four-color Gradient | ! | Pixels | topLeft = 220, topRight = 30, bottomLeft = 140, bottomRight = 310, mix = 0.8 |
| Hot Color | ! | Pixels | mix = 0.8 |
| Spectral Map | ! | Pixels | mix = 0.8 |
| Palette Map | ! | Pixels | mix = 0.8 |
| Dark Glow |  | Pixels | radius = 14, strength = 0.8 |
| Light Glow | ! | Pixels | radius = 14, cutoff = 140, gain = 1.6 |
| Soft Glow |  | Pixels | radius = 14, mix = 0.8 |
| Long Shadow | ! | Pixels | angle = 45, length = 75, strength = 0.8 |
| Radial Shadow | ! | Pixels | spread = 0.3, strength = 0.8 |
| Rays | ! | Pixels | spread = 0.55, strength = 0.8 |
| Bump Map | ! | Pixels | angle = 25, depth = 1 |

## Drawing & Edge (17)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Glow |  | Pixels | radius = 24, strength = 1.2 |
| Edges |  | Pixels | low = 45, high = 120 |
| Halftone | ! | Pixels | pitch = 12, angle = 30 |
| Halftone Lines |  | Pixels | pitch = 9, angle = 25 |
| CMYK Halftone Dots | ! | Pixels | pitch = 9 |
| Edge Glow | ! | Pixels | radius = 14, hue = 200, strength = 2 |
| Electric Edges | ! | Pixels | size = 20, seed = 12, hue = 200 |
| Glow Scan | ! | Pixels | position = 0.5, width = 0.1, hue = 200 |
| Inner Glow |  | Pixels | radius = 14, hue = 200, strength = 0.8 |
| Smooth Edges |  | Pixels | radius = 3 |
| Smooth Bevel | ! | Pixels | radius = 14, angle = 25, depth = 1 |
| Roughen Edges | ! | Pixels | amount = 18, size = 7, seed = 12 |
| Contour Lines | ! | Pixels | spacing = 7, rings = 3, hue = 200 |
| Contour Gradient | ! | Pixels | radius = 40, hue = 35 |
| Stroke Color |  | Pixels | hue = 200, width = 3 |
| Stroke Taper |  | Source or time | startWidth = 0.12, endWidth = 0.12, middle = 1.6 |
| Drawing Progress |  | Source or time | progress = 50 |

## Blur (18)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Gaussian blur |  | Pixels | radius = 8 |
| Directional blur | ! | Pixels | length = 20, angle = 30 |
| Zoom blur | ! | Pixels | strength = 0.12, samples = 8 |
| Spin blur | ! | Pixels | angle = 12, samples = 8 |
| Sharpen |  | Pixels | strength = 1, radius = 2 |
| Box Blur |  | Pixels | radius = 14 |
| Inner Blur | ! | Pixels | radius = 14 |
| Lens Blur | ! | Pixels | radius = 9, blades = 6 |
| Mask Blur | ! | Pixels | radius = 14, focus = 0.22, falloff = 0.12 |
| Chromatic Zoom Blur | ! | Pixels | amount = 0.2, shift = 0.04 |
| Mosaic |  | Pixels | block = 24 |
| Unsharp Mask |  | Pixels | radius = 14, amount = 1, threshold = 8 |
| Spin Streaks | ! | Pixels | length = 40, samples = 8, gain = 0.8 |
| Zoom Streaks | ! | Pixels | length = 40, samples = 8, gain = 0.8 |
| Linear Streaks | ! | Pixels | length = 40, samples = 8, gain = 0.8 |
| Streak Strips | ! | Pixels | width = 14, length = 30 |
| Warp Blur | ! | Pixels | radius = 14, amount = 24 |
| Motion Blur | ! | Source or time | samples = 6, shutter = 0.6 |

## Distortion / Warp (29)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Pixelate |  | Pixels | block = 14 |
| Twirl | ! | Pixels | angle = 100, radius = 300 |
| Wave | ! | Pixels | amplitude = 20, period = 150, phase = 0 |
| Mirror tiles |  | Pixels | columns = 3, rows = 3 |
| Lens distortion | ! | Pixels | power = 0.45 |
| Bend | ! | Pixels | amount = 80, origin = 0.5 |
| Circular Ripple | ! | Pixels | amount = 12, period = 60, phase = 0 |
| Displacement Map | ! | Pixels | dx = 36, dy = 0 |
| Polar Displacement Map | ! | Pixels | angle = 25, amount = 50 |
| Turbulent Displace | ! | Pixels | amount = 25, size = 40, seed = 12 |
| Fractal Warp | ! | Pixels | amount = 60, size = 135, seed = 12 |
| Glass | ! | Pixels | radius = 160, zoom = 1.5, cx = 0.5, cy = 0.5 |
| Mirror |  | Pixels | axis = 0, position = 0.5 |
| Kaleidoscope | ! | Pixels | segments = 7, angle = 25 |
| Polar Coordinates | ! | Pixels | angle = 0, scale = 1 |
| Pinch / Bulge | ! | Pixels | amount = 0.7, radius = 270, cx = 0.5, cy = 0.5 |
| Squeeze | ! | Pixels | amount = 0.55 |
| Stretch Segment |  | Pixels | position = 0.5, extent = 0.2 |
| Tiles |  | Pixels | columns = 3, rows = 3 |
| Tile Shift |  | Pixels | size = 40, shift = 25 |
| Tile Rotate | ! | Pixels | size = 100, angle = 25 |
| Hexagon Tiling | ! | Pixels | size = 65, amount = 35 |
| Hexagon Tile Shift | ! | Pixels | size = 65, amount = 35 |
| Hexagon Tile Rotate | ! | Pixels | size = 65, amount = 35 |
| 360° Viewer | ! | Pixels | yaw = 0, pitch = 0, fov = 90 |
| 360° Reorient Sphere | ! | Pixels | yaw = 45, pitch = 25 |
| Curl | ! | Pixels | bend = 175, thickness = 0.4 |
| Inner Pinch/Bulge | ! | Pixels | strength = 0.55, radius = 0.84 |
| Prismatic Glass | ! | Pixels | radius = 0.72, dispersion = 0.08 |

## Procedural (21)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Film grain | ! | Pixels | amount = 14, seed = 12 |
| Dots | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Grid | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Radial Rays | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Hexagon Array | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Stripes | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Concentric Rings | ! | Pixels | size = 40, angle = 25, mix = 0.8, hue = 200 |
| Contour Strips | ! | Pixels | size = 40, amount = 18, mix = 0.8 |
| Turbulence | ! | Pixels | size = 140, seed = 12, mix = 0.8 |
| Fractal Ridges | ! | Pixels | size = 140, seed = 12, mix = 0.8 |
| Grunge | ! | Pixels | size = 140, seed = 12, mix = 0.8 |
| Iridescence | ! | Pixels | size = 140, seed = 12, mix = 0.8 |
| Voronoi Cells | ! | Pixels | size = 60, seed = 12, mix = 0.8 |
| Simple Starfield |  | Pixels | stars = 250, seed = 12, speed = 0.04 |
| Starfield | ! | Pixels | density = 400, seed = 12, speed = 0.2 |
| Star | ! | Pixels | size = 120, rays = 6, hue = 200 |
| Lens Flare | ! | Pixels | cx = 0.25, cy = 0.3, size = 70, hue = 200 |
| Energy Beam | ! | Pixels | angle = 25, width = 4, hue = 200 |
| Lightning | ! | Pixels | amount = 45, seed = 12, hue = 200 |
| Ribbon |  | Pixels | width = 26, frequency = 1, hue = 200 |
| Diffusion | ! | Pixels | radius = 14, seed = 12, amount = 0.85 |

## 3D (19)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Page Curl | ! | Pixels | progress = 0.35, radius = 65 |
| Spherize | ! | Pixels | angle = 25, scale = 0.85 |
| Cylinder | ! | Pixels | angle = 25, scale = 0.85 |
| Ellipsoid | ! | Pixels | angle = 25, scale = 0.85 |
| Ring | ! | Pixels | angle = 25, scale = 0.85 |
| Torus | ! | Pixels | angle = 25, scale = 0.85 |
| Tunnel | ! | Pixels | angle = 25, scale = 0.85 |
| Heart | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Three-axis Cross | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Star Polyhedron | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Cube | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Box | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Flip Layer | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Hollow Box | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Hexagonal Prism | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Star Prism | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Pyramid | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Octahedron | ! | Pixels | yaw = 32, pitch = -21, size = 0.7 |
| Raster Extrude | ! | Pixels | depth = 24, angle = 25 |

## Move / Transform (12)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Offset |  | Pixels | x = 50, y = 0 |
| Raster Transform |  | Pixels | x = 0, y = 0, degrees = 25, scale = 0.8 |
| Spin |  | Pixels | speed = 90, phase = 0 |
| Swing |  | Pixels | frequency = 1, angle = 25, phase = 0 |
| Oscillate |  | Pixels | frequency = 1, distance = 40, angle = 25, phase = 0 |
| Pulse Size |  | Pixels | frequency = 1, amount = 0.15, phase = 0 |
| Auto-Shake |  | Pixels | frequency = 7, amount = 12, rotation = 3 |
| Random Jitter |  | Pixels | frequency = 10, amount = 15, seed = 12 |
| Random Displacement |  | Pixels | amount = 65, seed = 12 |
| Scale Assist |  | Pixels | width = 1.2, height = 0.8 |
| Stretch Axis |  | Pixels | angle = 25, scale = 1.4 |
| Move Along Path |  | Pixels | progress = 0.25, width = 350, height = 130 |

## Repeat (7)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Radial Repeat | ! | Pixels | copies = 6, spacing = 90, scale = 0.22, angle = 0, fade = 0.1 |
| Linear Repeat | ! | Pixels | copies = 6, spacing = 90, scale = 0.22, angle = 0, fade = 0.1 |
| Repeat Along Path | ! | Pixels | copies = 6, spacing = 90, scale = 0.22, angle = 0, fade = 0.1 |
| Scatter Repeat | ! | Pixels | copies = 6, spacing = 90, scale = 0.22, angle = 0, fade = 0.1 |
| Repeat | ! | Pixels | copies = 6, spacing = 90, scale = 0.22, angle = 0, fade = 0.1 |
| Grid Repeat | ! | Pixels | columns = 3, rows = 3, gap = 0.1 |
| Scatter Field | ! | Pixels | size = 22, amount = 32, seed = 12 |

## Matte / Mask / Key (13)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Shape Mask | | Pixels | Exclude or Include, black fill, feather = 0, strength = 100% |
| Chroma key | ! | Pixels | red = 0, green = 255, blue = 0, tolerance = 80, softness = 25 |
| Luma matte |  | Pixels | threshold = 0.5, softness = 0.1 |
| Vignette |  | Pixels | amount = 0.7, inner = 0.35 |
| Wipe |  | Pixels | progress = 50, feather = 30 |
| Radial reveal |  | Pixels | progress = 50, feather = 10 |
| Advanced Chroma Key | ! | Pixels | target = 120, width = 38, softness = 12, saturation = 0.25 |
| Key Spill Cleaner |  | Pixels | strength = 0.8 |
| Luma Stamper |  | Pixels | low = 40, high = 200 |
| Matte Choker |  | Pixels | radius = 4 |
| Matte Fringe |  | Pixels | radius = 5, hue = 200 |
| Radial Wipe | ! | Pixels | progress = 50, angle = 0 |
| Solid Matte |  | Pixels | hue = 200, opacity = 0.8 |

## Opacity / Visibility (7)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Blink |  | Pixels | frequency = 1, duty = 0.5 |
| Flicker |  | Pixels | amount = 0.8, frequency = 12, seed = 12 |
| Pulse Opacity |  | Pixels | frequency = 1, depth = 0.8 |
| Fade In/Out |  | Pixels | fadeIn = 0.4, fadeOut = 0.4 |
| Feather |  | Pixels | radius = 14 |
| Dissolve |  | Pixels | progress = 0.4, seed = 12 |
| Block Dissolve |  | Pixels | progress = 0.45, size = 40, seed = 12 |

## Text (6)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Count Up/Down |  | Source or time | start = 0, end = 100, decimals = 0 |
| Text Progress |  | Source or time | progress = 50 |
| Text Randomizer |  | Source or time | amount = 0.45, seed = 12 |
| Text Spacing |  | Source or time | tracking = 12, leading = 1.18 |
| Text Transform |  | Source or time | angle = 25, rise = 8 |
| Timecode |  | Source or time | offset = 0 |

## Other (7)

|Name|Cost warning|Stage|Controls|
|---|---|---|---|
| Channel Remap (RGB) |  | Pixels | first = 2, second = 0, third = 1 |
| Channel Remap (HSV) |  | Pixels | first = 2, second = 0, third = 1 |
| Fill Behind | ! | Pixels | radius = 14, scale = 1.6 |
| Copy Background |  | Pixels | mix = 1 |
| Magnify Background | ! | Pixels | scale = 1.8 |
| Echo Keyframes | ! | Source or time | copies = 5, interval = 3, decay = 0.7 |
| Time Quantization |  | Source or time | step = 4 |

