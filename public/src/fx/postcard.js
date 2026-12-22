// 回神 Resnap —— 1080×1440 离屏 Canvas「今日清醒签」明信片导出（纯前端零上传）

export function downloadClarityPostcard({ index, status, advice, stamp = '' } = {}) {
  const W = 1080;
  const H = 1440;
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  // 晨光棱镜渐变底
  const bg = ctx.createLinearGradient(0, 0, W, H);
  bg.addColorStop(0, '#faf6ee');
  bg.addColorStop(0.5, '#e6f3f5');
  bg.addColorStop(1, '#f5ede0');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // 柔和晨曦光团
  const orb1 = ctx.createRadialGradient(180, 220, 10, 180, 220, 420);
  orb1.addColorStop(0, 'rgba(250,192,114,0.42)');
  orb1.addColorStop(1, 'rgba(250,192,114,0)');
  ctx.fillStyle = orb1;
  ctx.fillRect(0, 0, W, H);

  const orb2 = ctx.createRadialGradient(920, 320, 10, 920, 320, 460);
  orb2.addColorStop(0, 'rgba(108,198,224,0.34)');
  orb2.addColorStop(1, 'rgba(108,198,224,0)');
  ctx.fillStyle = orb2;
  ctx.fillRect(0, 0, W, H);

  // 活版细边框
  ctx.strokeStyle = 'rgba(20,48,60,0.14)';
  ctx.lineWidth = 2;
  ctx.strokeRect(64, 64, W - 128, H - 128);

  // 顶标
  ctx.fillStyle = '#13666e';
  ctx.font = '600 26px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillText('健脑房 BRAIN GYM · 今日状态签', 112, 148);
  ctx.fillStyle = '#4e6470';
  ctx.font = '400 24px "IBM Plex Mono", monospace';
  ctx.fillText(stamp || new Date().toLocaleDateString('zh-CN'), 112, 192);

  // 中央水晶光学球
  const cx = W / 2;
  const cy = 580;
  ctx.beginPath();
  ctx.arc(cx, cy, 250, 0, Math.PI * 2);
  ctx.setLineDash([8, 14]);
  ctx.strokeStyle = 'rgba(28,124,132,0.28)';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.setLineDash([]);

  const sph = ctx.createRadialGradient(cx - 60, cy - 70, 20, cx, cy, 210);
  sph.addColorStop(0, 'rgba(255,255,255,0.96)');
  sph.addColorStop(0.55, 'rgba(228,246,248,0.78)');
  sph.addColorStop(1, 'rgba(250,228,192,0.62)');
  ctx.beginPath();
  ctx.arc(cx, cy, 204, 0, Math.PI * 2);
  ctx.fillStyle = sph;
  ctx.fill();
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 4;
  ctx.stroke();

  // 主数字与状态词
  ctx.textAlign = 'center';
  ctx.fillStyle = '#132830';
  ctx.font = '700 144px "IBM Plex Mono", monospace';
  ctx.fillText(index != null ? String(Math.round(index)) : '—', cx, cy + 28);
  ctx.fillStyle = '#13666e';
  ctx.font = '600 42px "Noto Serif SC", serif';
  ctx.fillText(status || '清醒记录', cx, cy + 98);

  // 一句体温建议
  ctx.fillStyle = '#2d4550';
  ctx.font = '500 34px "Noto Serif SC", serif';
  const text = advice || '只与昨日相照，不和任何人比。';
  ctx.fillText(text.slice(0, 22), cx, 980);
  if (text.length > 22) ctx.fillText(text.slice(22, 44), cx, 1036);

  // 底部克制落款
  ctx.textAlign = 'left';
  ctx.fillStyle = '#944b10';
  ctx.font = '400 22px "Noto Sans SC", "PingFang SC", sans-serif';
  ctx.fillText('健脑房 · 每天两分半，保持头脑轻盈', 112, H - 116);

  canvas.toBlob((blob) => {
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `braingym-clarity-${Date.now()}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }, 'image/png');
}
