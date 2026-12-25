const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
test('slotted plate has matching accessible preview and direct downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const gen=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="slotted-mount-travel">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && gen.includes(section));
 assert.equal(html.split('<h3 id="slotted-mount-travel">').length,2);
 assert.match(section,/slotted-mount-travel\.svg"[^>]+alt="[^"]+"/);
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/slotted-mount-travel.'+ext;
  assert.ok(section.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/slotted-mount-travel.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
});
test('overall slot length is not usable shank center travel',()=>{
 assert.equal((28.60-8).toFixed(2),'20.60');
 assert.equal(((8.60-8)/2).toFixed(2),'0.30');
 const s=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 assert.match(s,/<strong>20.60 mm<\/strong>/);
 assert.match(s,/<strong>0.30 mm<\/strong>/);
 assert.match(s,/not simultaneously available at the rounded ends/);
 assert.match(s,/not a standardized fit, manufacturing drawing or load-rated clamp/);
});
