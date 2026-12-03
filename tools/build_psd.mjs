// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Steward Melvin Tang

// Optional artwork export. Install sharp and ag-psd to run this tool.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const sharp = require(process.env.SHARP_MODULE || 'sharp');
const { initializeCanvas, readPsd, writePsdBuffer } = require(process.env.AG_PSD_MODULE || 'ag-psd');
initializeCanvas(
  () => { throw new Error('This exporter uses raw image data instead of a canvas.'); },
  (width, height) => ({ width, height, data: new Uint8ClampedArray(width * height * 4) }),
);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const assets = path.join(root, 'docs/assets');
const svg = await fs.readFile(path.join(assets, 'banner.svg'), 'utf8');
const width = 1600;
const height = 640;

function attributes(markup) {
  return Object.fromEntries([...markup.matchAll(/([\w:-]+)="([^"]*)"/g)].map(match => [match[1], match[2]]));
}

function color(hex) {
  const value = parseInt(hex.replace('#', ''), 16);
  return { r: (value >> 16) & 255, g: (value >> 8) & 255, b: value & 255 };
}

async function pixelData(input) {
  const { data, info } = await sharp(input).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data: new Uint8ClampedArray(data), width: info.width, height: info.height };
}

async function rasterLayer(name, markup) {
  const document = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}"><g font-family="Segoe UI, Arial, sans-serif">${markup}</g></svg>`;
  const pixels = await pixelData(Buffer.from(document));
  let left = width, top = height, right = 0, bottom = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (pixels.data[(y * width + x) * 4 + 3] === 0) continue;
      left = Math.min(left, x);
      top = Math.min(top, y);
      right = Math.max(right, x + 1);
      bottom = Math.max(bottom, y + 1);
    }
  }
  if (right <= left || bottom <= top) throw new Error(`Empty layer: ${name}`);
  const imageData = await pixelData(await sharp(Buffer.from(pixels.data), { raw: { width, height, channels: 4 } })
    .extract({ left, top, width: right - left, height: bottom - top }).png().toBuffer());
  return { name, left, top, right, bottom, imageData };
}

const textLayers = [];
for (const match of svg.matchAll(/<text\b([^>]*)>([\s\S]*?)<\/text>/g)) {
  const a = attributes(match[1]);
  const text = match[2].replace(/&amp;/g, '&');
  const fontSize = Number(a['font-size']);
  const layer = await rasterLayer(text, match[0]);
  layer.text = {
    text,
    transform: [1, 0, 0, 1, Number(a.x), Number(a.y)],
    shapeType: 'point',
    pointBase: [0, 0],
    antiAlias: 'smooth',
    orientation: 'horizontal',
    useFractionalGlyphWidths: true,
    style: {
      font: { name: a['font-weight'] === '600' ? 'SegoeUI-Semibold' : 'SegoeUI' },
      fontSize,
      fillColor: color(a.fill),
      tracking: Math.round(Number(a['letter-spacing'] || 0) * 1000 / fontSize),
      autoKerning: true,
    },
    paragraphStyle: { justification: a['text-anchor'] === 'end' ? 'right' : a['text-anchor'] === 'middle' ? 'center' : 'left' },
  };
  textLayers.push(layer);
}

const screenshot = {
  name: 'Actual Isaac Sim screenshot — move or replace',
  left: 1008, top: 60, right: 1480, bottom: 580,
  imageData: await pixelData(path.join(assets, 'screenshots/camera-bookmarks-panel.png')),
};
const border = await rasterLayer('Screenshot border', '<rect x="1007.5" y="59.5" width="473" height="521" fill="none" stroke="#d2d3cc"/>');
const divider = await rasterLayer('Footer divider', '<path d="M80 546H728" stroke="#d2d3cc"/>');
const background = await rasterLayer('Background — off-white', '<rect width="1600" height="640" fill="#f3f3ef"/>');
const psd = {
  width, height,
  imageData: await pixelData(path.join(assets, 'banner.png')),
  imageResources: { resolutionInfo: { horizontalResolution: 72, horizontalResolutionUnit: 'PPI', widthUnit: 'Inches', verticalResolution: 72, verticalResolutionUnit: 'PPI', heightUnit: 'Inches' } },
  // ag-psd's arrays are written bottom-to-top, including layers inside groups.
  children: [
    background,
    divider,
    { name: 'Extension screenshot', opened: true, children: [border, screenshot] },
    { name: 'Typography — editable text', opened: true, children: textLayers },
  ],
};
const output = path.join(assets, 'banner.psd');
const bytes = writePsdBuffer(psd, { generateThumbnail: false });
await fs.writeFile(output, bytes);

const verified = readPsd(bytes, { useImageData: true, skipThumbnail: true });
const flatten = layers => layers.flatMap(layer => layer.children ? flatten(layer.children) : [layer]);
const layers = flatten(verified.children);
if (verified.width !== width || verified.height !== height || layers.filter(layer => layer.text).length !== 9) {
  throw new Error('PSD dimensions or editable text layers did not round-trip');
}
if (!Buffer.from(verified.imageData.data).equals(Buffer.from(psd.imageData.data))) {
  throw new Error('PSD composite does not match the original banner');
}
console.log(`Created banner.psd: ${bytes.length.toLocaleString()} bytes, ${layers.length} layers, 9 editable text layers.`);
console.log('Verified PSD structure and exact composite-image match.');
