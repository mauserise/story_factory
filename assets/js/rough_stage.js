/* Deterministic, seeded offline rough-SVG and auto-fit helper for story_factory. */
(function (globalScope) {
  function createSeededRng(seed) {
    let a = (seed >>> 0) || 1;
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function roughStrokePath(points, seed, roughness, bowing) {
    if (!points || points.length < 2) return '';
    const rng = createSeededRng(seed || 42);
    const rough = roughness == null ? 1.35 : roughness;
    const bow = bowing == null ? 1.2 : bowing;

    function buildPass(scale) {
      let d = `M ${points[0][0].toFixed(1)} ${points[0][1].toFixed(1)}`;
      for (let i = 1; i < points.length; i++) {
        const [x0, y0] = points[i - 1];
        const [x1, y1] = points[i];
        const dx = x1 - x0;
        const dy = y1 - y0;
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len;
        const ny = dx / len;
        const bend = (rng() - 0.5) * bow * 4.5 * scale;
        const jx = (rng() - 0.5) * rough * 2.2 * scale;
        const jy = (rng() - 0.5) * rough * 2.2 * scale;
        const mx = (x0 + x1) * 0.5 + nx * bend + jx;
        const my = (y0 + y1) * 0.5 + ny * bend + jy;
        const ex = x1 + (rng() - 0.5) * rough * 1.4 * scale;
        const ey = y1 + (rng() - 0.5) * rough * 1.4 * scale;
        d += ` Q ${mx.toFixed(1)} ${my.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;
      }
      return d;
    }

    return buildPass(1.0);
  }

  function roughDoublePaths(points, seed, roughness, bowing) {
    return [
      roughStrokePath(points, seed, roughness, bowing),
      roughStrokePath(points, (seed || 42) + 17, (roughness || 1.35) * 0.85, (bowing || 1.2) * 0.9),
    ];
  }

  function roughArrowGeometry(x1, y1, cx, cy, x2, y2, headLen, seed) {
    const rng = createSeededRng(seed || 42);
    const jcx = cx + (rng() - 0.5) * 6;
    const jcy = cy + (rng() - 0.5) * 6;
    const shaftD = `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${jcx.toFixed(1)} ${jcy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
    const angle = Math.atan2(y2 - jcy, x2 - jcx);
    const spread = Math.PI / 6.2;
    const hLen = headLen || 22;
    const p1x = x2 - hLen * Math.cos(angle - spread);
    const p1y = y2 - hLen * Math.sin(angle - spread);
    const p2x = x2 - hLen * Math.cos(angle + spread);
    const p2y = y2 - hLen * Math.sin(angle + spread);
    const headD = `M ${p1x.toFixed(1)} ${p1y.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)} L ${p2x.toFixed(1)} ${p2y.toFixed(1)}`;
    return { shaftD, headD };
  }

  function roughRectPath(x, y, w, h, seed, roughness) {
    const pts = [
      [x, y],
      [x + w, y],
      [x + w, y + h],
      [x, y + h],
      [x, y],
    ];
    return roughStrokePath(pts, seed, roughness, 0.8);
  }

  function initStrokeDraw(pathEl) {
    if (!pathEl || typeof pathEl.getTotalLength !== 'function') return 0;
    const len = Math.max(1, Math.ceil(pathEl.getTotalLength()));
    pathEl.style.strokeDasharray = String(len);
    pathEl.style.strokeDashoffset = String(len);
    return len;
  }

  function stepStrokeDraw(pathEl, len, progress) {
    if (!pathEl || !len) return;
    const clamped = Math.max(0, Math.min(1, progress));
    pathEl.style.strokeDashoffset = String(len * (1 - clamped));
  }

  function shrinkToFit(el, maxFontPx, minFontPx) {
    if (!el) return;
    let size = maxFontPx || parseFloat(getComputedStyle(el).fontSize) || 44;
    const floor = minFontPx || 18;
    el.style.fontSize = `${size}px`;
    let guard = 0;
    while (
      guard < 40 &&
      size > floor &&
      (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
    ) {
      size -= 2;
      el.style.fontSize = `${size}px`;
      guard++;
    }
  }

  globalScope.StoryRough = {
    createSeededRng,
    roughStrokePath,
    roughDoublePaths,
    roughArrowGeometry,
    roughRectPath,
    initStrokeDraw,
    stepStrokeDraw,
    shrinkToFit,
  };
})(window);
