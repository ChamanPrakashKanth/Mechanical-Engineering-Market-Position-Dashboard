const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
test('flanged bushing assembly has unique accessible entry and matching source downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const gen=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="flanged-bushing-clearance">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && gen.includes(section));
 assert.equal(html.split('<h3 id="flanged-bushing-clearance">').length,2);
 assert.match(section,/flanged-bushing-clearance\.svg"[^>]+alt="[^"]+"/);
 for(const ext of ['step','py','svg']){
  const name='assets/cad/standard-parts/flanged-bushing-clearance.'+ext;
  assert.ok(section.includes('../'+name));
  assert.ok(fs.statSync(name).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/flanged-bushing-clearance.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});
test('nominal radial clearance stack uses half each diametral difference and states bounds',()=>{
 const outer=(20.10-20.00)/2,inner=(12.20-12.00)/2;
 assert.equal(outer.toFixed(2),'0.05');
 assert.equal(inner.toFixed(2),'0.10');
 assert.equal((outer+inner).toFixed(2),'0.15');
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const section=html.match(/<h3 id="flanged-bushing-clearance">[\s\S]+?(?=<\/section>)/)[0];
 assert.match(section,/<strong>0.15 mm<\/strong>/);
 assert.match(section,/assume no tilt/);
 assert.match(section,/not a supplier bearing, standardized fit/);
 assert.match(section,/0.148 mm total/);
});
