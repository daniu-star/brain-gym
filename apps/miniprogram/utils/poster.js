// 健脑房小程序 Canvas 2D 绘图库（兼容全版本微信基础库，无 roundRect 依赖）

function fillRoundRect(ctx, x, y, w, h, r, fillStyle, strokeStyle, lineWidth) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
  if (fillStyle) {
    ctx.fillStyle = fillStyle;
    ctx.fill();
  }
  if (strokeStyle) {
    ctx.strokeStyle = strokeStyle;
    ctx.lineWidth = lineWidth || 1;
    ctx.stroke();
  }
}

/** 绘制 4 周预期提升区间 + 真实周均分轨迹图 */
function drawProjectionChart(ctx, W, H, projection) {
  const curve = (projection && projection.curve) || [];
  ctx.clearRect(0, 0, W, H);
  if (!curve.length) return;

  const padL = 34;
  const padR = 16;
  const padT = 22;
  const padB = 28;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const vals = [];
  curve.forEach((p) => {
    if (p.expected_low != null) vals.push(Number(p.expected_low));
    if (p.expected_high != null) vals.push(Number(p.expected_high));
    if (p.actual != null) vals.push(Number(p.actual));
  });
  const minV = Math.max(30, Math.floor((Math.min(...vals) - 6) / 5) * 5);
  const maxV = Math.min(100, Math.ceil((Math.max(...vals) + 6) / 5) * 5);
  const span = Math.max(15, maxV - minV);

  const toX = (i) => (curve.length === 1 ? padL : padL + (i / (curve.length - 1)) * innerW);
  const toY = (v) => padT + innerH - ((Number(v) - minV) / span) * innerH;

  // 水平网格
  ctx.font = '11px sans-serif';
  ctx.textAlign = 'right';
  for (let i = 0; i <= 3; i += 1) {
    const val = Math.round(minV + (span * i) / 3);
    const y = toY(val);
    ctx.beginPath();
    ctx.strokeStyle = 'rgba(19, 40, 48, 0.10)';
    ctx.lineWidth = 1;
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillStyle = '#49626e';
    ctx.fillText(String(val), padL - 6, y + 4);
  }

  // 预期区间带
  ctx.beginPath();
  curve.forEach((p, i) => {
    const x = toX(i);
    const y = toY(p.expected_high);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  for (let i = curve.length - 1; i >= 0; i -= 1) {
    ctx.lineTo(toX(i), toY(curve[i].expected_low));
  }
  ctx.closePath();
  ctx.fillStyle = 'rgba(19, 102, 110, 0.16)';
  ctx.fill();

  // 中位虚线
  ctx.beginPath();
  ctx.setLineDash([5, 4]);
  curve.forEach((p, i) => {
    const x = toX(i);
    const y = toY(p.expected_mid);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = '#13666e';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.setLineDash([]);

  // 目标标注
  const last = curve[curve.length - 1];
  ctx.fillStyle = '#13666e';
  ctx.font = '600 11px sans-serif';
  ctx.textAlign = 'right';
  ctx.fillText(`目标 ${Math.round(last.expected_low)}-${Math.round(last.expected_high)}分`, W - padR, Math.max(14, toY(last.expected_high) - 6));

  // 实际轨
  const acts = curve
    .map((p, i) => ({ x: toX(i), y: p.actual != null ? toY(p.actual) : null }))
    .filter((p) => p.y != null);
  if (acts.length >= 2) {
    ctx.beginPath();
    acts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.strokeStyle = '#944b10';
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }
  acts.forEach((p) => {
    ctx.beginPath();
    ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
    ctx.fillStyle = '#c97324';
    ctx.fill();
    ctx.strokeStyle = '#fffdf8';
    ctx.lineWidth = 1.6;
    ctx.stroke();
  });

  // X 轴标签
  const step = curve.length > 6 ? 2 : 1;
  ctx.fillStyle = '#2c4752';
  ctx.font = '11px sans-serif';
  curve.forEach((p, i) => {
    if (i !== 0 && i !== curve.length - 1 && i % step !== 0) return;
    ctx.textAlign = i === 0 ? 'left' : (i === curve.length - 1 ? 'right' : 'center');
    ctx.fillText(p.label || `第${p.week}周`, toX(i), H - 8);
  });
}

/** 绘制 750x1040 Keep 式暖纸打卡海报并可导出保存到手机相册 */
function drawCheckinPoster(ctx, data) {
  const plan = data.plan || {};
  const today = data.today_session || {};
  const stats = data.stats || {};
  const prof = data.profile || {};
  const proj = plan.projection || {};

  ctx.fillStyle = '#f6efe2';
  ctx.fillRect(0, 0, 750, 1040);

  fillRoundRect(ctx, 42, 48, 666, 944, 28, '#fffdf8', 'rgba(19, 40, 48, 0.14)', 2);

  ctx.textAlign = 'left';
  ctx.fillStyle = '#13666e';
  ctx.font = '600 22px sans-serif';
  ctx.fillText('健脑房小程序 · KEEP 式长期认知健身打卡', 82, 112);

  ctx.fillStyle = '#132830';
  ctx.font = '700 34px sans-serif';
  ctx.fillText(String(plan.title || '专属健脑方案').slice(0, 20), 82, 168);

  ctx.fillStyle = '#49626e';
  ctx.font = '500 22px sans-serif';
  const tags = [prof.age_label, prof.role_label, `每日约 ${plan.daily_minutes || 6} 分钟`].filter(Boolean).join(' · ');
  ctx.fillText(tags, 82, 210);

  fillRoundRect(ctx, 82, 246, 586, 174, 20, '#f6efe2');
  ctx.fillStyle = '#13666e';
  ctx.font = '700 68px sans-serif';
  ctx.fillText(`DAY ${data.today_index || 1}`, 114, 344);
  ctx.fillStyle = '#49626e';
  ctx.font = '500 26px sans-serif';
  ctx.fillText(`/ ${plan.duration_days || 28}`, 346, 344);

  ctx.fillStyle = '#944b10';
  ctx.font = '700 44px sans-serif';
  ctx.fillText(`${stats.completion_pct || 0}%`, 510, 336);
  ctx.fillStyle = '#49626e';
  ctx.font = '500 20px sans-serif';
  ctx.fillText(`已达标 ${stats.completed_days || 0} 天`, 506, 374);

  fillRoundRect(ctx, 114, 388, 522, 12, 6, '#ede6d8');
  fillRoundRect(ctx, 114, 388, Math.max(16, Math.round(522 * ((stats.completion_pct || 0) / 100))), 12, 6, '#13666e');

  ctx.fillStyle = '#13666e';
  ctx.font = '600 22px sans-serif';
  ctx.fillText('今日站内微训练', 82, 476);
  ctx.fillStyle = '#132830';
  ctx.font = '600 28px sans-serif';
  const gNames = (today.games || []).map((g) => g.name).join(' + ') || '综合训练';
  ctx.fillText(gNames, 82, 522);

  ctx.fillStyle = '#944b10';
  ctx.font = '600 22px sans-serif';
  ctx.fillText('今日现实可实操健脑微习惯', 82, 594);
  ctx.fillStyle = '#132830';
  ctx.font = '600 28px sans-serif';
  ctx.fillText((today.habit && today.habit.title) || '专注微习惯', 82, 640);
  ctx.fillStyle = '#2c4752';
  ctx.font = '400 21px sans-serif';
  const act = String((today.habit && today.habit.action) || '');
  ctx.fillText(act.slice(0, 26), 82, 682);
  if (act.length > 26) ctx.fillText(act.slice(26, 52), 82, 714);

  fillRoundRect(ctx, 82, 756, 586, 114, 18, '#dff0ef');
  ctx.fillStyle = '#0f4e56';
  ctx.font = '600 22px sans-serif';
  ctx.fillText(`周期目标参考：${Math.round(proj.target_low || 75)}-${Math.round(proj.target_high || 85)} 分（${proj.score_gain_range || '+6 ~ +11 分'}）`, 108, 804);
  ctx.fillStyle = '#2c4752';
  ctx.font = '400 20px sans-serif';
  ctx.fillText(`反应时预计收窄 ${proj.rt_improve_range || '-30 ~ -75 ms'} · 规律训练，头脑轻盈`, 108, 844);

  ctx.fillStyle = '#49626e';
  ctx.font = '500 20px sans-serif';
  ctx.fillText('健脑房 · 每天几分钟认知健身', 82, 944);
  ctx.fillStyle = '#13666e';
  ctx.font = '600 20px sans-serif';
  ctx.fillText(data.today_date || '', 548, 944);
}

module.exports = {
  fillRoundRect,
  drawProjectionChart,
  drawCheckinPoster,
};
