const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

test('piloted flange pair is accessible and linked in the generated CAD hub',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="piloted-flange-pair">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="piloted-flange-pair">').length,2);
 assert.match(section,/piloted-flange-pair\.svg"[^>]+alt="[^"]+"/);
 for(const ext of ['step','svg','py']){
  const p='assets/cad/standard-parts/piloted-flange-pair.'+ext;
  assert.ok(section.includes('../'+p));
  assert.ok(fs.statSync(p).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/piloted-flange-pair.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});
test('pilot clearance is radial, pocket gap axial; model has no rating',()=>{
 assert.equal(((20.20-20)/2).toFixed(2),'0.10');
 assert.equal((3.50-3).toFixed(2),'0.50');
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 assert.match(html,/<strong>0.10 mm<\/strong> nominal radial clearance/);
 assert.match(html,/<strong>0.50 mm<\/strong> clearance between the pilot end and pocket bottom/);
 assert.match(html,/not a supplier or pressure-rated flange/);
});
