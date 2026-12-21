const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

test('bearing arrangement entry matches the generator and downloads exist', () => {
  const html = fs.readFileSync('engineering-careers/cad-library.html', 'utf8');
  const anchor = '<h3 id="fixed-floating-bearing">';
  const section = html.match(/<h3 id="fixed-floating-bearing">[\s\S]+?(?=<\/section>)/)?.[0];
  assert.ok(section);
  assert.equal(html.split(anchor).length, 2);
  assert.ok(fs.readFileSync('generate_cad_library.py', 'utf8').includes(section));
  assert.match(section, /fixed-floating-bearing\.svg"[^>]+alt="[^"]+"/);
  for (const extension of ['step', 'py', 'svg']) {
    const path = 'assets/cad/standard-parts/fixed-floating-bearing.' + extension;
    assert.ok(section.includes('../' + path));
    assert.ok(fs.statSync(path).size > 100);
  }
  assert.match(fs.readFileSync('assets/cad/standard-parts/fixed-floating-bearing.step', 'utf8'),
               /^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});

test('shaft growth uses only the one-way pocket clearance', () => {
  const growth = 120 * 80 * 12e-6;
  const travel = (13 - 12) / 2;
  assert.equal(growth.toFixed(4), '0.1152');
  assert.equal((travel - growth).toFixed(4), '0.3848');
  const html = fs.readFileSync('engineering-careers/cad-library.html', 'utf8');
  assert.ok(html.includes('<strong>' + growth.toFixed(4) + ' mm</strong>'));
  assert.ok(html.includes('<strong>' + (travel - growth).toFixed(4) + ' mm</strong>'));
});
