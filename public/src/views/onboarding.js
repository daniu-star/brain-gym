// 健脑房 v39 —— Keep 式 4 步个人特征建档与专属方案定制向导（#/onboarding）

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { editorialShell, h } from './shell.js';
import { buildProjectionSvg } from './plan-chart.js?v=39';

const AGE_OPTS = [
  ['u18', '18 岁以下', '学习起步'],
  ['18_25', '18–25 岁', '高校备考'],
  ['26_35', '26–35 岁', '高压职场'],
  ['36_45', '36–45 岁', '稳态续航'],
  ['46_59', '46–59 岁', '精力保鲜'],
  ['60p', '60 岁以上', '舒缓乐龄'],
];

const GENDER_OPTS = [
  ['male', '男'],
  ['female', '女'],
  ['prefer_not', '不便透露'],
];

const ROLE_OPTS = [
  ['student', '在校备考 / 学习', '记忆巩固与考场抗干扰'],
  ['office', '脑力职场 / 研发运营', '多任务切窗与午后去脑雾'],
  ['manager', '管理决策 / 高频会议', '散会清余韵与冷静抑制'],
  ['creative', '自由创作 / 灵活作息', '自主入流与灵感保持'],
  ['senior', '银发保活 / 优雅乐龄', '舒缓节奏均衡激活六维'],
];

const GOAL_OPTS = [
  ['focus', '专注抗干扰', '守住注意力带宽，少被消息打断'],
  ['memory', '记忆刷新力', '切窗听会不易忘，提升短时暂存'],
  ['speed', '反应提神醒脑', '打破午后脑雾，提速不冲动'],
  ['calm', '抗压与精力续航', '迷走神经降噪，稳住高压期清晰度'],
  ['vitality', '长期脑力保鲜', '细水长流保持六维脑力敏锐'],
];

const PAIN_OPTS = [
  ['afternoon_fog', '午后犯困发沉'],
  ['context_switch', '频繁切窗忘事'],
  ['screen_fatigue', '盯屏久了眼脑发直'],
  ['sleep_racing', '睡前脑子停不下来'],
  ['exam_recall', '背诵记忆容易混'],
];

const DUR_OPTS = [
  [14, '14 天轻体验', '快速建立基线与手感'],
  [28, '28 天标准方案', 'Keep 经典 4 周进阶（推荐）'],
  [56, '56 天深度巩固', '长期脑力稳态养成'],
];

export default function onboardingView() {
  let disposed = false;
  let step = 1;
  let previewData = null;
  let previewLoading = false;
  let submitting = false;
  let errMsg = '';

  const form = {
    age_group: '26_35',
    gender: 'prefer_not',
    role_scene: 'office',
    primary_goal: 'focus',
    daily_minutes: 6,
    weekly_days: 5,
    pain_points: [],
    elder_ui: false,
    cycle_care: false,
    duration_days: 28,
  };

  const stage = h('div', { class: 'ob-wrap' });

  const loadPreview = async () => {
    previewLoading = true;
    errMsg = '';
    render();
    try {
      const res = await api.previewPlan({
        duration_days: form.duration_days,
        profile: {
          age_group: form.age_group,
          gender: form.gender,
          role_scene: form.role_scene,
          primary_goal: form.primary_goal,
          daily_minutes: form.daily_minutes,
          weekly_days: form.weekly_days,
          pain_points: form.pain_points,
          elder_ui: form.elder_ui,
          cycle_care: form.cycle_care,
        },
      });
      if (disposed) return;
      previewData = res;
    } catch {
      if (!disposed) errMsg = '生成预览失败，请检查网络后重试。';
    } finally {
      if (!disposed) {
        previewLoading = false;
        render();
      }
    }
  };

  const activatePlan = async () => {
    if (submitting) return;
    submitting = true;
    errMsg = '';
    render();
    try {
      await api.createPlan({
        duration_days: form.duration_days,
        profile: {
          age_group: form.age_group,
          gender: form.gender,
          role_scene: form.role_scene,
          primary_goal: form.primary_goal,
          daily_minutes: form.daily_minutes,
          weekly_days: form.weekly_days,
          pain_points: form.pain_points,
          elder_ui: form.elder_ui,
          cycle_care: form.cycle_care,
        },
      });
      if (form.elder_ui) document.documentElement.dataset.elder = '1';
      else delete document.documentElement.dataset.elder;
      location.hash = '#/plan';
    } catch {
      if (!disposed) {
        submitting = false;
        errMsg = '保存方案失败，请稍后重试。';
        render();
      }
    }
  };

  const renderStep1 = () => h(
    'div',
    { class: 'ob-step' },
    h('div', { class: 'ob-step__head' },
      h('span', { class: 'rx-kicker' }, 'STEP 1 / 4 · 基础画像'),
      h('h1', { class: 'ob-title' }, '先认识一下你'),
      h('p', { class: 'ob-sub' }, '年龄用于匹配同龄常模与起步节奏；性别仅用于作息与恢复关怀，计分绝对公平。'),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '年龄段'),
      h('div', { class: 'ob-grid ob-grid--3' },
        ...AGE_OPTS.map(([id, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-card${form.age_group === id ? ' is-on' : ''}`,
          'aria-pressed': form.age_group === id ? 'true' : 'false',
          onClick: () => {
            playKeyClick();
            form.age_group = id;
            if (id === '60p') {
              form.role_scene = 'senior';
              form.primary_goal = 'vitality';
              form.elder_ui = true;
            } else if (id === 'u18' || id === '18_25') {
              form.role_scene = 'student';
            }
            render();
          },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '性别'),
      h('div', { class: 'ob-grid ob-grid--3' },
        ...GENDER_OPTS.map(([id, lbl]) => h('button', {
          type: 'button',
          class: `ob-pill${form.gender === id ? ' is-on' : ''}`,
          'aria-pressed': form.gender === id ? 'true' : 'false',
          onClick: () => {
            playKeyClick();
            form.gender = id;
            if (id !== 'female') form.cycle_care = false;
            render();
          },
        }, lbl)),
      ),
      form.gender === 'female'
        ? h('label', { class: 'ob-toggle' },
          h('input', {
            type: 'checkbox',
            checked: form.cycle_care ? 'checked' : undefined,
            onChange: (e) => { form.cycle_care = Boolean(e.target.checked); },
          }),
          h('span', {}, '开启生理节律柔和关怀（疲惫期支持一键切为深呼吸恢复课不断卡）'),
        )
        : null,
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '当前生活场景'),
      h('div', { class: 'ob-grid ob-grid--2' },
        ...ROLE_OPTS.map(([id, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-card${form.role_scene === id ? ' is-on' : ''}`,
          'aria-pressed': form.role_scene === id ? 'true' : 'false',
          onClick: () => { playKeyClick(); form.role_scene = id; render(); },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
  );

  const renderStep2 = () => h(
    'div',
    { class: 'ob-step' },
    h('div', { class: 'ob-step__head' },
      h('span', { class: 'rx-kicker' }, 'STEP 2 / 4 · 健脑目标'),
      h('h1', { class: 'ob-title' }, '这段时间最想提升什么？'),
      h('p', { class: 'ob-sub' }, '决定你的 4 阶段主攻脑区与现实可实操微习惯。'),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '核心目标（单选）'),
      h('div', { class: 'ob-list' },
        ...GOAL_OPTS.map(([id, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-row-card${form.primary_goal === id ? ' is-on' : ''}`,
          'aria-pressed': form.primary_goal === id ? 'true' : 'false',
          onClick: () => { playKeyClick(); form.primary_goal = id; render(); },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '近期最困扰的场景（可多选）'),
      h('div', { class: 'ob-chips' },
        ...PAIN_OPTS.map(([id, lbl]) => {
          const on = form.pain_points.includes(id);
          return h('button', {
            type: 'button',
            class: `ob-chip${on ? ' is-on' : ''}`,
            'aria-pressed': on ? 'true' : 'false',
            onClick: () => {
              playKeyClick();
              if (on) form.pain_points = form.pain_points.filter((x) => x !== id);
              else form.pain_points = [...form.pain_points, id];
              render();
            },
          }, lbl);
        }),
      ),
    ),
  );

  const renderStep3 = () => h(
    'div',
    { class: 'ob-step' },
    h('div', { class: 'ob-step__head' },
      h('span', { class: 'rx-kicker' }, 'STEP 3 / 4 · 训练节奏'),
      h('h1', { class: 'ob-title' }, '定制你能长期坚持的节奏'),
      h('p', { class: 'ob-sub' }, '像 Keep 一样按周频次自动安排主训日与主动恢复日，不内耗不断档。'),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '每天可投入时间'),
      h('div', { class: 'ob-grid ob-grid--3' },
        ...[
          [3, '3 分钟轻练', '1 项核心 + 1 微习惯'],
          [6, '6 分钟标准', '2 项组合 + 1 微习惯'],
          [10, '10 分钟强化', '3 项进阶 + 1 微习惯'],
        ].map(([val, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-card${form.daily_minutes === val ? ' is-on' : ''}`,
          'aria-pressed': form.daily_minutes === val ? 'true' : 'false',
          onClick: () => { playKeyClick(); form.daily_minutes = val; render(); },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '每周训练天数'),
      h('div', { class: 'ob-grid ob-grid--3' },
        ...[
          [3, '每周 3 天', '隔日主训，轻松起步'],
          [5, '每周 5 天', '工作日稳进（推荐）'],
          [7, '每天打卡', '高连续度强化养成'],
        ].map(([val, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-card${form.weekly_days === val ? ' is-on' : ''}`,
          'aria-pressed': form.weekly_days === val ? 'true' : 'false',
          onClick: () => { playKeyClick(); form.weekly_days = val; render(); },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
    h('div', { class: 'ob-field' },
      h('label', { class: 'ob-label' }, '方案周期'),
      h('div', { class: 'ob-grid ob-grid--3' },
        ...DUR_OPTS.map(([days, lbl, sub]) => h('button', {
          type: 'button',
          class: `ob-card${form.duration_days === days ? ' is-on' : ''}`,
          'aria-pressed': form.duration_days === days ? 'true' : 'false',
          onClick: () => { playKeyClick(); form.duration_days = days; render(); },
        }, h('strong', {}, lbl), h('span', {}, sub))),
      ),
    ),
  );

  const renderStep4 = () => {
    if (previewLoading || !previewData) {
      return h('div', { class: 'ob-step ob-loading' },
        h('span', { class: 'rx-kicker' }, 'STEP 4 / 4 · 方案预览'),
        h('h1', { class: 'ob-title' }, '正在为你测算专属周期方案与预期提升曲线…'),
      );
    }
    const pv = previewData.preview;
    const proj = pv.projection;
    const day1 = previewData.first_day;

    return h(
      'div',
      { class: 'ob-step' },
      h('div', { class: 'ob-step__head' },
        h('span', { class: 'rx-kicker' }, 'STEP 4 / 4 · 专属方案与预期提升'),
        h('h1', { class: 'ob-title' }, pv.title),
        h('p', { class: 'ob-sub' }, pv.tagline),
      ),
      h('div', { class: 'pl-kpi-grid' },
        h('div', { class: 'pl-kpi' },
          h('span', {}, '预计综合提升'),
          h('strong', {}, proj.score_gain_range),
        ),
        h('div', { class: 'pl-kpi' },
          h('span', {}, '干扰反应时预期'),
          h('strong', {}, proj.rt_improve_range),
        ),
        h('div', { class: 'pl-kpi' },
          h('span', {}, '正确率稳态预期'),
          h('strong', {}, proj.acc_improve_range),
        ),
      ),
      h('div', { class: 'pl-chart-card' },
        h('div', { class: 'pl-chart-card__head' },
          h('strong', {}, `${pv.duration_days} 天预期提升区间（${proj.baseline_estimated ? '按同龄中值预估起点' : `基线 ${proj.baseline_score} 分`}）`),
          h('span', { class: 'pl-chart-card__meta' }, `目标 ${Math.round(proj.target_low)}–${Math.round(proj.target_high)} 分`),
        ),
        buildProjectionSvg(proj),
        h('p', { class: 'pl-honesty' }, proj.honesty_note),
      ),
      h('div', { class: 'pl-outcomes-card' },
        h('strong', {}, '坚持完成后的预期日常体感'),
        h('ul', { class: 'pl-outcomes-list' },
          ...(proj.feel_outcomes || []).map((t) => h('li', {}, t)),
        ),
      ),
      day1
        ? h('div', { class: 'pl-day1-preview' },
          h('span', { class: 'rx-kicker' }, '第 1 天课表抢先看'),
          h('p', { class: 'pl-day1-line' },
            `站内微训练（${day1.est_minutes} 分钟）：${(day1.games || []).map((g) => g.name).join(' + ')}`,
          ),
          h('p', { class: 'pl-day1-line' },
            `现实可实操健脑动作：${day1.habit?.title} — ${day1.habit?.action}`,
          ),
        )
        : null,
      pv.care_note ? h('p', { class: 'pl-care-note' }, pv.care_note) : null,
    );
  };

  const render = () => {
    const body = step === 1 ? renderStep1()
      : (step === 2 ? renderStep2()
        : (step === 3 ? renderStep3() : renderStep4()));

    const pct = Math.round((step / 4) * 100);
    const navBar = h(
      'div',
      { class: 'ob-nav' },
      step > 1
        ? h('button', {
          type: 'button',
          class: 'rs-btn rs-btn--ghost',
          onClick: () => { playKeyClick(); step -= 1; render(); },
        }, '上一步')
        : h('a', { class: 'rs-btn rs-btn--ghost', href: '#/' }, '先逛逛'),
      step < 4
        ? h('button', {
          type: 'button',
          class: 'rs-btn rs-btn--primary',
          onClick: () => {
            playKeyClick();
            step += 1;
            if (step === 4) loadPreview();
            else render();
          },
        }, step === 3 ? '生成专属方案预览 →' : '下一步 →')
        : h('button', {
          type: 'button',
          class: 'rs-btn rs-btn--primary',
          disabled: submitting || previewLoading,
          onClick: () => { playKeyClick(); activatePlan(); },
        }, submitting ? '正在启用方案…' : `启用我的 ${form.duration_days} 天方案 →`),
    );

    stage.replaceChildren(
      h('div', { class: 'ob-prog' },
        h('div', { class: 'ob-prog__bar', style: `width:${pct}%` }),
      ),
      body,
      errMsg ? h('p', { class: 'ob-err', role: 'alert' }, errMsg) : null,
      navBar,
    );
  };

  // 回填用户已有画像
  api.profile().then((res) => {
    if (disposed) return;
    const p = res?.profile;
    if (p?.configured) {
      form.age_group = p.age_group || form.age_group;
      form.gender = p.gender || form.gender;
      form.role_scene = p.role_scene || form.role_scene;
      form.primary_goal = p.primary_goal || form.primary_goal;
      form.daily_minutes = p.daily_minutes || form.daily_minutes;
      form.weekly_days = p.weekly_days || form.weekly_days;
      form.pain_points = Array.isArray(p.pain_points) ? [...p.pain_points] : [];
      form.elder_ui = Boolean(p.elder_ui);
      form.cycle_care = Boolean(p.cycle_care);
      render();
    }
  }).catch(() => {});

  render();
  const shell = editorialShell('/onboarding', [stage]);
  shell.__cleanup = () => { disposed = true; shell.__abort?.abort(); };
  return shell;
}
