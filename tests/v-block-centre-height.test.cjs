const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const name='v-block-centre-height';
test('V-block workpiece assembly has unique accessible entry and direct downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="v-block-centre-height">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="v-block-centre-height">').length,2);
 assert.match(section,/v-block-centre-height\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*v-block-centre-height[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#v-block-centre-height"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+name+'.'+ext;
  assert.ok(section.includes('../'+path) && row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+name+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('cad-industrial-v-block.html'));
});
test('90 degree V-block height example independently distinguishes centre and top shifts',()=>{
 const angle=Math.PI/4, h=(d)=>d/2/Math.sin(angle), delta=h(20.2)-h(20);
 assert.equal(h(20).toFixed(3),'14.142');
 assert.equal((h(20)+10).toFixed(3),'24.142');
 assert.equal((h(20)+20).toFixed(3),'34.142');
 assert.equal(delta.toFixed(3),'0.141');
 assert.equal((delta+.1).toFixed(3),'0.241');
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="v-block-centre-height">[\s\S]+?(?=<\/section>)/)[0];
 for(const token of ['14.142 mm','24.142 mm','34.142 mm','0.141 mm','0.241 mm','0.01 mm upward','0.01 mm downward','not a metrology calibration'])assert.ok(section.includes(token));
});
