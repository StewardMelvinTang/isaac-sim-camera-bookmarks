# Banner sources and attribution

The approved banner is 1600 × 640 with this subtitle:

> Bookmark and restore Perspective and USD camera views for quick access

- [banner.png](banner.png): README banner.
- [banner.psd](banner.psd): 17 named pixel layers for Photopea or Photoshop.
- [banner.svg](banner.svg): editable text and vectors with relative image paths.
- [banner-standalone.svg](banner-standalone.svg): portable SVG with embedded images.
- [social-preview.png](social-preview.png): fitted 1280 × 640 social preview.

The lettering, paper edges, camera doodle, bookmark, tape, and arrow are built
in SVG, not generated images. The cream paper is 89% opaque; a separate SVG
grain-and-fiber layer supplies its paper texture. Fonts are Cooper Black and
Segoe UI, not redistributed. Text is rasterized in the PSD for visual
consistency; edit the SVG source to change the wording.

The [blurred warehouse background](warehouse-background.png) was generated
with the built-in image tool. It is an Isaac Sim-inspired illustration, not
an actual simulator screenshot. The [generation prompt](warehouse-background-prompt.md)
is recorded separately. No new AI imagery was used to build the paper layout.

The [extension screenshot](screenshots/camera-bookmarks-panel.png) was captured
in Isaac Sim 5.1. Its contents have not been redrawn. In the main banner it is
preserved pixel-for-pixel at its native 472 × 520 resolution.

## Third-party Isaac Sim icon

[isaac-sim-app-icon.png](isaac-sim-app-icon.png) is an unmodified copy of the
Isaac Sim app icon from the installed simulator's
`isaacsim.app.selector/icons/isaacsim.png`.

SHA-256: `A4172CE016A9F8728405D55B2F5001937606F220A4DCE926E9172105C7E8D49D`.

The icon identifies compatibility with Isaac Sim. The NVIDIA icon and
trademarks remain their respective owner's property and are not original
artwork licensed by this project under Apache-2.0. No NVIDIA endorsement
is implied.

## Rebuild

With Node.js and the optional development dependencies installed:

```shell
npm install --no-save --package-lock=false sharp xml-js ag-psd
node tools/build_psd.mjs
node tools/render_artwork.mjs
```

The first command after installation rebuilds the banner PNG, layered PSD,
and portable SVG. The next exports the Extension Manager and social previews.
Export verifies the PSD round-trip and screenshot pixel preservation. These
dependencies are not needed to install or run the extension.
