// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Steward Melvin Tang

// Optional publishing tool. It is not needed to install or use the extension.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { prepareBannerScreenshot } from './artwork_screenshot.mjs';

const require = createRequire(import.meta.url);
const sharp = require(process.env.SHARP_MODULE || 'sharp');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

async function inlineScreenshots(svgPath) {
  let svg = await fs.readFile(svgPath, 'utf8');
  const references = [...svg.matchAll(/<image\b[^>]*\bhref="([^"]+)"/g)];
  for (const reference of references) {
    const source = reference[1];
    if (source.startsWith('data:')) continue;
    const bytes = await fs.readFile(path.resolve(path.dirname(svgPath), source));
    svg = svg.replace(`href="${source}"`, `href="data:image/png;base64,${bytes.toString('base64')}"`);
  }
  return Buffer.from(svg);
}

await prepareBannerScreenshot(root, sharp);
const banner = await inlineScreenshots(path.join(root, 'docs/assets/banner.svg'));
// The social layout embeds the current banner PNG, so render it first.
await sharp(banner).png().toFile(path.join(root, 'docs/assets/banner.png'));
const social = await inlineScreenshots(path.join(root, 'docs/assets/social-preview.svg'));

await Promise.all([
  sharp(banner).resize(1280, 512).png().toFile(path.join(root, 'exts/steward.isaac.camera_bookmarks/data/preview.png')),
  sharp(social).png().toFile(path.join(root, 'docs/assets/social-preview.png')),
]);

console.log('Rendered the approved paper banner, Extension Manager preview, and fitted social image.');
