// 健脑房 v35 —— 深度洞察可视化组件（六维叠加雷达 + 黄金认知时段热力图 + N-of-1 生活对照 + 7 天补短板处方）

import { api, localIsoDate } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { h } from './shell.js';
import { iconSvg } from './visuals.js';

const RX_DONE_KEY = 'resnap.rx7d.done';

function readRxDone() {
  try {
    const anon = localStorage.getItem('resnap.anon') || 'guest';
    const raw = JSON.parse(localStorage.getItem(`${RX_DONE_KEY}.${anon}`) || '[]');
    return new Set(Array.isArray(raw) ? raw : []);
  } catch { return new Set(); }
}
function saveRxDone(setObj) {
  try {
    const anon = localStorage.getItem('resnap.anon') || 'guest';
    localStorage.setItem(`${RX_DONE_KEY}.${anon}`, JSON.stringify([...setObj]));
  } catch { /* ignore */ }
}

/** 1. 六维叠加雷达图 SVG（当前最新 vs 近 7 天均值 vs 常模基线） */
function buildRadarSvg(items = []) {
  const ns = 'http://www.w3.org/2000/svg';
  const size = 368;
  const cx = size / 2;
  const cy = size / 2;
  const R = 102;
  const n = items.length || 6;

  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', `0 0 ${size} ${size}`);
  svg.setAttribute('class', 'ins-radar-svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', '六维脑力叠加雷达图：对比当前成绩、近7天均值与常模基线');

  const pt = (idx, val) => {
    const angle = (-Math.PI / 2) + (idx * 2 * Math.PI) / n;
    const rad = Math.max(0.08, Math.min(1, Number(val || 0) / 100)) * R;
    return [cx + Math.cos(angle) * rad, cy + Math.sin(angle) * rad];
  };
  const polyStr = (vals) => vals.map((v, i) => {
    const [x, y] = pt(i, v);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

  // 同心网格（40 / 70 / 100）
  [40, 70, 100].forEach((lvl) => {
    const g = document.createElementNS(ns, 'polygon');
    g.setAttribute('points', polyStr(Array(n).fill(lvl)));
    g.setAttribute('fill', lvl === 100 ? 'rgba(246,239,226,0.55)' : 'none');
    g.setAttribute('stroke', 'rgba(19,40,48,0.12)');
    g.setAttribute('stroke-width', lvl === 100 ? '1.2' : '1');
    g.setAttribute('stroke-dasharray', lvl === 100 ? '' : '3 4');
    svg.appendChild(g);
  });

  // 轴线
  items.forEach((_, i) => {
    const [x, y] = pt(i, 100);
    const l = document.createElementNS(ns, 'line');
    l.setAttribute('x1', String(cx)); l.setAttribute('y1', String(cy));
    l.setAttribute('x2', x.toFixed(1)); l.setAttribute('y2', y.toFixed(1));
    l.setAttribute('stroke', 'rgba(19,40,48,0.10)');
    svg.appendChild(l);
  });

  // 常模基线层
  const normPoly = document.createElementNS(ns, 'polygon');
  normPoly.setAttribute('points', polyStr(items.map((it) => it.norm_mu || 68)));
  normPoly.setAttribute('fill', 'rgba(73,98,110,0.08)');
  normPoly.setAttribute('stroke', 'rgba(73,98,110,0.50)');
  normPoly.setAttribute('stroke-width', '1.4');
  normPoly.setAttribute('stroke-dasharray', '4 4');
  svg.appendChild(normPoly);

  // 近 7 天均值层
  if (items.some((it) => it.avg_7d != null)) {
    const avgPoly = document.createElementNS(ns, 'polygon');
    avgPoly.setAttribute('points', polyStr(items.map((it) => it.avg_7d ?? (it.current ?? 0))));
    avgPoly.setAttribute('fill', 'rgba(201,115,36,0.12)');
    avgPoly.setAttribute('stroke', '#c97324');
    avgPoly.setAttribute('stroke-width', '1.8');
    avgPoly.setAttribute('stroke-dasharray', '5 3');
    svg.appendChild(avgPoly);
  }

  // 当前最新层
  if (items.some((it) => it.current != null)) {
    const curPoly = document.createElementNS(ns, 'polygon');
    curPoly.setAttribute('points', polyStr(items.map((it) => it.current ?? 0)));
    curPoly.setAttribute('fill', 'rgba(19,102,110,0.22)');
    curPoly.setAttribute('stroke', '#13666e');
    curPoly.setAttribute('stroke-width', '2.4');
    svg.appendChild(curPoly);
  }

  // 顶点与中文标签
  items.forEach((it, i) => {
    const [lx, ly] = pt(i, 138);
    const a = document.createElementNS(ns, 'a');
    a.setAttribute('href', it.href);
    a.setAttribute('aria-label', `${it.name}，当前 ${it.current ?? '未测'} 分，点击进入训练`);
    const txt = document.createElementNS(ns, 'text');
    txt.setAttribute('x', lx.toFixed(1));
    txt.setAttribute('y', (ly + 4).toFixed(1));
    txt.setAttribute('text-anchor', 'middle');
    txt.setAttribute('fill', '#132830');
    txt.setAttribute('font-size', '13');
    txt.setAttribute('font-weight', '500');
    txt.textContent = it.name;
    a.appendChild(txt);
    svg.appendChild(a);

    if (it.current != null) {
      const [dx, dy] = pt(i, it.current);
      const dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', dx.toFixed(1));
      dot.setAttribute('cy', dy.toFixed(1));
      dot.setAttribute('r', '4.2');
      dot.setAttribute('fill', '#13666e');
      dot.setAttribute('stroke', '#fffdf8');
      dot.setAttribute('stroke-width', '1.6');
      svg.appendChild(dot);
    }
  });

  return svg;
}

export function buildRadarSection(radarItems = [], weakest = null) {
  const hasAny = radarItems.some((it) => it.current != null);
  return h(
    'section',
    { class: 'ins-card', 'aria-label': '六维脑力叠加雷达图' },
    h(
      'div',
      { class: 'ins-card__head' },
      h(
        'div',
        {},
        h('span', { class: 'rx-kicker' }, '六维叠加雷达'),
        h('h2', { class: 'ins-card__title' }, hasAny && weakest ? `当前短板：${weakest.name}（${Math.round(weakest.current)} 分）` : '完成任意游戏点亮个人雷达'),
      ),
      h(
        'div',
        { class: 'ins-legend' },
        h('span', {}, h('i', { class: 'is-cur' }), '当前'),
        h('span', {}, h('i', { class: 'is-avg' }), '近 7 天'),
        h('span', {}, h('i', { class: 'is-norm' }), '常模基线'),
      ),
    ),
    h(
      'div',
      { class: 'ins-radar-grid' },
      buildRadarSvg(radarItems),
      h(
        'div',
        { class: 'ins-radar-list' },
        ...radarItems.map((it) => h(
          'a',
          { class: 'ins-radar-row', href: it.href },
          h(
            'div',
            { class: 'ins-radar-row__left' },
            h('strong', {}, it.name),
            h('span', {}, it.brain),
          ),
          h(
            'div',
            { class: 'ins-radar-row__right' },
            h('strong', { class: it.current == null ? 'is-empty' : '' }, it.current != null ? String(Math.round(it.current)) : '—'),
            h('span', {}, `常模 ${Math.round(it.norm_mu)}`),
          ),
        )),
      ),
    ),
  );
}

/** 2. 个人黄金认知时段热力图（4 时段卡 + 24 小时微型柱状热力条） */
export function buildCircadianSection(circadian) {
  const windows = circadian?.windows || [];
  const hours = circadian?.hours || [];
  const bestId = circadian?.best_window;
  const weakId = circadian?.weak_window;
  const bestWin = windows.find((w) => w.id === bestId);

  const hourBars = h(
    'div',
    { class: 'ins-hours', role: 'img', 'aria-label': '24 小时认知状态分布热力条' },
    ...hours.map((hr) => {
      const has = hr.count > 0 && hr.avg_score != null;
      const pctH = has ? Math.max(24, Math.min(100, Math.round(hr.avg_score))) : 10;
      const tier = !has ? 'is-empty' : (hr.avg_score >= 84 ? 'is-peak' : (hr.avg_score >= 70 ? 'is-mid' : 'is-low'));
      return h('div', {
        class: `ins-hour ${tier}`,
        title: has ? `${String(hr.hour).padStart(2, '0')}:00 · 均分 ${Math.round(hr.avg_score)}（${hr.count} 局）` : `${String(hr.hour).padStart(2, '0')}:00 · 暂无记录`,
      }, h('i', { style: `height:${pctH}%;` }));
    }),
  );

  return h(
    'section',
    { class: 'ins-card', 'aria-label': '个人黄金认知时段画像' },
    h(
      'div',
      { class: 'ins-card__head' },
      h(
        'div',
        {},
        h('span', { class: 'rx-kicker' }, '黄金认知时段'),
        h('h2', { class: 'ins-card__title' },
          bestWin
            ? `你的黄金窗口：${bestWin.label}（${bestWin.range} 时 · 均分 ${Math.round(bestWin.avg_score)}）`
            : '再多玩 1–2 局解锁你的黄金时段'),
      ),
    ),
    h(
      'div',
      { class: 'ins-win-grid' },
      ...windows.map((w) => {
        const isBest = w.id === bestId && w.count > 0;
        const isWeak = w.id === weakId && w.count > 0 && weakId !== bestId;
        return h(
          'div',
          { class: `ins-win-card${isBest ? ' is-best' : ''}${isWeak ? ' is-weak' : ''}` },
          h(
            'div',
            { class: 'ins-win-card__top' },
            h('strong', {}, w.label),
            h('span', { class: 'ins-win-card__range' }, `${w.range} 时`),
          ),
          h('div', { class: `ins-win-card__score${w.avg_score == null ? ' is-empty' : ''}` }, w.avg_score != null ? String(Math.round(w.avg_score)) : '—'),
          h(
            'div',
            { class: 'ins-win-card__meta' },
            isBest ? '黄金窗口' : (isWeak ? '易疲劳时段' : (w.count ? `${w.count} 局记录` : '待记录')),
            w.avg_rt_ms ? ` · ${Math.round(w.avg_rt_ms)}ms` : '',
          ),
        );
      }),
    ),
    hourBars,
    h(
      'div',
      { class: 'ins-hours-axis', 'aria-hidden': 'true' },
      h('span', {}, '00:00'),
      h('span', {}, '06:00'),
      h('span', {}, '12:00'),
      h('span', {}, '18:00'),
      h('span', {}, '23:00'),
    ),
  );
}

/** 3. N-of-1 个人生活对照卡片 + 一键打卡 */
export function buildNOf1Section(nOf1 = [], todayIso = localIsoDate(), onUpdated = null) {
  const logFactor = async (code, value, btn) => {
    playKeyClick();
    btn.disabled = true;
    try {
      await api.putCovariate({ day: todayIso, code, value });
      onUpdated?.();
    } catch {
      btn.disabled = false;
    }
  };

  return h(
    'section',
    { class: 'ins-card', 'aria-label': '个人生活对照实验' },
    h(
      'div',
      { class: 'ins-card__head' },
      h(
        'div',
        {},
        h('span', { class: 'rx-kicker' }, 'N-of-1 生活对照'),
        h('h2', { class: 'ins-card__title' }, '点一下记今天状态，系统自动对比得分差'),
      ),
    ),
    h(
      'div',
      { class: 'ins-nof1-grid' },
      ...nOf1.map((item) => {
        const curVal = item.today_value;
        const isHighToday = curVal != null && (
          item.code === 'sleep' ? curVal >= 7.0
            : item.code === 'coffee' ? curVal >= 2.0
              : item.code === 'train' ? curVal >= 1.0
                : curVal >= 2.0
        );
        const isLowToday = curVal != null && !isHighToday;
        const deltaStr = item.delta_score == null
          ? '待对照'
          : `${item.delta_score > 0 ? '+' : ''}${item.delta_score} 分`;
        const rtStr = item.delta_rt_ms == null
          ? ''
          : ` · 反应 ${item.delta_rt_ms > 0 ? '+' : ''}${Math.round(item.delta_rt_ms)}ms`;

        const btnHigh = h('button', {
          type: 'button',
          class: `ins-chk-btn${isHighToday ? ' is-on' : ''}`,
          'aria-pressed': isHighToday ? 'true' : 'false',
          onClick: () => logFactor(item.code, item.quick_high, btnHigh),
        }, item.high_label);
        const btnLow = h('button', {
          type: 'button',
          class: `ins-chk-btn${isLowToday ? ' is-on' : ''}`,
          'aria-pressed': isLowToday ? 'true' : 'false',
          onClick: () => logFactor(item.code, item.quick_low, btnLow),
        }, item.low_label);

        return h(
          'div',
          { class: `ins-nof1-card${item.unlocked ? ' is-unlocked' : ''}` },
          h(
            'div',
            { class: 'ins-nof1-card__head' },
            h('strong', {}, item.label),
            h('span', { class: `ins-nof1-badge${item.unlocked ? ((item.delta_score || 0) >= 0 ? ' is-pos' : ' is-neg') : ''}` }, `${deltaStr}${rtStr}`),
          ),
          h(
            'div',
            { class: 'ins-nof1-stats' },
            h('span', {}, `${item.high_label}：${item.high_avg != null ? `${item.high_avg}分` : '—'}（${item.high_days}天）`),
            h('span', {}, `${item.low_label}：${item.low_avg != null ? `${item.low_avg}分` : '—'}（${item.low_days}天）`),
          ),
          h('p', { class: 'ins-nof1-note' }, item.note),
          h('div', { class: 'ins-nof1-acts' }, btnHigh, btnLow),
        );
      }),
    ),
  );
}

/** 4. 7 天补短板微训练处方 */
export function buildRx7dSection(rx7d = []) {
  const doneSet = readRxDone();
  return h(
    'section',
    { class: 'ins-card', 'aria-label': '7 天补短板微训练计划' },
    h(
      'div',
      { class: 'ins-card__head' },
      h(
        'div',
        {},
        h('span', { class: 'rx-kicker' }, '7 天补短板计划'),
        h('h2', { class: 'ins-card__title' }, '每天 2 分钟，按当前薄弱项排课'),
      ),
    ),
    h(
      'div',
      { class: 'ins-rx-list' },
      ...rx7d.map((step) => {
        const key = `${step.day}:${step.game_id}`;
        const isDone = doneSet.has(key);
        const chkBtn = h(
          'button',
          {
            type: 'button',
            class: `ins-rx-chk${isDone ? ' is-on' : ''}`,
            'aria-pressed': isDone ? 'true' : 'false',
            'aria-label': `标记第 ${step.day} 天${isDone ? '未完成' : '已完成'}`,
            onClick: () => {
              playKeyClick();
              const next = !doneSet.has(key);
              if (next) doneSet.add(key); else doneSet.delete(key);
              saveRxDone(doneSet);
              chkBtn.classList.toggle('is-on', next);
              chkBtn.setAttribute('aria-pressed', next ? 'true' : 'false');
              row.classList.toggle('is-done', next);
              chkBtn.replaceChildren(next ? iconSvg('check', 15) : String(step.day));
            },
          },
          isDone ? iconSvg('check', 15) : String(step.day),
        );
        const row = h(
          'div',
          { class: `ins-rx-row${isDone ? ' is-done' : ''}` },
          chkBtn,
          h(
            'div',
            { class: 'ins-rx-row__main' },
            h('strong', {}, step.title),
            h('span', {}, `${step.minutes} 分钟 · ${step.reason}`),
          ),
          h('a', { class: 'ins-rx-go', href: step.href }, '去练 →'),
        );
        return row;
      }),
    ),
  );
}

/** 首页轻量一键洞察入口条（1-tap 同步协变量 + 直达完整雷达/节律/N-of-1） */
export function buildTodayInsightsTeaser(insights) {
  const bestId = insights?.circadian?.best_window;
  const bestWin = (insights?.circadian?.windows || []).find((w) => w.id === bestId);
  const unlockedN = (insights?.n_of_1 || []).filter((x) => x.unlocked).length;
  const weakest = insights?.weakest_game;
  return h(
    'section',
    { class: 'ins-teaser', 'aria-label': '个人深度洞察速览' },
    h(
      'div',
      { class: 'ins-teaser__items' },
      h(
        'div',
        { class: 'ins-teaser__item' },
        h('span', { class: 'ins-teaser__k' }, '黄金认知窗口'),
        h('strong', {}, bestWin ? `${bestWin.label} ${bestWin.range} 时` : '再测 1 局解锁'),
      ),
      h(
        'div',
        { class: 'ins-teaser__item' },
        h('span', { class: 'ins-teaser__k' }, 'N-of-1 生活对照'),
        h('strong', {}, unlockedN ? `已解锁 ${unlockedN}/4 项` : '打卡满 2 天解锁'),
      ),
      h(
        'div',
        { class: 'ins-teaser__item' },
        h('span', { class: 'ins-teaser__k' }, '优先加固短板'),
        h('strong', {}, weakest ? `${weakest.name} · ${Math.round(weakest.current)} 分` : '完成首局生成'),
      ),
    ),
    h('a', { class: 'rs-text-link', href: '#/trend' }, '看雷达与对照 →'),
  );
}
