# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Native thumbnail gallery, camera flights, and portable scene bookmark libraries."""

from __future__ import annotations

import asyncio
import copy
import io
import json
import math
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import unquote, urlsplit

import carb
import carb.eventdispatcher
import carb.settings
import carb.tokens
import omni.ext
import omni.kit.app
import omni.kit.commands
import omni.kit.menu.utils
import omni.kit.renderer_capture
import omni.ui as ui
import omni.usd
from omni.kit.menu.utils import MenuItemDescription
from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport
from omni.kit.window import file as kit_file
from PIL import Image, ImageOps
from pxr import Gf, Sdf, Usd, UsdGeom

from . import library as lib

EXTENSION_ID = "steward.isaac.camera_bookmarks"
WINDOW_TITLE = "Camera Bookmarks"
SETTINGS_PATH = f"/persistent/exts/{EXTENSION_ID}/bookmarks_json"
OPTIONS_PATH = f"/persistent/exts/{EXTENSION_ID}/"
ICON_DIR = Path(__file__).resolve().parents[3] / "data" / "icons"
GUTTER = 12
CARD_INFO_HEIGHT = 64
ROW_HEIGHT = 78
STYLE = {
    "VStack::Root": {"margin": 12},
    "Button": {"border_radius": 4, "background_color": 0xFF3D3935, "padding": 4, "margin": 0,
               "stack_direction": ui.Direction.LEFT_TO_RIGHT},
    "Button:hovered": {"background_color": 0xFF514940},
    "Button:checked": {"background_color": 0xFF68543C},
    "Button::Save": {"background_color": 0xFF66533D, "stack_direction": ui.Direction.LEFT_TO_RIGHT,
                     "padding": 4, "margin": 0},
    "Button.Label": {"alignment": ui.Alignment.CENTER},
    "Rectangle::Card": {"background_color": 0xFF302D29, "border_radius": 5},
    "Label::Muted": {"color": 0xFFBEB6AD, "font_size": 12},
    "StringField": {"border_radius": 4, "padding": 5, "margin": 0},
    "ComboBox": {"border_radius": 4, "padding": 5, "margin": 0},
    "FloatDrag": {"margin": 0},
    "CheckBox": {"margin": 0},
    "ComboBox.Label": {"alignment": ui.Alignment.LEFT_CENTER},
    "Tooltip": {"background_color": 0xFF272421, "color": 0xFFF3F1EE,
                "padding": 10, "border_radius": 4},
}


async def _destroy_after_update(window):
    """Never destroy a native container while Kit is dispatching UI callbacks."""
    await omni.kit.app.get_app().next_update_async()
    window.destroy()


def _retire_window(window):
    # Hiding is safe during a click; destroying its callback tree is not. Keep
    # the old object alive until the next update, even if a new dialog replaces it.
    if hasattr(window, "hide"):
        window.hide()
    else:
        window.visible = False
    asyncio.ensure_future(_destroy_after_update(window))


class CameraBookmarksExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        self._ext_id = ext_id
        self._settings = carb.settings.get_settings()
        self._alive = True
        self._window = self._bookmark_frame = self._status_label = None
        self._picker = self._dialog = self._menu = None
        self._capture_tasks = {}
        self._transition = None
        self._columns, self._card_width = 2, 220
        self._compact_toolbar = False
        self._scope_model = None
        self._needs_refresh = False
        self._scene = self._scene_info()
        self._stage_id = omni.usd.get_context().get_stage_id()
        self._pending_save = None
        self._storage_error = None
        self._bookmarks = self._load_bookmarks()
        self._name_model = ui.SimpleStringModel("")
        self._fly_model = ui.SimpleBoolModel(self._option("fly", True))
        try:
            duration = min(5.0, max(0.2, float(self._option("duration", 0.8))))
        except (ValueError, TypeError):
            duration = 0.8
        self._duration_model = ui.SimpleFloatModel(duration)
        self._gallery = bool(self._option("gallery", True))
        configured = self._settings.get(f"/exts/{EXTENSION_ID}/thumbnail_directory")
        data = carb.tokens.get_tokens_interface().resolve("${data}")
        self._cache = Path(configured) if configured else Path(data) / EXTENSION_ID / "thumbnails"
        self._cache.mkdir(parents=True, exist_ok=True)
        self._menu_items = [MenuItemDescription(name=WINDOW_TITLE, ticked=True,
            ticked_fn=self._is_visible, onclick_fn=self._toggle_window)]
        ui.Workspace.set_show_window_fn(WINDOW_TITLE, self._show_window)
        omni.kit.menu.utils.add_menu_items(self._menu_items, "Window")
        self._update_sub = carb.eventdispatcher.get_eventdispatcher().observe_event(
            event_name=omni.kit.app.GLOBAL_EVENT_UPDATE,
            observer_name=f"{EXTENSION_ID}.update", on_event=self._on_update)
        self._stage_sub = omni.usd.get_context().get_stage_event_stream().create_subscription_to_pop(
            self._on_stage_event, name=f"{EXTENSION_ID}.stage")
        self._show_window(True)
        if self._storage_error:
            self._set_status(self._storage_error, error=True)

    def on_shutdown(self):
        self._alive = False
        self._transition = None
        self._update_sub = None
        self._stage_sub = None
        for task in self._capture_tasks.values():
            task.cancel()
        self._capture_tasks.clear()
        self._settings.set_bool(OPTIONS_PATH + "gallery", self._gallery)
        self._settings.set_bool(OPTIONS_PATH + "fly", self._fly_model.as_bool)
        self._settings.set_float(OPTIONS_PATH + "duration", self._duration())
        if self._picker:
            _retire_window(self._picker)
            self._picker = None
        self._close_dialog()
        if self._menu:
            self._menu.hide()
            self._menu = None
        omni.kit.menu.utils.remove_menu_items(self._menu_items, "Window")
        ui.Workspace.set_show_window_fn(WINDOW_TITLE, None)
        if self._window:
            self._window.set_visibility_changed_fn(None)
            _retire_window(self._window)
            self._window = None
        self._bookmark_frame = self._status_label = None

    def _option(self, name, default):
        value = self._settings.get(OPTIONS_PATH + name)
        return default if value is None else value

    def _duration(self):
        value = self._duration_model.as_float
        return min(5.0, max(0.2, value)) if math.isfinite(value) else 0.8

    def _scene_info(self):
        stage = omni.usd.get_context().get_stage()
        if not stage:
            return dict(scene_id="", scene_name="No scene", meters_per_unit=1.0, up_axis="Z")
        root = stage.GetRootLayer()
        return dict(scene_id=lib.scene_key(root.identifier),
                    scene_name="Unsaved scene" if root.anonymous else root.GetDisplayName(),
                    meters_per_unit=float(UsdGeom.GetStageMetersPerUnit(stage)),
                    up_axis=str(UsdGeom.GetStageUpAxis(stage)))

    def _scope(self):
        return ("scene", "global", "all")[self._scope_combo.model.get_item_value_model().as_int]

    def _visible_bookmarks(self):
        return lib.visible_bookmarks(self._bookmarks, self._scene["scene_id"], self._scope())

    def _is_visible(self):
        return bool(self._window and self._window.visible)

    def _toggle_window(self):
        self._show_window(not self._is_visible())

    def _show_window(self, visible):
        if visible and self._window is None:
            self._window = ui.Window(WINDOW_TITLE, width=520, height=610)
            self._window.frame.style = STYLE
            self._window.set_visibility_changed_fn(self._visibility_changed)
            with self._window.frame:
                self._build_ui()
        if self._window:
            self._window.visible = visible
            if visible:
                self._refresh()

    def _visibility_changed(self, visible):
        if not visible:
            self._transition = None
        omni.kit.menu.utils.refresh_menu_items("Window")

    def _build_ui(self):
        with ui.VStack(name="Root", spacing=10):
            with ui.HStack(height=32, spacing=8):
                ui.Label("Name", width=34, alignment=ui.Alignment.LEFT_CENTER)
                ui.StringField(model=self._name_model, height=32, tooltip="Optional bookmark name")
                self._icon_button("Save view", "bookmark-plus", 112, self._on_save_clicked,
                                  name="Save", height=32)
            self._toolbar_frame = ui.Frame(height=30)
            with self._toolbar_frame:
                self._build_toolbar()
            with ui.ScrollingFrame(horizontal_scrollbar_policy=ui.ScrollBarPolicy.SCROLLBAR_ALWAYS_OFF):
                # Build explicitly on update. A lazy build_fn inside a clipped,
                # docked ScrollingFrame can retain its old draw contents even
                # after rebuild(), while the data and footer already changed.
                self._bookmark_frame = ui.Frame(height=70)
            with ui.HStack(height=28, spacing=6):
                self._status_label = ui.Label("", name="Muted", elided_text=True)
                # Native CheckBox geometry is 18px, unlike the 28px footer.
                # Center its actual box instead of letting it stretch to the row.
                with ui.VStack(width=18, spacing=0):
                    ui.Spacer(height=5)
                    ui.CheckBox(model=self._fly_model, width=18, height=18,
                                identifier="animate_checkbox", tooltip="Animate camera restores")
                    ui.Spacer(height=5)
                ui.Label("Animate", width=53, alignment=ui.Alignment.LEFT_CENTER,
                         tooltip="Turn off for an instant jump")
                ui.FloatDrag(model=self._duration_model, min=0.2, max=5.0, step=0.05,
                             format="%.1f s", width=60, height=28, tooltip="Transition duration")
                self._stop_button = ui.Button("Stop", width=44, height=28, visible=False, clicked_fn=self._stop)
        self._refresh()

    def _icon_button(self, text, icon, width, action, **kwargs):
        kwargs.setdefault("height", 30)
        kwargs.setdefault("tooltip", text)
        style = dict(kwargs.pop("style", {}))
        style["Button.Image"] = {
            "alignment": ui.Alignment.CENTER,
            "fill_policy": ui.FillPolicy.PRESERVE_ASPECT_FIT,
            "margin": 0,
            "color": 0xFFFFFFFF,
            **style.get("Button.Image", {}),
        }
        if not text:
            # A full content-area Image centers the glyph horizontally too.
            # Use padding to keep the actual SVG at 16px, not a fixed-height
            # child that Kit places at the top of the button's internal stack.
            style["Button"] = {
                "padding": max(0, (min(width, kwargs["height"]) - 16) / 2),
                **style.get("Button", {}),
            }
        return ui.Button(text, image_url=str(ICON_DIR / f"{icon}.svg"),
                         image_width=16 if text else ui.Fraction(1),
                         image_height=ui.Fraction(1), spacing=5 if text else 0,
                         width=width, style=style, clicked_fn=action, **kwargs)

    def _build_layout_switcher(self):
        """One compact segmented control; both native buttons retain tooltips."""
        style = {
            "Button": {"background_color": 0x00000000, "border_radius": 3,
                       "margin": 0, "padding": 4},
            "Button:hovered": {"background_color": 0xFF423B34},
            "Button:checked": {"background_color": 0xFF68543C},
            "Button:checked:hovered": {"background_color": 0xFF756047},
        }
        with ui.ZStack(width=68, height=30, identifier="layout_switcher"):
            ui.Rectangle(style={"background_color": 0xFF252321, "border_radius": 5})
            # Target this container only: a generic margin style cascades
            # into the button's internal Image and shrinks its glyph.
            with ui.HStack(name="SwitcherContent", spacing=2,
                           style={"HStack::SwitcherContent": {"margin": 3}}):
                self._grid_button = self._icon_button("", "layout-grid", 30,
                    lambda: self._set_layout(True), height=24, style=style,
                    checked=self._gallery, tooltip="Gallery", identifier="gallery_button")
                self._list_button = self._icon_button("", "list", 30,
                    lambda: self._set_layout(False), height=24, style=style,
                    checked=not self._gallery, tooltip="List", identifier="list_button")

    def _build_toolbar(self):
        with ui.HStack(height=30, spacing=6):
            # Preserve the collection model when resizing into an icon-only toolbar.
            if self._scope_model is None:
                self._scope_combo = ui.ComboBox(0, "This scene", "Global", "All scenes", width=120, height=30)
                self._scope_model = self._scope_combo.model
                self._scope_model.add_item_changed_fn(lambda *_: self._refresh())
            else:
                self._scope_combo = ui.ComboBox(self._scope_model, width=120, height=30)
            compact = self._compact_toolbar
            self._build_layout_switcher()
            ui.Spacer()
            self._icon_button("" if compact else "Import", "import", 30 if compact else 76,
                lambda: self._file_picker(False), tooltip="Import", identifier="import_button")
            self._icon_button("" if compact else "Export", "upload", 30 if compact else 76,
                lambda: self._file_picker(True), tooltip="Export", identifier="export_button")

    def _set_layout(self, gallery):
        self._gallery = gallery
        self._grid_button.checked, self._list_button.checked = gallery, not gallery
        self._refresh()

    def _refresh(self):
        self._needs_refresh = True
        if self._status_label and not self._storage_error:
            self._status_label.text = f"{len(self._visible_bookmarks())} views"
        if hasattr(self, "_scope_combo"):
            self._scope_combo.tooltip = self._scene["scene_name"] + "\n" + self._scene["scene_id"]

    def _rebuild_bookmarks(self):
        """Replace the actual widget tree outside mouse/draw callbacks."""
        bookmarks = self._visible_bookmarks()
        if not bookmarks:
            height = 70
        elif self._gallery:
            rows = math.ceil(len(bookmarks) / self._columns)
            height = rows * (int(self._card_width * 9 / 16) + CARD_INFO_HEIGHT) + (rows - 1) * GUTTER
        else:
            height = len(bookmarks) * ROW_HEIGHT + max(0, len(bookmarks) - 1) * 8
        self._bookmark_frame.height = ui.Pixel(height)
        self._bookmark_frame.clear()
        with self._bookmark_frame:
            self._build_bookmarks(bookmarks, height)
        self._bookmark_frame.invalidate_raster()
        self._window.frame.invalidate_raster()
        self._needs_refresh = False

    def _build_bookmarks(self, bookmarks, height):
        if not bookmarks:
            with ui.VStack():
                ui.Spacer(height=35)
                ui.Label("Save a view to get started.", alignment=ui.Alignment.CENTER,
                         name="Muted", height=30)
            return
        if self._gallery:
            # Explicit rows give each card a real horizontal and vertical gutter.
            # VGrid's cell sizing can consume its spacing in docked Kit windows.
            with ui.VStack(spacing=GUTTER, height=height):
                for start in range(0, len(bookmarks), self._columns):
                    with ui.HStack(spacing=GUTTER, height=int(self._card_width * 9 / 16) + CARD_INFO_HEIGHT):
                        for bookmark in bookmarks[start:start + self._columns]:
                            self._build_card(bookmark)
                        if len(bookmarks[start:start + self._columns]) < self._columns:
                            ui.Spacer()
        else:
            with ui.VStack(spacing=8, height=height):
                for index, bookmark in enumerate(bookmarks):
                    with ui.ZStack(height=ROW_HEIGHT, identifier=f'bookmark_row_{bookmark["id"]}'):
                        ui.Rectangle(style={"background_color": 0xFF302D29 if index % 2 == 0 else 0xFF36322E,
                                            "border_radius": 5})
                        with ui.HStack(spacing=0):
                            ui.Spacer(width=10)
                            with ui.VStack(width=88, spacing=0):
                                ui.Spacer(height=14)
                                self._thumbnail(bookmark, 88, 50)
                                ui.Spacer(height=14)
                            ui.Spacer(width=10)
                            with ui.VStack(spacing=0):
                                ui.Spacer(height=14)
                                self._view_title(bookmark, 28)
                                ui.Label(self._badge(bookmark), name="Muted", height=22, elided_text=True,
                                         alignment=ui.Alignment.LEFT_CENTER)
                                ui.Spacer(height=14)
                            ui.Spacer(width=10)
                            with ui.VStack(width=70, spacing=0):
                                ui.Spacer(height=24)
                                ui.Button("Restore", width=70, height=30,
                                          clicked_fn=lambda b=bookmark: self._on_restore_clicked(b["id"]))
                                ui.Spacer(height=24)
                            ui.Spacer(width=6)
                            with ui.VStack(width=28, spacing=0):
                                ui.Spacer(height=25)
                                self._more_button(bookmark)
                                ui.Spacer(height=25)
                            ui.Spacer(width=10)

    def _badge(self, bookmark):
        camera_type = "Perspective" if bookmark["camera_path"].startswith("/OmniverseKit_") else "USD Camera"
        if not bookmark["scene_id"]:
            return camera_type + " · Global"
        if bookmark["scene_id"] != self._scene["scene_id"]:
            return bookmark["scene_name"] or "Other scene"
        return camera_type

    def _tooltip(self, bookmark):
        return bookmark["name"] + "\n" + bookmark["camera_path"] + "\n" + (bookmark["scene_id"] or "Global")

    def _view_tooltip(self, bookmark):
        # A dedicated opaque background is needed: a title Button's transparent
        # background can otherwise leak into Kit's default tooltip styling.
        with ui.ZStack(width=360, height=0):
            ui.Rectangle(style={"background_color": 0xFF272421, "border_radius": 5,
                                "border_color": 0xFF625B52, "border_width": 1})
            with ui.VStack(height=0, spacing=6, style={"margin": 10}):
                ui.Label(bookmark["name"], height=20, width=340, elided_text=True,
                         style={"color": 0xFFF5F3F0})
                ui.Label(bookmark["camera_path"], height=0, width=340, word_wrap=True,
                         style={"color": 0xFFD9D1C7, "font_size": 12})
                ui.Label(bookmark["scene_id"] or "Global · available in every scene",
                         height=0, width=340, word_wrap=True,
                         style={"color": 0xFFD9D1C7, "font_size": 12})

    def _build_card(self, bookmark):
        image_height = int(self._card_width * 9 / 16)
        with ui.ZStack(width=self._card_width, height=image_height + CARD_INFO_HEIGHT,
                       identifier=f'bookmark_card_{bookmark["id"]}'):
            ui.Rectangle(name="Card")
            with ui.VStack(spacing=0):
                self._thumbnail(bookmark, self._card_width, image_height)
                ui.Spacer(height=5)
                with ui.HStack(height=28, spacing=0):
                    ui.Spacer(width=10)
                    self._view_title(bookmark, 28)
                    ui.Spacer(width=6)
                    self._more_button(bookmark)
                    ui.Spacer(width=8)
                with ui.HStack(height=22):
                    ui.Spacer(width=10)
                    ui.Label(self._badge(bookmark), name="Muted", height=22,
                             alignment=ui.Alignment.LEFT_CENTER, elided_text=True,
                             mouse_pressed_fn=lambda _x, _y, button, _m:
                                 self._on_restore_clicked(bookmark["id"]) if button == 0 else None)
                    ui.Spacer(width=10)
                ui.Spacer(height=9)

    def _view_title(self, bookmark, height=28):
        ui.Button(bookmark["name"], name="ViewTitle",
                  identifier=f'bookmark_restore_{bookmark["id"]}',
                  height=height, tooltip_fn=lambda: self._view_tooltip(bookmark),
                  style={"background_color": 0x00000000,
                         "padding": 0, "Button.Label": {"alignment": ui.Alignment.LEFT_CENTER},
                         "Button:hovered": {"background_color": 0x223ED5B9}},
                  clicked_fn=lambda: self._on_restore_clicked(bookmark["id"]))

    def _thumbnail(self, bookmark, width, height):
        # The preview IS the button, rather than an Image beneath a transparent
        # event overlay. This uses the same native click path as title/toolbar
        # buttons, including physical mouse input in docked Full-app panels.
        filename = bookmark.get("thumbnail")
        preview = str(self._cache / filename) if filename and (self._cache / filename).is_file() else ""
        text = "" if preview else ("Capturing…" if bookmark["id"] in self._capture_tasks else "No preview")
        ui.Button(text, width=width, height=height,
                  image_url=preview, image_width=width, image_height=height, spacing=0,
                  style={"padding": 0, "margin": 0, "background_color": 0xFF252321,
                         "Button.Image": {"color": 0xFFFFFFFF},
                         "Button:hovered": {"background_color": 0xFF39332D}},
                  identifier=f'bookmark_thumbnail_{bookmark["id"]}',
                  tooltip="Restore view", clicked_fn=lambda: self._on_restore_clicked(bookmark["id"]))

    def _more_button(self, bookmark):
        self._icon_button("", "ellipsis", 28, lambda: self._show_actions(bookmark["id"]),
                          height=28, tooltip="Bookmark actions",
                          identifier=f'bookmark_actions_{bookmark["id"]}')

    def _show_actions(self, bookmark_id, x=None, y=None):
        bookmark = next((b for b in self._bookmarks if b["id"] == bookmark_id), None)
        if bookmark is None:
            # A queued event can refer to a card removed by a previous click.
            if self._menu:
                self._menu.hide()
            self._refresh()
            return
        if self._menu:
            self._menu.hide()
        self._menu = ui.Menu("Bookmark")
        with self._menu:
            ui.MenuItem("Restore", triggered_fn=lambda: self._on_restore_clicked(bookmark_id))
            ui.Separator(height=10)
            if self._scope() == "all":
                target = lib.scene_open_target(bookmark["scene_id"])
                ui.MenuItem("Open this level", enabled=bool(target),
                            tooltip="Open the bookmark's scene" if target else "This view has no saved scene to open",
                            triggered_fn=lambda: self._open_level(bookmark_id))
                ui.Separator(height=10)
            ui.MenuItem("Update from current view", triggered_fn=lambda: self._on_update_clicked(bookmark_id))
            ui.MenuItem("Refresh thumbnail", triggered_fn=lambda: self._refresh_thumbnail(bookmark_id))
            ui.MenuItem("Rename", triggered_fn=lambda: self._rename_dialog(bookmark_id))
            if bookmark["scene_id"]:
                ui.MenuItem("Make global", triggered_fn=lambda: self._change_scope(bookmark_id, False))
            else:
                ui.MenuItem("Move to this scene", triggered_fn=lambda: self._change_scope(bookmark_id, True))
            ui.Separator(height=10)
            ui.MenuItem("Delete", triggered_fn=lambda: self._confirm(
                "Delete view", f'Delete "{bookmark["name"]}"?', lambda: self._delete(bookmark_id), "Delete"))
        if x is None:
            self._menu.show()
        else:
            self._menu.show_at(x, y)

    def _open_level(self, bookmark_id):
        def open_level():
            bookmark = self._find(bookmark_id)
            target = lib.scene_open_target(bookmark["scene_id"])
            if not target:
                raise ValueError("This view has no saved scene to open.")
            self._stop()
            # Use Kit's standard File > Open workflow, including its native
            # Save / Don't Save / Cancel prompt. Never discard a dirty stage here.
            kit_file.open_stage(target)
        return self._guard(open_level)

    def _set_status(self, message, error=False):
        if self._alive and self._status_label:
            self._status_label.text = message
            self._status_label.tooltip = message
        if error:
            carb.log_warn(f"[{EXTENSION_ID}] {message}")

    def _find(self, bookmark_id):
        for bookmark in self._bookmarks:
            if bookmark["id"] == bookmark_id:
                return bookmark
        raise ValueError("That view no longer exists.")

    def _writable(self):
        if self._storage_error:
            raise ValueError(self._storage_error)

    def _guard(self, action):
        try:
            return action()
        except Exception as error:
            self._set_status(str(error), error=True)
            return None

    def _load_bookmarks(self):
        raw = self._settings.get(SETTINGS_PATH)
        if not raw:
            return []
        try:
            bookmarks = lib.load_document(json.loads(raw))
            if not self._settings.get(SETTINGS_PATH + "_backup"):
                # Preserve the previous format verbatim before any later mutation.
                self._settings.set_string(SETTINGS_PATH + "_backup", raw)
            return bookmarks
        except Exception as error:
            self._storage_error = f"Saved library needs repair: {error}"
            return []

    def _persist(self):
        self._writable()
        self._settings.set_string(SETTINGS_PATH, json.dumps(
            {"schema_version": lib.SCHEMA_VERSION, "bookmarks": self._bookmarks},
            ensure_ascii=False, allow_nan=False))

    def _on_save_clicked(self):
        def save():
            self._writable()
            self._sync_scene()
            if len(self._bookmarks) >= lib.MAX_BOOKMARKS:
                raise ValueError("The library already contains 100 views.")
            self._stop()
            bookmark = self._capture_active_view()
            bookmark.update(self._scene)
            if self._scope() == "global":
                bookmark["scene_id"], bookmark["scene_name"] = "", ""
            bookmark["id"] = lib.new_id()
            name = self._name_model.as_string.strip()
            if not name:
                number = 1
                names = {b["name"] for b in self._bookmarks if b["scene_id"] == bookmark["scene_id"]}
                while f"Bookmark {number}" in names:
                    number += 1
                name = f"Bookmark {number}"
            bookmark["name"] = lib.unique_name(name, self._bookmarks, bookmark["scene_id"])
            self._bookmarks.append(lib.validate_bookmark(bookmark))
            self._persist()
            self._name_model.set_value("")
            self._refresh()
            self._request_thumbnail(bookmark["id"])
        return self._guard(save)

    def _on_update_clicked(self, bookmark_id):
        def update():
            self._writable()
            self._sync_scene()
            self._stop()
            bookmark = self._find(bookmark_id)
            if bookmark["scene_id"] not in ("", self._scene["scene_id"]):
                raise ValueError("Open this view's scene before updating it.")
            pose = self._capture_active_view()
            bookmark.update(pose)
            bookmark.update({key: self._scene[key] for key in ("meters_per_unit", "up_axis")})
            old_thumbnail = bookmark.pop("thumbnail", None)
            self._persist()
            self._discard_thumbnail(old_thumbnail)
            self._refresh()
            self._request_thumbnail(bookmark_id)
        self._guard(update)

    def _rename_dialog(self, bookmark_id):
        bookmark = self._find(bookmark_id)
        model = ui.SimpleStringModel(bookmark["name"])
        def rename():
            self._writable()
            name = model.as_string.strip()
            if not name or len(name) > lib.MAX_NAME_LENGTH:
                raise ValueError("Enter a name with 1–80 characters.")
            current = self._find(bookmark_id)
            current["name"] = lib.unique_name(name, self._bookmarks, current["scene_id"], excluding=bookmark_id)
            self._persist()
            self._refresh()
            self._close_dialog()
        self._open_dialog("Rename view", 150)
        with self._dialog.frame, ui.VStack(name="Root", spacing=10):
            ui.StringField(model=model, height=30)
            self._dialog_buttons(lambda: self._guard(rename), "Rename")

    def _delete(self, bookmark_id):
        self._writable()
        bookmark = next((b for b in self._bookmarks if b["id"] == bookmark_id), None)
        if bookmark is None:
            self._refresh()
            return
        task = self._capture_tasks.pop(bookmark_id, None)
        if task:
            task.cancel()
        old_thumbnail = bookmark.get("thumbnail")
        self._bookmarks = [b for b in self._bookmarks if b["id"] != bookmark_id]
        self._persist()
        self._discard_thumbnail(old_thumbnail)
        self._refresh()

    def _discard_thumbnail(self, filename):
        if filename and not any(b.get("thumbnail") == filename for b in self._bookmarks):
            # Filenames have already passed the managed-token validator.
            try:
                (self._cache / filename).unlink(missing_ok=True)
            except OSError:
                pass  # A texture still held by the renderer can be released later.

    def _change_scope(self, bookmark_id, scene):
        def change():
            self._writable()
            self._sync_scene()
            bookmark = self._find(bookmark_id)
            if scene and not self._scene["scene_id"]:
                raise ValueError("Open a scene first.")
            if scene and not lib.compatible(bookmark, self._scene):
                raise ValueError("Stage units or up axis differ.")
            bookmark["scene_id"] = self._scene["scene_id"] if scene else ""
            bookmark["scene_name"] = self._scene["scene_name"] if scene else ""
            bookmark["name"] = lib.unique_name(bookmark["name"], self._bookmarks,
                                               bookmark["scene_id"], excluding=bookmark_id)
            self._persist()
            self._refresh()
        self._guard(change)

    def _capture_active_view(self):
        viewport = get_active_viewport()
        stage = omni.usd.get_context().get_stage()
        if viewport is None or stage is None:
            raise ValueError("Open a scene and a viewport first.")
        path = str(viewport.get_active_camera() or "/OmniverseKit_Persp")
        camera = stage.GetPrimAtPath(path)
        if not camera.IsValid() or not camera.IsA(UsdGeom.Camera):
            raise ValueError("The active camera is unavailable.")
        world = UsdGeom.Xformable(camera).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        eye = world.ExtractTranslation()
        attribute = camera.GetAttribute("omni:kit:centerOfInterest")
        center = attribute.Get() if attribute else None
        local = Gf.Vec3d(*center) if center is not None else Gf.Vec3d(0, 0, -10)
        if local.GetLength() < 1e-8:
            local = Gf.Vec3d(0, 0, -10)
        target = world.Transform(local)
        q = Gf.Transform(world).GetRotation().GetQuat().GetNormalized()
        return dict(camera_path=path, eye=list(eye), target=list(target),
                    orientation=[float(q.GetReal()), *[float(v) for v in q.GetImaginary()]])

    def _pose(self, bookmark):
        q = bookmark.get("orientation")
        if q is None:
            up = Gf.Vec3d(0, 0, 1) if self._scene["up_axis"] == "Z" else Gf.Vec3d(0, 1, 0)
            direction = Gf.Vec3d(*bookmark["target"]) - Gf.Vec3d(*bookmark["eye"])
            if abs(Gf.Dot(direction.GetNormalized(), up)) > 0.9999:
                up = Gf.Vec3d(1, 0, 0)
            matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*bookmark["eye"]), Gf.Vec3d(*bookmark["target"]), up).GetInverse()
            rotation = Gf.Transform(matrix).GetRotation().GetQuat().GetNormalized()
            q = [rotation.GetReal(), *rotation.GetImaginary()]
        matrix = Gf.Matrix4d().SetRotate(Gf.Quatd(q[0], Gf.Vec3d(*q[1:])))
        matrix.SetTranslateOnly(Gf.Vec3d(*bookmark["eye"]))
        local = matrix.GetInverse().Transform(Gf.Vec3d(*bookmark["target"]))
        return dict(eye=bookmark["eye"], orientation=q, local=list(local))

    def _apply_pose(self, viewport, path, pose):
        stage = omni.usd.get_context().get_stage()
        camera = UsdGeom.Camera(stage.GetPrimAtPath(path))
        if not camera:
            raise ValueError("The bookmarked camera was removed.")
        q = pose["orientation"]
        world = Gf.Matrix4d().SetRotate(Gf.Quatd(q[0], Gf.Vec3d(*q[1:])))
        world.SetTranslateOnly(Gf.Vec3d(*pose["eye"]))
        parent = camera.ComputeParentToWorldTransform(Usd.TimeCode.Default())
        local = world * parent.GetInverse()
        center = [0.0 if abs(v) < 1e-12 else v for v in pose["local"]]
        # Built-in cameras have stronger session-layer opinions. Writing their
        # orbit center into the root layer silently leaves the old target active.
        edit_target = stage.GetSessionLayer() if path.startswith("/OmniverseKit_") else stage.GetEditTarget()
        with Usd.EditContext(stage, edit_target):
            camera.GetPrim().CreateAttribute("omni:kit:centerOfInterest", Sdf.ValueTypeNames.Vector3d).Set(Gf.Vec3d(*center))
            omni.kit.commands.create("TransformPrimCommand", path=path, new_transform_matrix=local,
                old_transform_matrix=camera.ComputeLocalToWorldTransform(Usd.TimeCode.Default()) * parent.GetInverse(),
                time_code=Usd.TimeCode.Default(), usd_context_name=viewport.usd_context_name).do()

    def _on_restore_clicked(self, bookmark_id):
        def restore():
            self._sync_scene()
            bookmark = self._find(bookmark_id)
            if not lib.compatible(bookmark, self._scene):
                raise ValueError("This view uses different stage units or an up axis.")
            if bookmark["scene_id"] not in ("", self._scene["scene_id"]):
                stage_id = self._stage_id
                def confirmed_restore():
                    self._sync_scene()
                    if self._stage_id != stage_id:
                        raise ValueError("The scene changed. Select the view again.")
                    self._restore_view(bookmark)
                self._confirm("Different scene", f'This view belongs to {bookmark["scene_name"] or "another scene"}. Restore here?',
                              confirmed_restore, "Restore")
            else:
                self._restore_view(bookmark)
        self._guard(restore)

    def _restore_view(self, bookmark, smooth=None):
        self._sync_scene()
        if not lib.compatible(bookmark, self._scene):
            raise ValueError("This view uses different stage units or an up axis.")
        self._stop()
        for task in self._capture_tasks.values():
            task.cancel()
        viewport = get_active_viewport()
        stage = omni.usd.get_context().get_stage()
        if viewport is None or stage is None:
            raise ValueError("Open a scene and a viewport first.")
        start = self._pose(self._capture_active_view())
        prim = stage.GetPrimAtPath(bookmark["camera_path"])
        fallback = not (prim.IsValid() and prim.IsA(UsdGeom.Camera))
        path = "/OmniverseKit_Persp" if fallback else bookmark["camera_path"]
        viewport.set_active_camera(path)
        end = self._pose(bookmark)
        fly = self._fly_model.as_bool if smooth is None else smooth
        if fly:
            self._apply_pose(viewport, path, start)
            self._transition = dict(viewport=viewport, path=path, start=start, end=end,
                                    last=self._capture_active_view(), began=time.monotonic(),
                                    duration=self._duration(), stage_id=self._stage_id)
            self._stop_button.visible = True
        else:
            self._apply_pose(viewport, path, end)
        self._set_status("Restoring on Perspective" if fallback else bookmark["name"])
        return fallback

    def _stop(self):
        self._transition = None
        if hasattr(self, "_stop_button"):
            self._stop_button.visible = False

    def _sync_scene(self):
        stage_id = omni.usd.get_context().get_stage_id()
        scene = self._scene_info()
        if stage_id == self._stage_id and scene == self._scene:
            return
        self._stop()
        for task in self._capture_tasks.values():
            task.cancel()
        # Saving an anonymous stage assigns a filename without changing its stage.
        if (not self._storage_error and stage_id == self._stage_id and self._scene["scene_id"].startswith("anon:")
                and scene["scene_id"] and not scene["scene_id"].startswith("anon:")):
            for bookmark in self._bookmarks:
                if bookmark["scene_id"] == self._scene["scene_id"]:
                    bookmark["scene_id"], bookmark["scene_name"] = scene["scene_id"], scene["scene_name"]
            self._persist()
        self._scene, self._stage_id = scene, stage_id
        self._refresh()

    def _on_stage_event(self, event):
        if not self._alive:
            return
        if event.type == int(omni.usd.StageEventType.SAVING):
            self._pending_save = dict(self._scene)
        elif event.type == int(omni.usd.StageEventType.SAVED):
            previous, self._pending_save = self._pending_save, None
            scene = self._scene_info()
            if (previous and previous["scene_id"].startswith("anon:") and scene["scene_id"]
                    and not scene["scene_id"].startswith("anon:")):
                def migrate():
                    for bookmark in self._bookmarks:
                        if bookmark["scene_id"] == previous["scene_id"]:
                            bookmark["scene_id"], bookmark["scene_name"] = scene["scene_id"], scene["scene_name"]
                    self._persist()
                    self._scene = scene
                    self._stage_id = omni.usd.get_context().get_stage_id()
                    self._refresh()
                self._guard(migrate)

    def _on_update(self, _event):
        if not self._alive:
            return
        try:
            self._sync_scene()
            if self._bookmark_frame is not None:
                # Fixed-width cards can temporarily report their old minimum
                # content width while the parent window is being narrowed.
                # Cap that stale value by the actual panel's available width.
                width = min(self._bookmark_frame.computed_width, max(1, self._window.width - 24))
                if width > 30:
                    compact = width < 380
                    if compact != self._compact_toolbar:
                        self._compact_toolbar = compact
                        self._toolbar_frame.clear()
                        with self._toolbar_frame:
                            self._build_toolbar()
                        self._refresh()
                    columns = max(1, int((width + GUTTER) / (190 + GUTTER)))
                    card_width = max(100, (width - GUTTER * (columns - 1)) / columns)
                    if columns != self._columns or abs(card_width - self._card_width) > 3:
                        self._columns, self._card_width = columns, card_width
                        self._needs_refresh = True
                if self._needs_refresh:
                    self._rebuild_bookmarks()
            flight = self._transition
            if not flight:
                return
            viewport = flight["viewport"]
            if (omni.usd.get_context().get_stage_id() != flight["stage_id"] or
                    str(viewport.get_active_camera()) != flight["path"] or
                    not lib.same_view(self._capture_active_view(), flight["last"])):
                self._stop()  # User navigation and camera changes always win.
                return
            t = min(1.0, (time.monotonic() - flight["began"]) / flight["duration"])
            eased = lib.smoothstep(t)
            start, end = flight["start"], flight["end"]
            pose = dict(eye=lib.lerp(start["eye"], end["eye"], eased),
                        orientation=lib.slerp(start["orientation"], end["orientation"], eased),
                        local=lib.lerp(start["local"], end["local"], eased))
            self._apply_pose(viewport, flight["path"], end if t >= 1 else pose)
            flight["last"] = self._capture_active_view()
            if t >= 1:
                self._stop()
        except Exception as error:
            self._stop()
            self._set_status(str(error), error=True)

    def _request_thumbnail(self, bookmark_id):
        previous = self._capture_tasks.get(bookmark_id)
        if previous:
            previous.cancel()
        task = asyncio.ensure_future(self._capture_thumbnail(bookmark_id))
        self._capture_tasks[bookmark_id] = task
        self._refresh()
        def finished(done):
            if self._capture_tasks.get(bookmark_id) is done:
                self._capture_tasks.pop(bookmark_id, None)
                if self._alive:
                    self._refresh()
        task.add_done_callback(finished)

    async def _capture_thumbnail(self, bookmark_id):
        token = lib.new_id()
        temporary = self._cache / (token + ".capture.png")
        try:
            bookmark = self._find(bookmark_id)
            expected, stage_id = self._capture_active_view(), self._stage_id
            expected_bookmark = bookmark
            stage = omni.usd.get_context().get_stage()
            stored = stage.GetPrimAtPath(bookmark["camera_path"])
            if (expected["camera_path"] == "/OmniverseKit_Persp" and
                    not (stored.IsValid() and stored.IsA(UsdGeom.Camera))):
                expected_bookmark = dict(bookmark, camera_path=expected["camera_path"])
            if not lib.same_view(expected, expected_bookmark):
                return
            viewport = get_active_viewport()
            capture = capture_viewport_to_file(viewport, str(temporary))
            result = await asyncio.wait_for(capture.wait_for_result(), timeout=15)
            if not result:
                raise RuntimeError("The viewport did not return a color frame.")
            # A completed viewport delegate can still have an image encode in flight.
            omni.kit.renderer_capture.acquire_renderer_capture_interface().wait_async_capture()
            if not self._alive or stage_id != self._stage_id or not lib.same_view(self._capture_active_view(), expected):
                return  # Do not attach a different camera's frame to the saved view.
            with Image.open(temporary) as image:
                image.load()
                thumb = ImageOps.pad(image.convert("RGB"), (384, 216), color=(33, 35, 39),
                                     method=Image.Resampling.LANCZOS)
                output = io.BytesIO()
                thumb.save(output, format="PNG", optimize=True)
            data = lib.png_bytes(output.getvalue())
            filename = token + ".png"
            (self._cache / filename).write_bytes(data)
            current = self._find(bookmark_id)
            old_thumbnail = current.get("thumbnail")
            current["thumbnail"] = filename
            self._persist()
            self._discard_thumbnail(old_thumbnail)
            self._refresh()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            carb.log_warn(f"[{EXTENSION_ID}] Thumbnail unavailable: {error}")
            if self._alive:
                self._set_status("View saved; preview unavailable")
        finally:
            temporary.unlink(missing_ok=True)

    def _refresh_thumbnail(self, bookmark_id):
        def refresh():
            self._writable()
            self._sync_scene()
            bookmark = self._find(bookmark_id)
            if bookmark["scene_id"] not in ("", self._scene["scene_id"]):
                raise ValueError("Open this view's scene to refresh its preview.")
            self._restore_view(bookmark, smooth=False)
            self._request_thumbnail(bookmark_id)
        self._guard(refresh)

    def _open_dialog(self, title, height=170):
        self._close_dialog()
        self._dialog = ui.Window(title, width=400, height=height,
                                 flags=ui.WINDOW_FLAGS_NO_DOCKING | ui.WINDOW_FLAGS_NO_COLLAPSE)
        self._dialog.frame.style = STYLE

    def _close_dialog(self):
        if self._dialog:
            dialog = self._dialog
            self._dialog = None
            _retire_window(dialog)

    def _dialog_buttons(self, action, label):
        with ui.HStack(height=30, spacing=8):
            ui.Spacer()
            ui.Button("Cancel", width=85, clicked_fn=self._close_dialog)
            ui.Button(label, width=95, clicked_fn=action)

    def _confirm(self, title, message, action, label="Continue"):
        self._open_dialog(title, 170)
        def accept():
            self._close_dialog()
            self._guard(action)
        with self._dialog.frame, ui.VStack(name="Root", spacing=12):
            ui.Label(message, word_wrap=True)
            self._dialog_buttons(accept, label)

    def _file_picker(self, exporting):
        self._guard(self._writable)
        if self._storage_error:
            return
        from omni.kit.window.filepicker import FilePickerDialog
        if self._picker:
            _retire_window(self._picker)
            self._picker = None
        # Snapshot the selected collection, even if the stage changes in the picker.
        bookmarks = copy.deepcopy(self._visible_bookmarks()) if exporting else None
        def selected(filename, directory):
            def apply():
                path = self._local_path(filename, directory)
                if exporting and path.suffix.lower() != ".json":
                    path = path.with_suffix(".json")
                elif not exporting and path.suffix.lower() != ".json":
                    raise ValueError("Choose a Camera Bookmarks JSON file.")
                self._picker.hide()
                if exporting:
                    text = lib.export_document(bookmarks, self._cache)
                    if path.exists():
                        self._confirm("Replace file", f'Replace "{path.name}"?',
                                      lambda: self._write_export(path, text), "Replace")
                    else:
                        self._write_export(path, text)
                else:
                    self._read_import(path)
            self._guard(apply)
        self._picker = FilePickerDialog("Export views" if exporting else "Import views",
            width=850, height=560, apply_button_label="Export" if exporting else "Import",
            click_apply_handler=selected)
        if exporting:
            self._picker.set_filename("camera-bookmarks.json")
        self._picker.show()

    @staticmethod
    def _local_path(filename, directory):
        if not filename:
            raise ValueError("Choose a JSON file.")
        directory = str(directory)
        if directory.lower().startswith("file:"):
            parsed = urlsplit(directory)
            directory = unquote(parsed.path)
            if parsed.netloc:
                directory = "//" + parsed.netloc + directory
            elif len(directory) > 2 and directory[0] == "/" and directory[2] == ":":
                directory = directory[1:]
        elif "://" in directory or "://" in filename:
            raise ValueError("Choose a local JSON file.")
        return Path(directory) / filename

    def _write_export(self, path, text):
        # Replace only the selected file, atomically, after overwrite confirmation.
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=".camera-bookmarks-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(text)
            os.replace(temporary, path)
            self._set_status("Exported views")
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)

    def _read_import(self, path):
        if path.stat().st_size > lib.MAX_TRANSFER_BYTES:
            raise ValueError("Choose a JSON library smaller than 32 MB.")
        incoming, images = lib.read_transfer(path.read_bytes())
        # Decode before importing anything; never show unvalidated image data.
        for data in images.values():
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
        scene_id = self._stage_id
        self._open_dialog("Import views", 180)
        with self._dialog.frame, ui.VStack(name="Root", spacing=12):
            ui.Label(f"{len(incoming)} views", height=24)
            with ui.HStack(height=28, spacing=8):
                ui.Label("Add to", width=55)
                destination = ui.ComboBox(0, "This scene", "Global", "Original scenes")
            def apply():
                if self._stage_id != scene_id:
                    raise ValueError("The scene changed. Open the import again.")
                mode = ("scene", "global", "original")[destination.model.get_item_value_model().as_int]
                self._apply_import(incoming, images, mode)
                self._close_dialog()
            self._dialog_buttons(lambda: self._guard(apply), "Import")

    def _apply_import(self, incoming, images, destination):
        self._writable()
        output, imported = lib.prepare_import(self._bookmarks, incoming, self._scene, destination)
        for source_id, bookmark in imported:
            if source_id in images:
                filename = lib.new_id() + ".png"
                with Image.open(io.BytesIO(images[source_id])) as image:
                    image.load()
                    thumb = ImageOps.pad(image.convert("RGB"), (384, 216),
                                         method=Image.Resampling.LANCZOS, color=(33, 35, 39))
                    output_image = io.BytesIO()
                    thumb.save(output_image, format="PNG", optimize=True)
                (self._cache / filename).write_bytes(lib.png_bytes(output_image.getvalue()))
                bookmark["thumbnail"] = filename
        self._bookmarks = output
        self._persist()
        self._refresh()
        self._set_status(f"Imported {len(imported)} views")
