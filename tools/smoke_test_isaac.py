# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Isolated Isaac Sim integration check. Run with Isaac Sim's python.bat.

Does not connect to, replace, or save a stage in any already running simulator.
Uses a temporary stage, thumbnail cache, and non-persistent Kit settings.
"""

import argparse
import asyncio
import json
import math
from pathlib import Path
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument("--visible", action="store_true", help="Render the actual native UI and viewport captures")
args, _ = parser.parse_known_args()
if not args.visible:
    parser.error("This native UI integration check requires --visible so the viewport can render thumbnails.")
from isaacsim import SimulationApp

app = SimulationApp({"headless": not args.visible, "hide_ui": False, "fast_shutdown": True,
                     "width": 1440, "height": 900, "renderer": "RaytracedLighting",
                     "extra_args": ["--/app/settings/persistent=false", "--/app/settings/loadUserConfig=false",
                                    "--/app/settings/saveUserConfig=false", "--/app/window/title=Camera Bookmarks QA"]})

import carb.settings
import omni.kit.app
import omni.ui as ui
import omni.usd
from pxr import Gf, Usd, UsdGeom, UsdLux
from isaacsim.core.utils.extensions import enable_extension
from omni.kit.viewport.utility import create_viewport_window, get_active_viewport
from omni.kit.viewport.utility.camera_state import ViewportCameraState

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "exts/steward.isaac.camera_bookmarks"))
enable_extension("omni.kit.window.filepicker")
enable_extension("omni.kit.pip_archive")
enable_extension("omni.kit.ui_test")
import omni.kit.ui_test as ui_test
from steward.isaac.camera_bookmarks.extension import CameraBookmarksExtension, SETTINGS_PATH, EXTENSION_ID, ICON_DIR
from steward.isaac.camera_bookmarks import library as lib

temporary = tempfile.TemporaryDirectory(prefix="camera-bookmarks-qa-")
cache = Path(temporary.name) / "thumbnails"
settings = carb.settings.get_settings()
settings.set_string(f"/exts/{EXTENSION_ID}/thumbnail_directory", str(cache))
settings.set_string(SETTINGS_PATH, json.dumps({"schema_version": 1, "bookmarks": [
    dict(name="Legacy", camera_path="/OmniverseKit_Persp", eye=[4, 3, 3], target=[0, 0, 0])]}))
settings.set_bool(f"/persistent/exts/{EXTENSION_ID}/fly", True)
settings.set_float(f"/persistent/exts/{EXTENSION_ID}/duration", .25)
extension = None
passed = False
manager = omni.kit.app.get_app().get_extension_manager()
manager.add_path(str(ROOT / "exts"))


def start_extension():
    """Use Kit's actual lifecycle, as when enabling the installed extension."""
    assert manager.set_extension_enabled_immediate(EXTENSION_ID, True)
    from omni.ext._impl import _internal
    enabled_id = manager.get_enabled_extension_id(EXTENSION_ID)
    # Test-only introspection; production code does not depend on Kit internals.
    instances = _internal._extensions[enabled_id]._started_extensions
    return next(instance for instance, _ in instances
                if type(instance).__name__ == "CameraBookmarksExtension")


def stop_extension():
    manager.set_extension_enabled_immediate(EXTENSION_ID, False)
    updates(4)  # Finish deferred container cleanup before re-enabling it.


def updates(count=10):
    for _ in range(count):
        app.update()


def wait_until(predicate, seconds=25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        if predicate():
            return
    raise AssertionError("Timed out waiting for integration result")


def widgets(root):
    """Inspect the rendered native tree, not just the extension's Python data."""
    yield root
    for child in ui.Inspector.get_children(root):
        yield from widgets(child)


def button(root, text):
    return next(w for w in widgets(root) if isinstance(w, ui.Button) and w.text == text)


def click(widget):
    """Deliver a real click during Kit's UI event processing."""
    position = ui_test.Vec2(widget.screen_position_x + widget.computed_width / 2,
                            widget.screen_position_y + widget.computed_height / 2)
    task = asyncio.ensure_future(ui_test.emulate_mouse_move_and_click(position, human_delay_speed=1))
    wait_until(task.done)
    task.result()
    updates(5)


def rendered_names():
    names = {b["name"] for b in extension._visible_bookmarks()}
    return [w.text for w in widgets(extension._bookmark_frame)
            if isinstance(w, (ui.Button, ui.Label)) and w.text in names
            and w.computed_width > 0 and w.computed_height > 0]


def identified(root, identifier):
    return next(w for w in widgets(root) if getattr(w, "identifier", "") == identifier)


def capture_panel(name):
    """Capture real rendered pixels, not a mock-up of the layout."""
    import omni.appwindow
    import omni.kit.renderer_capture
    from PIL import Image
    updates(10)  # Let raster invalidation and layout changes finish drawing.
    window = omni.appwindow.get_default_app_window()
    capture = omni.kit.renderer_capture.acquire_renderer_capture_interface()
    screenshot = ROOT / f"dist/camera-bookmarks-{name}-qa.png"
    capture.capture_next_frame_swapchain(str(screenshot), window)
    updates(5)
    capture.wait_async_capture(window)
    assert screenshot.is_file()
    with Image.open(screenshot) as image:
        image.crop((40, 60, 560, 670)).save(ROOT / f"dist/camera-bookmarks-{name}-panel.png")
    return screenshot


try:
    context = omni.usd.get_context()
    context.new_stage()
    stage = context.get_stage()
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    cube = UsdGeom.Cube.Define(stage, "/World/Cube")
    cube.CreateDisplayColorAttr().Set([(0.25, .65, .5)])
    light = UsdLux.DomeLight.Define(stage, "/World/Light")
    light.CreateIntensityAttr(1000)
    view = get_active_viewport()
    if view is None:
        viewport_window = create_viewport_window("QA viewport", width=960, height=540,
                                                 camera_path="/OmniverseKit_Persp")
        view = viewport_window.viewport_api
    view.set_active_camera("/OmniverseKit_Persp")
    view.fill_frame = False
    view.resolution = (640, 360)  # Keep QA GPU usage modest beside an open user scene.
    view.updates_enabled = True
    updates(12)  # Let Kit create its own built-in camera transform stack.
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        state = ViewportCameraState("/OmniverseKit_Persp", view)
        state.set_position_world(Gf.Vec3d(4, 3, 3), False)
        state.set_target_world(Gf.Vec3d(0), True)
    extension = start_extension()
    updates(25)
    assert len(extension._bookmarks) == 1 and not extension._bookmarks[0]["scene_id"]
    assert settings.get(SETTINGS_PATH + "_backup")
    print("PASS: legacy migration and backup", flush=True)
    # Match the user's docked panel, exercising real UI events and rendered results.
    dock = ui.Window("QA dock", width=560, height=650)
    updates(3)
    ui.Workspace.get_window("Camera Bookmarks").dock_in(ui.Workspace.get_window("QA dock"), ui.DockPosition.SAME)
    ui.Workspace.get_window("Camera Bookmarks").focus()
    updates(8)
    assert not extension._bookmark_frame.has_build_fn(), "Gallery must not rely on clipped lazy draws"
    click(identified(extension._window.frame, "list_button"))
    assert not extension._gallery
    assert button(extension._bookmark_frame, "Restore")
    click(identified(extension._window.frame, "gallery_button"))
    assert extension._gallery and rendered_names() == ["Legacy"], (extension._gallery, rendered_names())
    extension._name_model.set_value("Delete regression")
    click(button(extension._window.frame, "Save view"))
    wait_until(lambda: not extension._capture_tasks)
    doomed = extension._bookmarks[-1]
    assert doomed["name"] == "Delete regression" and "Delete regression" in rendered_names()
    extension._confirm("Delete view", 'Delete "Delete regression"?',
                       lambda: extension._delete(doomed["id"]), "Delete")
    updates(4)
    click(button(extension._dialog.frame, "Delete"))
    assert extension._dialog is None
    assert len(extension._bookmarks) == 1 and rendered_names() == ["Legacy"]
    assert extension._status_label.text == "1 views"
    # Late input from a retired card must not resurrect it or throw into omni.ui.
    extension._show_actions(doomed["id"])
    extension._delete(doomed["id"])
    updates(3)
    assert len(extension._bookmarks) == 1 and rendered_names() == ["Legacy"]
    assert any(isinstance(w, ui.Label) and w.text == "Animate" for w in widgets(extension._window.frame))
    assert not any(isinstance(w, ui.Label) and w.text == "Fly" for w in widgets(extension._window.frame))
    ui.Workspace.get_window("Camera Bookmarks").undock()
    dock.destroy()
    # Keep the test panel off the viewport while taking snapshots. Kit may
    # cull viewport rendering when a floating panel completely obscures it.
    extension._window.position_x, extension._window.position_y = 820, 60
    updates(40)
    print("PASS: docked Gallery/List, Save, and confirmed Delete through real UI clicks", flush=True)
    extension._name_model.set_value("Warehouse overview")
    extension._on_save_clicked()
    saved = extension._bookmarks[-1]
    assert saved["name"] == "Warehouse overview" and saved["scene_id"].startswith("anon:")
    wait_until(lambda: not extension._capture_tasks)
    assert "thumbnail" in saved, "Viewport snapshot did not produce a thumbnail"
    from PIL import Image
    with Image.open(cache / saved["thumbnail"]) as preview:
        assert preview.size == (384, 216)
        assert any(high - low > 20 for low, high in preview.getextrema()), "Snapshot is blank"
    print("PASS: actual viewport snapshot and gallery", flush=True)
    burst = []
    for name in ("Quick save A", "Quick save B"):
        extension._name_model.set_value(name)
        extension._on_save_clicked()
        burst.append(extension._bookmarks[-1])
    wait_until(lambda: not extension._capture_tasks)
    assert all(item.get("thumbnail") and (cache / item["thumbnail"]).is_file() for item in burst)
    for item in burst:
        extension._delete(item["id"])
    updates(4)
    print("PASS: consecutive saves keep both preview captures", flush=True)
    moved = lib.validate_bookmark(dict(saved, id=lib.new_id(), name="Close-up", eye=[2, -3, 2], target=[0, 0, 0]))
    moved.pop("orientation", None)
    extension._bookmarks.append(moved)
    extension._restore_view(moved, smooth=False)
    extension._refresh()
    updates(5)
    # Click the actual title button, not the controller method, to start motion.
    click(button(extension._bookmark_frame, saved["name"]))
    wait_until(lambda: extension._transition is None)
    actual = extension._capture_active_view()
    assert math.dist(actual["eye"], saved["eye"]) < 1e-6, (actual, saved)
    assert math.dist(actual["target"], saved["target"]) < 1e-6
    print("PASS: bookmark title click animates to the exact saved pose while paused", flush=True)
    extension._restore_view(moved, smooth=False)
    updates(3)
    thumbnail = next(w for w in widgets(extension._bookmark_frame)
                     if getattr(w, "identifier", "") == f'bookmark_thumbnail_{saved["id"]}')
    click(thumbnail)
    wait_until(lambda: extension._transition is None)
    assert lib.same_view(extension._capture_active_view(), saved), "Thumbnail left-click did not restore the view"
    print("PASS: thumbnail's native button click restores the saved camera", flush=True)
    click(identified(extension._bookmark_frame, f'bookmark_actions_{saved["id"]}'))
    assert extension._menu and extension._menu.visible, "Bookmark actions icon did not open the menu"
    extension._menu.hide()
    print("PASS: the actions icon opens the context menu separately from thumbnail restore", flush=True)
    extension._restore_view(moved, smooth=True)
    manual = extension._pose(dict(saved, eye=[9, 8, 7]))
    extension._apply_pose(view, "/OmniverseKit_Persp", manual)
    updates(2)
    assert extension._transition is None
    assert math.dist(extension._capture_active_view()["eye"], [9, 8, 7]) < 1e-6
    print("PASS: user navigation cancels the flight", flush=True)
    extension._restore_view(saved, smooth=False)
    extension._set_layout(False)
    updates(5)
    extension._set_layout(True)
    updates(5)
    transfer = lib.export_document([saved], cache)
    incoming, images = lib.read_transfer(transfer.encode())
    extension._apply_import(incoming, images, "scene")
    saved = extension._find(saved["id"])
    moved = extension._find(moved["id"])
    assert extension._bookmarks[-1]["name"] == "Warehouse overview (2)"
    assert (cache / extension._bookmarks[-1]["thumbnail"]).is_file()
    print("PASS: portable image round-trip and non-destructive duplicate naming", flush=True)
    extension._refresh_thumbnail(saved["id"])
    wait_until(lambda: not extension._capture_tasks)
    extension._show_actions(saved["id"])
    updates(2)
    extension._menu.hide()
    print("PASS: thumbnail refresh and action menu", flush=True)
    previous_thumbnail = saved["thumbnail"]
    extension._on_update_clicked(saved["id"])
    wait_until(lambda: not extension._capture_tasks)
    assert saved.get("thumbnail") and saved["thumbnail"] != previous_thumbnail
    assert not (cache / previous_thumbnail).exists()
    print("PASS: Update replaces the preview and releases the old cached image", flush=True)
    parent = UsdGeom.Xform.Define(stage, "/World/CameraMount")
    parent.AddTranslateOp().Set(Gf.Vec3d(3, 4, 2))
    parent.AddRotateZOp().Set(35)
    child = UsdGeom.Camera.Define(stage, "/World/CameraMount/Camera")
    child.AddTransformOp().Set(Gf.Matrix4d(1))
    mounted = dict(saved, camera_path=str(child.GetPath()))
    extension._restore_view(mounted, smooth=False)
    actual = extension._capture_active_view()
    assert math.dist(actual["eye"], saved["eye"]) < 1e-6
    assert math.dist(actual["target"], saved["target"]) < 1e-6
    extension._restore_view(dict(saved, camera_path="/World/MissingCamera"), smooth=False)
    assert str(view.get_active_camera()) == "/OmniverseKit_Persp"
    print("PASS: transformed-parent USD Camera and missing-camera fallback", flush=True)
    mounted_goal = dict(mounted, eye=[5, -3, 4])
    extension._restore_view(mounted_goal, smooth=True)
    wait_until(lambda: extension._transition is None)
    assert lib.same_view(extension._capture_active_view(), mounted_goal)
    extension._restore_view(saved, smooth=False)
    q = Gf.Quatd(saved["orientation"][0], Gf.Vec3d(*saved["orientation"][1:]))
    q = (q * Gf.Quatd(math.cos(.2), Gf.Vec3d(0, 0, math.sin(.2)))).GetNormalized()
    rolled = dict(saved, orientation=[q.GetReal(), *q.GetImaginary()])
    extension._restore_view(rolled, smooth=False)
    updates(3)
    assert lib.same_view(extension._capture_active_view(), rolled)
    print("PASS: parented-camera flight and independent camera roll", flush=True)
    extension._restore_view(moved, smooth=True)
    extension._restore_view(saved, smooth=True)
    wait_until(lambda: extension._transition is None)
    assert math.dist(extension._capture_active_view()["eye"], saved["eye"]) < 1e-6
    print("PASS: a second restore replaces the first flight", flush=True)
    extension._window.width = 340
    updates(8)
    assert extension._columns == 1, extension._columns
    assert extension._compact_toolbar
    extension._scope_combo.model.get_item_value_model().set_value(2)
    updates(3)
    extension._window.width = 760
    updates(8)
    assert extension._columns >= 3, extension._columns
    assert extension._scope() == "all", "Resizing lost the selected collection"
    extension._scope_combo.model.get_item_value_model().set_value(0)
    extension._window.width = 520
    updates(8)
    print("PASS: responsive gallery at narrow and wide panel sizes", flush=True)
    export_path = Path(temporary.name) / "views.json"
    extension._write_export(export_path, lib.export_document([saved], cache))
    extension._read_import(export_path)
    updates(2)
    assert extension._dialog
    extension._close_dialog()
    extension._file_picker(True)
    updates(3)
    extension._picker.hide()
    print("PASS: native file picker and import destination dialog", flush=True)
    # Fill legacy/moved placeholders using real refresh operations for the UI check.
    for item in (extension._bookmarks[0], moved):
        extension._refresh_thumbnail(item["id"])
        wait_until(lambda: not extension._capture_tasks)
        current_item = extension._find(item["id"])
        assert current_item.get("thumbnail")
    extension._restore_view(saved, smooth=False)
    count = len(extension._bookmarks)
    stop_extension()
    extension = start_extension()
    updates(5)
    assert len(extension._bookmarks) == count
    assert extension._bookmarks[1].get("thumbnail")
    print("PASS: extension reload preserves library and previews", flush=True)
    if args.visible:
        extension._window.position_x, extension._window.position_y = 40, 60
        updates(12)
        cards = [w for w in widgets(extension._bookmark_frame)
                 if getattr(w, "identifier", "").startswith("bookmark_card_")]
        assert len(cards) >= 2
        assert cards[1].screen_position_x - cards[0].screen_position_x - cards[0].computed_width >= 11
        toolbar = [identified(extension._window.frame, name) for name in
                   ("gallery_button", "list_button", "import_button", "export_button")]
        print("TOOLBAR BOUNDS:", [(type(w).__name__, w.computed_width, w.computed_height,
                                   w.screen_position_x, w.screen_position_y)
                                  for w in toolbar + [extension._scope_combo]], flush=True)
        capture_panel("gallery")
        assert all(Path(w.image_url).is_file() for w in toolbar)
        switcher = identified(extension._window.frame, "layout_switcher")
        assert abs(switcher.computed_width - 68) < 1
        assert abs(switcher.computed_height - 30) < 1
        assert all(w.text == "" and w.tooltip for w in toolbar[:2])
        assert extension._grid_button.checked and not extension._list_button.checked
        assert all(abs(w.computed_height - 24) < 1 for w in toolbar[:2])
        assert all(abs(w.computed_height - 30) < 1 for w in toolbar[2:] + [extension._scope_combo])
        center = extension._scope_combo.screen_position_y + extension._scope_combo.computed_height / 2
        assert all(abs(w.screen_position_y + w.computed_height / 2 - center) < 1 for w in toolbar + [switcher])
        assert button(extension._window.frame, "Save view").image_url.endswith("bookmark-plus.svg")
        screenshot = capture_panel("gallery")
        # Inspect rendered ink, not just matching widget rectangles. A 16px
        # image child can have correct Button bounds but still draw too high.
        with Image.open(screenshot) as pixels:
            rgb = pixels.convert("RGB")
            for widget in toolbar + [button(extension._window.frame, "Save view")]:
                x, y = round(widget.screen_position_x), round(widget.screen_position_y)
                h = round(widget.computed_height)
                left, right = (4, 20) if widget.text else (0, round(widget.computed_width))
                foreground_y = [iy for iy in range(h) for ix in range(left, right)
                                if min(rgb.getpixel((x + ix, y + iy))) > 180]
                assert foreground_y, f"Missing icon: {widget.tooltip}"
                ink_center = (min(foreground_y) + max(foreground_y) + 1) / 2
                assert abs(ink_center - h / 2) <= 1.5, (widget.tooltip, ink_center, h)
        print("PASS: icon-only segmented switcher and centered icon pixels", flush=True)
        extension._set_layout(False)
        updates(8)
        assert extension._list_button.checked and not extension._grid_button.checked
        rows = [w for w in widgets(extension._bookmark_frame)
                if getattr(w, "identifier", "").startswith("bookmark_row_")]
        restores = [w for w in widgets(extension._bookmark_frame)
                    if isinstance(w, ui.Button) and w.text == "Restore"]
        capture_panel("list")
        print("LIST BOUNDS:", [(row.screen_position_y, row.computed_height,
                                restore.screen_position_y, restore.computed_height)
                               for row, restore in zip(rows, restores)], flush=True)
        assert len(rows) == len(restores) >= 2
        assert len({round(w.screen_position_x, 1) for w in restores}) == 1
        assert all(abs(w.computed_height - 30) < 1 for w in restores)
        for row, restore in zip(rows, restores):
            assert abs(row.screen_position_y + row.computed_height / 2 -
                       restore.screen_position_y - restore.computed_height / 2) < 1
        checkbox = identified(extension._window.frame, "animate_checkbox")
        animate = next(w for w in widgets(extension._window.frame) if isinstance(w, ui.Label) and w.text == "Animate")
        print("FOOTER BOUNDS:", checkbox.screen_position_y, animate.screen_position_y,
              extension._window.height, extension._window.position_y, flush=True)
        assert checkbox.screen_position_y + checkbox.computed_height < extension._window.position_y + extension._window.height
        assert abs(checkbox.screen_position_y + checkbox.computed_height / 2 -
                   animate.screen_position_y - animate.computed_height / 2) < 1
        capture_panel("list")
        title = button(extension._bookmark_frame, "Warehouse overview")
        hover = asyncio.ensure_future(ui_test.emulate_mouse_move(ui_test.Vec2(
            title.screen_position_x + 30, title.screen_position_y + title.computed_height / 2)))
        wait_until(hover.done)
        hover.result()
        began = time.monotonic()
        wait_until(lambda: time.monotonic() - began > 1.5)
        capture_panel("tooltip")
        extension._show_actions(saved["id"])
        updates(3)
        assert sum(isinstance(w, ui.Separator) for w in widgets(extension._menu)) == 2
        extension._menu.hide()
        extension._set_layout(True)
        updates(4)
        print("PASS: real card gutters, toolbar bounds/icons, aligned list rows/footer, menu separators and UI captures", flush=True)
    # Saving the anonymous stage should attach its views to its new stable path.
    scene_file = Path(temporary.name) / "warehouse.usd"
    context.save_as_stage(str(scene_file))
    updates(8)
    assert extension._scene["scene_id"] == lib.scene_key(str(scene_file))
    assert all(not b["scene_id"].startswith("anon:") for b in extension._bookmarks)
    extension._scope_combo.model.get_item_value_model().set_value(2)
    updates(4)
    extension._show_actions(saved["id"])
    updates(3)
    menu_labels = [getattr(w, "text", "") for w in widgets(extension._menu)]
    assert "Open this level" in menu_labels, menu_labels
    capture_panel("menu")
    with patch("steward.isaac.camera_bookmarks.extension.kit_file.open_stage") as open_stage:
        click(next(w for w in widgets(extension._menu) if isinstance(w, ui.MenuItem) and w.text == "Open this level"))
        open_stage.assert_called_once_with(lib.scene_key(str(scene_file)))
    extension._menu.hide()
    extension._scope_combo.model.get_item_value_model().set_value(0)
    updates(3)
    print("PASS: All scenes Open this level dispatches through Kit's unsaved-changes-safe file workflow", flush=True)
    other_file = Path(temporary.name) / "other.usd"
    other_stage = Usd.Stage.CreateNew(str(other_file))
    UsdGeom.SetStageUpAxis(other_stage, "Z")
    UsdGeom.SetStageMetersPerUnit(other_stage, 1.0)
    other_stage.GetRootLayer().Save()
    extension._restore_view(saved, smooth=True)
    context.open_stage(str(other_file))
    updates(8)
    assert extension._transition is None
    assert len(extension._visible_bookmarks()) == 1  # Only the migrated Global view.
    print("PASS: Save As identity migration, scene filtering, and scene-change flight cancellation", flush=True)
    passed = True
    print("ALL ISAAC SIM INTEGRATION CHECKS PASSED", flush=True)
except Exception:
    traceback.print_exc()
    print("ISAAC SIM INTEGRATION CHECK FAILED", flush=True)
finally:
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist/camera-bookmarks-smoke-result.json").write_text(json.dumps({"passed": passed}), encoding="utf-8")
    if extension:
        stop_extension()
    # Temporary cache cleanup only; persistent user files were never used.
    try:
        temporary.cleanup()
    except PermissionError:
        pass
    if not passed:
        import os
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)  # Kit's fast shutdown otherwise replaces failure exit codes.
    app.close()
sys.exit(0 if passed else 1)
