"""What did the user point at: a folder, one file, a finished program, or a web address?"""
from __future__ import annotations

import fnmatch
import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from i18n import tr

MAX_FILES = 20000
# Generated or downloaded folders: testing them would report other people's code.
ALWAYS_SKIP = {"node_modules", "venv", "env", "bin", "obj", "dist", "build", "out", "__pycache__", "ephemeral", "pods"}
# Folders starting with a dot are tool caches, except these, which people write themselves.
WRITTEN_BY_HAND = {".github", ".vscode", ".well-known"}
# Skipped only next to the file that proves they are generated.
SKIP_BESIDE = {"library": "ProjectSettings", "temp": "ProjectSettings", "logs": "ProjectSettings",
               "target": "pom.xml", "vendor": "composer.json"}
WINDOW_SUBSYSTEM = 2


class BadTarget(Exception):
    """The path cannot be tested; the message is shown to the user."""


@dataclass(frozen=True)
class Target:
    """`path` is what the user chose, `root` the folder it lives in, `files` everything worth reading."""

    path: Path | None
    root: Path
    url: str
    files: tuple[Path, ...]
    skipped: tuple[str, ...] = ()
    cut: bool = False

    @property
    def name(self) -> str:
        return self.path.stem if self.path else urlsplit(self.url).netloc.replace(":", "-")

    @property
    def is_folder(self) -> bool:
        return self.path is not None and self.path.is_dir()

    def having(self, *suffixes: str) -> list[Path]:
        return [f for f in self.files if f.suffix.lower() in suffixes]

    def nearest(self, *patterns: str) -> Path | None:
        """The matching file closest to the chosen folder."""
        matches = [f for f in self.files if any(fnmatch.fnmatch(f.name.lower(), p) for p in patterns)]
        return min(matches, key=lambda f: (len(f.parts), str(f)), default=None)


def open_target(text: str) -> Target:
    """Turn what the user typed into a Target, or raise BadTarget with a clear message."""
    text = text.strip().strip('"')
    if not text:
        raise BadTarget(tr("اكتب أو اختار مسار البرنامج الأول.", "Type or choose the program path first."))
    if text.lower().startswith(("http://", "https://")):
        if not urlsplit(text).hostname:
            raise BadTarget(tr("الرابط ناقص.", "The address is incomplete."))
        return Target(None, Path.cwd(), text.rstrip("/"), ())
    path = Path(text)
    if not path.exists():
        raise BadTarget(tr(f"المسار مش موجود: {text}", f"The path does not exist: {text}"))
    path = path.resolve()
    if path.is_file():
        return Target(path, path.parent, "", (path,))
    if path == Path(path.anchor):
        raise BadTarget(tr("اختار فولدر البرنامج نفسه، مش الدرايف كله.", "Choose the program's own folder, not the "
            "whole drive."))
    files, skipped, cut = list_files(path)
    if not files:
        raise BadTarget(tr("الفولدر فاضي، أو كل اللي فيه ملفات متولدة.", "The folder is empty, or everything in it "
            "is generated files."))
    return Target(path, path, "", tuple(files), tuple(sorted(skipped)), cut)


def list_files(root: Path) -> tuple[list[Path], set[str], bool]:
    """Every file worth testing, the names of the folders left out, and whether the list was cut short."""
    files: list[Path] = []
    skipped: set[str] = set()
    for folder, inner, names in os.walk(root):
        left_out = {n for n in inner if is_generated(n, Path(folder))}
        skipped |= left_out
        inner[:] = sorted(set(inner) - left_out)
        files += [Path(folder, n) for n in sorted(names)]
        if len(files) > MAX_FILES:
            return files[:MAX_FILES], skipped, True
    return files, skipped, False


def is_generated(name: str, folder: Path) -> bool:
    low = name.lower()
    if low.startswith("."):
        return low not in WRITTEN_BY_HAND
    if low in ALWAYS_SKIP or (low in SKIP_BESIDE and (folder / SKIP_BESIDE[low]).exists()):
        return True
    # A link leads outside the chosen folder, or back into it for ever.
    return (folder / name).is_junction() or (folder / name).is_symlink()


def is_local(url: str) -> bool:
    """True only for this computer. Attack and load tests are refused for every other address."""
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def opens_window(program: Path) -> bool:
    """Read the Windows program header: does it open a window, or run in a console?"""
    with program.open("rb") as file:
        head = file.read(4096)
    start = int.from_bytes(head[0x3C:0x40], "little")
    if head[:2] != b"MZ" or head[start:start + 4] != b"PE\0\0":
        return False
    return int.from_bytes(head[start + 0x5C:start + 0x5E], "little") == WINDOW_SUBSYSTEM
