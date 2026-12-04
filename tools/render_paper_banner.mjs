// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Steward Melvin Tang

// Deterministic artwork only: SVG shapes, installed fonts, and existing images.
// Optional development dependencies: sharp, xml-js, ag-psd.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { bannerScreenshot, prepareBannerScreenshot } from './artwork_screenshot.mjs';

const require = createRequire(import.meta.url);
const sharp = require(process.env.SHARP_MODULE || 'sharp');
const xml = require(process.env.XML_JS_MODULE || 'xml-js');
const { initializeCanvas, readPsd, writePsdBuffer } = require(process.env.AG_PSD_MODULE || 'ag-psd');
initializeCanvas(
  () => { throw new Error('This exporter uses raw pixels, not canvas.'); },
  (width, height) => ({ width, height, data: new Uint8ClampedArray(width * height * 4) }),
);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const assets = path.join(root, 'docs/assets');
const width = 1600, height = 640;
const stem = process.argv[2] || 'banner';
// The approved source is banner.svg; other names support optional local drafts.
if (!['banner', 'banner-paper', 'banner-paper-v2', 'banner-simple'].includes(stem)) {
  throw new Error('Expected banner, banner-paper, banner-paper-v2, or banner-simple as the artwork name.');
}
if (stem === 'banner') await prepareBannerScreenshot(root, sharp);
let source = await fs.readFile(path.join(assets, `${stem}.svg`), 'utf8');
for (const sourcePath of new Set([...source.matchAll(/<image\b[^>]*\bhref="([^"]+)"/g)].map(match => match[1]))) {
  const bytes = await fs.readFile(path.resolve(assets, sourcePath));
  source = source.replaceAll(`href="${sourcePath}"`, `href="data:image/png;base64,${bytes.toString('base64')}"`);
}
const png = await sharp(Buffer.from(source)).png().toBuffer();
await fs.writeFile(path.join(assets, `${stem}.png`), png);
const embedded = path.join(assets, `${stem}-standalone.svg`);
await fs.writeFile(embedded, source);

const document = xml.xml2js(source);
const svg = document.elements.find(element => element.name === 'svg');
const definitions = svg.elements.filter(element => element.name === 'defs');
const groups = svg.elements.filter(element => element.name === 'g' && element.attributes?.id?.startsWith('layer-'));

async function pixelData(input) {
  const { data, info } = await sharp(input).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { width: info.width, height: info.height, data: new Uint8ClampedArray(data) };
}

const layers = [];
for (const group of groups) {
  const markup = xml.js2xml({ elements: [{
    type: 'element', name: 'svg',
    attributes: { xmlns: 'http://www.w3.org/2000/svg', width: String(width), height: String(height) },
    elements: [...definitions, group],
  }] });
  const pixels = await pixelData(Buffer.from(markup));
  let left = width, top = height, right = 0, bottom = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (pixels.data[(y * width + x) * 4 + 3] === 0) continue;
      left = Math.min(left, x); top = Math.min(top, y);
      right = Math.max(right, x + 1); bottom = Math.max(bottom, y + 1);
    }
  }
  if (right <= left || bottom <= top) throw new Error(`Empty layer: ${group.attributes.id}`);
  const cropped = await sharp(Buffer.from(pixels.data), { raw: { width, height, channels: 4 } })
    .extract({ left, top, width: right - left, height: bottom - top }).png().toBuffer();
  layers.push({ name: group.attributes['data-name'], left, top, right, bottom, imageData: await pixelData(cropped) });
}

// Keep all styled groups as pixel layers so their exact appearance is portable.
// The companion SVG retains editable text and vector shapes.
const psd = { width, height, imageData: await pixelData(png), children: layers };
const bytes = writePsdBuffer(psd, { generateThumbnail: false });
await fs.writeFile(path.join(assets, `${stem}.psd`), bytes);
const verified = readPsd(bytes, { useImageData: true, skipThumbnail: true });
if (verified.width !== width || verified.height !== height || verified.children.length !== groups.length) {
  throw new Error('PSD dimensions or layers did not round-trip.');
}
if (!Buffer.from(verified.imageData.data).equals(Buffer.from(psd.imageData.data))) {
  throw new Error('PSD composite does not match the rendered PNG.');
}
const screenshot = stem === 'banner' ? bannerScreenshot : {
  inset: 'docs/assets/screenshots/camera-bookmarks-panel.png',
  left: 1042, top: 61, width: 472, height: 520,
};
const sourceScreenshot = await pixelData(path.join(root, screenshot.inset));
const { left, top, width: screenshotWidth, height: screenshotHeight } = screenshot;
const renderedScreenshot = await pixelData(await sharp(png)
  .extract({ left, top, width: screenshotWidth, height: screenshotHeight }).png().toBuffer());
if (!Buffer.from(sourceScreenshot.data).equals(Buffer.from(renderedScreenshot.data))) {
  throw new Error('The real extension screenshot was altered or obscured.');
}
console.log(`Rendered ${stem}.png, embedded standalone SVG, and ${groups.length}-layer ${stem}.psd.`);
console.log('Verified PSD composite, layer round-trip, and unobscured screenshot inset pixels.');
