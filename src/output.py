"""Stream final frames and mix audio in a single FFmpeg process."""

import os
import subprocess
import tempfile
from pathlib import Path

from gain import gain_filter
from media import FF, FLAGS, local
from render import Renderer


def audio_args(p, start=0):
    args, filters, inputs = [], [], []
    fps = p["fps"]
    for d in p["layers"]:
        if not (
            d["visible"]
            and not d.get("muted")
            and d["audio"]
            and (d["volume"] or d["keys"].get("volume"))
            and d["end"] > start
        ):
            continue
        i = len(inputs)
        pos = max(start, d["start"])
        args += [
            "-ss",
            str((d["offset"] + pos - d["start"]) / fps),
            "-t",
            str((d["end"] - pos) / fps),
            "-i",
            local(d["path"]),
        ]
        delay = round((pos - start) * 48000 / fps)
        filters.append(
            f"[{i}:a:0]aresample=48000,asetpts=PTS-STARTPTS,{gain_filter(d, fps, d['offset'] + pos - d['start'])},adelay={delay}S:all=1[a{i}]"
        )
        inputs.append(f"[a{i}]")
    if inputs:
        filters.append(
            "".join(inputs) + f"amix=inputs={len(inputs)}:normalize=0,apad[mix]"
        )
    return args, filters


def filter_script(folder, graph):
    # Avoid the Windows command line length limit on long automation curves.
    path = Path(folder) / "audio.txt"
    path.write_text(graph, encoding="utf8")
    return str(path)


def play_audio(p, start, stop):
    args, filters = audio_args(p, start)
    if not filters:
        return
    import sounddevice as sd

    with (
        tempfile.TemporaryDirectory() as folder,
        sd.RawOutputStream(samplerate=48000, channels=2, dtype="int16") as stream,
    ):
        proc = subprocess.Popen(
            [
                FF,
                "-v",
                "error",
                *args,
                "-filter_complex_script",
                filter_script(folder, ";".join(filters)),
                "-map",
                "[mix]",
                "-t",
                str((p["frames"] - start) / p["fps"]),
                "-ac",
                "2",
                "-ar",
                "48000",
                "-f",
                "s16le",
                "-",
            ],
            stdout=subprocess.PIPE,
            creationflags=FLAGS,
        )
        try:
            while not stop.is_set():
                data = proc.stdout.read(4096)
                if not data:
                    break
                stream.write(data)
        finally:
            proc.kill()
            proc.wait()
            proc.stdout.close()


def export(p, path, crf=18, progress=lambda x: None, cancel=lambda: False):
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in [".mp4", ".mov", ".gif", ".wav"]:
        raise ValueError("Use .mp4, .mov, .gif or .wav")
    if any(
        d["path"] and Path(d["path"]).resolve() == path.resolve() for d in p["layers"]
    ):
        raise ValueError("Choose a new output path")
    args, filters = audio_args(p) if ext != ".gif" else ([], [])
    if ext == ".wav" and not filters:
        raise ValueError("No audible tracks")
    cmd = [FF, "-y", "-v", "error", *args]
    if ext != ".wav":
        cmd += [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{p['w']}x{p['h']}",
            "-r",
            str(p["fps"]),
            "-i",
            "pipe:0",
        ]
    if filters:
        cmd += [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[mix]",
            "-c:a",
            "pcm_s16le" if ext == ".wav" else "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
        ]
    if ext != ".wav":
        cmd += ["-map", str(args.count("-i")) + ":v"]
        if ext == ".gif":
            cmd += ["-loop", "0"]
        elif ext == ".mov":
            cmd += ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]
        else:
            cmd += [
                "-vf",
                "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
            ]
    renderer = Renderer()
    with (
        tempfile.TemporaryDirectory(dir=path.parent) as folder,
        tempfile.TemporaryFile() as err,
    ):
        if filters:
            index = cmd.index("-filter_complex")
            cmd[index : index + 2] = [
                "-filter_complex_script",
                filter_script(folder, ";".join(filters)),
            ]
        out = Path(folder) / ("render" + ext)
        cmd += ["-threads", "2", "-t", str(p["frames"] / p["fps"]), str(out)]
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stderr=err, creationflags=FLAGS
        )
        try:
            if ext != ".wav":
                for f in range(p["frames"]):
                    if cancel():
                        raise InterruptedError("Export cancelled")
                    proc.stdin.write(renderer.frame(p, f))
                    progress(int(100 * (f + 1) / p["frames"]))
            proc.stdin.close()
            if proc.wait():
                raise BrokenPipeError()
            if cancel():
                raise InterruptedError("Export cancelled")
            os.replace(out, path)
        except BrokenPipeError:
            proc.wait()
            err.seek(0)
            raise RuntimeError(
                err.read().decode(errors="replace")[-900:] or "Encoder failed"
            )
        finally:
            renderer.media.close()
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            if not proc.stdin.closed:
                try:
                    proc.stdin.close()
                except BrokenPipeError:
                    pass


def extract_file(p, clip, path):
    with tempfile.TemporaryDirectory() as folder:
        _extract(p, clip, path, folder)


def _extract(p, clip, path, folder):
    """Write just the selected source range, independent of the project mix."""
    out = Path(path)
    if out.suffix.lower() not in (".wav", ".mp3"):
        raise ValueError("Choose WAV or MP3")
    if any(
        d["path"] and Path(d["path"]).resolve() == out.resolve() for d in p["layers"]
    ):
        raise ValueError("Choose a destination different from the source media.")
    codec = (
        ["-c:a", "libmp3lame", "-q:a", "2"]
        if out.suffix.lower() == ".mp3"
        else ["-c:a", "pcm_s16le"]
    )
    with tempfile.NamedTemporaryFile(
        dir=out.parent, suffix=out.suffix, delete=False
    ) as f:
        temp = Path(f.name)
    try:
        result = subprocess.run(
            [
                FF,
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-ss",
                str(clip["offset"] / p["fps"]),
                "-i",
                local(clip["path"]),
                "-t",
                str((clip["end"] - clip["start"]) / p["fps"]),
                "-map",
                "0:a:0",
                "-vn",
                "-filter_script:a",
                filter_script(
                    folder,
                    "asetpts=PTS-STARTPTS,"
                    + gain_filter(clip, p["fps"], clip["offset"]),
                ),
                *codec,
                str(temp),
            ],
            capture_output=True,
            creationflags=FLAGS,
        )
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace")[-800:])
        os.replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)
