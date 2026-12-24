const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const cp = require('node:child_process');
const html = fs.readFileSync('engineering-careers/cad-library.html','utf8');

test('generated quick STEP table is at the top and exactly matches source entries', () => {
  const source = fs.readFileSync('generate_cad_library.py','utf8');
  const section = source.match(/STANDARD_PARTS_STEP = """([\s\S]*?)"""/)[1];
  const generated = cp.execFileSync('python3',['-c','import sys; from scripts.cad_step_index import make_step_quick_index; print(make_step_quick_index(sys.stdin.read()), end="")'],{input:section,encoding:'utf8'});
  assert.ok(html.includes(generated));
  const existingCoupon = '<a class="cta" href="3d-print-hole-fit-coupon-generator.html">Generate a hole-fit coupon →</a>';
  assert.ok(html.includes(existingCoupon) && source.includes(existingCoupon));
  assert.ok(html.indexOf('id="quick-step-downloads"') < html.indexOf('<h2>What is included?</h2>'));
  assert.equal(html.split('id="quick-step-downloads"').length,2);
  assert.equal(html.split('id="standard-parts-step"').length,2);
  const oldLinks = Array.from(section.matchAll(/href="([^"]+\.(?:step|py))"/g),m=>m[1]);
  const newLinks = Array.from(generated.matchAll(/href="([^"]+\.(?:step|py))"/g),m=>m[1]);
  assert.deepEqual(new Set(newLinks),new Set(oldLinks));
  for (const link of newLinks) assert.ok(fs.existsSync(link.replace(/^\.\.\//,'')));
  const expectedCount = new Set(section.match(/<h3[^>]*>[^<]+<\/h3>/g)).size;
  assert.equal((generated.match(/data-step-row="/g)||[]).length,expectedCount);
  assert.match(generated,/scope="col"/);
  assert.match(generated,/scope="row"/);
  assert.ok(generated.includes('role="status">' + expectedCount + ' assemblies'));
  assert.match(generated,/id="step-filter-controls" hidden/);
  assert.match(generated,/id="step-search" type="search"/);
  assert.match(generated,/not supplier-certified standard parts or fabrication drawings/);
});

test('later STEP entries automatically appear with an honest dimension fallback', () => {
  const snippet='<h3 id="future-shaft">Future shaft sample</h3><img src="../assets/cad/standard-parts/future-shaft.svg" alt="Sample preview"><a class="cta" download href="../assets/cad/standard-parts/future-shaft.step">STEP</a><a download href="../assets/cad/standard-parts/future-shaft.py">Python</a>';
  const result=cp.execFileSync('python3',['-c','import sys; from scripts.cad_step_index import make_step_quick_index; print(make_step_quick_index(sys.stdin.read()))'],{input:snippet,encoding:'utf8'});
  assert.match(result,/Shaft assemblies/);
  assert.match(result,/See worked example for dimensions/);
  assert.match(result,/future-shaft\.step/);
  assert.match(result,/future-shaft\.py/);
  assert.match(result,/href="#future-shaft"/);
  assert.match(result,/role="status">1 assembly/);
});
