const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

test('CAD hub offers an HTML jump from its main actions to the STEP collection', () => {
  const html = read('engineering-careers/cad-library.html');
  const generator = read('generate_cad_library.py');
  const link = '<a class="cta secondary" href="#quick-step-downloads">Browse free STEP downloads</a>';
  const target = 'id="quick-step-downloads"';
  const actions = html.match(/<div class="actions">([\s\S]*?)<\/div>/)?.[1];
  assert.ok(actions?.includes(link));
  assert.ok(generator.includes(link));
  assert.equal(html.split(target).length, 2);
  assert.ok(html.indexOf(link) < html.indexOf(target));
  assert.match(html.slice(html.indexOf(target)), /Free standard parts CAD downloads \(STEP\)[\s\S]*?download href="[^"]+\.step"/);
});
