const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const stem='three-point-support-plane';
test('three-point support model is accessible through one static index row and worked example',()=>{
 const html=fs.readFileSync('engineering-careers/cad-library.html','utf8');
 const section=html.match(/<h3 id="three-point-support-plane">[\s\S]+?(?=<\/section>)/)?.[0];
 assert.ok(section && fs.readFileSync('generate_cad_library.py','utf8').includes(section));
 assert.equal(html.split('<h3 id="three-point-support-plane">').length,2);
 assert.match(section,/three-point-support-plane\.svg"[^>]+alt="[^"]+"/);
 const row=html.match(/<tr data-step-row="[^"]*three-point-support-plane[^"]*">[\s\S]*?<\/tr>/)?.[0];
 assert.ok(row && row.includes('href="#three-point-support-plane"'));
 for(const ext of ['step','py','svg']){
  const path='assets/cad/standard-parts/'+stem+'.'+ext;
  assert.ok(section.includes('../'+path)&&row.includes('../'+path));
  assert.ok(fs.statSync(path).size>100);
 }
 assert.match(fs.readFileSync('assets/cad/standard-parts/'+stem+'.step','utf8'),/^ISO-10303-21;[\s\S]*END-ISO-10303-21;/);
 assert.ok(section.includes('Final%20Report%202003.pdf'));
});
test('three support centres define a plane and fourth pad clearance has an independent check',()=>{
 const a=[-20,-12],b=[20,-12],c=[0,12];
 const area=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
 assert.equal(area,480);
 const gap=(5+8)-(5+7.7);
 assert.ok(Math.abs(gap-.3)<1e-12);
 assert.ok(Math.abs(gap-.29-.01)<1e-12);
 assert.ok(Math.abs(gap-.30)<1e-12);
 assert.ok(gap-.31<0);
 const section=fs.readFileSync('engineering-careers/cad-library.html','utf8').match(/<h3 id="three-point-support-plane">[\s\S]+?(?=<\/section>)/)[0];
 for(const v of ['0.30 mm','480 mm²','0.29 mm','0.31 mm','six valid solids','Not a complete 3-2-1 locator']) assert.ok(section.includes(v));
});
