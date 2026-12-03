# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Dockable viewport camera bookmark tool for Isaac Sim."""

from __future__ import annotations

import json
import math
from typing import Any

import carb
import carb.settings
import omni.ext
import omni.kit.menu.utils
import omni.ui as ui
import omni.usd
from omni.kit.menu.utils import MenuItemDescription
from omni.kit.viewport.utility import get_active_viewport
from omni.kit.viewport.utility.camera_state import ViewportCameraState
from pxr import Gf, Usd, UsdGeom


EXTENSION_ID = "steward.isaac.camera_bookmarks"
WINDOW_TITLE = "Camera Bookmarks"
MENU_GROUP = "Window"
SETTINGS_PATH = f"/persistent/exts/{EXTENSION_ID}/bookmarks_json"
MAX_BOOKMARKS = 100
MAX_NAME_LENGTH = 80
DEFAULT_TARGET_DISTANCE = 10.0


class CameraBookmarksExtension(omni.ext.IExt):
    """Save and restore eye/target pairs for the active viewport camera."""

    def on_startup(self, ext_id: str) -> None:
        self._ext_id = ext_id
        self._settings = carb.settings.get_settings()
        self._bookmarks: list[dict[str, Any]] = self._load_bookmarks()

        self._window: ui.Window | None = None
        self._name_model = ui.SimpleStringModel(self._next_default_name())
        self._status_label: ui.Label | None = None
        self._bookmark_frame: ui.Frame | None = None

        ui.Workspace.set_show_window_fn(WINDOW_TITLE, self._show_window)
        self._menu_items = [
            MenuItemDescription(
                name=WINDOW_TITLE,
                ticked=True,
                ticked_fn=self._is_window_visible,
                onclick_fn=self._toggle_window,
            )
        ]
        omni.kit.menu.utils.add_menu_items(self._menu_items, MENU_GROUP)

        self._show_window(True)
        carb.log_info(f"[{EXTENSION_ID}] Started with {len(self._bookmarks)} bookmark(s).")

    def on_shutdown(self) -> None:
        if getattr(self, "_menu_items", None):
            omni.kit.menu.utils.remove_menu_items(self._menu_items, MENU_GROUP)
            self._menu_items = None

        ui.Workspace.set_show_window_fn(WINDOW_TITLE, None)

        if self._window is not None:
            self._window.set_visibility_changed_fn(None)
            self._window.destroy()
            self._window = None

        self._bookmark_frame = None
        self._status_label = None
        carb.log_info(f"[{EXTENSION_ID}] Shut down.")

    # -------------------------------------------------------------------------
    # Window and UI
    # -------------------------------------------------------------------------

    def _show_window(self, visible: bool) -> None:
        if visible and self._window is None:
            self._window = ui.Window(WINDOW_TITLE, width=470, height=520)
            self._window.set_visibility_changed_fn(self._on_visibility_changed)
            with self._window.frame:
                self._build_ui()

        if self._window is not None:
            self._window.visible = visible

    def _toggle_window(self) -> None:
        self._show_window(not self._is_window_visible())

    def _is_window_visible(self) -> bool:
        return self._window is not None and self._window.visible

    def _on_visibility_changed(self, _visible: bool) -> None:
        omni.kit.menu.utils.refresh_menu_items(MENU_GROUP)

    def _build_ui(self) -> None:
        with ui.VStack(spacing=8):
            ui.Spacer(height=2)
            ui.Label(
                "Save the active viewport's eye and orbit target.",
                word_wrap=True,
                height=32,
            )

            with ui.HStack(height=28, spacing=6):
                ui.Label("Name", width=48)
                ui.StringField(model=self._name_model)

            ui.Button(
                "Save Current View",
                clicked_fn=self._on_save_clicked,
                height=34,
                tooltip="Capture the active viewport camera as a new bookmark.",
            )

            ui.Separator(height=2)
            ui.Label("Saved views", height=22)

            with ui.ScrollingFrame():
                self._bookmark_frame = ui.Frame(build_fn=self._build_bookmark_rows)

            ui.Separator(height=2)
            self._status_label = ui.Label(
                f"Ready. {len(self._bookmarks)} bookmark(s) loaded.",
                word_wrap=True,
                height=40,
            )
            ui.Spacer(height=2)

    def _build_bookmark_rows(self) -> None:
        with ui.VStack(spacing=6):
            if not self._bookmarks:
                ui.Label(
                    "No bookmarks yet. Move the viewport and save your first view.",
                    word_wrap=True,
                    height=44,
                )
                return

            for index, bookmark in enumerate(self._bookmarks):
                name = bookmark["name"]
                camera_path = bookmark["camera_path"]

                with ui.VStack(spacing=3):
                    with ui.HStack(height=28, spacing=5):
                        ui.Label(f"{index + 1}. {name}", tooltip=name)
                        ui.Button(
                            "Restore",
                            width=78,
                            clicked_fn=lambda i=index: self._on_restore_clicked(i),
                            tooltip="Restore this camera view.",
                        )

                    with ui.HStack(height=24, spacing=5):
                        ui.Label(camera_path, tooltip=camera_path)
                        ui.Button(
                            "Update",
                            width=64,
                            clicked_fn=lambda i=index: self._on_update_clicked(i),
                            tooltip="Replace this bookmark with the current view.",
                        )
                        ui.Button(
                            "Rename",
                            width=66,
                            clicked_fn=lambda i=index: self._on_rename_clicked(i),
                            tooltip="Rename using the Name field above.",
                        )
                        ui.Button(
                            "Delete",
                            width=58,
                            clicked_fn=lambda i=index: self._on_delete_clicked(i),
                            tooltip="Delete this bookmark.",
                        )

                    ui.Separator(height=1)

    def _refresh_bookmark_rows(self) -> None:
        if self._bookmark_frame is not None:
            self._bookmark_frame.rebuild()

    def _set_status(self, message: str, error: bool = False) -> None:
        text = f"Error: {message}" if error else message
        if self._status_label is not None:
            self._status_label.text = text
        if error:
            carb.log_error(f"[{EXTENSION_ID}] {message}")
        else:
            carb.log_info(f"[{EXTENSION_ID}] {message}")

    # -------------------------------------------------------------------------
    # Bookmark actions
    # -------------------------------------------------------------------------

    def _on_save_clicked(self) -> None:
        try:
            if len(self._bookmarks) >= MAX_BOOKMARKS:
                raise RuntimeError(f"The {MAX_BOOKMARKS}-bookmark limit has been reached.")

            bookmark = self._capture_active_view()
            requested_name = self._name_model.as_string.strip() or self._next_default_name()
            bookmark["name"] = self._unique_name(requested_name)
            self._bookmarks.append(bookmark)
            self._save_bookmarks()
            self._name_model.set_value(self._next_default_name())
            self._refresh_bookmark_rows()
            self._set_status(f'Saved "{bookmark["name"]}" from {bookmark["camera_path"]}.')
        except Exception as exc:
            self._set_status(str(exc), error=True)

    def _on_restore_clicked(self, index: int) -> None:
        try:
            bookmark = self._bookmark_at(index)
            used_fallback = self._restore_view(bookmark)
            suffix = " on Perspective (saved camera is missing)." if used_fallback else "."
            self._set_status(f'Restored "{bookmark["name"]}"{suffix}')
        except Exception as exc:
            self._set_status(str(exc), error=True)

    def _on_update_clicked(self, index: int) -> None:
        try:
            existing = self._bookmark_at(index)
            updated = self._capture_active_view()
            updated["name"] = existing["name"]
            self._bookmarks[index] = updated
            self._save_bookmarks()
            self._refresh_bookmark_rows()
            self._set_status(f'Updated "{existing["name"]}" from the active viewport.')
        except Exception as exc:
            self._set_status(str(exc), error=True)

    def _on_rename_clicked(self, index: int) -> None:
        try:
            bookmark = self._bookmark_at(index)
            new_name = self._name_model.as_string.strip()
            if not new_name:
                raise RuntimeError("Enter a new name before selecting Rename.")
            if len(new_name) > MAX_NAME_LENGTH:
                raise RuntimeError(f"Names can contain at most {MAX_NAME_LENGTH} characters.")

            duplicate = any(
                i != index and item["name"].casefold() == new_name.casefold()
                for i, item in enumerate(self._bookmarks)
            )
            if duplicate:
                raise RuntimeError(f'A bookmark named "{new_name}" already exists.')

            old_name = bookmark["name"]
            bookmark["name"] = new_name
            self._save_bookmarks()
            self._name_model.set_value(self._next_default_name())
            self._refresh_bookmark_rows()
            self._set_status(f'Renamed "{old_name}" to "{new_name}".')
        except Exception as exc:
            self._set_status(str(exc), error=True)

    def _on_delete_clicked(self, index: int) -> None:
        try:
            bookmark = self._bookmark_at(index)
            name = bookmark["name"]
            del self._bookmarks[index]
            self._save_bookmarks()
            self._name_model.set_value(self._next_default_name())
            self._refresh_bookmark_rows()
            self._set_status(f'Deleted "{name}".')
        except Exception as exc:
            self._set_status(str(exc), error=True)

    # -------------------------------------------------------------------------
    # Viewport camera capture and restore
    # -------------------------------------------------------------------------

    def _capture_active_view(self) -> dict[str, Any]:
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport is available.")

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage is open.")

        camera_path = str(viewport.get_active_camera() or "/OmniverseKit_Persp")
        camera_prim = stage.GetPrimAtPath(camera_path)
        if not camera_prim.IsValid() or not camera_prim.IsA(UsdGeom.Camera):
            raise RuntimeError(f'The active camera prim is unavailable: "{camera_path}".')

        camera_to_world = UsdGeom.Xformable(camera_prim).ComputeLocalToWorldTransform(
            Usd.TimeCode.Default()
        )
        eye = camera_to_world.ExtractTranslation()

        center_attr = camera_prim.GetAttribute("omni:kit:centerOfInterest")
        center_local = center_attr.Get() if center_attr and center_attr.IsValid() else None
        if center_local is None:
            center_local = Gf.Vec3d(0.0, 0.0, -DEFAULT_TARGET_DISTANCE)
        else:
            center_local = Gf.Vec3d(
                float(center_local[0]),
                float(center_local[1]),
                float(center_local[2]),
            )

        target = camera_to_world.Transform(center_local)
        return {
            "name": "",
            "camera_path": camera_path,
            "eye": [float(eye[0]), float(eye[1]), float(eye[2])],
            "target": [float(target[0]), float(target[1]), float(target[2])],
        }

    def _restore_view(self, bookmark: dict[str, Any]) -> bool:
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport is available.")

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage is open.")

        stored_camera_path = bookmark["camera_path"]
        stored_camera = stage.GetPrimAtPath(stored_camera_path)
        use_stored_camera = stored_camera.IsValid() and stored_camera.IsA(UsdGeom.Camera)
        camera_path = stored_camera_path if use_stored_camera else "/OmniverseKit_Persp"

        viewport.set_active_camera(camera_path)
        camera_state = ViewportCameraState(camera_path, viewport)
        eye = Gf.Vec3d(*bookmark["eye"])
        target = Gf.Vec3d(*bookmark["target"])

        # Setting position without rotation first avoids an uninitialized center
        # of interest on a newly-created Perspective camera. Setting the target
        # next authors the center of interest and the final camera orientation.
        camera_state.set_position_world(eye, False)
        camera_state.set_target_world(target, True)
        return not use_stored_camera

    # -------------------------------------------------------------------------
    # Persistence and validation
    # -------------------------------------------------------------------------

    def _load_bookmarks(self) -> list[dict[str, Any]]:
        raw = self._settings.get(SETTINGS_PATH)
        if not isinstance(raw, str) or not raw.strip():
            return []

        try:
            document = json.loads(raw)
            candidates = document.get("bookmarks", []) if isinstance(document, dict) else []
            if not isinstance(candidates, list):
                raise ValueError("bookmarks must be a list")

            bookmarks = []
            for candidate in candidates[:MAX_BOOKMARKS]:
                validated = self._validate_bookmark(candidate)
                if validated is not None:
                    bookmarks.append(validated)
            return bookmarks
        except Exception as exc:
            carb.log_warn(f"[{EXTENSION_ID}] Ignoring invalid saved bookmarks: {exc}")
            return []

    def _save_bookmarks(self) -> None:
        payload = json.dumps(
            {"schema_version": 1, "bookmarks": self._bookmarks},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self._settings.set_string(SETTINGS_PATH, payload)

    @staticmethod
    def _validate_bookmark(candidate: Any) -> dict[str, Any] | None:
        if not isinstance(candidate, dict):
            return None

        name = candidate.get("name")
        camera_path = candidate.get("camera_path")
        eye = CameraBookmarksExtension._validate_vector(candidate.get("eye"))
        target = CameraBookmarksExtension._validate_vector(candidate.get("target"))

        if not isinstance(name, str) or not name.strip():
            return None
        if not isinstance(camera_path, str) or not camera_path.startswith("/"):
            return None
        if eye is None or target is None:
            return None

        return {
            "name": name.strip()[:MAX_NAME_LENGTH],
            "camera_path": camera_path,
            "eye": eye,
            "target": target,
        }

    @staticmethod
    def _validate_vector(value: Any) -> list[float] | None:
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            return None
        try:
            vector = [float(component) for component in value]
        except (TypeError, ValueError):
            return None
        return vector if all(math.isfinite(component) for component in vector) else None

    def _bookmark_at(self, index: int) -> dict[str, Any]:
        if index < 0 or index >= len(self._bookmarks):
            raise RuntimeError("That bookmark no longer exists.")
        return self._bookmarks[index]

    def _next_default_name(self) -> str:
        existing = {item["name"].casefold() for item in self._bookmarks}
        number = 1
        while f"bookmark {number}" in existing:
            number += 1
        return f"Bookmark {number}"

    def _unique_name(self, requested: str) -> str:
        base = requested.strip()[:MAX_NAME_LENGTH] or self._next_default_name()
        existing = {item["name"].casefold() for item in self._bookmarks}
        if base.casefold() not in existing:
            return base

        suffix = 2
        while True:
            suffix_text = f" ({suffix})"
            candidate = f"{base[: MAX_NAME_LENGTH - len(suffix_text)]}{suffix_text}"
            if candidate.casefold() not in existing:
                return candidate
            suffix += 1
