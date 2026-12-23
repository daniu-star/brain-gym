// 健脑房 v26 —— 统一脑力对话助手（默认直进对话 + 无落盘 CORS 代理 + 12 轮历史持久化 + Dialog 无障碍）

import { api } from '../api.js';
import { h } from './shell.js';
import { playKeyClick } from '../fx/audio.js';
import { iconSvg } from './visuals.js';

const STARTERS = [
  '今天适合做什么？',
  '波动 4.4 以内算正常吗？',
  '这些小游戏真有用吗？',
  '没睡好喝咖啡有用吗？',
];

const PROVIDERS = [
  { id: 'deepseek', name: 'DeepSeek V4.1 Flash', endpoint: 'https://api.deepseek.com/v1/chat/completions', model: 'deepseek-flash' },
  { id: 'deepseek-pro', name: 'DeepSeek V4 Pro', endpoint: 'https://api.deepseek.com/v1/chat/completions', model: 'deepseek-v4-pro' },
  { id: 'openai', name: 'OpenAI', endpoint: 'https://api.openai.com/v1/chat/completions', model: 'gpt-4o-mini' },
  { id: 'kimi', name: 'Kimi', endpoint: 'https://api.moonshot.cn/v1/chat/completions', model: 'moonshot-v1-8k' },
  { id: 'qwen', name: '通义千问', endpoint: 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions', model: 'qwen-plus' },
  { id: 'custom', name: '自定义', endpoint: '', model: '' },
];

const RETIRED_DEEPSEEK_MODELS = new Set(['deepseek-chat', 'deepseek-reasoner']);

function normalizeByokModel(endpoint, model) {
  const m = String(model || '').trim();
  const isOfficialDeepSeek = /^https:\/\/api\.deepseek\.com(\/|$)/i.test(String(endpoint || '').trim());
  if (!m) return isOfficialDeepSeek ? 'deepseek-flash' : PROVIDERS[0].model;
  if (isOfficialDeepSeek && RETIRED_DEEPSEEK_MODELS.has(m.toLowerCase())) {
    return 'deepseek-flash';
  }
  return m;
}

function friendlyByokError(err) {
  const status = err?.status || 0;
  const raw = String(err?.code || err?.message || '').trim();
  const low = raw.toLowerCase();
  if (status === 402 || low.includes('upstream_http_402') || low.includes('insufficient_balance') || low.includes('insufficient balance')) {
    return 'API 账户余额不足（HTTP 402），请前往对应平台（如 platform.deepseek.com）充值或更换可用 Key';
  }
  if (status === 401 || low.includes('upstream_http_401') || low.includes('invalid_api_key')) {
    return 'API Key 无效或已过期（HTTP 401），请检查 Key 是否完整';
  }
  if (status === 404 || low.includes('upstream_http_404') || low.includes('model_not_found')) {
    return '模型不存在或已下线（HTTP 404），DeepSeek 请使用 deepseek-flash 或 deepseek-v4-pro';
  }
  if (status === 429 || low.includes('upstream_http_429') || low.includes('rate_limit')) {
    return '请求过于频繁或配额已满（HTTP 429），请稍后再试';
  }
  if (low.includes('upstream_unreachable') || low.includes('timeout') || low.includes('abort')) {
    return '暂时无法连接到该 API 接口，请检查网络或接口地址';
  }
  const clean = raw.replace(/^upstream_http_\d+:\s*/i, '').slice(0, 120);
  return clean || '网络或 Key 错误';
}

const HIST_KEY_BASE = 'resnap.chat.history';
const getHistKey = () => {
  try { return `${HIST_KEY_BASE}.${localStorage.getItem('resnap.anon') || 'guest'}`; }
  catch { return HIST_KEY_BASE; }
};

function readHistory() {
  try {
    const arr = JSON.parse(localStorage.getItem(getHistKey()) || '[]');
    return Array.isArray(arr) ? arr.slice(-12) : [];
  } catch { return []; }
}

function saveHistory(arr) {
  try { localStorage.setItem(getHistKey(), JSON.stringify(arr.slice(-12))); } catch { /* ignore */ }
}

export function getByokConfig() {
  try {
    const endpoint = (localStorage.getItem('resnap.byok.endpoint') || PROVIDERS[0].endpoint).trim();
    const savedModel = (localStorage.getItem('resnap.byok.model') || '').trim();
    const model = normalizeByokModel(endpoint, savedModel);
    if (savedModel && model !== savedModel) {
      localStorage.setItem('resnap.byok.model', model);
    }
    return {
      key: (localStorage.getItem('resnap.byok') || '').trim(),
      endpoint,
      model,
      provider: (localStorage.getItem('resnap.byok.provider') || 'deepseek').trim(),
    };
  } catch {
    return { key: '', endpoint: PROVIDERS[0].endpoint, model: PROVIDERS[0].model, provider: 'deepseek' };
  }
}

export function saveByokConfig({ key, endpoint, model, provider }) {
  try {
    const k = (key || '').trim();
    const ep = (endpoint || '').trim();
    const md = (model || '').trim();
    if (k) localStorage.setItem('resnap.byok', k);
    else localStorage.removeItem('resnap.byok');
    if (ep) localStorage.setItem('resnap.byok.endpoint', ep);
    else localStorage.removeItem('resnap.byok.endpoint');
    if (md) localStorage.setItem('resnap.byok.model', md);
    else localStorage.removeItem('resnap.byok.model');
    if (provider) localStorage.setItem('resnap.byok.provider', provider);
  } catch { /* ignore */ }
}

/** 优先经后端无落盘 CORS 代理透传 + 红线核查，离线时自动降级浏览器直连 */
async function callUserLlm({ question, history = [], ragRes, cfg, onChunk = null }) {
  const citesText = (ragRes?.citations || [])
    .map((c) => `[${c.id}] ${c.statement}${c.quote ? `（原话：${c.quote}）` : ''}`)
    .join('\n');
  const systemPrompt = [
    '你是「健脑房」的脑力健康顾问，说话像懂认知科学的朋友：结论先行、直接给明确判断和 1–2 步立刻能用的做法。',
    '严禁使用防御性套话（禁止说“我无法判断”“个体差异大不能确定”“我不会凭空猜测”“仅供参考”等）。',
    '仅当用户明确询问临床开药或疾病确诊时，温和建议咨询专业医生；其余关于专注、记忆、睡眠、咖啡、饮食、训练效果的问题，直接给出清晰笃定的回答。',
    ragRes?.reply ? `参考知识与用户真实状态：${ragRes.reply}` : '',
    citesText ? `补充知识库背景：\n${citesText}` : '',
    '请用 2–3 句自然简洁的中文直接回答用户。',
  ].filter(Boolean).join('\n');

  const messages = [
    { role: 'system', content: systemPrompt },
    ...history.slice(-10).map((m) => ({ role: m.role, content: m.content })),
    { role: 'user', content: question },
  ];

  // 1. 优先走后端无落盘 CORS 代理（免去 DeepSeek/Kimi/Qwen/OpenAI 浏览器跨域拦截，并带红线核验）
  try {
    const proxied = await api.byokProxy({
      endpoint: cfg.endpoint,
      model: cfg.model,
      messages,
      temperature: 0.35,
      max_tokens: 360,
      apiKey: cfg.key,
    });
    if (proxied?.reply) {
      onChunk?.(proxied.reply);
      return {
        reply: proxied.reply,
        took_ms: proxied.took_ms ?? 0,
        source: `API 安全代理 · ${cfg.model}`,
      };
    }
  } catch (proxyErr) {
    // 若明确返回 4xx 业务/鉴权错误直接抛出，不重复重试；仅在代理不可达时回退浏览器直连
    if (proxyErr?.status && proxyErr.status >= 400 && proxyErr.status < 500) {
      throw proxyErr;
    }
  }

  // 2. 降级浏览器直连（支持 SSE 流式输出）
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 24000);
  const t0 = performance.now();
  try {
    const res = await fetch(cfg.endpoint, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        authorization: `Bearer ${cfg.key}`,
      },
      body: JSON.stringify({
        model: cfg.model,
        stream: true,
        messages,
        temperature: 0.35,
        max_tokens: 360,
      }),
      signal: ctrl.signal,
    });
    if (!res.ok) {
      const errText = await res.text().catch(() => '');
      const e = new Error(`upstream_http_${res.status}: ${errText.slice(0, 120)}`);
      e.status = res.status;
      throw e;
    }
    const ctype = (res.headers.get('content-type') || '').toLowerCase();
    if (ctype.includes('text/event-stream') && res.body) {
      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buf = '';
      let full = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop() || '';
        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line.startsWith('data:')) continue;
          const payload = line.slice(5).trim();
          if (payload === '[DONE]') continue;
          try {
            const j = JSON.parse(payload);
            const delta = j?.choices?.[0]?.delta?.content || '';
            if (delta) {
              full += delta;
              onChunk?.(full);
            }
          } catch { /* ignore partial chunk */ }
        }
      }
      if (!full.trim()) throw new Error('模型返回为空');
      return { reply: full.trim(), took_ms: Math.round(performance.now() - t0), source: `API 流式 · ${cfg.model}` };
    }
    const data = await res.json();
    const content = data?.choices?.[0]?.message?.content?.trim();
    if (!content) throw new Error('模型返回为空');
    onChunk?.(content);
    return {
      reply: content,
      took_ms: Math.round(performance.now() - t0),
      source: `API · ${cfg.model}`,
    };
  } finally {
    clearTimeout(timer);
  }
}

export function buildChatPanel({ role = 'explainer', inline = false, onClose = null } = {}) {
  const feed = h('div', { class: 'rc-feed' });
  const input = h('input', {
    class: 'rc-input',
    type: 'text',
    'aria-label': '向健脑房小助手提问',
    placeholder: '问问今天状态、怎么选游戏，或护脑方法…',
    maxlength: '300',
  });
  const sendBtn = h('button', { type: 'submit', class: 'rc-send' }, '发送');
  const subEl = h('div', { class: 'rc-head__sub' }, '');
  const cfgToggleBtn = h('button', { type: 'button', class: 'rc-cfg-btn' });

  let mode = 'chat';
  let history = readHistory();
  const cfgView = h('div', { class: 'rc-cfg-view', style: 'display:none;' });
  const chips = h(
    'div',
    { class: 'rc-chips' },
    ...STARTERS.map((q) => h('button', { type: 'button', class: 'rc-chip', onClick: () => ask(q) }, q)),
  );
  const form = h(
    'form',
    {
      class: 'rc-form',
      onSubmit: (e) => { e.preventDefault(); ask(input.value); },
    },
    input,
    sendBtn,
  );

  const syncHeader = () => {
    const cfg = getByokConfig();
    const live = Boolean(cfg.key && cfg.endpoint && cfg.model);
    subEl.textContent = live ? `已接入 · ${cfg.model}` : '本地知识库实时在线 · 可随时接自带 API';
    cfgToggleBtn.classList.toggle('is-live', live);
    cfgToggleBtn.replaceChildren(
      h('span', { class: 'rc-cfg-dot', 'aria-hidden': 'true' }),
      live ? 'API 已连' : '配置 API',
    );
  };

  const setMode = (next) => {
    mode = next;
    const isCfg = mode === 'config';
    cfgView.style.display = isCfg ? 'flex' : 'none';
    feed.style.display = isCfg ? 'none' : 'flex';
    chips.style.display = isCfg ? 'none' : 'flex';
    form.style.display = isCfg ? 'none' : 'flex';
    if (isCfg) renderConfigForm();
  };

  const renderConfigForm = () => {
    const cfg = getByokConfig();
    let curProvider = cfg.provider || 'deepseek';
    cfgView.innerHTML = '';

    const keyInput = h('input', {
      type: 'password',
      value: cfg.key,
      placeholder: '粘贴你的 sk-... API Key',
      autocomplete: 'off',
    });
    const epInput = h('input', {
      type: 'url',
      value: cfg.endpoint,
      placeholder: 'https://api.deepseek.com/v1/chat/completions',
    });
    const modelInput = h('input', {
      type: 'text',
      value: cfg.model,
      placeholder: 'deepseek-flash / deepseek-v4-pro / gpt-4o-mini',
    });

    const presetRow = h('div', { class: 'rc-presets' });
    const renderPresets = () => {
      presetRow.innerHTML = '';
      for (const p of PROVIDERS) {
        presetRow.append(
          h(
            'button',
            {
              type: 'button',
              class: `rc-preset${p.id === curProvider ? ' is-on' : ''}`,
              onClick: () => {
                playKeyClick();
                curProvider = p.id;
                if (p.endpoint) epInput.value = p.endpoint;
                if (p.model) modelInput.value = p.model;
                renderPresets();
              },
            },
            p.name,
          ),
        );
      }
    };
    renderPresets();

    const saveBtn = h(
      'button',
      {
        type: 'button',
        class: 'rc-cfg-save',
        onClick: () => {
          playKeyClick();
          const k = keyInput.value.trim();
          const ep = epInput.value.trim();
          const md = modelInput.value.trim();
          if (!k) {
            keyInput.focus();
            keyInput.style.borderColor = 'var(--accent-danger)';
            return;
          }
          saveByokConfig({ key: k, endpoint: ep, model: md, provider: curProvider });
          syncHeader();
          setMode('chat');
          appendBot({
            reply: `已连好 ${md}，现在可直接结合你的训练记录与知识库作答。`,
          });
        },
      },
      '保存并回到对话',
    );

    const clearBtn = h(
      'button',
      {
        type: 'button',
        class: 'rc-cfg-clear',
        onClick: () => {
          playKeyClick();
          saveByokConfig({ key: '', endpoint: epInput.value, model: modelInput.value, provider: curProvider });
          keyInput.value = '';
          syncHeader();
          setMode('chat');
        },
      },
      '清除 Key',
    );

    cfgView.append(
      h('h3', { class: 'rc-cfg-title' }, '接入你的大模型 API（可选）'),
      h('p', { class: 'rc-cfg-desc' }, '不配置也能直接用本地知识库；填入自己的 API Key 可获得多轮深度定制回答。'),
      presetRow,
      h('div', { class: 'rc-field' }, h('label', { for: 'rc-byok-key' }, 'API Key（必填）'), Object.assign(keyInput, { id: 'rc-byok-key' })),
      h('div', { class: 'rc-field' }, h('label', { for: 'rc-byok-ep' }, '接口地址（OpenAI 兼容 HTTPS）'), Object.assign(epInput, { id: 'rc-byok-ep' })),
      h('div', { class: 'rc-field' }, h('label', { for: 'rc-byok-md' }, '模型名称'), Object.assign(modelInput, { id: 'rc-byok-md' })),
      h('div', { class: 'rc-cfg-actions' }, saveBtn, cfg.key ? clearBtn : null),
      h(
        'button',
        { type: 'button', class: 'rc-cfg-skip', onClick: () => { playKeyClick(); setMode('chat'); } },
        '返回对话（使用本地知识库）→',
      ),
      h('div', { class: 'rc-cfg-note' }, '密钥保存在当前浏览器；请求经无日志 HTTPS 代理转发以解决跨域，服务端绝不留存密钥或对话正文。'),
    );
  };

  cfgToggleBtn.addEventListener('click', () => {
    playKeyClick();
    setMode(mode === 'config' ? 'chat' : 'config');
  });

  const appendBot = ({ reply, citations = [], suggested_actions = [], took_ms = null, source = '', showConfigLink = false }) => {
    const msg = h('div', { class: 'rc-msg rc-msg--bot' }, h('div', {}, reply));
    const quoteBox = h('div', { class: 'rc-cite-quote', style: 'display:none;' });

    if (citations.length) {
      msg.append(
        h(
          'div',
          { class: 'rc-cites' },
          ...citations.map((c) => h(
            'button',
            {
              type: 'button',
              class: 'rc-cite',
              onClick: () => {
                playKeyClick();
                quoteBox.style.display = 'block';
                quoteBox.textContent = `[${c.id}] ${c.statement}${c.quote ? ` —— 「${c.quote}」` : ''}`;
              },
            },
            c.id,
          )),
        ),
        quoteBox,
      );
    }

    if (suggested_actions.length || showConfigLink) {
      msg.append(
        h(
          'div',
          { class: 'rc-acts' },
          ...suggested_actions.map((a) => h('a', { class: 'rc-act-a', href: a.href, onClick: () => onClose?.() }, a.label)),
          showConfigLink
            ? h('button', { type: 'button', class: 'rc-act-a', style: 'border:0;cursor:pointer;', onClick: () => setMode('config') }, '修改 API 配置')
            : null,
        ),
      );
    }
    if (took_ms !== null) {
      msg.append(h('div', { class: 'rc-msg__meta' }, `${source || '本地知识库'} · ${took_ms}ms`));
    }
    feed.append(msg);
    feed.scrollTop = feed.scrollHeight;
  };

  // 回放持久化对话历史（最多 12 条）
  const initCfg = getByokConfig();
  if (history.length) {
    for (const m of history) {
      if (m.role === 'user') feed.append(h('div', { class: 'rc-msg rc-msg--user' }, m.content));
      else appendBot({ reply: m.content });
    }
  } else {
    appendBot({
      reply: initCfg.key
        ? `已连上 ${initCfg.model}，也备好了本地认知科学资料。想问什么，直接说。`
        : '你好，想聊今天的状态、选哪款游戏或护脑吃法，直接问就行；右上角也支持接你自己的大模型。',
    });
  }

  const ask = async (text) => {
    const q = (text || '').trim();
    if (!q) return;
    playKeyClick();
    if (mode !== 'chat') setMode('chat');
    feed.append(h('div', { class: 'rc-msg rc-msg--user' }, q));
    input.value = '';
    feed.scrollTop = feed.scrollHeight;

    const cfg = getByokConfig();
    const useUserApi = Boolean(cfg.key && cfg.endpoint && cfg.model);
    const pending = h('div', { class: 'rc-msg rc-msg--bot', style: 'opacity:0.65;' }, useUserApi ? `正在请求 ${cfg.model}…` : '正在查本地知识库…');
    feed.append(pending);
    feed.scrollTop = feed.scrollHeight;

    let ragRes = null;
    try { ragRes = await api.aiChat(q, role); } catch { /* ignore */ }

    if (useUserApi) {
      try {
        const llmRes = await callUserLlm({
          question: q,
          history,
          ragRes,
          cfg,
          onChunk: (partial) => {
            pending.style.opacity = '1';
            pending.textContent = partial;
            feed.scrollTop = feed.scrollHeight;
          },
        });
        history.push({ role: 'user', content: q }, { role: 'assistant', content: llmRes.reply });
        history = history.slice(-12);
        saveHistory(history);
        pending.remove();
        // 仅在模型回答里确实包含对应引用 ID 或主题高度相关时才附带引用，拒绝无脑硬贴伪溯源
        const matchedCites = (ragRes?.citations || []).filter((c) => c.id && llmRes.reply.includes(c.id));
        appendBot({
          reply: llmRes.reply,
          citations: matchedCites,
          suggested_actions: [],
          took_ms: llmRes.took_ms,
          source: llmRes.source,
        });
        return;
      } catch (err) {
        pending.remove();
        const fallbackReply = ragRes?.reply || '请检查 API Key 或模型名称。';
        history.push({ role: 'user', content: q }, { role: 'assistant', content: fallbackReply });
        history = history.slice(-12);
        saveHistory(history);
        appendBot({
          reply: `自带 API 调用失败（${friendlyByokError(err)}）。先为你展示本地知识库回答：\n${fallbackReply}`,
          citations: ragRes?.citations || [],
          showConfigLink: true,
        });
        return;
      }
    }

    pending.remove();
    if (ragRes) {
      history.push({ role: 'user', content: q }, { role: 'assistant', content: ragRes.reply });
      history = history.slice(-12);
      saveHistory(history);
      appendBot({ ...ragRes, source: '本地知识库' });
    } else {
      appendBot({ reply: '暂时连不上本地服务，可点右上角「配置 API」直连你的大模型，或确认本地后端运行中。', showConfigLink: true });
    }
  };

  syncHeader();

  const clearHistBtn = h(
    'button',
    {
      type: 'button',
      class: 'rc-cfg-btn',
      title: '清空历史记录',
      onClick: () => {
        playKeyClick();
        history = [];
        saveHistory([]);
        feed.innerHTML = '';
        appendBot({ reply: '记录已清空，想聊今天的状态或玩法，直接问就行。' });
      },
    },
    '清空',
  );

  const head = h(
    'div',
    { class: 'rc-head' },
    h(
      'div',
      {},
      h('div', { class: 'rc-head__title' }, '健脑房小助手'),
      subEl,
    ),
    h(
      'div',
      { class: 'rc-head__acts' },
      clearHistBtn,
      cfgToggleBtn,
      inline ? null : h('button', { type: 'button', class: 'rc-close', 'aria-label': '关闭助手', onClick: () => onClose?.() }, iconSvg('close', 16)),
    ),
  );

  const wrapAttrs = inline
    ? { class: 'rc-inline', 'data-open': '1' }
    : { class: 'rc-drawer', role: 'dialog', 'aria-label': '健脑房小助手', 'aria-modal': 'false', 'data-open': '0', inert: '', hidden: '' };
  const wrap = h('div', wrapAttrs, head, cfgView, feed, chips, form);

  return {
    wrap,
    ask,
    input,
    setRole: (r) => { role = r; },
    syncOpen: (isOpen) => {
      syncHeader();
      if (isOpen) {
        setMode('chat');
        wrap.removeAttribute('hidden');
        wrap.removeAttribute('inert');
      } else {
        wrap.setAttribute('inert', '');
        wrap.setAttribute('hidden', '');
      }
    },
  };
}

let mounted = null;
let globalChatListenersBound = false;

/** 挂载全局助手：默认直进对话（不强弹 Key 门槛）+ Escape 关闭 + 移动端顶栏联动 */
export function ensureGlobalChatbot() {
  if (mounted && mounted.fab.isConnected) return mounted;

  let open = false;
  let openFocusTimer = null;
  const setOpen = (next) => {
    clearTimeout(openFocusTimer);
    open = Boolean(next);
    panel.syncOpen(open);
    panel.wrap.dataset.open = open ? '1' : '0';
    fab.replaceChildren(h('span', { class: 'rs-btn__label' }, iconSvg(open ? 'close' : 'spark', 16), open ? '收起' : '问健脑房'));
    fab.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      fab.removeAttribute('data-fx-label');
      fab.removeAttribute('data-fx-sub');
      openFocusTimer = setTimeout(() => panel.input?.focus(), 60);
    } else {
      fab.setAttribute('data-fx-label', '脑力顾问');
      fab.setAttribute('data-fx-sub', '随口问问或配置个人 API');
    }
  };

  const panel = buildChatPanel({ onClose: () => { setOpen(false); fab.focus(); } });
  const fab = h(
    'button',
    {
      type: 'button',
      class: 'rc-fab',
      'data-fx-label': '脑力顾问',
      'data-fx-sub': '随口问问或配置个人 API',
      'aria-expanded': 'false',
      onClick: () => { playKeyClick(); setOpen(!open); },
    },
    h('span', { class: 'rs-btn__label' }, iconSvg('spark', 16), '问健脑房'),
  );

  if (!globalChatListenersBound) {
    globalChatListenersBound = true;
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && mounted?.isOpen()) {
        e.preventDefault();
        mounted.setOpen(false);
        mounted.fab.focus();
      }
    });
    window.addEventListener('resnap:toggle-chat', () => {
      playKeyClick();
      mounted?.setOpen(!mounted.isOpen());
    });
  }

  document.body.append(panel.wrap, fab);
  mounted = {
    fab,
    drawer: panel.wrap,
    isOpen: () => open,
    setOpen,
    setHidden(hidden) {
      fab.dataset.hidden = hidden ? '1' : '0';
      if (hidden) setOpen(false);
    },
  };
  return mounted;
}
