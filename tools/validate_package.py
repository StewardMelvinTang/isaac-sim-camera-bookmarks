# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Check a source checkout without importing Isaac Sim or installing packages."""

from __future__ import annotations

import ast
from pathlib import Path
import re
import struct
import sys
import tomllib
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "exts" / "steward.isaac.camera_bookmarks"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as stream:
        header = stream.read(24)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and len(header) == 24, f"Invalid PNG: {path}")
    return struct.unpack(">II", header[16:24])


def validate() -> str:
    metadata = tomllib.loads((EXTENSION / "config" / "extension.toml").read_text(encoding="utf-8"))
    package = metadata["package"]
    version = package["version"]
    require(re.fullmatch(r"\d+\.\d+\.\d+", version) is not None, "Expected a major.minor.patch version")
    require(package["license"] == "Apache-2.0", "Missing Apache-2.0 package license")
    for key in ("readme", "changelog", "icon", "preview_image"):
        require((EXTENSION / package[key]).is_file(), f"Missing package asset: {key}")
    for module in metadata["python"]["module"]:
        entry = EXTENSION.joinpath(*module["name"].split(".")) / "__init__.py"
        require(entry.is_file(), f"Missing Python module entry point: {entry}")

    sources = [*EXTENSION.rglob("*.py"), *ROOT.joinpath("tools").glob("*.py")]
    for source in sources:
        text = source.read_text(encoding="utf-8")
        ast.parse(text, filename=str(source), feature_version=(3, 11))
        compile(text, str(source), "exec")

    for path, expected in (
        (EXTENSION / "data" / "icon.png", (256, 256)),
        (EXTENSION / "data" / "preview.png", (1280, 512)),
        (ROOT / "docs" / "assets" / "banner.png", (1600, 640)),
        (ROOT / "docs" / "assets" / "social-preview.png", (1280, 640)),
        (ROOT / "docs" / "assets" / "screenshots" / "camera-bookmarks-panel.png", (472, 520)),
        (ROOT / "docs" / "assets" / "screenshots" / "camera-bookmarks-gallery.png", (573, 656)),
        (ROOT / "docs" / "assets" / "screenshots" / "camera-bookmarks-banner.png", (454, 520)),
    ):
        require(png_dimensions(path) == expected, f"Unexpected image dimensions: {path}")
    social_preview = ROOT / "docs" / "assets" / "social-preview.png"
    require(social_preview.stat().st_size < 1_000_000, "Social preview must be under 1 MB")

    icons = EXTENSION / "data" / "icons"
    require((icons / "LICENSE.txt").is_file(), "Missing third-party icon license")
    for name in ("layout-grid", "list", "import", "upload", "bookmark-plus", "ellipsis"):
        require((icons / f"{name}.svg").is_file(), f"Missing button icon: {name}")
    for svg in [*EXTENSION.joinpath("data").rglob("*.svg"), *ROOT.joinpath("docs", "assets").glob("*.svg")]:
        tree = ET.parse(svg).getroot()
        require(tree.tag.endswith("svg"), f"Invalid SVG: {svg}")
        for image in tree.iter("{http://www.w3.org/2000/svg}image"):
            source = image.get("href", "")
            if source and not urlsplit(source).scheme:
                require((svg.parent / source).is_file(), f"Missing screenshot reference: {source}")

    documents = [*ROOT.glob("*.md"), *ROOT.joinpath("docs").rglob("*.md"), *EXTENSION.joinpath("docs").glob("*.md")]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        links = re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text)
        links += re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', text)
        for link in links:
            target = urlsplit(link.strip("<>"))
            if target.scheme or target.netloc or not target.path:
                continue
            path = document.parent / unquote(target.path)
            require(path.is_file(), f"Broken local link in {document.relative_to(ROOT)}: {link}")

    for filename in ("README.md", "LICENSE", "NOTICE", "CONTRIBUTING.md"):
        require((ROOT / filename).is_file(), f"Missing repository file: {filename}")

    print(f"PASS: Camera Bookmarks {version}; {len(sources)} Python files; metadata, artwork, and local documentation links.")
    print("Interactive viewport behavior must be checked separately in Isaac Sim.")
    return version


if __name__ == "__main__":
    try:
        validate()
    except (ValueError, OSError, KeyError, SyntaxError, ET.ParseError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
