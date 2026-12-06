const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = p => fs.readFileSync(path.join(__dirname, '..', p), 'utf8');

test('simulation catalog links the thermal gap model, editable source, and benchmark', () => {
  const page = read('engineering-careers/simulation-cad-library.html');
  const card = page.match(/<section class="card" id="thermal-expansion-gap">([\s\S]*?)<\/section>/)[1];
  for (const ext of ['step', 'py', 'svg']) {
    const asset = 'assets/cad/simulation/thermal-expansion-gap.' + ext;
    assert.ok(card.includes('../' + asset), asset);
    assert.ok(read(asset).trim());
  }
  const step = read('assets/cad/simulation/thermal-expansion-gap.step');
  assert.ok(step.startsWith('ISO-10303-21;'));
  assert.ok(step.includes('SI_UNIT(.MILLI.,.METRE.)'));
  assert.equal((step.match(/MANIFOLD_SOLID_BREP/g) || []).length, 2);
  assert.ok(card.includes('thermal-expansion-worked-example.html'));
  assert.ok(card.includes('not an FEA result'));
  assert.ok(read('generate_simulation_cad.py').includes(card));
});

test('thermal gap example matches the two regimes from strain compatibility', () => {
  const alpha = 12e-6, length = 1000, gap = 0.5, initial = 20, modulus = 200000, area = 100;
  const free = temperature => alpha * length * (temperature - initial);
  const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, `${a} ≠ ${b}`);
  near(gap - free(60), 0.02);
  near(initial + gap / (alpha * length), 61.6666666667);
  near(free(80), 0.72);
  const stress = modulus * (Math.min(gap, free(80)) - free(80)) / length;
  near(stress, -44);
  near(stress * area / 1000, -4.4);
});
