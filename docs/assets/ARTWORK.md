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

The [extension screenshot](screenshots/camera-bookmarks-gallery.png) is the
573 × 656 hospital gallery capture supplied by Steward. The README uses the
original file unchanged. A separate [banner inset](screenshots/camera-bookmarks-banner.png)
is proportionally resized to 454 × 520, with no cropping, redrawing, or generated
interface content. It is also the screenshot layer in the PSD.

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
Both renderers rebuild the inset from the original capture. PSD export verifies
the layer round-trip and checks that the inset appears unobscured and
pixel-for-pixel in the banner. These dependencies are not needed to install or
run the extension.
