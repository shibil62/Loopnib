<div align="center">

# Loopnib

**Motion graphics and video editing for low-end Windows PCs**

![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%7C%2011%20x64-2463a5)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Qt 6](https://img.shields.io/badge/Qt%206-PySide6-398467)
![C](https://img.shields.io/badge/C-Windows%20launcher-515159)

[**Download for Windows**](https://github.com/shibil62/Loopnib/releases/latest) · [User guide](docs/handbook.md) · [Shortcuts](docs/handbook.md#shortcut-reference)

![The Orbit title animation open in Loopnib with the layer timeline and text inspector](docs/screenshots/editor.png)

</div>

## Edit on a modest laptop

Loopnib keeps playback light by rendering smaller frames. Pause to see sharper text and check alignment. Export uses the original media at your project resolution.

For an older laptop, start with **Eco** and **CPU**. Right click a video and choose **Build preview proxy** to edit with a smaller 360p copy. Complex effects can still slow playback. A red **!** marks the heavier ones.

## Install

Choose **one** installer from [Releases](https://github.com/shibil62/Loopnib/releases/latest). Both support 64-bit Windows 10 and 11.

| Download | When to use it |
| --- | --- |
| **EXE** | Recommended. Setup downloads the runtime and adds a Start menu shortcut. |
| **MSI** | Install through Windows Installer. Start Loopnib once to download the runtime. |

Allow about 200 MB of downloads and 1 GB of free disk space. The installers are unsigned, so Windows may display a publisher warning. Editing works offline after setup.

## Make your first animation

Open **Orbit** from the welcome screen. Select **Main title**, press **Ctrl + G** and drag the two white handles to change how the text moves between keyframes. Press **Space** to preview.

| Choose a canvas | Adjust the motion |
| :---: | :---: |
| ![Canvas presets including 2.39:1 Cinema](docs/screenshots/canvas.png) | ![Bézier timing curve for the Orbit title](docs/screenshots/curve.png) |

* **Animate** text, shapes, freehand strokes and vector paths. Stack [186 effects](docs/desktop-effects.md), including blur, glow and shape masks.
* **Cut to music** with waveform previews, beat markers and volume curves. Press **M** during playback to mark a beat.
* **Export** MP4, MOV, GIF or WAV with **Ctrl + E**. Save an editable project with **Ctrl + S**.

Open **Guide** or press **Shift + F1** for offline tutorials.

## Updates

Loopnib checks [GitHub Releases](https://github.com/shibil62/Loopnib/releases) at startup at most once a day. When a newer stable version is available, choose **View release** to download it. You decide when to install. Open **F1 → Check for updates** to check manually or turn off daily checks in the same window. Project files stay on your computer.

## Development

The editor uses Python, PySide6, OpenCV, NumPy and FFmpeg. The Windows launcher and setup program use C. See the [build instructions](docs/guide.md#source-build-and-validation) and [test notes](docs/verification.md).

[Report a bug](https://github.com/shibil62/Loopnib/issues) with your Windows version and steps to reproduce it.

Created by [Shibil](https://github.com/shibil62) · [MIT license](LICENSE)
