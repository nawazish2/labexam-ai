// Draws the arrows of a diagram page from window.EDGES, so each page only places its boxes.
// An edge runs from one side of a box to a side of another ('t', 'b', 'l', 'r'), with square
// turns and rounded corners:
//   { from: 'api', s: 'b', to: 'db', e: 't', label: 'reads, writes', fx: 0.3, tx: 0.5,
//     mid: 420, at: 0.5, cls: 'dash', lcls: 'on-grey' }
// fx and tx say where along each side it starts and ends (0 to 1; or fpx and tpx in pixels from
// the side's top or left), mid moves the middle turn,
// at says where along the arrow its label sits (or lx, ly put it at a point).
(function () {
  const canvas = document.querySelector('.canvas');
  const box = canvas.getBoundingClientRect();
  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('class', 'edges');
  svg.innerHTML =
    '<defs>' +
    ['#86868b', '#3a3a3c', '#b91c1c']
      .map(
        (c, i) =>
          `<marker id="edge-arrow-${i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">` +
          `<path d="M1 1 L9 5 L1 9 z" fill="${c}" stroke="none"/></marker>`,
      )
      .join('') +
    '</defs>';
  canvas.prepend(svg);

  const vertical = (s) => s === 't' || s === 'b';

  function anchor(id, side, f, px) {
    const el = document.getElementById(id);
    if (!el) throw new Error('no box ' + id);
    const r = el.getBoundingClientRect();
    const x = r.left - box.left, y = r.top - box.top;
    if (px != null) f = px / (vertical(side) ? r.width : r.height);
    if (side === 't') return [x + r.width * f, y];
    if (side === 'b') return [x + r.width * f, y + r.height];
    if (side === 'l') return [x, y + r.height * f];
    return [x + r.width, y + r.height * f];
  }

  function route(e) {
    const p = anchor(e.from, e.s, e.fx ?? 0.5, e.fpx);
    const q = anchor(e.to, e.e, e.tx ?? 0.5, e.tpx);
    if (vertical(e.s) && vertical(e.e)) {
      if (Math.abs(p[0] - q[0]) < 1) return [p, q];
      const m = e.mid ?? (p[1] + q[1]) / 2;
      return [p, [p[0], m], [q[0], m], q];
    }
    if (!vertical(e.s) && !vertical(e.e)) {
      if (Math.abs(p[1] - q[1]) < 1) return [p, q];
      const m = e.mid ?? (p[0] + q[0]) / 2;
      return [p, [m, p[1]], [m, q[1]], q];
    }
    return vertical(e.s) ? [p, [p[0], q[1]], q] : [p, [q[0], p[1]], q];
  }

  function rounded(pts, r = 10) {
    let d = `M${pts[0][0]},${pts[0][1]}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const [a, b, c] = [pts[i - 1], pts[i], pts[i + 1]];
      const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]), l2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
      const k = Math.min(r, l1 / 2, l2 / 2);
      const s = [b[0] - ((b[0] - a[0]) / l1) * k, b[1] - ((b[1] - a[1]) / l1) * k];
      const t = [b[0] + ((c[0] - b[0]) / l2) * k, b[1] + ((c[1] - b[1]) / l2) * k];
      d += ` L${s[0]},${s[1]} Q${b[0]},${b[1]} ${t[0]},${t[1]}`;
    }
    const z = pts[pts.length - 1];
    return d + ` L${z[0]},${z[1]}`;
  }

  function pointAt(pts, f) {
    const lens = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
    let left = lens.reduce((a, b) => a + b, 0) * f;
    for (let i = 0; i < lens.length; i++) {
      if (left <= lens[i]) {
        const t = lens[i] ? left / lens[i] : 0;
        return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t];
      }
      left -= lens[i];
    }
    return pts[pts.length - 1];
  }

  for (const e of window.EDGES || []) {
    const pts = route(e);
    const path = document.createElementNS(svgNS, 'path');
    path.setAttribute('d', rounded(pts));
    const cls = e.cls || '';
    path.setAttribute('class', cls);
    const m = cls.includes('back') ? 2 : cls.includes('strong') ? 1 : 0;
    if (!e.noHead) path.setAttribute('marker-end', `url(#edge-arrow-${m})`);
    if (e.both) path.setAttribute('marker-start', `url(#edge-arrow-${m})`);
    svg.appendChild(path);
    if (e.label) {
      const [x, y] = pointAt(pts, e.at ?? 0.5);
      const l = document.createElement('div');
      l.className = 'label ' + (e.lcls || '');
      l.innerHTML = e.label;
      l.style.left = (e.lx ?? x + (e.dx || 0)) + 'px';
      l.style.top = (e.ly ?? y + (e.dy || 0)) + 'px';
      canvas.appendChild(l);
    }
  }
  document.body.dataset.ready = '1';
})();
