# Changelog

## Unreleased

## 0.2.4

- Center button icons in the full content height instead of top-aligning fixed-height image children.
- Replace separate Gallery/List labels with one icon-only segmented switcher on a shared dark background.
- Retain hover labels, exclusive selection, and the active scene filter across panel resizing.
- Check rendered icon pixel alignment alongside native switcher clicks and layout bounds.

## 0.2.3

- Add real gutters between gallery cards, padded alternating list rows, and consistently centered controls.
- Add locally bundled Lucide icons to Save view, Gallery, List, Import, Export, and bookmark actions.
- Keep narrow panels usable with a compact icon toolbar, preserving the selected scene filter.
- Make name tooltips opaque and readable, including the full saved scene path.
- Separate Restore from editing actions in the context menu.
- Make previews native image buttons instead of transparent event overlays; keep editing actions on the ellipsis menu.
- Add Open this level in All scenes, using Isaac Sim's normal unsaved-changes prompt.
- Verify thumbnail-click animation, native layout bounds, and safe scene-open dispatch in integration tests.

## 0.2.2

- Replace clipped, lazy bookmark builds with explicit widget-tree updates and content sizing on Kit's update event.
- Invalidate panel raster caches so new cards, thumbnails, and Gallery/List changes are displayed together.
- Make bookmark titles and card badges restore the view, alongside thumbnails; keep the actions menu separate.
- Fix custom thumbnail mouse handling swallowing left-click restores; retain right-click actions.
- Retain independent preview captures during consecutive saves and show Capturing while a preview is pending.
- Check real title clicks, laid-out widgets, consecutive preview saves, and native screenshots in the integration test.

## 0.2.1

- Defer dialog destruction until after UI events to avoid native container errors on Delete, Rename, and Import.
- Request bookmark rebuilds directly after changes, including in docked or hidden tabs.
- Safely ignore queued actions for already-deleted cards and cancel their pending preview captures.
- Rename the Fly toggle to Animate, retaining existing animation preferences.
- Exercise docked Save, Gallery/List, and confirmed Delete with real UI clicks in the native integration check.

## 0.2.0

- Add a responsive thumbnail gallery and compact list view with action menus.
- Capture cached 384 × 216 viewport previews on Save and Update; refresh previews independently.
- Add eased camera flights with adjustable duration, instant Jump, and cancellation on manual navigation, scene change, or another restore.
- Preserve camera orientation, including roll, alongside the orbit target.
- Add This scene, Global, and All scenes collections; migrate existing views to Global without losing them.
- Add portable JSON import/export with embedded previews, scene remapping, duplicate-safe names, size limits, and units/up-axis checks.
- Preserve a backup of the previous saved library before migrating its format.
- Add standalone data/interpolation tests and an isolated Isaac Sim integration check.

## 0.1.0 publication polish

- Use a real Isaac Sim panel screenshot in a simpler banner and social image.
- Add original extension icon, Extension Manager preview, and repository artwork.
- Expand the installation guide, controls reference, and bookmark behavior FAQ.
- Add package validation, source ZIP tooling, and GitHub contribution templates.

## 0.1.0

- Initial release.
- Save, restore, update, rename, and delete viewport camera bookmarks.
- Persistent bookmark storage through Kit settings.
- Dockable `omni.ui` window with a Window menu entry.
