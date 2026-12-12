/*
 * Stroke data source resolution for hanzi-practice-buddy.
 *
 * Primary source: bundled AnimCJK ZhHant (Taiwan-oriented Traditional Chinese)
 * stroke data in data/animcjk_zhhant.json, converted to Hanzi Writer charData
 * format ({ strokes, medians }). Per-character fallback: Hanzi Writer's default
 * CDN dataset (hanzi-writer-data@2.0 on jsdelivr), fetched on demand and
 * cached by the service worker like before.
 *
 * Works in the browser (window.StrokeSource) and in Node (module.exports)
 * so the logic can be unit-tested without a DOM.
 */
(function (root, factory) {
  const mod = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = mod;
  if (root) root.StrokeSource = mod;
})(typeof self !== 'undefined' ? self : globalThis, function () {
  'use strict';

  // Same base URL Hanzi Writer 2.3 uses by default (src/defaultCharDataLoader.js).
  const HANZI_WRITER_DATA_BASE = 'https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0/';
  const ANIMCJK_DATA_URL = 'data/animcjk_zhhant.json';

  // Hanzi Writer 2.3 Positioner: character bounds in data coordinates.
  const BOUNDS = { x0: 0, y0: -124, x1: 1024, y1: 900 };
  const DEFAULT_PADDING = 20;

  let animcjkChars = {};
  let lastResolved = null;

  function isValidCharData(d) {
    return !!d &&
      Array.isArray(d.strokes) && d.strokes.length > 0 &&
      d.strokes.every(s => typeof s === 'string' && s.length > 0) &&
      Array.isArray(d.medians) && d.medians.length === d.strokes.length &&
      d.medians.every(m => Array.isArray(m) && m.length >= 2 &&
        m.every(p => Array.isArray(p) && p.length === 2 &&
          Number.isFinite(p[0]) && Number.isFinite(p[1])));
  }

  // Accepts the full bundled payload ({ meta, chars }) or a bare chars map.
  function setAnimcjkData(payload) {
    const chars = payload && payload.chars ? payload.chars : payload;
    animcjkChars = chars && typeof chars === 'object' ? chars : {};
    return Object.keys(animcjkChars).length;
  }

  function loadAnimcjkData(url) {
    const fetchFn = (typeof fetch !== 'undefined') ? fetch : null;
    if (!fetchFn) return Promise.resolve(false);
    return fetchFn(url || ANIMCJK_DATA_URL)
      .then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); })
      .then(payload => { setAnimcjkData(payload); return true; })
      .catch(() => false); // offline / missing file: per-char fallback still works
  }

  // Decide which renderer/data source serves a character. Per character, never global.
  // Returns { source: 'animcjk', data } or { source: 'hanzi-writer' }.
  function resolveStrokeSource(char) {
    const d = animcjkChars[char];
    let resolved;
    if (isValidCharData(d)) {
      resolved = { source: 'animcjk', data: d };
    } else {
      resolved = { source: 'hanzi-writer' };
    }
    lastResolved = { char: char, source: resolved.source };
    return resolved;
  }

  function getLastResolved() { return lastResolved; }

  // Hanzi Writer 2.x charDataLoader signature: (char, onLoad, onError).
  function charDataLoader(char, onLoad, onError) {
    const resolved = resolveStrokeSource(char);
    if (resolved.source === 'animcjk') {
      onLoad(resolved.data);
      return;
    }
    const fetchFn = (typeof fetch !== 'undefined') ? fetch : null;
    if (!fetchFn) {
      if (onError) onError(new Error('fetch unavailable'));
      return;
    }
    fetchFn(HANZI_WRITER_DATA_BASE + encodeURIComponent(char) + '.json')
      .then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); })
      .then(d => {
        if (!isValidCharData(d)) throw new Error('invalid hanzi-writer data for ' + char);
        onLoad(d);
      })
      .catch(err => { if (onError) onError(err); });
  }

  // --- Geometry helpers (mirror hanzi-writer 2.3 Positioner) ---

  function computeTransform(width, height, padding) {
    const p = (padding === undefined) ? DEFAULT_PADDING : padding;
    const preW = BOUNDS.x1 - BOUNDS.x0;
    const preH = BOUNDS.y1 - BOUNDS.y0;
    const effW = width - 2 * p;
    const effH = height - 2 * p;
    const scale = Math.min(effW / preW, effH / preH);
    const xBuf = p + (effW - scale * preW) / 2;
    const yBuf = p + (effH - scale * preH) / 2;
    return {
      scale: scale,
      xOffset: -BOUNDS.x0 * scale + xBuf,
      yOffset: -BOUNDS.y0 * scale + yBuf
    };
  }

  // data (y-up) -> screen (y-down) pixels inside the writer box
  function dataToScreen(point, t, height) {
    return {
      x: point[0] * t.scale + t.xOffset,
      y: height - (point[1] * t.scale + t.yOffset)
    };
  }

  // One label per stroke, anchored at the stroke's start (first median point),
  // nudged up-left and clamped inside the box so it stays clear of the glyph.
  function strokeNumberLabels(medians, width, height, padding) {
    if (!Array.isArray(medians) || !medians.length) return [];
    const t = computeTransform(width, height, padding);
    const offX = -14, offY = -14;
    const r = 11; // label radius for clamping
    return medians.map((m, i) => {
      const p = dataToScreen(m[0], t, height);
      return {
        n: i + 1,
        x: Math.min(Math.max(p.x + offX, r), width - r),
        y: Math.min(Math.max(p.y + offY, r), height - r)
      };
    });
  }

  return {
    HANZI_WRITER_DATA_BASE: HANZI_WRITER_DATA_BASE,
    ANIMCJK_DATA_URL: ANIMCJK_DATA_URL,
    BOUNDS: BOUNDS,
    DEFAULT_PADDING: DEFAULT_PADDING,
    isValidCharData: isValidCharData,
    setAnimcjkData: setAnimcjkData,
    loadAnimcjkData: loadAnimcjkData,
    resolveStrokeSource: resolveStrokeSource,
    getLastResolved: getLastResolved,
    charDataLoader: charDataLoader,
    computeTransform: computeTransform,
    dataToScreen: dataToScreen,
    strokeNumberLabels: strokeNumberLabels
  };
});
