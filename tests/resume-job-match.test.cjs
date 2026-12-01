'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '../engineering-careers/mechanical-engineering-resume-checker.html'), 'utf8');
const script = html.match(/<script>([\s\S]+?)<\/script>/)[1];

// Exercise the real inline form handlers without adding a browser dependency to CI.
function checker() {
  const elements = new Map();
  const element = () => ({
    textContent: '', children: [], listeners: new Map(),
    append(...children) { this.children.push(...children); },
    replaceChildren() { this.children = []; },
    focus() {},
    addEventListener(name, fn) { this.listeners.set(name, fn); },
    requestSubmit() { this.listeners.get('submit')({ preventDefault() {} }); },
  });
  function get(id) {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  }
  vm.runInNewContext(script, { document: { createElement: element, getElementById: get } });
  const result = () => get('report').children;
  const compare = (job, resume) => {
    get('job').value = job;
    get('resume').value = resume;
    get('match-form').requestSubmit();
    return result();
  };
  return { compare, result, demo: () => get('demo').listeners.get('click')() };
}

test('FreeCAD is recognized case-insensitively as its own skill group', () => {
  const { compare } = checker();
  const report = compare('FreeCAD and Python', 'Built a part in fReEcAd.');
  assert.equal(report[0].textContent, '50%');
  assert.match(report[1].textContent, /1 of 2 recognized job skill groups/);
  assert.equal(report[3].children[0].textContent, 'FreeCAD');
  assert.equal(report[5].children[0].textContent, 'Python');
  const missing = compare('FreeCAD', 'Used Python to check dimensions.');
  assert.match(missing[6].children[0].textContent, /FreeCAD.*parameter change.*regenerated drawing/);
});

test('FreeCAD does not match generic CAD, other tools or longer words', () => {
  const { compare } = checker();
  for (const other of ['CAD', 'SolidWorks', 'FreeCADist']) {
    assert.equal(compare('FreeCAD', other)[0].textContent, '0%');
  }
  assert.equal(compare('CAD', 'FreeCAD')[0].textContent, '0%');
});

test('the fictional demo and unrecognized-posting behavior stay unchanged', () => {
  const { compare, demo, result } = checker();
  demo();
  assert.equal(result()[0].textContent, '60%');
  assert.equal(compare('Widget assembly', 'FreeCAD')[0].textContent, 'No recognized technical terms');
});
