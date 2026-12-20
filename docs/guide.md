# Loopnib editing and build guide

## Automatic detail on pause

Keep Eco, Adaptive or a fixed preview percentage selected. Press Space to pause. After a short delay the editor renders the same frame again so text and edges are easier to inspect. Drag the ruler or edit a layer and the preview sharpens once you stop moving. Press Space again to resume at the playback quality you selected. Hover over the render timing to check for “Paused detail”.

The extra render uses original video media with preview motion sampling. For 16:9 projects the automatic boost targets up to 720p in Eco or 1080p in other modes depending on the preview area. It never reduces an already higher preview setting or exceeds project size. Large stacks can take longer to settle. The previous preview stays visible while the detail render runs. Export settings are unchanged.

## Timeline and media

* **Projects** lists up to 32 recently opened or saved projects on this computer. Search by name or folder. Browse for older .mforge files once to add them. Switching prompts you to save unsaved work. Settings edits your current composition.
* **Timeline** scrolls three rows per standard wheel notch. Shift scrolls horizontally, Ctrl zooms. Select a clip, click the ruler at the destination and press Alt + M to move its start there. This preserves length, trim and local animation. For a first frame placement use the First frame button and Alt + M.
* **Trim** affects only the selected layer. The buttons flanking Split discard the part before the playhead or the part from the playhead onward. The source stays intact. The right boundary is exclusive. Other clips stay in place. Undo with Ctrl + Z.
* **Audio** tracks are teal and videos are blue. Waveforms appear after background decoding. Select a clip and use Audio in the inspector to mute or change volume from 0 to 400 percent. Right-click a video with sound and choose Extract audio to layer to create an independent audio track referencing the same file. The original video is muted. Unmute it if you remove the new layer. Save clip audio as WAV or MP3 writes the selected source range with the clip volume, even when muted in the composition.
* **Inspector** scrolling passes over controls until you click a field. Click another control to stop wheel adjustments. Adding an effect brings its name into view. Click the row to adjust its controls. Hover over the red ! for a processing cost warning. Search fonts and use Imported only to narrow the font list.
* **Preview** offers Eco for slower PCs. It limits preview resolution and assigns 12 MiB each to decoded stills and rendered frames. Adaptive adjusts with playback speed and budgets 32 MiB per cache. Fixed 100% mode uses 64 MiB per cache. These budgets exclude the media decoders, working surfaces, history and application itself. Final output always uses the project resolution.

Save a copy before using new features. Opening a muted project with an older build may play the original and extracted sound together.

## Layers and animation

* Select a visual layer and press **Ctrl + F**. Search by name or choose a category. Double-click a name to add it. The red exclamation mark warns of heavier processing. Text and path tools appear on compatible layers. See docs/desktop-effects.md for the list.
* To try a curve, open **Projects → Import XML** and select **examples/Arrival.xml**. Open as a new project. Select Orbit on the timeline, press **Ctrl + G** and choose the x segment. Drag both white circles and press OK. Scrub the first two seconds. The graph controls progress between keys. The dotted line marks the current time. With no segment selected, the graph sets defaults for future keys.
* **Ctrl + Shift + D** creates a freehand layer. **Ctrl + Shift + V** creates a vector path. Click for a corner, drag when adding a node to bend the line, drag existing nodes or their tangent handles, and Ctrl + click a point to remove it. Close and fill paths in the inspector. Esc ends drawing. Use Edit drawing to continue.
* **Ctrl + T** adds text. Use Import font in its inspector. Qt loads supported local font files, including compatible TTF, OTF and collections. Other formats depend on the platform. The editor saves a local copy for reuse. Projects store the family name. Import the same font on another PC to match the design.
* Right-click a layer on the stage or timeline for clip commands. The timeline works for hidden layers too. Video layers include a proxy command. Press **F1** for About.

## Running from the extracted source

1. Extract the source into a writable folder, keeping the directory structure intact.
2. Run Loopnib.cmd to start the editor. The first launch downloads the private Python runtime and pinned packages. If you build Loopnib.exe, use that launcher for desktop integration.
3. In a build with the EXE, use **Set up desktop and project files** to register the launcher for the current account. Windows may ask you to select Loopnib.exe in Open With.
4. Click **Open Orbit example**. Orbit.mforge is an editable timeline, like a document. It is not the program or a finished video. You can also open a project with Open, drop it on the editor, or drop it on Loopnib.exe. Press Space to preview. Save a copy and export an MP4 to share a finished video.

The Windows binary was cross-compiled on Linux. Windows shell registration, first start, physical GPU and audio hardware remain unverified.

### Try two photos and a video

1. Import all three. They start together at the playhead. The uppermost layer can cover the other two.
2. In the preview, click the video, pull a square corner toward its center to shrink it and drag the middle to move it. The circular handle rotates. Drag a revealed photo into place. A double-click with the second press held can also start a drag.
3. When clips overlap, Alt + click cycles through them. Or click the layer name in the timeline, then drag inside its outline. The selected track remains the target inside its bounds. Click empty space to clear selection. Shift constrains movement to one axis or rotation to 15 degree steps. Ctrl suppresses center snapping. Reset placement restores centered position, scale and rotation at the playhead.
4. To change time instead of position, drag the clip bar left or right. Moving a full-length photo right extends the composition. Drag the ends to trim. Drag the name vertically to change layer order. The eye toggles visibility. The timeline toolbar includes minus, fit and plus controls.
5. The three inspector icons jump to Transform, Transitions and Effects. Hover over a tool to see its label. Greyed controls require a selection or another valid editing state.

If startup fails, run build.cmd in a Command Prompt in this directory to see the error. Check Windows x64, network access to NuGet and PyPI and the Visual C++ x64 runtime. After setup, run .runtime\tools\python.exe src\main.py for console diagnostics. test.cmd runs the automated checks. Each launch after setup uses the private runtime. Removing .runtime removes downloaded packages. Your projects and the separate recovery directory are unaffected.

## Editing

* **Composition** — New sets resolution, integer fps, frame count and background. Settings changes these for the current edit. A frame-rate change preserves frame numbers, so media timing changes. Pick fps first.
* **Add media** — Import or drag local files in. Clips start at the cursor. Longer clips extend the timeline. A layer is one clip. Stack order in the list matches the stage. Click the dot to hide or mute. Move a clip by dragging the middle. Drag edges to trim. Drag the ruler to scrub. Ctrl + wheel zooms the time axis. Select a row and use the arrows next to Copy to reorder.
* **Stage** — Drag a visual directly to reposition it. Select Drawing and + Layer, then left-drag strokes then press Esc and drag to move the drawing. The second color controls stroke and gradient end. The mask choices clip the source before effects. For a track matte, place a visual directly above the target and select the target's matte mode. That upper track is consumed as a mask. Detach before splitting or rearranging the pair.
* **Animate** — Choose Linear, Smooth, Hold, Ease in/out, Bounce, Elastic or Bezier. Curve opens a live graph. Choose Bezier and drag the handles. Click a hollow diamond to set a key, move to another frame and change the property. Its keyed value now updates automatically. Right-click a diamond to edit easing between keys on that property. Clicking a filled diamond removes that key. Transform x and y are pixel offsets from center. Scale and opacity are percentages.
* **Effects** — Scroll down the inspector. Apply a transition to either end, or add an effect and animate its controls. Move, bypass or remove individual filters. Save stack writes a reusable .mfx file. Load stack appends it. Its keys keep their original source-frame positions.
* **Preview** — Start with Eco and CPU on the i5-4210U. For heavier edits try 12% and Build 360p proxy on video clips. The proxy is preview-only. OpenGL accelerates blending if a compatible context opens. Hover over the status beside the timecode to inspect the renderer and frame time. Compare it with CPU on the same project. Preview limits shutter sampling to three, while export supports up to 32.
* **Save and move** — .mforge is versioned JSON. Standard saves link to originals using absolute paths. Use Collect to create a fresh portable folder with a relative-path project and deduplicated copies. Choose a name that does not already exist. Relink source repairs a missing path. Save fonts separately when moving machines. A second launch forwards its project request to the running editor through a per-user file inbox. Recovery uses one file in %USERPROFILE%\.motionforge after a 1.5 second pause in edits. The same folder stores proxy MP4 files, which can be removed with the editor closed.
* **Output** — Choose an extension in Export. MP4 uses H.264 with adjustable CRF and AAC when audible sources exist. MOV uses ProRes 422 HQ, GIF loops without sound, WAV mixes 48 kHz stereo PCM, PNG saves the current frame. The encoder pads odd MP4 dimensions up to even. Final rendering uses composition size and original media. Use Cancel while encoding video to discard the unfinished output.

|Shortcut|Action|
|---|---|
|M|Add a marker during playback or toggle it while paused|
|Ctrl + Left / Right|Previous / next marker|
|Ctrl + Shift + O|Recent projects|
|Alt + [ / Alt + ]|Trim left / right|
|Alt + M|Move selected clip start to playhead|
|Ctrl + N / O / I|New / open / import|
|Ctrl + S / Ctrl + Shift + S|Save / save as|
|Ctrl + Z / Y|Undo / redo|
|Ctrl + D / K|Duplicate / split selected clip|
|Delete|Remove selected clip|
|Space / Home|Toggle playback / seek to beginning|
|Left / Right|Step a frame while paused|
|[ / ]|Previous / next key on selected layer|
|Ctrl + E|Export|
|Ctrl + F / Ctrl + G|Effect browser / curve editor|
|Ctrl + Alt + C / V|Copy / append compatible effects|
|Ctrl + Shift + I|Import XML scene or preset|
|Ctrl + T|Add text|
|Ctrl + Shift + D / V|Add freehand / vector|
|Esc|Finish drawing|
|F2 / F1|Rename / About|

## Source build and validation

Use 64-bit CPython 3.12 in a fresh virtual environment. Windows users can use the included setup scripts. From a shell with the environment activated, run the following commands from the project root.

    python -m pip install --only-binary=:all: -r requirements.txt
    python -m pip check
    python -m compileall -q src tests tools
    python -m unittest discover -s tests -v
    python tools/stress.py
    python src/main.py

On headless Linux set QT_QPA_PLATFORM=offscreen for stress tests. A normal desktop launch needs a display. tools/example.py recreates the editable example.

## Code map

|File|Responsibility|
|---|---|
|src/canvas.py, markers.py|Canvas presets and beat marker editing|
|installer/|Windows setup code and payload builder|
|src/model.py|Project validation, atomic JSON saves, animation, trims and transitions|
|launcher/main.c, app.rc, icon_build.py|Windows executable, version resource and icon generator|
|src/desktop.py, icons.py|Windows project registration, single-instance handoff and local vector icons|
|src/main.py|Desktop lifecycle, worker queues, playback and commands|
|src/widgets.py, inspector.py, curves.py|Stage, timeline, parameter panels and curve editor|
|src/render.py, blend.py|Source drawing, motion samples, compositing and GPU fallback|
|src/effects.py, filters.py, browser.py|Effect registry, filters and category search|
|src/actions.py, art.py, curves.py|Layer menus, fonts, path geometry and easing|
|src/xml_import.py|XML conversion, warnings and timing adjustments|
|src/preview.py, waveforms.py|Preview scaling, frame reuse and background audio peaks|
|src/workspace.py|Recent projects, deliberate wheel controls and font filtering|
|src/media.py, output.py|Media streams, still cache, proxies, collection, audio and export|
|tests/test_studio.py, tests/test_desktop.py|Headless integration and engine checks|

To add a numeric effect, decorate an RGBA function in src/effects.py with register and provide default, minimum and maximum for each parameter. Use the supplied preview scale for pixel distances. Return a same-size uint8 premultiplied RGBA array. Keep serialized names stable and add a reference-frame test. Existing inspector and animation controls read that registry.

The runtime dependencies are downloaded separately under their respective licenses. Review Qt/PySide, FFmpeg build and codec licensing before redistributing binaries. This repository includes original source, example data. The private runtime is downloaded during setup.


### Optional launcher rebuild

The full package contains the launcher. In a source checkout, use Loopnib.cmd or build the launcher. To reproduce it from source, activate the Python environment above and use Zig 0.13.0. Run these commands from the project directory.

    python launcher/icon_build.py
    cd launcher
    zig build-exe -target x86_64-windows-gnu -O ReleaseSmall -lc -luser32 -lshell32 --subsystem windows main.c app.rc -femit-bin=../Loopnib.exe

The private runtime hosts the Qt editor. The C program only initializes setup and starts the editor. After the first install the launcher does not need an internet connection for normal local editing.

    cd ..
    python installer/package.py

Set ZIG to a full executable path if Zig is outside PATH. The generated setup embeds the launcher, application, examples, tests and documentation. It downloads runtime dependencies when launched on Windows.

### MSI build

Build the launcher first. Install wixl from msitools (tested with 0.106 on Linux). Run **python installer/msi.py** from the project root to generate LoopnibSetup.msi. Both installers ship the editor and the pinned dependency list. The MSI stores files in the local Programs folder under Loopnib-MSI-1.0.0. First run builds the runtime in that directory. The MSI and EXE have separate installation locations and Start menu entries. Use only one installer. The MSI does not remove downloaded runtime files automatically.
