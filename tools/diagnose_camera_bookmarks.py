# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang
"""Read-only live diagnostics; run this file in Isaac Sim's Script Editor."""

import asyncio
import inspect
import json
from pathlib import Path
import sys
import tempfile
import time

import omni.kit.app
import omni.ui as ui
from omni.ext._impl import _internal
from omni.kit.viewport.utility import get_active_viewport

report = {"time": time.time(), "python": sys.executable}
manager = omni.kit.app.get_app().get_extension_manager()
ext_id = manager.get_enabled_extension_id("steward.isaac.camera_bookmarks")
report["extension_id"] = ext_id
report["extension_path"] = manager.get_extension_path(ext_id)
instances = _internal._extensions[ext_id]._started_extensions
instance = next(obj for obj, _ in instances if type(obj).__name__ == "CameraBookmarksExtension")
report["source"] = inspect.getfile(type(instance))
report["alive"] = instance._alive
report["scene"] = instance._scene
report["gallery"] = instance._gallery
report["bookmarks"] = instance._bookmarks
report["needs_refresh"] = instance._needs_refresh
report["cache"] = str(instance._cache)
report["cache_exists"] = instance._cache.is_dir()
report["capture_tasks"] = {key: dict(done=task.done(), cancelled=task.cancelled(), stack=[
    f"{frame.f_code.co_filename}:{frame.f_lineno}" for frame in task.get_stack()])
    for key, task in instance._capture_tasks.items()}
report["update_sub"] = str(instance._update_sub)
report["transition"] = str(instance._transition)


def tree(widget):
    output = {"type": type(widget).__name__}
    for attr in ("name", "text", "visible", "frozen", "computed_width", "computed_height"):
        try:
            output[attr] = getattr(widget, attr)
        except AttributeError:
            pass
    output["children"] = [tree(child) for child in ui.Inspector.get_children(widget)]
    return output


report["frame"] = tree(instance._bookmark_frame)
report["status"] = instance._status_label.text
report["current_pose"] = instance._capture_active_view()
viewport = get_active_viewport()
report["viewport"] = {key: str(getattr(viewport, key, None)) for key in (
    "camera_path", "resolution", "updates_enabled", "usd_context_name", "render_product_path")}
report["async_loop"] = str(asyncio.get_event_loop())
destination = Path(tempfile.gettempdir()) / "camera-bookmarks-diagnostic.json"
destination.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
print(f"Camera Bookmarks diagnostics: {destination}")
