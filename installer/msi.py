"""Generate a per-user x64 MSI from the same inputs as the online EXE."""

import subprocess
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
NAME = "Loopnib " + VERSION
UPGRADE = "F056EE33-731D-4417-A8E2-E1FDD94CD370"


def guid(name):
    return str(uuid.uuid5(uuid.UUID(UPGRADE), name)).upper()


def add(parent, tag, **attrs):
    return ET.SubElement(parent, tag, attrs)


def build():
    wix = ET.Element("Wix", xmlns="http://schemas.microsoft.com/wix/2006/wi")
    product = add(
        wix,
        "Product",
        Id=guid(VERSION),
        Name=NAME,
        Version=VERSION,
        Manufacturer="Shibil",
        Language="1033",
        UpgradeCode=UPGRADE,
    )
    add(
        product,
        "Package",
        InstallerVersion="500",
        Compressed="yes",
        InstallScope="perUser",
        Description="Loopnib motion editor",
    )
    add(product, "Media", Id="1", Cabinet="loopnib.cab", EmbedCab="yes")
    add(product, "Icon", Id="Loopnib.ico", SourceFile="launcher/Loopnib.ico")
    add(product, "Property", Id="ARPPRODUCTICON", Value="Loopnib.ico")
    root = add(product, "Directory", Id="TARGETDIR", Name="SourceDir")
    local = add(root, "Directory", Id="LocalAppDataFolder")
    programs = add(local, "Directory", Id="Programs", Name="Programs")
    home = add(programs, "Directory", Id="INSTALLDIR", Name="Loopnib-MSI-" + VERSION)
    menu = add(root, "Directory", Id="ProgramMenuFolder")
    feature = add(product, "Feature", Id="Editor", Title=NAME, Level="1")
    dirs = {Path("."): home}
    paths = [
        Path(n)
        for n in (
            "Loopnib.exe",
            "build.cmd",
            "Loopnib.cmd",
            "windows.lock",
            "requirements.txt",
            "LICENSE",
            "README.md",
        )
    ]
    for folder in ("src", "examples", "resources", "docs"):
        paths.extend(
            sorted(
                f.relative_to(ROOT)
                for f in (ROOT / folder).rglob("*")
                if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"
            )
        )
    for i, path in enumerate(paths):
        parent = Path(".")
        for part in path.parts[:-1]:
            child = parent / part
            if child not in dirs:
                dirs[child] = add(
                    dirs[parent], "Directory", Id="Dir" + str(len(dirs)), Name=part
                )
            parent = child
        cid = "Component" + str(i)
        component = add(
            dirs[parent],
            "Component",
            Id=cid,
            Guid=guid(VERSION + "/" + path.as_posix()),
            Win64="yes",
        )
        add(
            component,
            "File",
            Id="File" + str(i),
            Source=path.as_posix(),
            Name=path.name,
        )
        add(
            component,
            "RegistryValue",
            Root="HKCU",
            Key="Software\\Loopnib\\" + VERSION,
            Name=cid,
            Type="integer",
            Value="1",
            KeyPath="yes",
        )
        add(feature, "ComponentRef", Id=cid)
    shortcuts = add(
        menu, "Component", Id="StartShortcut", Guid=guid(VERSION + "/menu"), Win64="yes"
    )
    add(
        shortcuts,
        "Shortcut",
        Id="Launch",
        Name=NAME + " (MSI)",
        Target="[INSTALLDIR]Loopnib.exe",
        WorkingDirectory="INSTALLDIR",
        Icon="Loopnib.ico",
    )
    add(
        shortcuts,
        "RegistryValue",
        Root="HKCU",
        Key="Software\\Loopnib\\" + VERSION,
        Name="Shortcut",
        Type="integer",
        Value="1",
        KeyPath="yes",
    )
    add(feature, "ComponentRef", Id="StartShortcut")
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        source = Path(folder) / "editor.wxs"
        ET.ElementTree(wix).write(source, encoding="utf-8", xml_declaration=True)
        subprocess.run(
            ["wixl", "-a", "x64", "-o", "LoopnibSetup.msi", str(source)],
            cwd=ROOT,
            check=True,
        )


if __name__ == "__main__":
    build()
