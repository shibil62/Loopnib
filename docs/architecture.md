# Desktop design

Choose Qt Widgets via Python 3.12 for a native desktop window and compiled Qt rasterization, FFmpeg/PyAV for codecs and OpenCV/NumPy for image kernels. Python coordinates operations on whole surfaces. Avoid per-pixel Python loops. This trades interpreter and wheel footprint for portable validation on the available Linux host. A C++ renderer behind the same frame interface is the next option if profiling shows dispatch costs. WPF and Direct3D would require a Windows build and test host. A browser shell would add another runtime.

* Time uses integer frames and half-open clips. Animation time is source-relative including trim offsets. Key values and outgoing curves serialize as JSON. Timeline drawing should scale with visible rows. History stores edit snapshots without media bytes. Replace project files atomically and keep recovery separate.
* Render bottom to top into opaque sRGB output. Rasterize RGBA sources with premultiplied alpha. Keep filter controls in project units and scale spatial kernels for preview. Use an ordered effect registry with numeric parameters. GPU blending uses an optional worker-owned OpenGL context with CPU fallback. Texture transfers may dominate on hybrid graphics, so keep CPU selectable.
* Decode by timestamp and reuse nearby frames. Limit open streams and image cache, generate smaller preview surfaces, coalesce requests and skip late frames. A 1920 × 1080 byte RGBA buffer costs about 7.9 MiB. Never retain a full uncompressed timeline. Temporary float surfaces and decoder memory are additional costs.
* Use FFmpeg for sample rate conversion, trimming, delays, overlapping mixes and encoding. Stream video through a bounded pipe. Final output uses original sources and requested dimensions regardless of adaptive preview. Use a temporary sibling and publish only after successful completion.
* Isolate UI, preview and export ownership. Workers consume immutable snapshots. Avoid resident services and background indexing. Validate CPU parity before extending GPU work to more filters.

## Launch and desktop integration

Loopnib.exe starts the private Python runtime with the extracted directory as its working directory. The startup command used for installation is fixed. A selected project path is passed to the child process separately from setup. The desktop settings action uses current-user classes and a shortcut. A Qt file lock identifies the running editor. Additional launches deposit a project path atomically in the watched inbox. This design requires no resident service. Project files keep the original schema.
