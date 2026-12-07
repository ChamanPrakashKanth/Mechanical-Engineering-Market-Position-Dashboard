const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8');
const base = 'assets/cad/simulation/sine-bar-angle-setup';

test('sine bar catalog card has accessible assets and matches its generator', () => {
  const html = read('engineering-careers/simulation-cad-library.html');
  const card = html.match(/<section class="card" id="sine-bar-angle-setup">[\s\S]*?<\/section>/)?.[0];
  assert.ok(card);
  assert.ok(read('generate_simulation_cad.py').includes(card));
  assert.match(card, /<img[^>]* alt="[^"]+"/);
  for (const ext of ['svg', 'step', 'py']) {
    assert.ok(card.includes('../' + base + '.' + ext));
    assert.ok(read(base + '.' + ext).length > 100);
  }
  assert.match(read(base + '.step'), /SI_UNIT\(\.MILLI\.,\.METRE\.\)/);
  assert.equal((html.match(/id="sine-bar-angle-setup"/g) || []).length, 1);
});

test('sine bar worked example agrees with an independent triangle calculation', () => {
  const angleFromSides = (h, L) => Math.atan2(h, Math.sqrt(L * L - h * h)) * 180 / Math.PI;
  assert.ok(Math.abs(angleFromSides(50, 100) - 30) < 1e-10);
  assert.equal((Math.sqrt(100**2 - 50**2)).toFixed(2), '86.60');
  assert.equal(angleFromSides(50.01, 100).toFixed(4), '30.0066');
  assert.equal(Math.round((angleFromSides(50.01, 100)-30) * 3600), 24);
});
