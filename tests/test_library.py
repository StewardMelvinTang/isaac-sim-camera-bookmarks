# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Steward Melvin Tang

"""Run with python -m unittest discover -s tests -v; Kit is not needed."""

import base64
import copy
import importlib.util
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

SOURCE = Path(__file__).resolve().parents[1] / "exts/steward.isaac.camera_bookmarks/steward/isaac/camera_bookmarks/library.py"
spec = importlib.util.spec_from_file_location("bookmark_library", SOURCE)
lib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)


def bookmark(**overrides):
    result = dict(id="a" * 32, name="Overview", camera_path="/OmniverseKit_Persp",
                  eye=[1, 2, 3], target=[0, 0, 0], scene_id="", scene_name="")
    result.update(overrides)
    return result


SCENE = dict(scene_id="d:/warehouse.usd", scene_name="warehouse.usd", up_axis="Z", meters_per_unit=1.0)


def png():
    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(b"\0\xff\0\0")) + chunk(b"IEND", b""))


class LibraryTests(unittest.TestCase):
    def test_reopen_saved_usd_scenes(self):
        for scene in ("D:/Scenes/warehouse.usd", "file:///D:/Scenes/warehouse.usda",
                      "//server/scenes/test.usdc", "/tmp/test.usdz",
                      "https://example.org/assets/hospital.usd?version=1",
                      "omniverse://localhost/Scenes/factory.usd"):
            with self.subTest(scene=scene):
                self.assertEqual(lib.scene_open_target(scene), lib.scene_key(scene))

    def test_do_not_reopen_unsaved_or_non_scene_uris(self):
        for scene in ("", "anon:012:scene.usd", "relative.usd", "javascript:alert(1)",
                      "https://example.org/script.py", "custom://server/test.usd",
                      "D:/test.usd\n", "https:///test.usd", "https://[bad/test.usd"):
            with self.subTest(scene=scene):
                self.assertIsNone(lib.scene_open_target(scene))

    def test_v1_migrates_to_global_with_id(self):
        legacy = {k: v for k, v in bookmark().items() if k not in ("id", "scene_id", "scene_name")}
        result = lib.load_document(dict(schema_version=1, bookmarks=[legacy]))[0]
        self.assertEqual(result["scene_id"], "")
        self.assertEqual(len(result["id"]), 32)
        self.assertEqual(result["eye"], [1., 2., 3.])

    def test_unsupported_schema_rejected(self):
        for version in (3, -1, True, "2"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                lib.load_document(dict(schema_version=version, bookmarks=[]))

    def test_invalid_saved_records_are_skipped(self):
        result = lib.load_document(dict(bookmarks=[{}, bookmark(), None]))
        self.assertEqual(len(result), 1)

    def test_invalid_import_is_atomic(self):
        with self.assertRaises(ValueError):
            lib.read_transfer(json.dumps(dict(bookmarks=[bookmark(), {}])).encode())

    def test_all_floats_must_be_finite(self):
        for bad in (float("nan"), float("inf"), -float("inf"), True, "1", 1e20):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lib.validate_bookmark(bookmark(eye=[bad, 0, 0]))

    def test_degenerate_camera_rejected(self):
        with self.assertRaises(ValueError):
            lib.validate_bookmark(bookmark(eye=[0, 0, 0]))

    def test_invalid_shapes_rejected(self):
        for bad in (None, [1, 2], [1, 2, 3, 4], "123"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lib.validate_bookmark(bookmark(eye=bad))

    def test_relative_camera_path_rejected(self):
        with self.assertRaises(ValueError):
            lib.validate_bookmark(bookmark(camera_path="World/Camera"))

    def test_external_thumbnail_paths_removed(self):
        for filename in ("../../private.png", "C:/private.png", "https://a/image.png", "not-a-token.png"):
            self.assertNotIn("thumbnail", lib.validate_bookmark(bookmark(thumbnail=filename)))

    def test_managed_thumbnail_allowed(self):
        filename = "b" * 32 + ".png"
        self.assertEqual(lib.validate_bookmark(bookmark(thumbnail=filename))["thumbnail"], filename)

    def test_orientation_normalized(self):
        self.assertEqual(lib.validate_bookmark(bookmark(orientation=[2, 0, 0, 0]))["orientation"], [1., 0., 0., 0.])

    def test_zero_quaternion_rejected(self):
        with self.assertRaises(ValueError):
            lib.validate_bookmark(bookmark(orientation=[0, 0, 0, 0]))

    def test_invalid_metadata_rejected(self):
        for extra in (dict(meters_per_unit=0), dict(meters_per_unit=float("nan")),
                      dict(up_axis="X"), dict(scene_id=[]), dict(id="bad")):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                lib.validate_bookmark(bookmark(**extra))

    def test_names_are_validated(self):
        for name in ("", "   ", "x" * 81, None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                lib.validate_bookmark(bookmark(name=name))

    def test_windows_scene_aliases(self):
        expected = "d:/demo/warehouse.usd"
        for source in ("D:\\Demo\\warehouse.usd", "d:/Demo/warehouse.usd", "file:///D:/Demo/warehouse.usd"):
            self.assertEqual(lib.scene_key(source), expected)

    def test_server_scene_identifier_is_not_lowercased(self):
        url = "omniverse://server/Projects/MyScene.usd"
        self.assertEqual(lib.scene_key(url), url)

    def test_scene_filter_keeps_global_views(self):
        views = [bookmark(), bookmark(id="b"*32, **SCENE), bookmark(id="c"*32, scene_id="d:/other.usd")]
        self.assertEqual(len(lib.visible_bookmarks(views, SCENE["scene_id"], "scene")), 2)
        self.assertEqual(len(lib.visible_bookmarks(views, SCENE["scene_id"], "global")), 1)
        self.assertEqual(len(lib.visible_bookmarks(views, SCENE["scene_id"], "all")), 3)

    def test_unique_names_are_case_insensitive_per_scene(self):
        self.assertEqual(lib.unique_name("overview", [bookmark()], ""), "overview (2)")
        self.assertEqual(lib.unique_name("Overview", [bookmark()], "d:/other.usd"), "Overview")

    def test_suffix_respects_maximum_length(self):
        name = "x" * 80
        result = lib.unique_name(name, [bookmark(name=name)], "")
        self.assertEqual(len(result), 80)
        self.assertTrue(result.endswith(" (2)"))

    def test_rename_excludes_its_own_id(self):
        self.assertEqual(lib.unique_name("Overview", [bookmark()], "", excluding="a"*32), "Overview")

    def test_export_import_embeds_images_without_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            filename = "b"*32 + ".png"
            (Path(directory) / filename).write_bytes(png())
            text = lib.export_document([bookmark(thumbnail=filename)], directory)
        views, images = lib.read_transfer(text.encode())
        self.assertEqual(images["a"*32], png())
        self.assertNotIn("thumbnail", views[0])
        self.assertNotIn(directory, text)

    def test_missing_thumbnail_does_not_prevent_export(self):
        with tempfile.TemporaryDirectory() as directory:
            exported = json.loads(lib.export_document([bookmark(thumbnail="b"*32+".png")], directory))
        self.assertEqual(exported["thumbnails"], {})

    def test_wrong_format_rejected(self):
        with self.assertRaises(ValueError):
            lib.read_transfer(b'{"format":"another-app","bookmarks":[]}')

    def test_invalid_base64_rejected(self):
        for encoded in ("!!!", 17, "a" * (lib.MAX_THUMBNAIL_BYTES * 2)):
            document = dict(bookmarks=[bookmark()], thumbnails={"a"*32: encoded})
            with self.subTest(encoded=str(encoded)[:8]), self.assertRaises(ValueError):
                lib.read_transfer(json.dumps(document).encode())

    def test_non_png_rejected(self):
        document = dict(bookmarks=[bookmark()], thumbnails={"a"*32: base64.b64encode(b"not png").decode()})
        with self.assertRaises(ValueError):
            lib.read_transfer(json.dumps(document).encode())

    def test_oversized_png_dimensions_rejected(self):
        data = bytearray(png())
        data[16:20] = struct.pack(">I", 100000)
        with self.assertRaises(ValueError):
            lib.png_bytes(bytes(data))

    def test_limits_rejected_not_truncated(self):
        with self.assertRaises(ValueError):
            lib.load_document(dict(bookmarks=[bookmark()] * 101))
        with self.assertRaises(ValueError):
            lib.prepare_import([bookmark()] * 100, [bookmark()], SCENE, "scene")

    def test_import_adds_copies_and_remaps_to_current_scene(self):
        existing = [bookmark(**SCENE)]
        output, mapping = lib.prepare_import(existing, [bookmark()], SCENE, "scene")
        self.assertEqual(len(output), 2)
        self.assertEqual(output[1]["name"], "Overview (2)")
        self.assertNotEqual(output[0]["id"], output[1]["id"])
        self.assertEqual(mapping[0][0], "a"*32)
        self.assertEqual(output[1]["scene_id"], SCENE["scene_id"])
        self.assertEqual(existing, [bookmark(**SCENE)])

    def test_global_import_clears_scene(self):
        output, _ = lib.prepare_import([], [bookmark(**SCENE)], SCENE, "global")
        self.assertEqual(output[0]["scene_id"], "")

    def test_original_import_keeps_scene(self):
        output, _ = lib.prepare_import([], [bookmark(**SCENE)], dict(SCENE, scene_id="other"), "original")
        self.assertEqual(output[0]["scene_id"], SCENE["scene_id"])

    def test_mismatched_units_and_axis_do_not_silently_reinterpret(self):
        for extra in (dict(meters_per_unit=.01), dict(up_axis="Y")):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                lib.prepare_import([], [bookmark(**extra)], SCENE, "scene")

    def test_legacy_without_units_is_compatible(self):
        self.assertTrue(lib.compatible(bookmark(), SCENE))

    def test_invalid_destination_rejected(self):
        with self.assertRaises(ValueError):
            lib.prepare_import([], [], SCENE, "unknown")

    def test_smoothstep_bounds_and_center(self):
        self.assertEqual([lib.smoothstep(t) for t in (-1, 0, .5, 1, 2)], [0, 0, .5, 1, 1])

    def test_slerp_endpoints_and_unit_length(self):
        a, b = [1, 0, 0, 0], [0, 0, 0, 1]
        self.assertEqual(lib.slerp(a, b, 0), a)
        self.assertEqual(lib.slerp(a, b, 1), b)
        for t in (.1, .3, .5, .7, .9):
            self.assertAlmostEqual(sum(v*v for v in lib.slerp(a, b, t)), 1)

    def test_slerp_takes_shortest_arc(self):
        self.assertEqual(lib.slerp([1, 0, 0, 0], [-1, 0, 0, 0], .5), [1, 0, 0, 0])

    def test_lerp_keeps_endpoints(self):
        self.assertEqual(lib.lerp([1, 2, 3], [4, 5, 6], 0), [1, 2, 3])
        self.assertEqual(lib.lerp([1, 2, 3], [4, 5, 6], 1), [4, 5, 6])

    def test_duplicate_ids_in_import_are_rejected(self):
        with self.assertRaises(ValueError):
            lib.load_document(dict(bookmarks=[bookmark(), bookmark()]), strict=True)

    def test_same_view_tolerates_usd_roundoff(self):
        self.assertTrue(lib.same_view(bookmark(), bookmark(eye=[1 + 1e-10, 2, 3])))

    def test_same_view_detects_manual_navigation(self):
        self.assertFalse(lib.same_view(bookmark(), bookmark(eye=[1.01, 2, 3])))
        self.assertFalse(lib.same_view(bookmark(), bookmark(camera_path="/World/OtherCamera")))

    def test_same_view_detects_roll_but_accepts_quaternion_sign(self):
        a = bookmark(orientation=[1, 0, 0, 0])
        self.assertTrue(lib.same_view(a, bookmark(orientation=[-1, 0, 0, 0])))
        self.assertFalse(lib.same_view(a, bookmark(orientation=[.9, .1, 0, 0])))


if __name__ == "__main__":
    unittest.main()
