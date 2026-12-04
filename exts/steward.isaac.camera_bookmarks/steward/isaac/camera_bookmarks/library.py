# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Versioned bookmark data and camera interpolation, independent of Kit."""

from __future__ import annotations

import base64
import copy
import json
import math
import ntpath
import re
import struct
import uuid
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMA_VERSION = 2
MAX_BOOKMARKS = 100
MAX_NAME_LENGTH = 80
MAX_TRANSFER_BYTES = 32 * 1024 * 1024
MAX_THUMBNAIL_BYTES = 256 * 1024
FORMAT = "isaac-camera-bookmarks"
_TOKEN = re.compile(r"^[a-f0-9]{32}$")
_THUMBNAIL = re.compile(r"^[a-f0-9]{32}\.png$")


def new_id() -> str:
    return uuid.uuid4().hex


def scene_key(identifier: str) -> str:
    """Keep server URLs intact; normalize local Windows aliases consistently."""
    if identifier.startswith("anon:") or not identifier:
        return identifier
    if identifier.lower().startswith("file:"):
        parsed = urlsplit(identifier)
        identifier = unquote(parsed.path)
        if parsed.netloc:
            identifier = "//" + parsed.netloc + identifier
        elif re.match(r"^/[a-zA-Z]:", identifier):
            identifier = identifier[1:]
    if re.match(r"^[a-zA-Z]:[/\\]", identifier) or identifier.startswith(("\\\\", "//")):
        return ntpath.normpath(identifier).replace("\\", "/").casefold()
    return identifier


def scene_open_target(identifier: str) -> str | None:
    """Accept saved USD files/scene URLs, never an anonymous or executable URI."""
    if not identifier or identifier.startswith("anon:") or any(ord(c) < 32 for c in identifier):
        return None
    target = scene_key(identifier)
    windows_path = bool(re.match(r"^[a-zA-Z]:[/\\]", target))
    try:
        parsed = urlsplit(target)
    except ValueError:
        return None
    if windows_path or target.startswith(("/", "\\\\")):
        path = target
    elif parsed.scheme.lower() in ("https", "http", "omniverse") and parsed.netloc:
        path = unquote(parsed.path)
    else:
        return None
    return target if path.lower().endswith((".usd", ".usda", ".usdc", ".usdz")) else None


def vector(value, length=3):
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ValueError("Invalid camera vector.")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in value):
        raise ValueError("Camera coordinates must be numbers.")
    result = [float(v) for v in value]
    if not all(math.isfinite(v) and abs(v) <= 1e15 for v in result):
        raise ValueError("Camera coordinates must be finite.")
    return result


def quaternion(value):
    q = vector(value, 4)
    norm = math.sqrt(sum(v * v for v in q))
    if norm < 1e-10:
        raise ValueError("Invalid camera orientation.")
    return [v / norm for v in q]


def validate_bookmark(value):
    if not isinstance(value, dict):
        raise ValueError("Invalid bookmark.")
    name = value.get("name")
    camera = value.get("camera_path")
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME_LENGTH:
        raise ValueError("Bookmark names must contain 1–80 characters.")
    if not isinstance(camera, str) or not camera.startswith("/") or len(camera) > 4096:
        raise ValueError("Invalid camera path.")
    eye, target = vector(value.get("eye")), vector(value.get("target"))
    if math.dist(eye, target) < 1e-8:
        raise ValueError("Camera position and target must be different.")
    identifier = value.get("id", new_id())
    if not isinstance(identifier, str) or not _TOKEN.fullmatch(identifier):
        raise ValueError("Invalid bookmark ID.")
    scene = value.get("scene_id", "")
    label = value.get("scene_name", "")
    if not isinstance(scene, str) or len(scene) > 8192 or not isinstance(label, str) or len(label) > 512:
        raise ValueError("Invalid scene information.")
    result = dict(id=identifier, name=name.strip(), camera_path=camera, eye=eye, target=target,
                  scene_id=scene_key(scene), scene_name=label)
    if "orientation" in value:
        result["orientation"] = quaternion(value["orientation"])
    unit = value.get("meters_per_unit")
    if unit is not None:
        if isinstance(unit, bool) or not isinstance(unit, (int, float)) or not math.isfinite(unit) or unit <= 0:
            raise ValueError("Invalid stage units.")
        result["meters_per_unit"] = float(unit)
    axis = value.get("up_axis")
    if axis is not None:
        if axis not in ("Y", "Z"):
            raise ValueError("Invalid stage up axis.")
        result["up_axis"] = axis
    thumbnail = value.get("thumbnail")
    if isinstance(thumbnail, str) and _THUMBNAIL.fullmatch(thumbnail):
        result["thumbnail"] = thumbnail
    return result


def load_document(document, *, strict=False):
    if not isinstance(document, dict):
        raise ValueError("Expected a bookmark library.")
    version = document.get("schema_version", 1)
    if type(version) is not int or version not in (1, SCHEMA_VERSION):
        raise ValueError("Unsupported bookmark format. Saved data was not changed.")
    candidates = document.get("bookmarks")
    if not isinstance(candidates, list) or len(candidates) > MAX_BOOKMARKS:
        raise ValueError("A library can contain at most 100 views.")
    result, identifiers = [], set()
    for item in candidates:
        try:
            bookmark = validate_bookmark(item)
        except (ValueError, TypeError, OverflowError):
            if strict:
                raise ValueError("The library contains an invalid bookmark.") from None
            continue
        if bookmark["id"] in identifiers:
            if strict:
                raise ValueError("The library contains duplicate bookmark IDs.")
            bookmark["id"] = new_id()
        identifiers.add(bookmark["id"])
        result.append(bookmark)
    return result


def unique_name(requested, bookmarks, scene_id, *, excluding=None):
    base = requested.strip()[:MAX_NAME_LENGTH] or "Bookmark"
    names = {b["name"].casefold() for b in bookmarks if b["scene_id"] == scene_id and b["id"] != excluding}
    if base.casefold() not in names:
        return base
    number = 2
    while True:
        suffix = f" ({number})"
        candidate = base[:MAX_NAME_LENGTH - len(suffix)] + suffix
        if candidate.casefold() not in names:
            return candidate
        number += 1


def visible_bookmarks(bookmarks, scene_id, scope):
    if scope == "all":
        return list(bookmarks)
    if scope == "global":
        return [b for b in bookmarks if not b["scene_id"]]
    # Global favorites and migrated v1 bookmarks are available in every scene.
    return [b for b in bookmarks if b["scene_id"] in ("", scene_id)]


def compatible(bookmark, scene):
    return (bookmark.get("up_axis", scene["up_axis"]) == scene["up_axis"] and
            math.isclose(bookmark.get("meters_per_unit", scene["meters_per_unit"]),
                         scene["meters_per_unit"], rel_tol=1e-8, abs_tol=1e-12))


def png_bytes(data):
    if not isinstance(data, bytes) or not 24 <= len(data) <= MAX_THUMBNAIL_BYTES:
        raise ValueError("Thumbnail is too large or empty.")
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("Invalid thumbnail PNG.")
    width, height = struct.unpack(">II", data[16:24])
    if not 0 < width <= 1024 or not 0 < height <= 1024:
        raise ValueError("Thumbnail dimensions are too large.")
    return data


def export_document(bookmarks, thumbnail_directory):
    output = {"format": FORMAT, "schema_version": SCHEMA_VERSION, "bookmarks": [], "thumbnails": {}}
    for source in bookmarks:
        bookmark = validate_bookmark(source)
        filename = bookmark.pop("thumbnail", None)
        if filename:
            try:
                data = png_bytes((Path(thumbnail_directory) / filename).read_bytes())
                output["thumbnails"][bookmark["id"]] = base64.b64encode(data).decode("ascii")
            except (OSError, ValueError):
                pass  # A missing preview must not prevent sharing camera poses.
        output["bookmarks"].append(bookmark)
    text = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False)
    if len(text.encode("utf-8")) > MAX_TRANSFER_BYTES:
        raise ValueError("The exported library exceeds 32 MB.")
    return text + "\n"


def read_transfer(data):
    if len(data) > MAX_TRANSFER_BYTES:
        raise ValueError("Choose a JSON library smaller than 32 MB.")
    document = json.loads(data)
    if not isinstance(document, dict) or document.get("format", FORMAT) != FORMAT:
        raise ValueError("This is not a Camera Bookmarks library.")
    bookmarks = load_document(document, strict=True)
    images = document.get("thumbnails", {})
    if not isinstance(images, dict) or len(images) > MAX_BOOKMARKS:
        raise ValueError("Invalid thumbnail collection.")
    thumbnails = {}
    for bookmark in bookmarks:
        bookmark.pop("thumbnail", None)  # Never accept an external filesystem path.
        encoded = images.get(bookmark["id"])
        if encoded is not None:
            if not isinstance(encoded, str) or len(encoded) > MAX_THUMBNAIL_BYTES * 4 // 3 + 8:
                raise ValueError("Invalid embedded thumbnail.")
            try:
                thumbnails[bookmark["id"]] = png_bytes(base64.b64decode(encoded, validate=True))
            except (ValueError, TypeError) as error:
                raise ValueError("Invalid embedded thumbnail.") from error
    return bookmarks, thumbnails


def prepare_import(existing, incoming, scene, destination):
    if destination not in ("scene", "global", "original"):
        raise ValueError("Invalid import destination.")
    if len(existing) + len(incoming) > MAX_BOOKMARKS:
        raise ValueError("Import would exceed the 100-view limit.")
    output, sources = copy.deepcopy(existing), []
    for source in incoming:
        bookmark = validate_bookmark(source)
        source_id = bookmark["id"]
        bookmark["id"] = new_id()
        bookmark.pop("thumbnail", None)
        if destination == "scene":
            if not scene["scene_id"]:
                raise ValueError("Open a scene before importing scene views.")
            if not compatible(bookmark, scene):
                raise ValueError("Stage units or up axis differ. Choose Original scenes; automatic conversion is not supported.")
            bookmark.update({key: scene[key] for key in ("scene_id", "scene_name", "meters_per_unit", "up_axis")})
        elif destination == "global":
            bookmark["scene_id"], bookmark["scene_name"] = "", ""
        bookmark["name"] = unique_name(bookmark["name"], output, bookmark["scene_id"])
        output.append(bookmark)
        sources.append((source_id, bookmark))
    return output, sources


def slerp(a, b, t):
    a, b = quaternion(a), quaternion(b)
    dot = sum(x * y for x, y in zip(a, b))
    if dot < 0:
        b, dot = [-v for v in b], -dot
    dot = min(1.0, dot)
    if dot > 0.9995:
        return quaternion([x + (y - x) * t for x, y in zip(a, b)])
    angle = math.acos(dot)
    wa, wb = math.sin((1 - t) * angle) / math.sin(angle), math.sin(t * angle) / math.sin(angle)
    return [wa * x + wb * y for x, y in zip(a, b)]


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def same_view(a, b):
    """Ignore round-off from USD's transform decomposition, not user movement."""
    if a["camera_path"] != b["camera_path"]:
        return False
    tolerance = 1e-7 * max(1.0, math.dist(a["eye"], a["target"]))
    if any(math.dist(a[key], b[key]) > tolerance for key in ("eye", "target")):
        return False
    if "orientation" in a and "orientation" in b:
        return abs(sum(x*y for x, y in zip(quaternion(a["orientation"]), quaternion(b["orientation"])))) > 1 - 1e-10
    return True
