"""Build a small online installer with embedded application files."""

import os
import subprocess
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
here = root / "installer"
archive = here / "app.zip"
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
    for name in (
        "Loopnib.exe",
        "Loopnib.cmd",
        "build.cmd",
        "windows.lock",
        "requirements.txt",
        "README.md",
        "LICENSE",
    ):
        out.write(root / name, name)
    for name in ("src", "resources", "examples", "docs"):
        for f in sorted((root / name).rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                out.write(f, f.relative_to(root))
try:
    subprocess.run(
        [
            os.getenv("ZIG", "zig"),
            "build-exe",
            "-target",
            "x86_64-windows-gnu",
            "-O",
            "ReleaseSmall",
            "-lc",
            "-luser32",
            "-lshell32",
            "-lcomctl32",
            "-luuid",
            "--subsystem",
            "windows",
            "setup.c",
            "setup.rc",
            "-femit-bin=../LoopnibSetup.exe",
        ],
        cwd=here,
        check=True,
    )
finally:
    archive.unlink(missing_ok=True)
