# Publishing Camera Bookmarks

The project repository is
[StewardMelvinTang/isaac-sim-camera-bookmarks](https://github.com/StewardMelvinTang/isaac-sim-camera-bookmarks).
It includes an Apache-2.0 license and a complete extension package. Use this
guide for repository presentation and release preparation.

## Repository presentation

Repository name:

```text
isaac-sim-camera-bookmarks
```

Suggested GitHub About description:

```text
Save, name, and restore Isaac Sim viewport perspectives with persistent camera bookmarks.
```

Suggested topics:

```text
isaac-sim, omniverse, openusd, python, robotics, camera, viewport, extension
```

The extension's `package.repository` metadata points to the project repository.
For a fresh checkout, clone it using:

```shell
git clone https://github.com/StewardMelvinTang/isaac-sim-camera-bookmarks.git
```

## Artwork

| File | Use |
| --- | --- |
| [banner.png](assets/banner.png) | README header, 1600 x 640 |
| [banner.psd](assets/banner.psd) | Layered Photoshop / Photopea document, 1600 x 640 |
| [banner.svg](assets/banner.svg) | Editable text and vector source |
| [banner-standalone.svg](assets/banner-standalone.svg) | Portable SVG with embedded images |
| [social-preview.png](assets/social-preview.png) | GitHub social preview, 1280 x 640 |
| [icon.png](../exts/steward.isaac.camera_bookmarks/data/icon.png) | Extension Manager icon, 256 x 256 |
| [preview.png](../exts/steward.isaac.camera_bookmarks/data/preview.png) | Extension Manager preview, 1280 x 512 |
| [camera-bookmarks-gallery.png](assets/screenshots/camera-bookmarks-gallery.png) | Original hospital gallery screenshot, 573 x 656 |
| [camera-bookmarks-banner.png](assets/screenshots/camera-bookmarks-banner.png) | Uncropped banner inset, resized to 454 x 520 |

The banner and social image use an actual screenshot of Camera Bookmarks
running in Isaac Sim 5.1. The supplied capture shows the full extension panel;
its controls, text, and bookmark cards have not been redrawn or generated.
The README uses the original PNG; the banner's editable SVG references a
proportionally resized copy under `assets/screenshots/`, without cropping.
The paper lettering, tape, texture, and doodles are constructed in SVG. The
blurred warehouse background was AI-generated; the application screenshot was
not generated or redrawn. The original extension icon and layout artwork are
covered by the repository's Apache-2.0 license. The Isaac Sim app icon remains
third-party NVIDIA material, and the screenshot depicts the Isaac Sim interface.
See [artwork sources and attribution](assets/ARTWORK.md).

To render the layouts after editing their SVG sources, use Node.js and the
optional `sharp` development package:

```text
npm install --no-save --package-lock=false sharp
node tools/render_artwork.mjs
```

The renderer embeds the source images in memory and exports the PNG files.
The social preview fits the banner without cropping. This artwork tooling is
not required by the extension at runtime.

### Editing in Photopea or Photoshop

Open `docs/assets/banner.psd`. It contains 17 named pixel layers, including the
proportionally scaled extension screenshot, paper, texture overlay, lettering,
tape, and background. The document is 1600 x 640 pixels. The stylized lettering is
rasterized in the PSD to preserve its exact appearance; editable text remains
in `docs/assets/banner.svg` and `banner-standalone.svg`.

The SVG typefaces are Cooper Black and Segoe UI. Use licensed local copies if
editing the SVG's text. The PNG and layered PSD display without loading fonts.
Font files are not redistributed with this repository.

To rebuild the PSD from the current SVG and screenshot, install the optional
`sharp`, `xml-js`, and `ag-psd` development packages and run:

```text
npm install --no-save --package-lock=false sharp xml-js ag-psd
node tools/build_psd.mjs
node tools/render_artwork.mjs
```

To set the social image, open **Settings > General > Social preview**, choose
**Edit**, and upload `docs/assets/social-preview.png`. It meets GitHub's
[recommended dimensions and file-size limit](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview).

## Before the first release

- Run `python tools/validate_package.py`, `python -m unittest discover -s tests -v`,
  and `python tools/build_release.py`.
- Check the extension in Isaac Sim 5.1 using the workflow in
  [CONTRIBUTING.md](../CONTRIBUTING.md).
- The README includes a real panel screenshot. Add a short recording of the
  save-and-restore workflow when available.
- Check the README, extension metadata, changelog, and release version agree.
- Confirm the package-check workflow passes after pushing to GitHub.

The GitHub Actions workflow checks source syntax and packaging. It does not run
Isaac Sim or certify interactive camera behavior.

## A useful 20-second demo

1. Start on a warehouse overview with the Camera Bookmarks panel visible.
2. Save the view as `Warehouse overview`.
3. Move close to the robot and save `Gripper close-up`.
4. Restore the two bookmarks so viewers see the benefit immediately.
5. Finish with the project name and GitHub repository URL.

Capture the real panel and viewport. If the video shows cross-session
persistence, record an actual Isaac Sim restart rather than implying it from
an uninterrupted take.

## Draft release notes for 0.2.4

Camera Bookmarks is a small workflow extension for saving and restoring useful
Isaac Sim viewpoints.

- Save named views from Perspective or USD Camera prims.
- Browse thumbnail cards or compact rows in a responsive dockable panel.
- Switch layouts with a compact icon-only segmented control.
- Animate transitions between views or restore instantly; manual navigation cancels animations.
- Preserve camera position, orientation, and orbit target.
- Organize scene views and Global favorites; import/export JSON with embedded previews.
- Open a bookmark's saved scene from All scenes using Isaac Sim's unsaved-changes prompt.
- Update, refresh previews, rename, and delete through compact action menus.
- Keep bookmarks across Isaac Sim sessions using local Kit settings.
- Fall back to Perspective when a saved Camera prim is missing.

Target: Isaac Sim 5.1 / Kit 107. Install by extracting the source archive and
adding its `exts` directory to Extension Search Paths. See the README for details.

After validation, tag the intended commit as `v0.2.4`, create the GitHub release,
and attach `dist/camera-bookmarks-0.2.4.zip`. Building a ZIP locally does not
publish a release or create a tag.
