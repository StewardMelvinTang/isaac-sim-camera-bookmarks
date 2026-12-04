<p align="center">
  <img src="docs/assets/banner.png" alt="Camera Bookmarks for Isaac Sim: bookmark and restore Perspective and USD camera views for quick access. Paper-style banner with the real extension panel." width="1600">
</p>

# Camera Bookmarks for Isaac Sim

Save the viewpoints you use most and return to them in one click, even after
restarting Isaac Sim.

[![Isaac Sim 5.1](https://img.shields.io/badge/Isaac_Sim-5.1-76b900?style=flat-square)](#compatibility)
[![Package version 0.2.4](https://img.shields.io/badge/version-0.2.4-197d78?style=flat-square)](exts/steward.isaac.camera_bookmarks/docs/CHANGELOG.md)
[![Apache-2.0 license](https://img.shields.io/badge/license-Apache--2.0-35536d?style=flat-square)](LICENSE)

[Install](#install) · [First bookmark](#your-first-bookmark) ·
[Controls](#controls) · [FAQ](#faq) · [Contribute](CONTRIBUTING.md)

## Why Camera Bookmarks?

Scene setup often means revisiting the same views: a warehouse overview, the
robot's wrist, a picking area, or a sensor mount. Save those viewpoints once and
switch between them while you work.

| Your task | How bookmarks help |
| --- | --- |
| Build a scene | Return to the same overview as you place robots and props. |
| Inspect a robot | Keep useful views of joints, grippers, and sensors nearby. |
| Record a demonstration | Revisit prepared viewpoints between takes. |

## Features

- **Thumbnail gallery** with responsive columns and a compact list alternative.
- **Smooth camera flights** with adjustable duration, instant restore, and interruption.
- **Scene-aware libraries** with Global favorites and portable JSON import/export.
- **One-click restore** by selecting a preview.
- **Perspective and USD Cameras** supported.
- **Save, update, rename, refresh previews, and delete** from a dockable panel.
- **Persistent bookmarks** stored in your local Kit settings.
- **Orbit target capture** alongside the camera position.
- **Perspective fallback** when a bookmarked Camera prim is missing.

## Install

### 1. Get the extension

Clone this repository or download and extract its source ZIP. Keep the
`exts` directory and its contents together.

```shell
git clone https://github.com/StewardMelvinTang/isaac-sim-camera-bookmarks.git
```

### 2. Add it to Isaac Sim

1. Open **Window > Extensions**.
2. Open the Extension Manager settings and find **Extension Search Paths**.
3. Add the absolute path to this repository's **`exts`** directory.
4. Refresh the extension list.
5. Search for **Camera Bookmarks** or `steward.isaac.camera_bookmarks`.
6. Enable it. Turn on **Autoload** if you want it to open at startup.

Select this folder:

```text
isaac-sim-camera-bookmarks/
└── exts/                         ← add this search path
    └── steward.isaac.camera_bookmarks/
        ├── config/extension.toml
        ├── data/
        ├── docs/
        └── steward/
```

No separate pip installation is required.

<details>
<summary>Already installed an earlier copy?</summary>

Disable the old copy and replace its extension search path with this checkout's
`exts` directory, then restart Isaac Sim. Keep one copy enabled. The extension
ID and saved-settings key have stayed the same, so existing bookmarks remain
available in the same Kit settings profile.

</details>

## Your first bookmark

1. **Frame your view.** Open a scene and position the active viewport camera.
2. **Save it.** Enter a name such as `Warehouse overview` and select
   **Save view**. A thumbnail is captured automatically.
3. **Return to it.** Move somewhere else, then click its thumbnail, or select
   **Restore** in List view. Turn **Animate** off for an instant restore.

Close the panel whenever you need the space. Reopen it through
**Window > Camera Bookmarks**.

## Extension panel

<p align="center">
  <img src="docs/assets/screenshots/camera-bookmarks-gallery.png" alt="Camera Bookmarks in Isaac Sim 5.1: hospital scene bookmarks for Main Hall, Registration Area, Hallway 1, and Room 1, with the gallery switcher and Animate controls." width="573">
</p>

Four saved views of a hospital scene in Isaac Sim 5.1. Click a preview to return
to that view; secondary actions live in each card's menu. The same real panel
capture appears in the banner, scaled to fit without cropping or redrawing.

Prefer rows? See the [List view screenshot](docs/assets/screenshots/camera-bookmarks-list.png).

The banner's paper lettering and decorative elements are built in SVG; its
blurred warehouse background is AI-generated. The screenshot itself is real.
See [artwork sources and attribution](docs/assets/ARTWORK.md) for the layered
PSD, editable SVG, and Isaac Sim icon provenance.

## Controls

| Control | What it does |
| --- | --- |
| **Save view** | Saves the active camera and a static thumbnail. An empty Name field generates a name. |
| **Grid / list icons** | Switches between preview cards and compact rows in a shared segmented control. Hover for labels. |
| **This scene / Global / All scenes** | Filters the library. This scene also includes Global favorites. |
| **Thumbnail / title / Restore** | Restores the view; Animate controls whether the movement is animated. |
| **Animate / duration / Stop** | Enables an eased transition of 0.2–5 seconds, or stops at the current position. Manual camera navigation also stops a transition. |
| **... > Update from current view** | Replaces that bookmark's pose and thumbnail, keeping its name and collection. |
| **... > Refresh thumbnail** | Visits the saved view and captures a new preview without replacing its pose. |
| **... > Rename / Delete** | Opens a rename field or confirms deletion. |
| **... > Make global / Move to this scene** | Changes the bookmark's collection. |
| **... > Open this level** | In All scenes, opens the saved USD scene using Isaac Sim's normal unsaved-changes prompt. Unavailable for Global or unsaved scenes. |
| **Import / Export** | Shares the displayed collection as JSON with embedded thumbnail PNGs. |

Bookmarks capture the **name, camera prim path, world position, orientation
(including roll), and look-at/orbit target**, plus scene metadata and a cached
preview. Lens settings such as focal length and aperture are not captured.

### Sharing and scene behavior

New views belong to the current scene unless Global is selected. Existing
v0.1.0 bookmarks migrate to Global and remain available. Unsaved scenes have a
temporary identity; save the scene before closing it to keep its scene views
discoverable on reopening. Saving an anonymous scene assigns those views to
its new filename.

Export includes the current filtered collection and embedded previews. Import
offers This scene, Global, or Original scenes, and always adds copies rather
than overwriting existing views. Duplicate names receive a numeric suffix.
Moving or importing to a different scene does not automatically convert units
or up-axis conventions; mismatches are rejected. Restoring an All scenes view
from a different scene asks for confirmation without changing scenes. Use
**Open this level** in its menu to open that scene, then select the view.

The button icons are bundled from [Lucide](https://lucide.dev/); their
[license notices](exts/steward.isaac.camera_bookmarks/data/icons/LICENSE.txt)
are included. No runtime downloads are required.

The JSON limit is 32 MB. Import never reads external thumbnail paths. Previews
are cached 384 × 216 snapshots rather than live camera feeds. Fast camera
navigation during a capture can leave a placeholder; use Refresh thumbnail.

## Compatibility

| Component | Target |
| --- | --- |
| Isaac Sim | 5.1 |
| Omniverse Kit | 107 |
| Runtime | Python, USD, and `omni.ui` bundled with Isaac Sim |
| Extension ID | `steward.isaac.camera_bookmarks` |
| Dependencies | Bundled Kit extensions; resolved by Extension Manager |

Other Isaac Sim releases have not been verified for this package. The repository
includes automatic syntax and packaging checks; interactive camera behavior
still needs validation inside Isaac Sim.

## FAQ

<details>
<summary>Where are my bookmarks saved?</summary>

They are stored in persistent Kit settings:

```text
/persistent/exts/steward.isaac.camera_bookmarks/bookmarks_json
```

They belong to your local settings profile and are organized by scene or
Global scope, not embedded in a USD file. Thumbnail PNGs live in the app data
directory under `steward.isaac.camera_bookmarks/thumbnails`. Use Export to
share both views and previews. The limits remain 100 bookmarks and 80
characters per name. The original settings document is backed up at the same
key with `_backup` appended before the first migration.

</details>

<details>
<summary>What happens if I delete a bookmarked Camera prim?</summary>

Restore falls back to the default Perspective camera and applies the saved
position and target there.

</details>

<details>
<summary>Does restoring a bookmark edit my USD Camera?</summary>

Yes. When the saved Camera prim exists, restoring its view authors that
camera's transform in the current stage. Save your stage if you want those
camera edits to persist with the scene.

</details>

<details>
<summary>Why is the extension missing from Extension Manager?</summary>

Check that the search path ends in `exts`, one level above
`steward.isaac.camera_bookmarks`. Confirm that
`config/extension.toml` exists inside the package, then refresh the list. If an
older copy loads, replace the old search path and restart Isaac Sim.

</details>

<details>
<summary>Why does Save or Restore report that there is no viewport?</summary>

Open a USD stage and activate a viewport before using the camera controls.

</details>

## Development and contributions

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and the Isaac Sim validation
workflow. From the repository root, run the dependency-free package check:

```powershell
python tools/validate_package.py
python -m unittest discover -s tests -v
```

Build an installable source ZIP with:

```powershell
python tools/build_release.py
```

The archive is written to `dist/`. Python 3.11 or newer is required for these
repository tools; users run the extension through Isaac Sim.

Use the repository's **Issues** tab to report a bug or suggest an improvement.
Bug reports are most useful with your Isaac Sim version, reproduction steps,
and console output.

See the [changelog](exts/steward.isaac.camera_bookmarks/docs/CHANGELOG.md),
[extension overview](exts/steward.isaac.camera_bookmarks/docs/Overview.md), and
[publishing guide](docs/PUBLISHING.md) for more detail.

## License and author

Created by **Steward Melvin Tang**. Code and original artwork are available under
the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
The third-party Isaac Sim app icon and trademarks are excluded from this
project's original-artwork license; see [artwork attribution](docs/assets/ARTWORK.md).
