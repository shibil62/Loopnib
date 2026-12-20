# Your first edit

1. Choose **New** and pick a canvas. Choose **Cinema 2.39:1** for a wide frame or start at 1920 × 1080 for a standard landscape video. A wide canvas changes the output dimensions. Use Shape Mask to draw bars within an existing frame.
2. Press **Ctrl + I** to import. Each item starts at the playhead on its own layer. If you see only the last photo, move the clips apart in time or resize the top one. Drag in the preview to move and drag corners to resize. Alt + click selects overlapping layers.
3. Press **Space** to play. Pause for a sharper preview. Eco reduces playback load. Right click a video to build a 360p proxy. Export uses your original media.
4. Save with **Ctrl + S**. A .mforge file stores edit decisions and references to media. Keep originals where they are or use Collect to copy project media together. Open the file in Loopnib.
5. Export with **Ctrl + E**. Pick MP4 for sharing, MOV for further editing, GIF for a silent loop or WAV for sound alone.

## Timeline and sound

Drag a clip horizontally to move it. Drag its name vertically to change stacking order. Drag either end to trim. To move a distant clip precisely, select it, click the ruler at the new start time and press **Alt + M**.

* Press **M** during playback to mark beats. While paused, M toggles a marker. Right click a marker to name it. Ctrl + Left or Right jumps between beats.
* **Ctrl + K** splits at the playhead. **Alt + [** removes the left part. **Alt + ]** removes the right part. Original media stays intact.
* If an older edit has a blank ending, press **Ctrl + Alt + End** to fit the project to all layers. Hidden clips and audio count. To cut everything at a specific time, including backgrounds, press **Ctrl + Shift + End** and confirm. Ctrl + Z restores later clips and markers.
* Teal tracks are audio. Blue tracks are video. Right click a video and choose **Extract audio to layer** to copy the volume animation and mute the original. If you delete the extracted layer, unmute the video to hear it again.

## Volume keyframes and curves

Select a video with sound or an audio layer. In **Audio**, 100% is original level and 0% is silence. High levels can cause distortion. Start with a quiet listening volume.

To lower music under speech from 5 to 9 seconds, use four keys.

1. At 4 seconds, set **Volume %** to 100 and click its diamond once.
2. At 5 seconds, change the value to 20. A new key appears automatically.
3. At 9 seconds, click the empty diamond to hold 20% until this point.
4. At 10 seconds, set the level back to 100. A filled diamond removes the current key when clicked.
5. Click **Volume curve…** and select the 4 to 5 second segment. The menu shows frame numbers. At 30 fps this is 120 → 150. Choose **S curve** or drag the two white handles, then press OK. Repeat for the return segment.

Linear changes at a constant rate. Hold jumps at the next key. With Bézier easing the horizontal axis is elapsed time and the vertical axis is progress toward the next value. Overshoot can exceed your target. Playback and export constrain volume to 0–400%. Mute overrides the entire curve in the mix.

## Black bars and shape masks

1. Place a **Rectangle** above your footage. Center it and set its width to the canvas width. On a 1920 × 1080 canvas, set the height to **804** for approximately 2.39:1 with 138 pixels of bar at each edge.
2. Select that rectangle and press **Ctrl + F**. Under **Matte / Mask / Key**, double click **Shape Mask**. Click its numbered row to show settings.
3. **Exclude** leaves the inside clear and fills everything outside the rectangle. **Include** colors only the inside. Click Color to change black to any color. Strength controls the fill percentage and Feather softens the boundary.
4. For an animated opening, key the rectangle height at 804, move ahead one second and change it to 1080. Use **Ctrl + G** to ease the movement. Set the mask layer length to cover the intended shot.

The effect follows the layer's transparency. An opaque photo covers the whole canvas, so use a separate shape above it. Closed, filled vector paths also work. For one layer to cut another layer's actual transparency, use the Matte control on the lower layer and place its source directly above.

## Things easy to miss

* A red **!** warns that an effect can slow preview. Try Eco or disable individual effects to isolate a slowdown. Stack order matters. Blur before a mask softens the source outline. Blur afterwards softens the completed fill.
* Press **Ctrl + T** for text. Import a font in the inspector, then search or select Imported only. Install or import the same font on another computer.
* Draw freehand with **Ctrl + Shift + D**. For vector paths use **Ctrl + Shift + V**, click corners and drag for curves. Ctrl + click removes a point. Esc ends drawing.
* Use Projects for recent edits and XML imports. Missing media needs relinking. Save a copy before working with an imported project.
* Click a number before using the wheel to adjust it. Over the timeline, scroll vertically, Shift + wheel pans and Ctrl + wheel zooms.

## Shortcut reference

|Action|Keys|
|---|---|
|Open guide / About and updates|Shift + F1 / F1|
|New / Open / Recent projects|Ctrl + N / Ctrl + O / Ctrl + Shift + O|
|Save / Save as|Ctrl + S / Ctrl + Shift + S|
|Import media / XML|Ctrl + I / Ctrl + Shift + I|
|Play or pause / Start|Space / Home|
|Step a frame|Left / Right|
|Mark / Jump between markers|M / Ctrl + Left or Right|
|Split / Move start to playhead|Ctrl + K / Alt + M|
|Trim left / right|Alt + [ / Alt + ]|
|Fit to layers / End all at playhead|Ctrl + Alt + End / Ctrl + Shift + End|
|Previous / next keyframe|[ / ]|
|Add effect / Edit curve|Ctrl + F / Ctrl + G|
|Copy / Paste effects|Ctrl + Alt + C / Ctrl + Alt + V|
|Duplicate / Rename / Remove layer|Ctrl + D / F2 / Delete|
|Undo / Redo|Ctrl + Z / Ctrl + Y|
|Export|Ctrl + E|
