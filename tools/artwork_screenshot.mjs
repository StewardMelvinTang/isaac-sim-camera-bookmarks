// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Steward Melvin Tang

import path from 'node:path';

export const bannerScreenshot = {
  source: 'docs/assets/screenshots/camera-bookmarks-gallery.png',
  inset: 'docs/assets/screenshots/camera-bookmarks-banner.png',
  left: 1051, top: 61, width: 454, height: 520,
};

// Keep the original capture untouched; fit a separate copy without cropping.
export async function prepareBannerScreenshot(root, sharp) {
  const { source, inset, width, height } = bannerScreenshot;
  const result = await sharp(path.join(root, source))
    .resize({ width, height, fit: 'inside', withoutEnlargement: true })
    .png()
    .toFile(path.join(root, inset));
  if (result.width !== width || result.height !== height) {
    throw new Error('The screenshot no longer fits the banner frame; update its layout first.');
  }
}
