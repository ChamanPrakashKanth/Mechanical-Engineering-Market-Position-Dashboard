const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

test('two-piece shaft collar has accessible preview and matching catalog downloads', () => {
  const html = fs.readFileSync('engineering-careers/cad-library.html','utf8');
  const generator = fs.readFileSync('generate_cad_library.py','utf8');
  const anchor = '<h3 id="two-piece-shaft-collar">';
  const section = html.match(/<h3 id="two-piece-shaft-collar">[\s\S]+?(?=<\/section>)/)?.[0];
  assert.ok(section && generator.includes(section));
  assert.equal(html.split(anchor).length,2);
  assert.match(section,/two-piece-shaft-collar\.svg"[^>]+alt="[^"]+"/);
  for (const ext of ['step','py','svg']) {
    const path='assets/cad/standard-parts/two-piece-shaft-collar.'+ext;
    assert.ok(section.includes('../'+path));
    assert.ok(fs.statSync(path).size>100);
  }
  assert.match(fs.readFileSync('assets/cad/standard-parts/two-piece-shaft-collar.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});

test('collar nominal radial clearance and split are separate dimensions', () => {
  assert.equal(((20.20-20.00)/2).toFixed(2),'0.10');
  assert.equal((0.50-(-0.50)).toFixed(2),'1.00');
  const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
  assert.match(html,/<strong>0.10 mm<\/strong> nominal radial clearance/);
  assert.match(html,/leaving a 1.00 mm gap/);
  assert.match(html,/not the holding force of a real clamp/);
});
