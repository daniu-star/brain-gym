// 健脑房 v39 —— 专属长期方案总控台（#/plan）
// 展示周期进度、今日课表（站内微训练自动核销 + 现实可实操健脑动作打卡 + 轻量恢复调课）、4 周预期区间 vs 真实走势、周课表浏览器

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { editorialShell, h } from './shell.js';
import { iconSvg } from './visuals.js';
import { buildProjectionSvg } from './plan-chart.js?v=39';

export default function planView() {
  let disposed = false;
  let data = null;
  let activeWeek = 1;
  let busy = false;
  const host = h('div', { class: 'pl-wrap' }, h('div', { class: 'pl-loading' }, '正在加载你的长期健脑方案…'));

  const renderEmpty = () => {
    host.replaceChildren(
      h('section', { class: 'pl-empty-hero' },
        h('span', { class: 'rx-kicker' }, 'KEEP 式个人认知健身方案'),
        h('h1', { class: 'pl-h1' }, '45 秒定制你的专属健脑计划'),
        h('p', { class: 'pl-empty-desc' }, '结合你的年龄段、性别作息、生活场景与核心目标，生成 14 / 28 / 56 天渐进课表、现实可实操健脑微习惯与阶段预期提升曲线。'),
        h('div', { class: 'pl-empty-feats' },
          h('div', { class: 'pl-feat' }, h('strong', {}, '分龄定制节奏'), h('span', {}, '6 档年龄段参考与适老舒缓起步')),
          h('div', { class: 'pl-feat' }, h('strong', {}, '站内 + 站外双轨'), h('span', {}, '微训练 + 现实生活可落地健脑动作')),
          h('div', { class: 'pl-feat' }, h('strong', {}, '预期提升可视'), h('span', {}, '4 周预期区间带叠加你的真实轨迹')),
        ),
        h('a', { class: 'rs-btn rs-btn--primary pl-empty-cta', href: '#/onboarding' }, '开始 45 秒定制专属方案 →'),
      ),
    );
  };

  const renderActive = () => {
    const plan = data.plan;
    const prof = data.profile || {};
    const stats = data.stats || {};
    const today = data.today_session;
    const days = Array.isArray(data.days) ? data.days : [];
    const proj = plan.projection || {};
    const totalWeeks = Math.max(2, Math.ceil(plan.duration_days / 7));
    if (activeWeek > totalWeeks) activeWeek = 1;

    const todayDoneGames = new Set(today?.completed_games || []);
    const habitDone = Boolean(today?.offline_habit_done);
    const isRecovered = today?.status === 'adapted_recovery';
    const isDayDone = today?.status === 'done' || isRecovered;

    const onHabitToggle = async () => {
      if (busy || !today) return;
      playKeyClick();
      busy = true;
      try {
        const next = await api.checkPlanDay(today.day_index, { offline_habit_done: !habitDone });
        if (!disposed) {
          data = next;
          renderActive();
        }
      } finally {
        busy = false;
      }
    };

    const onAdaptRecovery = async () => {
      if (busy || !today) return;
      playKeyClick();
      busy = true;
      try {
        const next = await api.checkPlanDay(today.day_index, { adapt_recovery: true });
        if (!disposed) {
          data = next;
          renderActive();
        }
      } finally {
        busy = false;
      }
    };

    // 1. 顶部方案总览卡
    const heroCard = h(
      'section',
      { class: 'pl-hero' },
      h('div', { class: 'pl-hero__top' },
        h('div', {},
          h('span', { class: 'rx-kicker' }, `第 ${data.today_index} / ${plan.duration_days} 天 · ${today?.phase_name || ''}`),
          h('h1', { class: 'pl-h1' }, plan.title),
        ),
        h('a', { class: 'rs-btn rs-btn--ghost pl-reconfig', href: '#/onboarding' }, '调整特征/换方案'),
      ),
      h('div', { class: 'pl-hero__tags' },
        prof.age_label ? h('span', { class: 'pl-tag' }, prof.age_label) : null,
        prof.role_label ? h('span', { class: 'pl-tag' }, prof.role_label) : null,
        h('span', { class: 'pl-tag' }, `每天约 ${plan.daily_minutes} 分钟`),
        h('span', { class: 'pl-tag' }, `每周 ${plan.weekly_days} 天`),
      ),
      h('div', { class: 'pl-prog' },
        h('div', { class: 'pl-prog__meta' },
          h('span', {}, `周期完成度 · 已达标 ${stats.completed_days || 0} 天 · 实操打卡 ${stats.habits_done || 0} 次`),
          h('strong', {}, `${stats.completion_pct || 0}%`),
        ),
        h('div', { class: 'pl-prog__track' },
          h('div', { class: 'pl-prog__fill', style: `width:${stats.completion_pct || 0}%` }),
        ),
      ),
    );

    // 2. 今日课表行动卡（站内微训练 + 现实可实操健脑动作 + 一键轻量恢复调课）
    const todayCard = today
      ? h(
        'section',
        { class: `pl-today-card${isDayDone ? ' is-done' : ''}`, 'aria-label': '今日健脑课表' },
        h('div', { class: 'pl-today-card__head' },
          h('div', {},
            h('span', { class: 'rx-kicker' }, `今日课表 · Day ${today.day_index} · ${today.focus_label}`),
            h('h2', { class: 'pl-h2' }, isDayDone ? '今日训练已达标，保持好状态！' : `预计 ${today.est_minutes} 分钟站内训练 + 1 项现实微习惯`),
          ),
          !isDayDone
            ? h('button', {
              type: 'button',
              class: 'pl-adapt-btn',
              onClick: onAdaptRecovery,
            }, '今天太累？切恢复课')
            : h('span', { class: 'pl-done-pill' }, isRecovered ? '已切恢复课 ✓' : '今日完成 ✓'),
        ),
        today.adapt_reason ? h('p', { class: 'pl-adapt-note' }, today.adapt_reason) : null,
        h('div', { class: 'pl-tasks' },
          ...(today.games || []).map((g) => {
            const gDone = todayDoneGames.has(g.game_id) || (g.game_id === 'challenge' && isDayDone);
            const diffCn = { easy: '简单', normal: '普通', hard: '困难' }[g.difficulty] || g.difficulty;
            return h('a', { class: `pl-task${gDone ? ' is-done' : ''}`, href: g.href },
              h('span', { class: 'pl-task__chk' }, gDone ? iconSvg('check', 15) : '练'),
              h('div', { class: 'pl-task__main' },
                h('strong', {}, g.name),
                h('span', {}, `${g.brain} · `, h('span', { style: 'white-space:nowrap;' }, `${diffCn}档 · ${g.minutes}分钟`)),
              ),
              h('span', { class: 'pl-task__cta' }, gDone ? '再练 →' : '开始 →'),
            );
          }),
          today.milestone
            ? h('a', { class: 'pl-task pl-task--mile', href: today.milestone.href },
              h('span', { class: 'pl-task__chk is-mile' }, '战'),
              h('div', { class: 'pl-task__main' },
                h('strong', {}, today.milestone.label),
                h('span', {}, '阶段检验节点 · 检验你的近期进步'),
              ),
              h('span', { class: 'pl-task__cta' }, '迎战 →'),
            )
            : null,
        ),
        today.habit
          ? h('div', { class: `pl-habit-box${habitDone ? ' is-done' : ''}` },
            h('div', { class: 'pl-habit-box__top' },
              h('span', { class: 'pl-habit-tag' }, `现实可实操健脑动作 · ${today.habit.when}`),
              h('button', {
                type: 'button',
                class: `pl-habit-btn${habitDone ? ' is-on' : ''}`,
                'aria-pressed': habitDone ? 'true' : 'false',
                onClick: onHabitToggle,
              }, habitDone ? '已实操打卡 ✓' : '标记已做到'),
            ),
            h('strong', { class: 'pl-habit-title' }, today.habit.title),
            h('p', { class: 'pl-habit-act' }, today.habit.action),
          )
          : null,
      )
      : null;

    // 3. 预期提升轨迹 vs 真实进度对照卡
    const projCard = h(
      'section',
      { class: 'pl-card' },
      h('div', { class: 'pl-card__head' },
        h('div', {},
          h('span', { class: 'rx-kicker' }, '预期提升与实际对照'),
          h('h2', { class: 'pl-h2' }, `目标区间 ${Math.round(proj.target_low || 75)}–${Math.round(proj.target_high || 85)} 分（${proj.score_gain_range || '+6 ~ +11 分'}）`),
        ),
        h('div', { class: 'pl-legend' },
          h('span', {}, h('i', { class: 'is-band' }), '预期提升带'),
          h('span', {}, h('i', { class: 'is-actual' }), '真实周均分'),
        ),
      ),
      buildProjectionSvg(proj),
      h('div', { class: 'pl-kpi-grid' },
        h('div', { class: 'pl-kpi' }, h('span', {}, '综合分预期'), h('strong', {}, proj.score_gain_range || '—')),
        h('div', { class: 'pl-kpi' }, h('span', {}, '反应时收窄预期'), h('strong', {}, proj.rt_improve_range || '—')),
        h('div', { class: 'pl-kpi' }, h('span', {}, '正确率稳态预期'), h('strong', {}, proj.acc_improve_range || '—')),
      ),
      h('div', { class: 'pl-milestones' },
        ...(proj.milestones || []).map((m) => {
          const reached = (data.today_index || 1) >= m.day && (stats.completed_days || 0) >= Math.ceil(m.day * 0.5);
          return h('div', { class: `pl-mile${reached ? ' is-reached' : ''}` },
            h('span', { class: 'pl-mile__day' }, `Day ${m.day}`),
            h('div', {},
              h('strong', {}, m.title),
              h('p', {}, m.target),
            ),
          );
        }),
      ),
      h('p', { class: 'pl-honesty' }, proj.honesty_note || ''),
    );

    // 4. 分周课表浏览器（W1..WN）
    const weekDays = days.filter((d) => d.week === activeWeek);
    const weekTabs = h(
      'div',
      { class: 'pl-week-tabs', role: 'tablist', 'aria-label': '按周浏览课表' },
      ...Array.from({ length: totalWeeks }, (_, i) => i + 1).map((wk) => h('button', {
        type: 'button',
        role: 'tab',
        'aria-selected': wk === activeWeek ? 'true' : 'false',
        class: `pl-week-tab${wk === activeWeek ? ' is-on' : ''}`,
        onClick: () => { playKeyClick(); activeWeek = wk; renderActive(); },
      }, `第 ${wk} 周`)),
    );

    const calCard = h(
      'section',
      { class: 'pl-card' },
      h('div', { class: 'pl-card__head' },
        h('div', {},
          h('span', { class: 'rx-kicker' }, '完整周期课表'),
          h('h2', { class: 'pl-h2' }, `第 ${activeWeek} 周训练安排`),
        ),
        weekTabs,
      ),
      h('div', { class: 'pl-day-list' },
        ...weekDays.map((d) => {
          const done = d.status === 'done' || d.status === 'adapted_recovery';
          return h('div', { class: `pl-day-row${d.is_today ? ' is-today' : ''}${done ? ' is-done' : ''}` },
            h('div', { class: 'pl-day-row__idx' },
              h('strong', {}, `D${d.day_index}`),
              h('span', {}, d.is_today ? '今天' : (done ? '已达标' : d.focus_label)),
            ),
            h('div', { class: 'pl-day-row__body' },
              h('strong', {}, (d.games || []).map((g) => g.name).join(' + ')),
              h('span', {}, `实操：${d.habit?.title || ''}${d.milestone ? ` · ${d.milestone.label}` : ''}`),
            ),
            d.is_today && !done && d.games?.[0]?.href
              ? h('a', { class: 'pl-day-go', href: d.games[0].href }, '开练 →')
              : h('span', { class: 'pl-day-stat' }, d.day_score != null ? `${Math.round(d.day_score)} 分` : `${d.est_minutes}分`),
          );
        }),
      ),
    );

    host.replaceChildren(heroCard, todayCard, projCard, calCard);
  };

  api.currentPlan().then((res) => {
    if (disposed) return;
    data = res;
    if (!res?.has_plan) {
      renderEmpty();
      return;
    }
    activeWeek = Math.max(1, Math.ceil((res.today_index || 1) / 7));
    renderActive();
  }).catch(() => {
    if (!disposed) renderEmpty();
  });

  const shell = editorialShell('/plan', [host]);
  shell.__cleanup = () => { disposed = true; shell.__abort?.abort(); };
  return shell;
}
