# Camera Bookmarks for Isaac Sim

Save useful viewport perspectives and return to them with one click. Camera
Bookmarks is a dockable Isaac Sim extension for managing views while building
scenes, inspecting robots, and preparing demonstrations.

## Features

- Save named views from the default Perspective camera or a USD Camera prim.
- Restore the camera position and its look-at/orbit target.
- Update, rename, and delete saved views.
- Keep bookmarks across Isaac Sim sessions using persistent Kit settings.
- Reopen the dockable panel through **Window > Camera Bookmarks**.
- Fall back to Perspective when a saved Camera prim is no longer available.

## Requirements

The extension targets **Isaac Sim 5.1 / Kit 107** and uses the Python, USD, and
`omni.ui` modules bundled with Isaac Sim. No separate pip installation is needed.
Other Isaac Sim versions have not been verified for this repository setup.

## Install

1. Clone or download this repository.
2. Open Isaac Sim and select **Window > Extensions**.
3. Open the Extension Manager settings and find **Extension Search Paths**.
4. Add the absolute path to this repository's `exts` directory:

   ```text
   <repository>/exts
   ```

5. Refresh the extension list and search for **Camera Bookmarks** or
   `steward.isaac.camera_bookmarks`.
6. Enable the extension. Enable **Autoload** if you want it to start with Isaac Sim.

The search path is the folder containing the extension package. Select `exts`,
one level above `steward.isaac.camera_bookmarks`.

If you previously installed another copy, disable it and replace its old search
path with this repository's `exts` path. Keep one copy of this extension enabled.
The extension ID and persistent settings key are unchanged, so existing saved
bookmarks remain available.

## Use

1. Open a scene and position the active viewport camera.
2. Enter an optional bookmark name and select **Save Current View**.
3. Move the viewport, then select **Restore** beside the saved bookmark.
4. Select **Update** to replace a bookmark with the current view.
5. To rename a bookmark, enter its new name in the top **Name** field and select
   **Rename** on that bookmark's row.
6. Select **Delete** to remove a bookmark.

Reopen a closed panel through **Window > Camera Bookmarks**.

## Saved data and behavior

Bookmarks are stored in your local Kit settings under:

```text
/persistent/exts/steward.isaac.camera_bookmarks/bookmarks_json
```

They are shared across scenes in that Kit settings profile and are not embedded
in the USD scene or committed to this repository. The extension supports up to
100 bookmarks, with names up to 80 characters long.

Restoring a bookmark activates its saved camera, when present, and restores its
eye and target. Restoring a USD Camera prim authors that camera's transform in
the current stage. If the Camera prim is missing, the view is restored on
Perspective instead. Bookmarks store position and target; lens settings such as
focal length and aperture are not captured.

## Troubleshooting

- **Extension not listed:** confirm the search path ends in `exts` and that
  `exts/steward.isaac.camera_bookmarks/config/extension.toml` exists, then refresh.
- **No active viewport or stage:** open a scene and activate a viewport before
  saving or restoring a view.
- **An older copy loads:** remove the old extension search path, restart Isaac
  Sim, and enable the package from this repository.

## Repository layout

```text
IsaacSim_CameraBookmark/
  README.md
  LICENSE
  NOTICE
  CONTRIBUTING.md
  exts/
    steward.isaac.camera_bookmarks/
      config/extension.toml
      docs/Overview.md
      docs/CHANGELOG.md
      steward/isaac/camera_bookmarks/
        __init__.py
        extension.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for local development and validation, and
the [changelog](exts/steward.isaac.camera_bookmarks/docs/CHANGELOG.md) for release
history.

## License

Copyright 2026 Steward Melvin Tang. Licensed under the
[Apache License, Version 2.0](LICENSE).
