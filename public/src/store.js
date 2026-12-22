// 回神 Resnap —— 单一状态树
// 约束：只有这里能改 state；视图是纯函数，副作用只允许出现在 api.js / runtime/*。

const listeners = new Set();

const initialState = {
  // 身份
  me: null,
  token: null,
  // 数据
  today: null,        // { index, status, dims, week:[...], lastSessionAt, plan }
  trend: null,
  evidence: null,
  session: null,      // 当前会话（测量/训练）
  // UI
  ui: {
    theme: 'light',
    motionOn: true,
    cursorOn: false,
    route: '/',
    busy: false,
    toast: null,
    menu: null,
    sheet: null,
  },
  // 计数器（反成瘾门禁用）
  counters: {
    trainingFeedbackEvents: 0,
  },
  flags: {
    flexScoring: false,
    hasKey: false,
  },
};

const state = structuredClone(initialState);

export const get = () => state;

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function notify(meta) {
  for (const fn of listeners) fn(state, meta);
}

/** 浅合并顶层字段；对象字段深合并一层。 */
export function set(patch, meta = {}) {
  for (const [k, v] of Object.entries(patch)) {
    if (v && typeof v === 'object' && !Array.isArray(v) && state[k] && typeof state[k] === 'object') {
      state[k] = { ...state[k], ...v };
    } else {
      state[k] = v;
    }
  }
  notify(meta);
}

export function setUi(patch, meta = {}) {
  set({ ui: { ...state.ui, ...patch } }, meta);
}

export function reset() {
  Object.assign(state, structuredClone(initialState));
  notify({ type: 'reset' });
}

/** 反成瘾：训练流里出现正反馈就 +1，门禁要求必须为 0。 */
export function countTrainingFeedback() {
  state.counters.trainingFeedbackEvents += 1;
}

// ---------------------------------------------------------------- selectors
// 派生值只算一次、只在这里算；视图不许自己算数字。

export const selectors = {
  index: () => state.today?.index ?? null,
  status: () => state.today?.status ?? null,
  dims: () => state.today?.dims ?? null,
  week: () => state.today?.week ?? [],
  route: () => state.ui.route,
  busy: () => state.ui.busy,
  /** 是否已测过（决定「开始」按钮文案：开始 / 再测一次） */
  hasMeasured: () => Boolean(state.today?.lastSessionAt),
  /** 五维是否全部已测（决定是否显示「未测」） */
  dimsComplete: () => {
    const d = state.today?.dims;
    if (!d) return false;
    return Object.values(d).every((v) => v != null);
  },
};
