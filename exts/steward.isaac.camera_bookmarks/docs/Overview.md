# Camera Bookmarks

Save and restore useful viewport views.

Camera Bookmarks saves useful viewport perspectives so you can return to a
scene overview, robot close-up, or picking area with one click. It targets
Isaac Sim 5.1 / Kit 107 and works with Perspective and USD Camera prims.

## Workflow

1. Position the active viewport camera.
2. Enter an optional bookmark name.
3. Click **Save Current View**.
4. Click **Restore** beside any saved bookmark to return to it.

Each row also provides **Update**, **Rename**, and **Delete** actions. Bookmarks
are persisted in Kit settings and remain available after restarting Isaac Sim.

The extension captures both the camera eye position and its center of interest.
This preserves the orbit target and avoids a jump during the next camera orbit.

## Bookmark behavior

- Save up to 100 bookmarks, with names up to 80 characters.
- Bookmarks are stored in your local Kit settings profile and shared across its
  scenes; they are not saved inside a USD stage.
- If a saved Camera prim is missing, Restore uses Perspective instead.
- Restoring a USD Camera authors its transform in the open stage.
- Bookmarks capture position and target, not lens settings or independent roll.

Reopen the panel through **Window > Camera Bookmarks**. To rename a bookmark,
enter the new name in the top Name field, then select Rename on that row.
