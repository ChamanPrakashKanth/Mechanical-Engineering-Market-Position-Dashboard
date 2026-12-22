const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

test('keyed shaft entry matches generator and all downloads exist', () => {
  const html = fs.readFileSync('engineering-careers/cad-library.html', 'utf8');
  const anchor = '<h3 id="keyed-shaft-hub">';
  const section = html.match(/<h3 id="keyed-shaft-hub">[\s\S]+?(?=<\/section>)/)?.[0];
  assert.ok(section);
  assert.equal(html.split(anchor).length, 2);
  assert.ok(fs.readFileSync('generate_cad_library.py','utf8').includes(section));
  assert.match(section, /keyed-shaft-hub\.svg"[^>]+alt="[^"]+"/);
  for(const ext of ['step','py','svg']) {
    const path = 'assets/cad/standard-parts/keyed-shaft-hub.'+ext;
    assert.ok(section.includes('../'+path));
    assert.ok(fs.statSync(path).size > 100);
  }
  assert.match(fs.readFileSync('assets/cad/standard-parts/keyed-shaft-hub.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});

test('radial and side clearance calculations are distinct', () => {
  const top = 12.8 - 6.5 - 6;
  const side = (6.2 - 6) / 2;
  assert.equal(top.toFixed(2),'0.30');
  assert.equal(side.toFixed(2),'0.10');
  const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
  assert.ok(html.includes('<strong>'+top.toFixed(2)+' mm</strong> nominal top clearance'));
  assert.ok(html.includes('<strong>'+side.toFixed(2)+' mm</strong> nominal clearance at each side'));
});
