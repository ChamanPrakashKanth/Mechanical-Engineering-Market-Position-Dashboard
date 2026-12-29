const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const name='gauge-block-stack';
test('Gauge block stack has unique accessible entry and direct downloadable source and STEP',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const generator=fs.readFileSync('generate_cad_library.py','utf8');
 const section=html.match(/<h3 id="gauge-block-stack">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && generator.includes(section));
 assert.equal(html.split('<h3 id="gauge-block-stack">').length,2);
 assert.match(section,/gauge-block-stack\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*gauge-block-stack[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#gauge-block-stack"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+name+'.'+ext;
  assert.ok(section.includes('../'+path) && row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+name+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('nistmonograph180.pdf'));
});
test('Gauge block nominal stack and illustrative unit conversion agree with published example',()=>{
 const nominal=20+5+1.3, dev=(.2-.1+.3)/1000;
 assert.equal(nominal.toFixed(3),'26.300');
 assert.equal(dev.toFixed(4),'0.0004');
 assert.equal((nominal+dev).toFixed(4),'26.3004');
 assert.equal((30*9*.01).toFixed(1),'2.7');
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="gauge-block-stack">[\s\S]+?(?=<\/section>)/)[0];
 for(const value of ['26.300 mm','0.0004 mm','26.3004 mm','2.7 mm³','not a measurement uncertainty','Not a calibration artifact'])assert.ok(section.includes(value));
});
