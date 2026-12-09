const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8');

test('locating fixture appears in generated CAD hub with all three assets', () => {
  const html = read('engineering-careers/cad-library.html');
  const section = html.match(/<section class="card" id="standard-parts-step">[\s\S]*?<\/section>/)?.[0];
  assert.ok(section?.includes('id="locating-pin-fixture"'));
  assert.ok(read('generate_cad_library.py').includes(section));
  for (const extension of ['step','svg','py']) {
    const file = 'assets/cad/standard-parts/locating-pin-fixture.' + extension;
    assert.ok(section.includes('../' + file));
    assert.ok(read(file).length > 200);
    if (extension === 'step') assert.match(read(file), /SI_UNIT\(\.MILLI\.,\.METRE\.\)/);
  }
});

test('round fit fails but a clipped pin retains positive clearance', () => {
  const p = 0.35, pin = 5, hole = 5.1, halfWeb = 1;
  assert.ok(p > 2 * (hole - pin));
  assert.equal((hole - Math.hypot(halfWeb + p, Math.sqrt(pin**2 - halfWeb**2))).toFixed(3), '0.018');
});
