// 健脑房 v39 —— 预期提升区间 vs 真实走势图 SVG（共享于建档预览页与长期方案页）

export function buildProjectionSvg(projection) {
  const curve = Array.isArray(projection?.curve) ? projection.curve : [];
  const ns = 'http://www.w3.org/2000/svg';
  const W = 540;
  const H = 210;
  const padL = 42;
  const padR = 24;
  const padT = 22;
  const padB = 34;

  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.setAttribute('class', 'pl-proj-svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', '长期健脑方案预期提升区间与实际轨迹对照图');

  if (!curve.length) return svg;

  const allVals = [];
  curve.forEach((p) => {
    if (p.expected_low != null) allVals.push(Number(p.expected_low));
    if (p.expected_high != null) allVals.push(Number(p.expected_high));
    if (p.actual != null) allVals.push(Number(p.actual));
  });
  const minV = Math.max(30, Math.floor((Math.min(...allVals) - 6) / 5) * 5);
  const maxV = Math.min(100, Math.ceil((Math.max(...allVals) + 6) / 5) * 5);
  const spanV = Math.max(15, maxV - minV);

  const innerW = W - padL - padR;
  const innerH = H - padT - padB;
  const toX = (idx) => (curve.length === 1 ? padL : padL + (idx / (curve.length - 1)) * innerW);
  const toY = (v) => padT + innerH - ((Number(v) - minV) / spanV) * innerH;

  // 背景水平网格
  for (let i = 0; i <= 3; i += 1) {
    const val = Math.round(minV + (spanV * i) / 3);
    const y = toY(val);
    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', String(padL));
    line.setAttribute('x2', String(W - padR));
    line.setAttribute('y1', y.toFixed(1));
    line.setAttribute('y2', y.toFixed(1));
    line.setAttribute('stroke', 'rgba(19, 40, 48, 0.10)');
    line.setAttribute('stroke-dasharray', i === 0 ? '' : '3 4');
    svg.appendChild(line);

    const lbl = document.createElementNS(ns, 'text');
    lbl.setAttribute('x', String(padL - 8));
    lbl.setAttribute('y', (y + 4).toFixed(1));
    lbl.setAttribute('text-anchor', 'end');
    lbl.setAttribute('fill', '#49626e');
    lbl.setAttribute('font-size', '13.5');
    lbl.setAttribute('font-family', 'IBM Plex Mono, monospace');
    lbl.textContent = String(val);
    svg.appendChild(lbl);
  }

  // 预期区间带（上边界正向 + 下边界反向闭合多边形）
  const upperPts = curve.map((p, i) => `${toX(i).toFixed(1)},${toY(p.expected_high).toFixed(1)}`);
  const lowerPts = [...curve].reverse().map((p, revIdx) => {
    const i = curve.length - 1 - revIdx;
    return `${toX(i).toFixed(1)},${toY(p.expected_low).toFixed(1)}`;
  });
  const band = document.createElementNS(ns, 'polygon');
  band.setAttribute('points', [...upperPts, ...lowerPts].join(' '));
  band.setAttribute('fill', 'rgba(19, 102, 110, 0.16)');
  band.setAttribute('stroke', 'rgba(19, 102, 110, 0.35)');
  band.setAttribute('stroke-width', '1');
  svg.appendChild(band);

  // 预期中位虚线
  const midD = curve.map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i).toFixed(1)} ${toY(p.expected_mid).toFixed(1)}`).join(' ');
  const midPath = document.createElementNS(ns, 'path');
  midPath.setAttribute('d', midD);
  midPath.setAttribute('fill', 'none');
  midPath.setAttribute('stroke', '#13666e');
  midPath.setAttribute('stroke-width', '2.2');
  midPath.setAttribute('stroke-dasharray', '6 4');
  svg.appendChild(midPath);

  // 起点与终点目标标注
  const lastIdx = curve.length - 1;
  const lastPt = curve[lastIdx];
  const endTag = document.createElementNS(ns, 'text');
  endTag.setAttribute('x', (toX(lastIdx) - 4).toFixed(1));
  endTag.setAttribute('y', String(Math.max(14, toY(lastPt.expected_high) - 7)));
  endTag.setAttribute('text-anchor', 'end');
  endTag.setAttribute('fill', '#13666e');
  endTag.setAttribute('font-size', '14');
  endTag.setAttribute('font-weight', '600');
  endTag.setAttribute('font-family', 'IBM Plex Mono, monospace');
  endTag.textContent = `目标 ${Math.round(lastPt.expected_low)}–${Math.round(lastPt.expected_high)} 分`;
  svg.appendChild(endTag);

  // 真实实测轨迹（若有）
  const actuals = curve
    .map((p, i) => ({ x: toX(i), y: p.actual != null ? toY(p.actual) : null, val: p.actual, i }))
    .filter((p) => p.y != null);
  if (actuals.length >= 2) {
    const actD = actuals.map((p, k) => `${k === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
    const actPath = document.createElementNS(ns, 'path');
    actPath.setAttribute('d', actD);
    actPath.setAttribute('fill', 'none');
    actPath.setAttribute('stroke', '#944b10');
    actPath.setAttribute('stroke-width', '2.8');
    actPath.setAttribute('stroke-linecap', 'round');
    svg.appendChild(actPath);
  }
  actuals.forEach((p) => {
    const dot = document.createElementNS(ns, 'circle');
    dot.setAttribute('cx', p.x.toFixed(1));
    dot.setAttribute('cy', p.y.toFixed(1));
    dot.setAttribute('r', '4.8');
    dot.setAttribute('fill', '#c97324');
    dot.setAttribute('stroke', '#fffdf8');
    dot.setAttribute('stroke-width', '2');
    svg.appendChild(dot);
  });

  // X 轴周标签（超 5 周隔周抽稀）
  const stepLbl = curve.length > 6 ? 2 : 1;
  curve.forEach((p, i) => {
    if (i !== 0 && i !== lastIdx && i % stepLbl !== 0) return;
    const t = document.createElementNS(ns, 'text');
    t.setAttribute('x', toX(i).toFixed(1));
    t.setAttribute('y', String(H - 10));
    t.setAttribute('text-anchor', i === 0 ? 'start' : (i === lastIdx ? 'end' : 'middle'));
    t.setAttribute('fill', '#2c4752');
    t.setAttribute('font-size', '13.5');
    t.textContent = p.label || `第${p.week}周`;
    svg.appendChild(t);
  });

  return svg;
}
