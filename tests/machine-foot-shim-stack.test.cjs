const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8');

test('shim assembly is in the generated CAD hub with its downloads', () => {
  const blueprint = read('generate_cad_library.py');
  const html = read('engineering-careers/cad-library.html');
  const section = html.match(/<section class="card" id="standard-parts-step">[\s\S]*?<\/section>/)?.[0];
  assert.ok(section?.includes('id="machine-foot-shim-stack"'));
  assert.ok(blueprint.includes(section));
  assert.match(section, /<strong>0\.10 mm residual gap<\/strong>/);
  for (const suffix of ['svg', 'step', 'py']) {
    const asset = 'assets/cad/standard-parts/machine-foot-shim-stack.' + suffix;
    assert.ok(section.includes('../' + asset));
    assert.ok(read(asset).length > 200);
    if (suffix === 'step') assert.match(read(asset), /SI_UNIT\(\.MILLI\.,\.METRE\.\)/);
  }
});

test('0.20 mm plus 0.10 mm leaves 0.10 mm of a 0.40 mm parallel gap', () => {
  assert.equal((0.40 - (0.20 + 0.10)).toFixed(2), '0.10');
});
