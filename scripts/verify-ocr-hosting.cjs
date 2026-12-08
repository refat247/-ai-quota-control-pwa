'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const bundle = path.resolve(process.argv[2] || root);
const site = path.join(bundle, 'dist-ocr');
const expected = [
  'icon-192.png',
  'icon-512.png',
  'index.html',
  'manifest.webmanifest',
  'ocr/LICENSES/tesseract.js-LICENSE.md',
  'ocr/LICENSES/tesseract.js-core-LICENSE',
  'ocr/LICENSES/tesseract.js-data-eng-README.md',
  'ocr/core/tesseract-core-lstm.wasm.js',
  'ocr/core/tesseract-core-simd-lstm.wasm.js',
  'ocr/lang/eng.traineddata.gz',
  'ocr/ocr-evidence.js',
  'ocr/ocr-review.css',
  'ocr/ocr-ui.js',
  'ocr/tesseract.min.js',
  'ocr/worker.min.js',
  'sw.js',
].sort();

function readConfig(filename) {
  assert(fs.lstatSync(filename).isFile(), 'Hosting configuration must be a regular file');
  return JSON.parse(fs.readFileSync(filename, 'utf8'));
}

function listFiles(directory, prefix = '') {
  assert(fs.lstatSync(directory).isDirectory(), 'Hosting root must be a real directory');
  return fs.readdirSync(directory, {withFileTypes: true}).flatMap(entry => {
    const relative = prefix + entry.name;
    if (entry.isDirectory()) return listFiles(path.join(directory, entry.name), relative + '/');
    assert(entry.isFile(), `Expected a regular public file: ${relative}`);
    return relative;
  });
}

const config = readConfig(path.join(bundle, 'firebase.ocr-live.json'));
const standard = readConfig(path.join(root, 'firebase.json'));
assert.deepEqual(config, {hosting: {...standard.hosting, public: 'dist-ocr'}});
const hosting = config.hosting;
for (const key of ['site', 'target', 'predeploy', 'postdeploy', 'rewrites', 'redirects']) {
  assert.equal(hosting[key], undefined, `Unexpected Hosting option: ${key}`);
}

assert.deepEqual(listFiles(site).sort(), [...expected, 'OCR-MANIFEST.json'].sort());
const manifest = JSON.parse(fs.readFileSync(path.join(site, 'OCR-MANIFEST.json'), 'utf8'));
const purpose = process.argv.includes('--production')
  ? 'OCR Production Hosting build'
  : 'OCR Preview test build; not production';
assert.equal(manifest.purpose, purpose, 'Unexpected manifest purpose for this release lane');
assert.deepEqual(manifest.files.map(file => file.file).sort(), expected);
for (const entry of manifest.files) {
  const content = fs.readFileSync(path.join(site, entry.file));
  assert.equal(content.length, entry.bytes, entry.file);
  assert.equal(crypto.createHash('sha256').update(content).digest('hex'), entry.sha256, entry.file);
}
assert.match(fs.readFileSync(path.join(site, 'index.html'), 'utf8'), /data-ocr-entry/);
const worker = fs.readFileSync(path.join(site, 'sw.js'), 'utf8');
assert.match(worker, process.argv.includes('--production')
  ? /const CACHE_PREFIX='ai-quota-shell-ocr-live-';/
  : /const CACHE_PREFIX='ai-quota-shell-ocr-candidate-';/);
assert.match(worker, /CACHE_PREFIX\+'[a-f0-9]{24}'/);
console.log('PASS: exact OCR Hosting allowlist and manifest hashes');
