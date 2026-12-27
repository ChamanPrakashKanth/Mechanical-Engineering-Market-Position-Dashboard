const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const name='shoulder-spacer-clearance';
test('shoulder and chamfered spacer assembly has unique accessible entry and matching downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="shoulder-spacer-clearance">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="shoulder-spacer-clearance">').length,2);
 assert.match(section,/shoulder-spacer-clearance\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*shoulder-spacer-clearance[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#shoulder-spacer-clearance"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+name+'.'+ext;
  assert.ok(section.includes('../'+path) && row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+name+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});
test('shoulder transition and relief example states independent overlap and clearance bounds',()=>{
 // Radius of shaft transition r=7-z; integral of pi(r²−bore²) from z=0 to .9.
 const bore=6.1, z=7-bore;
 const volume=Math.PI*((49-bore*bore)*z-7*z*z+z*z*z/3);
 assert.equal(z.toFixed(2),'0.90');
 assert.equal(volume.toFixed(3),'16.286');
 assert.equal((7.3-7).toFixed(2),'0.30');
 assert.equal((bore-6).toFixed(2),'0.10');
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="shoulder-spacer-clearance">[\s\S]+?(?=<\/section>)/)[0];
 for(const token of ['16.286 mm³','0.099 mm','0.101 mm','conical, not a stress-relieving radius','not a standard fit'])assert.ok(section.includes(token));
});
