const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const stem='go-no-go-plug-gauge';
test('GO/NO-GO gauge has one accessible static catalog row and checked downloads',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const section=html.match(/<h3 id="go-no-go-plug-gauge">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && fs.readFileSync('generate_cad_library.py','utf8').includes(section));
 assert.equal(html.split('<h3 id="go-no-go-plug-gauge">').length,2);
 const row=html.match(/<tr data-step-row="[^"]*go-no-go-plug-gauge[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#go-no-go-plug-gauge"'));
 assert.match(section,/go-no-go-plug-gauge\.svg"[^>]+alt="[^"]+"/);
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+stem+'.'+ext;
  assert.ok(row.includes('../'+path) && section.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+stem+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('pin-gages') && section.includes('Product-Fundamentals.pdf'));
});
test('nominal cylindrical plug trials classify undersize, middle and oversize holes',()=>{
 const bores=[9.8,10.1,10.4], plugs=[10,10.3];
 assert.deepEqual(bores.map(d=>plugs.map(p=>p<d)),[[false,false],[true,false],[true,true]]);
 assert.ok(Math.abs((bores[1]-plugs[0])/2-.05)<1e-12);
 assert.ok(Math.abs((plugs[1]-bores[1])/2-.10)<1e-12);
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="go-no-go-plug-gauge">[\s\S]+?(?=<\/section>)/)[0];
 for(const v of ['0.05 mm','0.10 mm','five solids','blocked/blocked, passes/blocked, passes/passes','No calibrated gauge'])assert.ok(section.includes(v));
});
