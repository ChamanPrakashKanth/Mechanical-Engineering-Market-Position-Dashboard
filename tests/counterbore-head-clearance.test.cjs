const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const name='counterbore-head-clearance';
test('Counterbore entry has direct downloads, accessible diagram, reference and unique index row',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="counterbore-head-clearance">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="counterbore-head-clearance">').length,2);
 assert.match(section,/counterbore-head-clearance\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*counterbore-head-clearance[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#counterbore-head-clearance"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+name+'.'+ext;
  assert.ok(section.includes('../'+path) && row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+name+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('fastener_handout.pdf'));
});
test('Counterbore recess, limiting radial clearance and illustrative tolerance chain agree with independent checks',()=>{
 const depth=5.5, height=5;
 const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-12);
 close(depth-height,.5);
 close(Math.min((6.6-6)/2,(12.8-12)/2),.3);
 close((12.8-12)/2,.4);
 close((depth-.1)-(height+.1),.3);
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="counterbore-head-clearance">[\s\S]+?(?=<\/section>)/)[0];
 for(const v of ['0.50 mm','0.30 mm','0.40 mm','0.299 mm','0.301 mm','Not a supplier model']) assert.ok(section.includes(v));
});
