const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8');
const dir = 'assets/cad/standard-parts';

test('CAD catalog and generator agree on the M8 section and its downloads', () => {
  const html = read('engineering-careers/cad-library.html');
  const card = html.match(/<section class="card" id="standard-parts-step">[\s\S]*?<\/section>/)?.[0];
  assert.ok(card);
  assert.ok(read('generate_cad_library.py').includes(card));
  assert.match(card, /<img[^>]+alt="[^"]+"/);
  for (const file of ['m8-joint.step','m8-screw.step','m8-nut.step','m8-washer.step','m8-joint.svg','m8-joint.py']) {
    assert.ok(card.includes('../' + dir + '/' + file));
    const contents = read(dir + '/' + file);
    assert.ok(contents.length > 100);
    if (file.endsWith('.step')) assert.match(contents, /SI_UNIT\(\.MILLI\.,\.METRE\.\)/);
  }
  assert.match(card, /not a procurement drawing/);
});

test('length stacks two plates, washer and nut under the screw head', () => {
  const length = 25;
  const grip = 6 + 6;
  const outside = length - grip - 1.6 - 6.5;
  assert.equal(outside.toFixed(2), '4.90');
  assert.match(read('engineering-careers/cad-library.html'), /<strong>4\.9 mm<\/strong>/);
});
