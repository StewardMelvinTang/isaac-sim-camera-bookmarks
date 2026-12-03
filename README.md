<p align="center">
  <img src="docs/assets/banner.png" alt="Camera Bookmarks for Isaac Sim: bookmark and restore Perspective and USD camera views for quick access. Paper-style banner with the real extension panel." width="1600">
</p>

# Camera Bookmarks for Isaac Sim

Save the viewpoints you use most and return to them in one click, even after
restarting Isaac Sim.

[![Isaac Sim 5.1](https://img.shields.io/badge/Isaac_Sim-5.1-76b900?style=flat-square)](#compatibility)
[![Package version 0.1.0](https://img.shields.io/badge/version-0.1.0-197d78?style=flat-square)](exts/steward.isaac.camera_bookmarks/docs/CHANGELOG.md)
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

- **One-click restore** for named viewport perspectives.
- **Perspective and USD Cameras** supported.
- **Save, update, rename, and delete** from a dockable panel.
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
   **Save Current View**.
3. **Return to it.** Move somewhere else, then select **Restore** beside the
   saved bookmark.

Close the panel whenever you need the space. Reopen it through
**Window > Camera Bookmarks**.

## Extension panel

<p align="center">
  <img src="docs/assets/screenshots/camera-bookmarks-panel.png" alt="Camera Bookmarks running in Isaac Sim 5.1, with three saved views and Restore, Update, Rename, and Delete controls." width="472">
</p>

The actual extension panel, captured in Isaac Sim 5.1. The banner uses the same
screenshot; the controls have not been redrawn or generated.

The banner's paper lettering and decorative elements are built in SVG; its
blurred warehouse background is AI-generated. The screenshot itself is real.
See [artwork sources and attribution](docs/assets/ARTWORK.md) for the layered
PSD, editable SVG, and Isaac Sim icon provenance.

## Controls

| Control | What it does |
| --- | --- |
| **Save Current View** | Creates a bookmark from the active viewport. A name is generated if the Name field is empty. |
| **Restore** | Activates the saved camera, when present, and restores its position and target. |
| **Update** | Replaces that bookmark's view with the current view, keeping its name. |
| **Rename** | Uses the text in the top **Name** field as the new name for that row. |
| **Delete** | Removes that bookmark. |

Bookmarks capture the **name, camera prim path, world position, and look-at/orbit
target**. They do not capture lens settings such as focal length or aperture,
or an independent camera roll angle.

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

They belong to your local settings profile, are shared across its scenes, and
are not embedded in a USD file. They are not included when you share this
repository. The current limits are 100 bookmarks and 80 characters per name.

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
