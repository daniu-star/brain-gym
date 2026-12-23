// 健脑房 v27 —— 极简策略复盘页（纯无字悬停脑图 + 光纸浮雕案例 + 零冗余角标与免责重复）

import { api } from '../api.js';
import { editorialShell, h } from './shell.js';
import { buildChatPanel } from './chatbot.js';
import { playKeyClick } from '../fx/audio.js';
import { buildBrainMapCard, iconSvg } from './visuals.js';

function renderPrescription(data) {
  const sum = data?.summary || {
    index: null,
    weak_code: 'wm',
    headline: '今天还没测，先按轻清单开个头',
    diagnosis: '',
  };
  const dimReview = Array.isArray(data?.dim_review) ? data.dim_review : [];
  const cases = Array.isArray(data?.cases) ? data.cases : [];
  const eatMore = Array.isArray(data?.eat_more) ? data.eat_more : [];
  const avoid = Array.isArray(data?.avoid) ? data.avoid : [];
  const kbRefs = Array.isArray(data?.kb_refs) ? data.kb_refs : [];

  const dimScores = {};
  for (const d of dimReview) {
    if (typeof d.value === 'number') dimScores[d.code] = d.value;
  }

  const uProf = data?.user_profile || {};
  const actPlan = data?.active_plan || null;
  const profileBar = uProf.configured
    ? h('div', { class: 'rx-prof-bar' },
      h('span', {},
        `已按画像定制：${uProf.age_label || ''} · ${uProf.role_label || ''} · 目标「${uProf.goal_label || ''}」`,
        actPlan ? ` · 方案第 ${actPlan.day_index}/${actPlan.duration_days} 天` : '',
      ),
      h('a', { class: 'rx-link', href: actPlan ? '#/plan' : '#/onboarding' }, actPlan ? '回今日课表 →' : '定制长期方案 →'),
    )
    : h('div', { class: 'rx-prof-bar is-unset' },
      h('span', {}, '当前展示通用建议；完善年龄、性别与场景特征后，策略与食单会按你的实际身份量身定制。'),
      h('a', { class: 'rx-link', href: '#/onboarding' }, '45 秒建档 →'),
    );

  const masthead = h(
    'header',
    { class: 'rx-head' },
    h(
      'div',
      { class: 'rx-head__left', 'data-reveal': 'left' },
      profileBar,
      h('h1', { class: 'rx-title' }, sum.headline),
      data?.has_score && sum.diagnosis ? h('p', { class: 'rx-lead' }, sum.diagnosis) : null,
    ),
    h(
      'div',
      {
        class: 'rx-stamp',
        'data-fx': 'tilt',
        'data-fx-spot': '1',
        'data-reveal': 'right',
        'data-fx-label': data?.has_score ? '综合脑力分' : '今日待测',
        'data-fx-sub': data?.has_score ? '再练一局实时刷新诊断' : '两分半连闯三关自动点亮',
      },
      h('span', { class: 'rx-stamp__label' }, data?.has_score ? '综合分' : '待测'),
      h('strong', { class: 'rx-stamp__num' }, sum.index != null ? String(Math.round(sum.index)) : '—'),
      h(
        'a',
        { class: 'rx-link', href: data?.has_score ? '#/train' : '#/challenge', 'data-fx': 'magnet-soft' },
        data?.has_score ? '去冲分 →' : '开始挑战 →',
      ),
    ),
  );

  // 三维复盘：静止仅留短名 + 分数 + 偏弱轻标，学术全称与评语迁入悬停
  const reviewSec = dimReview.length
    ? h(
      'section',
      { class: 'rx-block', 'data-reveal': 'left' },
      h('div', { class: 'rx-kicker' }, data?.has_score ? '结果复盘' : '三维指标'),
      h(
        'div',
        { class: 'rx-dim-list', 'data-fx-spot-group': '1' },
        ...dimReview.map((d) => h(
          'div',
          {
            class: `rx-dim-row${d.is_weak ? ' is-weak' : ''}`,
            'data-fx-spot': '1',
            'data-fx-label': `${d.name} · ${d.full}`,
            'data-fx-sub': d.note || d.tag,
            'aria-label': `${d.name}（${d.full}）：${d.value ?? '未测'}，${d.note}`,
          },
          h('strong', { class: 'rx-dim-name' }, d.full || d.name),
          h(
            'div',
            { class: 'rx-dim-val' },
            d.is_weak ? h('span', { class: 'rx-dim-tag is-weak' }, '优先练') : null,
            h('strong', {}, d.value != null ? String(d.value) : '—'),
          ),
          d.note ? h('span', { class: 'rx-dim-note' }, d.note) : null,
        )),
      ),
    )
    : null;

  // 对症建议：光纸浮雕卡片，静止留标题 + 一句核心行动，点击展开场景背景
  const caseSec = h(
    'section',
    { class: 'rx-block', 'data-reveal': 'up' },
    h('div', { class: 'rx-kicker' }, '对症行动'),
    h(
      'div',
      { class: 'rx-cases', 'data-fx-spot-group': '1', 'data-reveal-group': '1' },
      ...cases.map((c, idx) => {
        const sceneEl = c.scenario ? h('p', { class: 'rx-case__scene', style: 'display:none;' }, c.scenario) : null;
        const card = h(
          'article',
          {
            class: 'rx-case',
            'data-fx-spot': '1',
            'data-reveal': 'up',
            'data-reveal-delay': String(idx * 52),
          },
          h(
            'div',
            { class: 'rx-case__head' },
            h('span', { class: 'rx-case__num' }, String(idx + 1).padStart(2, '0')),
            c.href
              ? h('a', { class: 'rx-tl-act', href: c.href, 'data-fx': 'magnet-soft' }, `${c.cta || '去练'} →`)
              : null,
          ),
          h('h2', { class: 'rx-case__title' }, c.title),
          h('p', { class: 'rx-case__action' }, c.action),
          sceneEl,
          sceneEl
            ? h('button', {
              type: 'button',
              class: 'rx-case__more',
              'aria-expanded': 'false',
              onClick: (e) => {
                playKeyClick();
                const show = sceneEl.style.display === 'none';
                sceneEl.style.display = show ? 'block' : 'none';
                e.currentTarget.setAttribute('aria-expanded', show ? 'true' : 'false');
                e.currentTarget.textContent = show ? '收起场景' : '看场景';
              },
            }, '看场景')
            : null,
        );
        return card;
      }),
    ),
  );

  // 今日食单：静止仅留食材名，悬停显食用时机，点击展开理由
  const foodSec = h(
    'section',
    { class: 'rx-block', 'data-reveal': 'up' },
    h('span', { class: 'rx-kicker' }, '今日食单'),
    h(
      'ul',
      { class: 'rx-food-list' },
      ...eatMore.map((f) => {
        const note = h('div', { class: 'rx-food-note', style: 'display:none;' }, `${f.when ? `${f.when} · ` : ''}${f.benefit}`);
        const btn = h(
          'button',
          {
            type: 'button',
            class: 'rx-food-btn',
            'aria-expanded': 'false',
            'data-fx-label': f.name,
            'data-fx-sub': `${f.when || '日常搭配'} · 点击看理由`,
            onClick: () => {
              playKeyClick();
              const show = note.style.display === 'none';
              note.style.display = show ? 'block' : 'none';
              btn.setAttribute('aria-expanded', show ? 'true' : 'false');
            },
          },
          h('strong', { class: 'rx-food-name' }, f.name),
          note,
        );
        return h('li', { class: 'rx-food-row' }, btn);
      }),
    ),
  );

  // 右栏粘性视觉锚点：纯无字悬停皮层脑图（静止无杂字，悬停弹出对应脑区名与分）
  const brainMap = buildBrainMapCard({
    weakCode: sum.weak_code || 'wm',
    dimScores,
    hasScore: Boolean(data?.has_score),
    title: '脑区图谱',
  });

  const kbList = h(
    'div',
    { class: 'rx-kb-list', style: 'display:none;' },
    ...kbRefs.map((r) => h('p', { class: 'rx-kb-item' }, `[${r.id}] ${r.statement}`)),
  );
  const kbBtn = kbRefs.length
    ? h(
      'button',
      {
        type: 'button',
        class: 'rx-quiet-btn',
        'aria-expanded': 'false',
        onClick: (e) => {
          playKeyClick();
          const show = kbList.style.display === 'none';
          kbList.style.display = show ? 'block' : 'none';
          e.currentTarget.setAttribute('aria-expanded', show ? 'true' : 'false');
          e.currentTarget.textContent = show ? '收起参考' : `参考（${kbRefs.length}）`;
        },
      },
      `参考（${kbRefs.length}）`,
    )
    : null;

  const avoidSec = h(
    'section',
    { class: 'rx-block', 'data-reveal': 'right' },
    h('div', { class: 'rx-kicker' }, '今天少做'),
    h(
      'ol',
      { class: 'rx-avoid' },
      ...avoid.map((line, i) => h(
        'li',
        { class: 'rx-avoid-row' },
        h('span', { class: 'rx-avoid-num' }, String(i + 1).padStart(2, '0')),
        h('span', {}, line),
      )),
    ),
    kbBtn,
    kbList,
  );

  const chat = buildChatPanel({ role: 'coach', inline: true });
  let expanded = false;
  const chatBox = h('div', { class: 'rx-chat-drawer', style: 'display:none;' }, chat.wrap);
  const quickIn = h('input', {
    class: 'rx-ask-input',
    type: 'text',
    'aria-label': '针对这次结果提问',
    placeholder: '有想问的，直接说…',
    maxlength: '200',
  });
  const toggleBtn = h(
    'button',
    {
      type: 'button',
      class: 'rx-quiet-btn rx-quiet-btn--ico',
      'aria-expanded': 'false',
      'aria-label': '展开对话或配置 API',
      'data-fx-label': '对话与 API',
      'data-fx-sub': '展开完整对话或配置个人密钥',
      onClick: () => {
        playKeyClick();
        expanded = !expanded;
        chatBox.style.display = expanded ? 'block' : 'none';
        toggleBtn.setAttribute('aria-expanded', expanded ? 'true' : 'false');
      },
    },
    iconSvg('settings', 15),
  );
  const askBar = h(
    'form',
    {
      class: 'rx-ask-bar',
      onSubmit: (e) => {
        e.preventDefault();
        const q = quickIn.value.trim();
        if (!q) return;
        expanded = true;
        chatBox.style.display = 'block';
        toggleBtn.setAttribute('aria-expanded', 'true');
        quickIn.value = '';
        chat.ask(q);
      },
    },
    quickIn,
    h('button', { type: 'submit', class: 'rx-ask-send', 'data-fx': 'magnet-soft' }, '问一下'),
  );

  const askSec = h(
    'section',
    { class: 'rx-block', 'data-reveal': 'right' },
    h('div', { class: 'rx-kicker-row' }, h('span', { class: 'rx-kicker' }, '随口问问'), toggleBtn),
    askBar,
    chatBox,
  );

  const body = h(
    'div',
    { class: 'rx-grid' },
    h('div', { class: 'rx-col-main' }, reviewSec, caseSec, foodSec),
    h('aside', { class: 'rx-col-side' }, brainMap, avoidSec, askSec),
  );

  return [masthead, body];
}

export default function evidenceView() {
  let disposed = false;
  const container = h(
    'div',
    { class: 'rx-page' },
    h('p', { class: 'rs-muted', style: 'padding:48px 0;' }, '正在整理复盘…'),
  );
  const shell = editorialShell('/strategy', [container]);
  shell.__cleanup = () => { disposed = true; };

  api.strategy()
    .then((data) => { if (!disposed) container.replaceChildren(...renderPrescription(data)); })
    .catch(() => {
      if (!disposed) {
        container.replaceChildren(
          h('div', { class: 'rp-card', style: 'text-align:center;padding:40px 24px;' },
            h('p', { class: 'rs-h3' }, '策略服务暂未连通'),
            h('p', { class: 'rs-muted', style: 'margin-bottom:16px;' }, '请检查网络或稍后重试。'),
            h('button', { type: 'button', class: 'rs-btn rs-btn--primary', onClick: () => location.reload() }, h('span', { class: 'rs-btn__label' }, '重新加载')),
          ),
        );
      }
    });

  return shell;
}
