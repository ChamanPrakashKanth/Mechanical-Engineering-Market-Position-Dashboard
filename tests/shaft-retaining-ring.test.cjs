const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (file) => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');

test('CAD hub contains one accessible retaining-ring model and its downloads', () => {
  const html = read('engineering-careers/cad-library.html');
  const section = html.match(/<section class="card" id="standard-parts-step">[\s\S]+?<\/section>/)?.[0];
  assert.ok(section);
  assert.equal([...html.matchAll(/id="shaft-retaining-ring"/g)].length, 1);
  assert.ok(read('generate_cad_library.py').includes(section));
  assert.match(section, /shaft-retaining-ring\.svg"[^>]+alt="[^"]+"/);
  assert.match(section, /<strong>1\.00 mm<\/strong>/);
  for (const extension of ['step', 'svg', 'py']) {
    const file = 'assets/cad/standard-parts/shaft-retaining-ring.' + extension;
    assert.ok(section.includes('../' + file));
    const asset = read(file);
    assert.ok(asset.length > 200);
    if (extension === 'step') {
      assert.match(asset, /^ISO-10303-21;/);
      assert.match(asset, /SI_UNIT\(\.MILLI\.,\.METRE\.\)/);
    }
  }
});

test('saved gap plus free groove width gives the two-stop spacer travel', () => {
  const shoulderToNearWall = 20;
  const spacerLength = 19.5;
  const grooveWidth = 2;
  const ringThickness = 1.5;
  assert.equal(shoulderToNearWall - spacerLength, 0.5);
  assert.equal(grooveWidth - ringThickness, 0.5);
  assert.equal(shoulderToNearWall + grooveWidth - spacerLength - ringThickness, 1);
});
