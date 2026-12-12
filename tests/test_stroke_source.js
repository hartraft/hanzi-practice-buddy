/*
 * Node unit tests for js/stroke-source.js (no dependencies).
 * Run with: node tests/test_stroke_source.js
 */
'use strict';

const assert = require('node:assert');
const path = require('node:path');
const fs = require('node:fs');

const StrokeSource = require(path.join(__dirname, '..', 'js', 'stroke-source.js'));

let passed = 0;
function test(name, fn) {
  try {
    fn();
    passed++;
    console.log(`ok - ${name}`);
  } catch (err) {
    console.error(`FAIL - ${name}`);
    console.error(err);
    process.exitCode = 1;
  }
}

const VALID = {
  strokes: ['M10 10 L100 100 Z', 'M200 200 L300 300 Z'],
  medians: [[[10, 800], [100, 700]], [[200, 600], [300, 500]]]
};

function freshFixture() {
  StrokeSource.setAnimcjkData({ chars: { '房': VALID, 'broken': { strokes: [], medians: [] } } });
}

test('animcjk is primary for bundled characters', () => {
  freshFixture();
  const r = StrokeSource.resolveStrokeSource('房');
  assert.strictEqual(r.source, 'animcjk');
  assert.strictEqual(r.data, VALID);
  assert.strictEqual(StrokeSource.getLastResolved().source, 'animcjk');
});

test('hanzi-writer fallback for characters missing from AnimCJK data', () => {
  freshFixture();
  const r = StrokeSource.resolveStrokeSource('ㄊ');
  assert.strictEqual(r.source, 'hanzi-writer');
  assert.strictEqual(r.data, undefined);
});

test('invalid AnimCJK entries fall back instead of rendering garbage', () => {
  StrokeSource.setAnimcjkData({ chars: {
    emptyStrokes: { strokes: [], medians: [] },
    mismatched: { strokes: ['M0 0L1 1Z'], medians: [] },
    shortMedian: { strokes: ['M0 0L1 1Z'], medians: [[[1, 1]]] },
    nonFinite: { strokes: ['M0 0L1 1Z'], medians: [[[NaN, 1], [2, 2]]] }
  }});
  for (const c of ['emptyStrokes', 'mismatched', 'shortMedian', 'nonFinite']) {
    assert.strictEqual(StrokeSource.resolveStrokeSource(c).source, 'hanzi-writer', c);
  }
});

test('charDataLoader serves bundled AnimCJK data synchronously', () => {
  freshFixture();
  let got = null;
  StrokeSource.charDataLoader('房', d => { got = d; }, () => { throw new Error('should not error'); });
  assert.strictEqual(got, VALID);
});

test('charDataLoader falls back to the Hanzi Writer CDN per character', async () => {
  freshFixture();
  const calls = [];
  const originalFetch = global.fetch;
  global.fetch = (url) => {
    calls.push(url);
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({ strokes: ['M1 1L2 2Z'], medians: [[[1, 900], [2, 800]]] })
    });
  };
  try {
    const data = await new Promise((resolve, reject) => {
      StrokeSource.charDataLoader('ㄊ', resolve, reject);
    });
    assert.strictEqual(data.strokes.length, 1);
    assert.strictEqual(calls.length, 1);
    assert.ok(calls[0].includes('hanzi-writer-data@2.0/'), calls[0]);
    assert.ok(calls[0].endsWith(encodeURIComponent('ㄊ') + '.json'), calls[0]);
  } finally {
    global.fetch = originalFetch;
  }
});

test('charDataLoader reports an error when fallback data is invalid or unreachable', async () => {
  freshFixture();
  const originalFetch = global.fetch;
  global.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve({ strokes: [], medians: [] }) });
  try {
    await new Promise((resolve) => {
      StrokeSource.charDataLoader('X', () => resolve('loaded'), () => resolve('error'));
    }).then(r => assert.strictEqual(r, 'error'));
  } finally {
    global.fetch = originalFetch;
  }
  global.fetch = () => Promise.reject(new Error('network down'));
  try {
    await new Promise((resolve) => {
      StrokeSource.charDataLoader('X', () => resolve('loaded'), () => resolve('error'));
    }).then(r => assert.strictEqual(r, 'error'));
  } finally {
    global.fetch = originalFetch;
  }
});

test('computeTransform matches hanzi-writer 2.3 Positioner math', () => {
  const t = StrokeSource.computeTransform(300, 300, 20);
  assert.ok(Math.abs(t.scale - 260 / 1024) < 1e-12);
  assert.ok(Math.abs(t.xOffset - 20) < 1e-12);
  assert.ok(Math.abs(t.yOffset - (124 * (260 / 1024) + 20)) < 1e-12);
  // bottom-left and top-right character bounds map to the padded box corners
  const bl = StrokeSource.dataToScreen([0, -124], t, 300);
  const tr = StrokeSource.dataToScreen([1024, 900], t, 300);
  assert.ok(Math.abs(bl.x - 20) < 1e-9 && Math.abs(bl.y - 280) < 1e-9, bl);
  assert.ok(Math.abs(tr.x - 280) < 1e-9 && Math.abs(tr.y - 20) < 1e-9, tr);
});

test('strokeNumberLabels returns one clamped label per stroke, in order', () => {
  const medians = [
    [[512, 388]],           // near centre
    [[0, -124]],             // bottom-left corner -> label must clamp inside
    [[1024, 900]]            // top-right corner -> label must clamp inside
  ];
  const labels = StrokeSource.strokeNumberLabels(medians, 300, 300, 20);
  assert.strictEqual(labels.length, 3);
  assert.deepStrictEqual(labels.map(l => l.n), [1, 2, 3]);
  const centre = StrokeSource.dataToScreen([512, 388], StrokeSource.computeTransform(300, 300, 20), 300);
  assert.ok(Math.abs(labels[0].x - (centre.x - 14)) < 1e-9);
  assert.ok(Math.abs(labels[0].y - (centre.y - 14)) < 1e-9);
  for (const l of labels) {
    assert.ok(l.x >= 11 && l.x <= 300 - 11, l);
    assert.ok(l.y >= 11 && l.y <= 300 - 11, l);
  }
});

test('strokeNumberLabels handles empty input', () => {
  assert.deepStrictEqual(StrokeSource.strokeNumberLabels([], 300, 300, 20), []);
  assert.deepStrictEqual(StrokeSource.strokeNumberLabels(null, 300, 300, 20), []);
});

test('bundled dataset on disk loads through setAnimcjkData', () => {
  const payload = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'animcjk_zhhant.json'), 'utf8'));
  const count = StrokeSource.setAnimcjkData(payload);
  assert.ok(count > 300, `expected >300 chars, got ${count}`);
  assert.strictEqual(StrokeSource.resolveStrokeSource('房').source, 'animcjk');
  assert.strictEqual(StrokeSource.resolveStrokeSource('ㄊ').source, 'hanzi-writer');
});

console.log(`${passed} tests passed${process.exitCode ? ' (with failures)' : ''}`);
