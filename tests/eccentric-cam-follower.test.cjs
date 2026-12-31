const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const name='eccentric-cam-follower';
test('Eccentric cam has unique accessible entry and direct STEP/source downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="eccentric-cam-follower">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="eccentric-cam-follower">').length,2);
 assert.match(section,/eccentric-cam-follower\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*eccentric-cam-follower[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#eccentric-cam-follower"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+name+'.'+ext;
  assert.ok(section.includes('../'+path) && row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+name+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('chpt6.html'));
});
test('Eccentric circular disk support height independently gives stated nominal follower stroke',()=>{
 const pts=[0,90,180,270].map(a=>Math.round(20+4*Math.sin(a*Math.PI/180)));
 assert.deepEqual(pts,[20,24,20,16]);
 assert.equal(Math.max(...pts)-Math.min(...pts),8);
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="eccentric-cam-follower">[\s\S]+?(?=<\/section>)/)[0];
 for(const v of ['8 mm','20, 24, 20 and 16 mm','90° high pose','0.01 mm','Not a supplier model'])assert.ok(section.includes(v));
});
