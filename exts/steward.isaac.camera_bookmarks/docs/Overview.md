# Camera Bookmarks

Camera Bookmarks is a small Isaac Sim workflow extension for saving several
active-viewport camera views and restoring them later.

## Workflow

1. Position the active viewport camera.
2. Enter an optional bookmark name.
3. Click **Save Current View**.
4. Click **Restore** beside any saved bookmark to return to it.

Each row also provides **Update**, **Rename**, and **Delete** actions. Bookmarks
are persisted in Kit settings and remain available after restarting Isaac Sim.

The extension captures both the camera eye position and its center of interest.
This preserves the orbit target and avoids a jump during the next camera orbit.
