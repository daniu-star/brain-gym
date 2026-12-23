// 健脑房 v27 —— 极简画廊主页（段位光球 + 无框三关轻轨 + 3×2 光纸浮雕砖 + 悬停显名）

import { set, selectors } from '../store.js';
import { api, localIsoDate } from '../api.js';
import { editorialShell, h, buildWaveSvg, timeGreeting } from './shell.js';
import { playKeyClick } from '../fx/audio.js';
import { iconSvg, tierBadgeSvg, orbProgressSvg, dimGlyphSvg } from './visuals.js';
import { buildTodayInsightsTeaser } from './insights-ui.js?v=35';

const CTX_TAGS = ['睡够了', '喝了咖啡', '刚散会', '犯困中', '开工前'];
const SLEEP_CONFLICT = { 睡够了: '犯困中', 犯困中: '睡够了' };
const CTX_KEY = 'resnap.today.ctx';

function readCtx() {
  try {
    const raw = JSON.parse(localStorage.getItem(CTX_KEY) || 'null');
    if (Array.isArray(raw)) return new Set(); // 清理旧版无日期脏缓存
    if (raw && raw.day === localIsoDate() && Array.isArray(raw.tags)) return new Set(raw.tags);
    return new Set();
  } catch { return new Set(); }
}
function saveCtx(setObj) {
  try { localStorage.setItem(CTX_KEY, JSON.stringify({ day: localIsoDate(), tags: [...setObj] })); } catch { /* ignore */ }
}

function headlineCopy(score, pct, doneCount, totalCount) {
  if (score == null) return '两分半，测今日状态';
  if (doneCount >= totalCount) return `今日三关全通 · ${Math.round(score)} 分`;
  return `综合 ${Math.round(score)} 分 · 超 ${pct}%`;
}

function buildTodayPlanStrip(planData, onRefresh) {
  if (planData === undefined) return null;
  if (!planData || !planData.has_plan) {
    return h(
      'section',
      { class: 'td-plan-strip is-empty', 'aria-label': '定制个人长期健脑方案' },
      h('div', { class: 'td-plan-strip__copy' },
        h('span', { class: 'rx-kicker' }, 'KEEP 式个人定制'),
        h('strong', { class: 'td-plan-strip__title' }, '45 秒按年龄、性别与目标定制 14/28/56 天健脑方案'),
        h('span', { class: 'td-plan-strip__sub' }, '含每日站内微训练、现实可实操健脑动作与 4 周预期提升曲线'),
      ),
      h('a', { class: 'rs-btn rs-btn--primary td-plan-strip__cta', href: '#/onboarding' }, '开始定制 →'),
    );
  }

  const plan = planData.plan;
  const today = planData.today_session;
  const stats = planData.stats || {};
  const doneGames = new Set(today?.completed_games || []);
  const firstPending = (today?.games || []).find((g) => !doneGames.has(g.game_id)) || today?.games?.[0];
  const isDone = today?.status === 'done' || today?.status === 'adapted_recovery';
  const habitDone = Boolean(today?.offline_habit_done);

  return h(
    'section',
    { class: `td-plan-strip${isDone ? ' is-done' : ''}`, 'aria-label': '今日专属方案课表' },
    h('div', { class: 'td-plan-strip__copy' },
      h('span', { class: 'rx-kicker' }, `我的方案 · 第 ${planData.today_index}/${plan.duration_days} 天 · 已完成 ${stats.completion_pct || 0}%`),
      h('strong', { class: 'td-plan-strip__title' },
        isDone ? `${plan.title} · 今日训练已达标 ✓` : `今日课表：${(today?.games || []).map((g) => g.name).join(' + ')}（约 ${today?.est_minutes || 2} 分钟）`,
      ),
      today?.habit
        ? h('span', { class: 'td-plan-strip__sub' }, `现实实操：${today.habit.title}（${today.habit.when}）`)
        : null,
    ),
    h('div', { class: 'td-plan-strip__acts' },
      firstPending
        ? h('a', { class: 'rs-btn rs-btn--primary', href: firstPending.href }, isDone ? '继续加练 →' : `开练${firstPending.name} →`)
        : null,
      today?.habit
        ? h('button', {
          type: 'button',
          class: `rs-btn rs-btn--ghost td-plan-habit${habitDone ? ' is-on' : ''}`,
          onClick: async (e) => {
            playKeyClick();
            const btn = e.currentTarget;
            btn.disabled = true;
            try {
              const next = await api.checkPlanDay(today.day_index, { offline_habit_done: !habitDone });
              onRefresh?.(next);
            } catch {
              btn.disabled = false;
            }
          },
        }, habitDone ? '实操已打卡 ✓' : '打卡现实动作')
        : null,
      h('a', { class: 'rs-text-link', href: '#/plan' }, '看完整方案 →'),
    ),
  );
}

function renderTodayInner(profile, insights = null, planData = undefined, onPlanRefresh = null) {
  const comp = profile?.composite_score ?? selectors.index();
  const pct = profile?.composite_percentile ?? null;
  const tier = profile?.tier || { name: '未定段', color: '#49626e', progress_pct: 16 };
  const streak = profile?.streak_days ?? 0;
  const hasReal = comp !== null && comp !== undefined;

  const mainline = profile?.mainline || [
    { game_id: 'nback', name: '记图形', brain: '背外侧前额叶', href: '#/train/nback', done: false },
    { game_id: 'flanker', name: '看箭头', brain: '前扣带回 ACC', href: '#/train/flanker', done: false },
    { game_id: 'stroop', name: '认颜色', brain: '前额叶 · 扣带回', href: '#/train/stroop', done: false },
  ];
  const doneCount = profile?.mainline_done ?? 0;
  const dims = profile?.dims || [
    { game_id: 'nback', name: '记图形', brain: '背外侧前额叶', href: '#/train/nback', best: null, percentile: null },
    { game_id: 'flanker', name: '看箭头', brain: '前扣带回 ACC', href: '#/train/flanker', best: null, percentile: null },
    { game_id: 'switch', name: '切规则', brain: '前额—顶叶网络', href: '#/train/switch', best: null, percentile: null },
    { game_id: 'breath', name: '深呼吸', brain: '迷走神经 · 脑岛', href: '#/train/breath', best: null, percentile: null },
    { game_id: 'stroop', name: '认颜色', brain: '前额叶 · 扣带回', href: '#/train/stroop', best: null, percentile: null },
    { game_id: 'trail', name: '连连看', brain: '顶叶—视觉皮层', href: '#/train/trail', best: null, percentile: null },
  ];
  const recentVals = (profile?.recent_days || []).slice(-7).map((d) => d.index);

  const defaultNum = hasReal ? String(Math.round(comp)) : '2:30';
  const orbHoverTitle = hasReal ? `${tier.name}段位` : timeGreeting();
  const orbHoverSub = hasReal
    ? (profile?.rank_pos
      ? `全站 #${profile.rank_pos} · 超过 ${pct ?? 50}%${streak > 1 ? ` · 活跃 ${streak} 天` : ''}`
      : `综合 ${Math.round(comp)} 分 · 超过 ${pct ?? 50}%`)
    : '连闯三关即定今日段位与全站排名';

  const orbSphereEl = h(
    'div',
    { class: 'rs-orb-free__sphere' },
    h('span', { class: 'rs-orb-num', 'data-score': '1' }, defaultNum),
    h(
      'span',
      { class: 'rs-orb-status', style: hasReal ? `color:${tier.color};` : undefined },
      tierBadgeSvg(tier.name, 20),
      hasReal ? tier.name : '随时开战',
    ),
  );

  const freeOrb = h(
    'a',
    {
      class: 'rs-orb-free',
      href: hasReal ? '#/rank' : '#/challenge',
      'data-fx': 'tilt',
      'data-tilt-scale': 'orb',
      'data-fx-spot': 'orb',
      'data-reveal': 'left',
      'data-fx-label': orbHoverTitle,
      'data-fx-sub': orbHoverSub,
      'aria-label': `${orbHoverTitle}，${orbHoverSub}`,
    },
    h('div', { class: 'rs-orb-free__orbit-outer', 'aria-hidden': 'true' }),
    orbProgressSvg(hasReal ? (tier.progress_pct ?? 50) : 18, hasReal ? tier.color : '#13666e'),
    orbSphereEl,
  );

  // 无边框三关轻轨（静止极净，悬停弹出脑区与单练提示）
  const mainlineBar = h(
    'div',
    { class: 'td-mainline' },
    h('div', { class: 'td-mainline__head' }, h('span', { class: 'rx-kicker' }, `今日三关 · ${doneCount}/${mainline.length}`)),
    h(
      'div',
      { class: 'td-steps', 'data-fx-spot-group': '1' },
      ...mainline.map((m, i) => h(
        'a',
        {
          class: `td-step${m.done ? ' is-done' : ''}`,
          href: m.href,
          'data-fx-spot': '1',
          'data-fx-label': m.name,
          'data-fx-sub': `${m.brain} · ${m.done ? '已完成，可再冲分' : '点击单练'}`,
          'aria-label': `${m.name}，${m.brain}`,
        },
        h('span', { class: 'td-step__idx' }, m.done ? iconSvg('check', 14) : `0${i + 1}`),
        h('strong', {}, m.name),
      )),
    ),
  );

  // 1-tap 互斥情境胶囊（去冗余「此刻状态：」前缀）
  const COV_MAP = {
    睡够了: { code: 'sleep', value: 7.5 },
    喝了咖啡: { code: 'coffee', value: 1 },
    刚散会: { code: 'overtime', value: 1 },
    犯困中: { code: 'sleep', value: 5.5 },
    开工前: { code: 'train', value: 1 },
  };
  const todayIso = localIsoDate();
  const activeCtx = readCtx();
  const ctxToast = h('span', { class: 'rs-ctx-toast', role: 'status', 'aria-live': 'polite' }, '');
  const chipMap = new Map();
  let toastTimer = null;

  const showCtxToast = (txt) => {
    clearTimeout(toastTimer);
    ctxToast.textContent = txt;
    toastTimer = setTimeout(() => { ctxToast.textContent = ''; }, 1800);
  };

  const ctxRow = h(
    'div',
    { class: 'rs-ctx-row', 'aria-label': '此刻状态标签' },
    h('span', { class: 'rs-ctx-label' }, '此刻状态'),
    ...CTX_TAGS.map((tag) => {
      const btn = h(
        'button',
        {
          type: 'button',
          class: `rs-ctx-chip${activeCtx.has(tag) ? ' is-on' : ''}`,
          'aria-pressed': activeCtx.has(tag) ? 'true' : 'false',
          onClick: () => {
            playKeyClick();
            const on = !activeCtx.has(tag);
            const opp = SLEEP_CONFLICT[tag];
            if (on && opp && activeCtx.has(opp)) {
              activeCtx.delete(opp);
              const oppBtn = chipMap.get(opp);
              if (oppBtn) {
                oppBtn.classList.remove('is-on');
                oppBtn.setAttribute('aria-pressed', 'false');
              }
            }
            if (on) activeCtx.add(tag); else activeCtx.delete(tag);
            saveCtx(activeCtx);
            btn.classList.toggle('is-on', on);
            btn.setAttribute('aria-pressed', on ? 'true' : 'false');
            showCtxToast(on ? `已记：${tag}` : '');
            const mapped = COV_MAP[tag];
            if (mapped) {
              if (on) api.putCovariate({ day: todayIso, code: mapped.code, value: mapped.value }).catch(() => {});
              else api.delCovariate(mapped.code, todayIso).catch(() => {});
            }
          },
        },
        tag,
      );
      chipMap.set(tag, btn);
      return btn;
    }),
    ctxToast,
  );

  const openRight = h(
    'div',
    { class: 'rs-open-today__ctrl', 'data-reveal': 'right' },
    h('h1', { class: 'rs-h2' }, headlineCopy(comp, pct ?? 50, doneCount, mainline.length)),
    mainlineBar,
    ctxRow,
    h(
      'div',
      { class: 'rs-open-links' },
      h(
        'a',
        {
          class: 'rs-btn rs-btn--primary',
          href: '#/challenge',
          'data-fx': 'magnet',
          'data-fx-label': '每日三关连闯',
          'data-fx-sub': '约 2.5 分钟 · 连出段位与策略',
        },
        h('span', { class: 'rs-btn__label' }, doneCount >= mainline.length ? '再冲三关 →' : '开始三关挑战 →'),
      ),
      doneCount >= mainline.length
        ? h('a', { class: 'rs-text-link', href: '#/strategy', 'data-fx': 'magnet-soft' }, '查看复盘 →')
        : null,
    ),
  );

  // 六维光纸浮雕砖（3×2，零常驻小字，悬停显脑区+百分位 + 聚光 + 微倾）
  const profileSection = h(
    'section',
    { class: 'td-profile', 'data-reveal': 'up' },
    h(
      'div',
      { class: 'rx-kicker-row' },
      h('span', { class: 'rx-kicker' }, '六维档案'),
    ),
    h(
      'div',
      { class: 'td-dims', 'data-fx-spot-group': '1', 'data-reveal-group': '1' },
      ...dims.map((d, idx) => {
        const subInfo = d.percentile != null
          ? `${d.brain} · 超过 ${d.percentile}%`
          : `${d.brain} · 点击单练`;
        return h(
          'a',
          {
            class: 'td-dim',
            href: d.href,
            'data-fx': 'tilt',
            'data-tilt-scale': 'subtle',
            'data-fx-spot': '1',
            'data-reveal': 'up',
            'data-reveal-delay': String(idx * 44),
            'data-fx-label': d.name,
            'data-fx-sub': subInfo,
            'aria-label': `${d.name}，${subInfo}`,
          },
          h(
            'div',
            { class: 'td-dim__head' },
            dimGlyphSvg(d.game_id, 38),
            h(
              'div',
              { class: 'td-dim__meta' },
              h('strong', { class: 'td-dim__name' }, d.name),
              h('span', { class: 'td-dim__sub' }, d.percentile != null ? `超 ${d.percentile}%` : d.brain),
            ),
          ),
          h('strong', { class: `td-dim__score${d.best == null ? ' is-empty' : ''}` }, d.best != null ? String(Math.round(d.best)) : '—'),
        );
      }),
    ),
  );

  // 底部极净 7 日曲线（空态呈现幽灵虚线曲线，悬停提示）
  const trendStrip = h(
    'section',
    {
      class: 'td-profile td-trend',
      'data-reveal': 'up',
      'data-fx-spot': '1',
      'data-fx-label': recentVals.length ? '近 7 天起伏' : '7 天曲线待点亮',
      'data-fx-sub': recentVals.length ? '点击查看完整 30 天趋势' : '完成任意一局即可点亮曲线',
    },
    h(
      'div',
      { class: 'rx-kicker-row' },
      h('span', { class: 'rx-kicker' }, '近 7 天'),
      h('a', { class: 'rx-link', href: '#/trend', 'data-fx': 'magnet-soft' }, '30 天 →'),
    ),
    buildWaveSvg(recentVals),
  );

  return h(
    'div',
    { class: 'rs-open-today' },
    buildTodayPlanStrip(planData, onPlanRefresh),
    h('section', { class: 'rs-open-today__top' }, freeOrb, openRight),
    profileSection,
    buildTodayInsightsTeaser(insights),
    trendStrip,
  );
}

export default function todayView() {
  let disposed = false;
  let lastProfile = null;
  let lastInsights = null;
  let lastPlan = undefined;
  const host = h('div', {}, renderTodayInner(null, null, undefined, null));
  const shell = editorialShell('/', [host]);
  shell.__cleanup = () => { disposed = true; shell.__abort?.abort(); };

  const repaint = () => {
    if (!disposed) {
      host.replaceChildren(renderTodayInner(lastProfile, lastInsights, lastPlan, (nextPlan) => {
        lastPlan = nextPlan;
        repaint();
      }));
    }
  };

  Promise.all([
    api.gamesProfile().catch(() => null),
    api.today().catch(() => null),
    api.insights().catch(() => null),
    api.currentPlan().catch(() => null),
  ]).then(([profile, todayData, insights, planData]) => {
    if (todayData) set({ today: todayData });
    lastProfile = profile;
    lastInsights = insights;
    lastPlan = planData;
    if (planData?.profile?.elder_ui) document.documentElement.dataset.elder = '1';
    repaint();
  });

  return shell;
}
