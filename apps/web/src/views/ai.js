// 健脑房 v26 —— 事实核验室（05-ai · 3 角色事实核验 + 本地/BYOK 对话）

import { api, isDemo } from '../api.js';
import { editorialShell, h } from './shell.js';
import { buildChatPanel } from './chatbot.js';
import { playKeyClick } from '../fx/audio.js';

const KEY_STORE = 'resnap.byok';
export function getByok() {
  try { return localStorage.getItem(KEY_STORE) || ''; } catch { return ''; }
}
export function setByok(v) {
  try {
    if (v) localStorage.setItem(KEY_STORE, v);
    else localStorage.removeItem(KEY_STORE);
  } catch { /* ignore */ }
}

const ROLES = [
  ['explainer', '状态解读官', '结合今日记录与七日曲线，客观讲清此刻起伏'],
  ['coach', '练习建议官', '根据偏弱脑区给出 1–3 分钟工位微休整建议'],
  ['refuser', '科学解读官', '用通俗语言拆解训练原理与日常状态变化'],
];

async function askModel(facts, endpoint, key, model) {
  if (!endpoint || !key) return null;
  const system = [
    '你是一个只解释数据的产品助手。规则：',
    `1) 最多 ${facts.max_sentences} 句，每句不超过 40 字。`,
    '2) 只能使用给定事实，不得引入任何新数字或新结论。',
    '3) 每句必须在 eids 里列出用到的事实编号。',
    '4) 不得出现：' + facts.forbidden.join('、') + '。',
    '5) 只输出 JSON：{"sentences":[{"text":"...","eids":["F-INDEX"]}]}。',
    '允许出现的数字白名单：' + (facts.allowed_numbers || []).join('、'),
    '事实：',
    ...facts.items.map((i) => `- ${i.eid}: ${i.text}${i.note ? `（${i.note}）` : ''}`),
  ].join('\n');

  const res = await api.byokProxy({
    endpoint,
    model,
    messages: [{ role: 'system', content: system }, { role: 'user', content: '请按规则给出解读。' }],
    temperature: 0.2,
    max_tokens: 300,
    apiKey: key,
  });
  const raw = res?.reply ?? '';
  const parsed = JSON.parse(raw.slice(raw.indexOf('{'), raw.lastIndexOf('}') + 1));
  if (!Array.isArray(parsed.sentences)) throw new Error('bad shape');
  return parsed.sentences;
}

export default function aiView() {
  let activeRole = 'explainer';
  const proseEl = h('p', { class: 'rs-ai-prose' }, '正在读取今日事实包…');
  const statusEl = h('div', { class: 'rs-story-num' }, 'RAG + 事实核验引擎');
  const factsHost = h('div', { style: 'margin-top:20px;' });
  const chat = buildChatPanel({ role: activeRole, inline: true });

  const loadRole = async (role) => {
    activeRole = role;
    chat.setRole(role);
    proseEl.textContent = '正在核验事实包…';
    try {
      const { facts, fallback } = await api.aiFacts(role);
      proseEl.textContent = fallback.map((s) => s.text).join('');

      factsHost.innerHTML = '';
      if (facts?.items?.length) {
        factsHost.append(
          h('div', { class: 'rs-bento__eyebrow', style: 'margin-bottom:10px;' }, `本次引用的核验事实（${facts.items.length} 条）`),
          ...facts.items.map((it) => h(
            'div',
            { class: 'rs-claim-row' },
            h('span', { class: 'rs-bento__eyebrow', style: 'white-space:nowrap;' }, it.eid),
            h('p', { class: 'rs-body' }, `${it.text}${it.note ? `（${it.note}）` : ''}`),
            h('span', { class: 'rs-badge-soft' }, '已核验'),
          )),
        );
      }

      const endpoint = localStorage.getItem('resnap.byok.endpoint') || '';
      const model = localStorage.getItem('resnap.byok.model') || '';
      const key = getByok();
      const willCall = !!(endpoint && key && model) && !isDemo();
      statusEl.textContent = willCall ? `已连接 ${model}` : '本地认知知识库引擎';

      if (!willCall) {
        api.aiCheck(role, fallback, { modelAttempted: false, byokPresent: !!key, requestSent: false }).catch(() => {});
        return;
      }
      let cand = null;
      try { cand = await askModel(facts, endpoint, key, model); } catch { /* fallback */ }
      const checked = await api.aiCheck(role, cand || fallback, { modelAttempted: true, byokPresent: true, requestSent: true });
      if (checked?.sentences?.length) proseEl.textContent = checked.sentences.map((s) => s.text).join('');
    } catch {
      proseEl.textContent = '服务暂未连通，请确认本地后端已启动。';
    }
  };

  const roleTabs = h(
    'div',
    { class: 'rs-ctx-row', style: 'margin-top:0;margin-bottom:18px;' },
    ...ROLES.map(([code, label, tip]) => h(
      'button',
      {
        type: 'button',
        class: `rs-ctx-chip${code === activeRole ? ' is-on' : ''}`,
        'data-fx-label': tip,
        onClick: (e) => {
          playKeyClick();
          roleTabs.querySelectorAll('.rs-ctx-chip').forEach((b) => b.classList.remove('is-on'));
          e.currentTarget.classList.add('is-on');
          loadRole(code);
        },
      },
      label,
    )),
  );

  const head = h(
    'section',
    { class: 'rs-sub-head', 'data-reveal': '1' },
    h(
      'div',
      {},
      statusEl,
      h('h1', { class: 'rs-h2' }, '健脑房事实核验室'),
      h('p', { class: 'rs-body', style: 'max-width:50ch;' }, '左侧按三大角色展示经服务端白名单核验的今日解读，右侧可直接向认知科学知识库或自带模型提问。'),
    ),
    h('a', { class: 'rs-text-link', href: '#/settings' }, '配置本机 BYOK 模型 →'),
  );

  const split = h(
    'section',
    { class: 'rs-claim-grid', style: 'align-items:start;' },
    h('div', {}, roleTabs, proseEl, factsHost),
    h('div', {}, h('div', { class: 'rs-bento__eyebrow', style: 'margin-bottom:12px;' }, '认知科学知识库对话'), chat.wrap),
  );

  loadRole('explainer');
  return editorialShell('/ai', [head, split], { metaText: '事实核验室' });
}
