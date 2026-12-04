# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Build an installable source ZIP containing a root folder and its exts folder."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from validate_package import ROOT, validate


def build() -> Path:
    version = validate()
    distribution = ROOT / "dist"
    distribution.mkdir(exist_ok=True)
    destination = distribution / f"camera-bookmarks-{version}.zip"
    archive_root = f"camera-bookmarks-{version}"
    files = [ROOT / name for name in ("README.md", "LICENSE", "NOTICE", "CONTRIBUTING.md")]
    for folder in ("exts", "docs", "tools", "tests"):
        files.extend(
            path for path in ROOT.joinpath(folder).rglob("*")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
        )
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(set(files)):
            archive.write(path, f"{archive_root}/{path.relative_to(ROOT).as_posix()}")
    with ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Archive integrity check failed")
    print(f"Built {destination.name}: {destination.stat().st_size:,} bytes")
    return destination


if __name__ == "__main__":
    build()
