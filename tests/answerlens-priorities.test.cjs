const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { Script, runInNewContext } = require('node:vm');
const html = readFileSync(join(__dirname, '../answerlens/index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const start = script.indexOf('function prioritizeFindings(');
const end = script.indexOf('function auditHTML(', start);
const prioritize = runInNewContext(script.slice(start,end) + '; prioritizeFindings');
const flag = (id, status='review', weight=1) => ({id,status,weight,evidence:'observed'});
const ids = (findings) => Array.from(prioritize(findings), x=>x.id);

test('AnswerLens prioritizes eligibility over editorial weights', () => {
  assert.deepEqual(ids([flag('questions','review',3),flag('index'),flag('response'),flag('title')]),
    ['response','index','title']);
  assert.equal(prioritize([flag('index')])[0].priority, 'Verify search eligibility');
});

test('AnswerLens avoids duplicating an indexing block without hiding independent snippet reviews', () => {
  assert.deepEqual(ids([flag('index'),flag('snippet'),flag('alt'),flag('answer')]), ['index','alt','answer']);
  assert.deepEqual(ids([flag('index','pass'),flag('snippet')]), ['snippet']);
});

test('AnswerLens excludes untested and passing checks and labels editorial suggestions', () => {
  assert.deepEqual(ids([flag('index','not-checked'),flag('title','pass')]), []);
  assert.equal(prioritize([flag('text')])[0].priority, 'Optional editorial review');
  assert.equal(prioritize([flag('alt')])[0].evidence, 'observed');
});

test('AnswerLens exposes the same priority list in the UI and both existing downloads', () => {
  assert.match(html, /<ol id="next-steps"><\/ol>/);
  assert.match(script, /nextSteps:prioritizeFindings\(checks\)/);
  assert.match(script, /const steps=report\.nextSteps/);
  assert.match(script, /JSON\.stringify\(report,null,2\)/);
  assert.match(script, /## What to do first.*report\.nextSteps/);
  new Script(script);
});
