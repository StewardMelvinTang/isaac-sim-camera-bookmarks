# Camera Bookmarks

Save camera views, browse their thumbnails, and fly back to them.

## Quick start

1. Frame the active viewport and select **Save view**. A name is optional.
2. Click a thumbnail to restore it. Disable **Animate** for an instant jump.
3. Use **...** on a card for Update, Refresh thumbnail, Rename, Delete, or scope.

The dockable panel is under **Window > Camera Bookmarks**. Gallery columns
adapt to its width; List offers a compact alternative. The bottom duration
control sets flights to 0.2–5 seconds. Stop, manual navigation, camera changes,
and scene changes cancel the flight at its current position.

Click either a preview or its title to restore the view. Cards have separate
actions menus; List rows use the same control order. Hover over a title to
see its camera and scene paths in a readable tooltip. In narrow panels the
toolbar uses icons, with the labels available on hover. The grid/list icons
form a single segmented switcher; its highlighted segment is the active layout.

## Collections and sharing

This scene includes that scene's views and Global favorites. Global works
across scenes; All scenes shows the whole library. New views save to the
current scene unless Global is selected. Legacy bookmarks migrate to Global
and the previous settings document is backed up before migration.

In All scenes, a saved scene's context menu offers **Open this level**. It
uses Isaac Sim's standard unsaved-changes prompt before opening the USD file.
Global and unsaved-scene views have no saved level to open. Opening a level
and restoring its camera view are separate actions.

Export shares the visible collection as JSON with embedded previews. Import
adds copies to This scene, Global, or Original scenes and numbers duplicate
names. It never overwrites saved views or follows external image paths.
Different stage units or up-axis conventions are not automatically converted.

Save an unsaved scene before closing it to retain a stable scene identity.
The library stays in persistent local Kit settings; previews stay in the
application data folder. Neither is embedded in USD. Use JSON to share them.

## Capture and restore

Save and Update capture a static 384 × 216 preview of the rendered viewport.
Refresh thumbnail visits the saved view without replacing its stored pose.
A capture interrupted by navigation may leave a placeholder instead of a
misleading image. No extra live viewports are created for the gallery.

Bookmarks preserve world position, orientation (including roll), and orbit
target. Lens settings are not captured. Restoring a USD Camera edits its
transform in the stage; Perspective is used if that Camera prim is missing.
Camera flights do not perform collision avoidance and may pass through geometry.

Target: Isaac Sim 5.1 / Kit 107. Limits: 100 bookmarks, 80-character names,
32 MB import/export files. No separate runtime pip installation is needed.
