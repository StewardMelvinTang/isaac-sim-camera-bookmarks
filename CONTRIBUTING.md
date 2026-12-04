# Contributing

Camera Bookmarks is an Isaac Sim extension. Its runtime imports require Isaac
Sim; installing the source as a standalone pip package is not part of the setup.

## Local development

1. Follow the installation instructions in [README.md](README.md), pointing
   Isaac Sim at this checkout's `exts` directory.
2. Edit files under `exts/steward.isaac.camera_bookmarks`.
3. Disable and re-enable the extension after changing code. Restart Isaac Sim
   if an imported module remains cached.
4. Check the Isaac Sim console for extension errors.

Keep the extension ID `steward.isaac.camera_bookmarks` and its persistent
settings path stable unless a migration is included.

## Validation

Run the package check from the repository root using Python 3.11 or newer:

```powershell
python tools/validate_package.py
python -m unittest discover -s tests -v
```

For interactive validation in Isaac Sim 5.1:

- Enable the extension and reopen its panel from the Window menu.
- Save a Perspective view, move the camera, and restore the bookmark.
- Check that orbiting after restore retains the saved target.
- Save and restore a USD Camera prim, including one under a transformed parent.
- Check Update, Rename, and Delete, including duplicate names.
- Remove a bookmarked Camera prim and confirm restore falls back to Perspective.
- Restart Isaac Sim and confirm saved bookmarks persist.
- Disable the extension and confirm its panel and menu entry are removed.
- Save and Update a view; confirm its thumbnail matches the saved camera.
- Toggle Gallery/List and resize the panel through one, two, and three columns.
- In a docked tab, click Save and confirm Delete; verify rendered cards and the count agree, without native container errors.
- Refresh a thumbnail after changing the scene, without overwriting its pose.
- Animate transitions while paused; interrupt with manual navigation, another restore, and Stop.
- Open another stage and verify This scene, Global, and All scenes filtering.
- Export/import a JSON file with previews; confirm duplicates become copies.
- Confirm a different up axis or stage scale is not silently reinterpreted.

An isolated integration test uses a temporary stage and thumbnail cache in a
separate process. It does not modify the scene in an already running app:

```powershell
<isaac-sim-install>/python.bat tools/smoke_test_isaac.py --visible
```

The package check verifies syntax, extension metadata, image assets, and local
documentation links. GitHub Actions runs the same check and builds the source
ZIP. These checks do not replace the Isaac Sim runtime checks above.

Build an installable source ZIP with:

```powershell
python tools/build_release.py
```

Generated archives go into the ignored `dist/` directory. See
[the publishing guide](docs/PUBLISHING.md) for repository artwork and release
preparation.

## Changes

Describe the problem, the change, and the Isaac Sim version used for validation.
For behavior changes, update the extension documentation and changelog. Keep
machine-specific paths, local settings, and generated output out of commits.

Contributions are provided under the repository's Apache-2.0 license.
