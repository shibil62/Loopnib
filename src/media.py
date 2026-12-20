import hashlib
import os
import subprocess
from collections import OrderedDict
from pathlib import Path

import av
import imageio_ffmpeg
from PySide6.QtGui import QImage, QImageReader

from model import layer

FF = imageio_ffmpeg.get_ffmpeg_exe()
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CACHE = Path.home() / ".motionforge"


def local(path):
    if not Path(path).is_file():
        raise FileNotFoundError("Relink missing file: " + path)
    return str(Path(path).resolve())


def inspect(path, p, start):
    path = local(path)
    if QImageReader(path).canRead() and Path(path).suffix.lower() not in (
        ".gif",
        ".webp",
    ):
        d = layer("Image", p, start)
        reader = QImageReader(path)
        size = reader.size()
        if size.isValid():
            if int(reader.transformation().value) & 4:
                size.transpose()
            d["sourceSize"] = [size.width(), size.height()]
    else:
        with av.open(path) as c:
            video = [
                v
                for v in c.streams.video
                if not v.disposition.attached_pic & v.disposition
            ]
            d = layer("Video" if video else "Audio", p, start)
            if video:
                d["sourceSize"] = [video[0].width, video[0].height]
            d["audio"] = bool(c.streams.audio)
            duration = c.duration / av.time_base if c.duration else None
            if duration:
                d["end"] = start + max(1, round(duration * p["fps"]))
    d.update(path=path, name=Path(path).name)
    return d


def token(path):
    st = os.stat(local(path))
    return hashlib.sha256(f"{path}:{st.st_mtime_ns}:{st.st_size}".encode()).hexdigest()


def proxy(path):
    return CACHE / (token(path) + ".mp4")


def generate_proxy(path):
    out = proxy(path)
    CACHE.mkdir(exist_ok=True)
    temp = out.with_suffix(".tmp.mp4")
    try:
        subprocess.run(
            [
                FF,
                "-v",
                "error",
                "-y",
                "-i",
                local(path),
                "-an",
                "-vf",
                "scale=640:360:force_original_aspect_ratio=decrease:force_divisible_by=2",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-g",
                "12",
                "-threads",
                "2",
                str(temp),
            ],
            check=True,
            creationflags=FLAGS,
        )
        os.replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)


class Stream:
    def __init__(self, path):
        self.c = av.open(path)
        self.v = self.c.streams.video[0]
        self.v.thread_count = 2
        self.origin = self.v.start_time or 0
        self.it = None
        self.prev = self.next = None
        self.t = -1

    def read(self, t, w, h):
        v = self.v
        pts = self.origin + int(t / float(v.time_base) + 0.00001)
        if self.it is None or t < self.t or t - self.t > 1:
            self.c.seek(pts, stream=v)
            self.it = self.c.decode(v)
            self.prev = None
            self.next = next(self.it, None)
        self.t = t
        while self.next is not None and (self.next.pts is None or self.next.pts <= pts):
            self.prev = self.next
            self.next = next(self.it, None)
        frame = self.prev or self.next
        if frame is None:
            raise ValueError("No decodable video frame")
        scale = min(1, w / frame.width, h / frame.height)
        a = frame.to_ndarray(
            format="rgba",
            width=max(1, round(frame.width * scale)),
            height=max(1, round(frame.height * scale)),
        )
        return QImage(
            a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format_RGBA8888
        ).copy()


class Media:
    def __init__(self, budget=64 << 20):
        self.allow_proxy = True
        self.images = OrderedDict()
        self.streams = OrderedDict()
        self.budget = budget

    def read(self, d, t, w, h, preview):
        path = local(d["path"])
        if d["kind"] == "Video":
            if preview and self.allow_proxy and proxy(path).exists():
                path = str(proxy(path))
            key = (path, os.stat(path).st_mtime_ns)
            if key not in self.streams:
                if len(self.streams) >= 4:
                    self.streams.popitem(last=False)[1].c.close()
                self.streams[key] = Stream(path)
            self.streams.move_to_end(key)
            return self.streams[key].read(t, w, h)
        key = path, os.stat(path).st_mtime_ns, w, h
        if key in self.images:
            self.images.move_to_end(key)
            return self.images[key]
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and (size.width() > w or size.height() > h):
            from PySide6.QtCore import Qt

            reader.setScaledSize(size.scaled(w, h, Qt.KeepAspectRatio))
        img = reader.read()
        if img.isNull():
            raise ValueError(reader.errorString())
        self.images[key] = img
        self.trim()
        return img

    def trim(self):
        size = sum(i.sizeInBytes() for i in self.images.values())
        while size > self.budget:
            size -= self.images.popitem(last=False)[1].sizeInBytes()

    def close(self):
        for stream in self.streams.values():
            stream.c.close()
        self.streams.clear()
        self.images.clear()


def collect(p, dest):
    """Create a portable project in a fresh directory. Never modify the current edit."""
    import copy
    import shutil
    import tempfile

    from model import save

    dest = Path(dest)
    if dest.exists():
        raise FileExistsError("Choose a new collection name")
    out = copy.deepcopy(p)
    seen = {}
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "bundle"
        (folder / "Media").mkdir(parents=True)
        for d in out["layers"]:
            if not d["path"]:
                continue
            path = local(d["path"])
            if path not in seen:
                name = "Media/" + str(len(seen) + 1) + "-" + Path(path).name
                shutil.copy2(path, folder / name)
                seen[path] = name
            d["path"] = seen[path]
        save(out, folder / "Project.mforge")
        folder.rename(dest)
