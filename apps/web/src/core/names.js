// 悬停显名与「更多」下拉 —— 全部逐字来自原型（docs/design/v20/out_text/*.html 的
// data-name 属性与 .dropdown 内容），不是新写的文案。
//
// 提取脚本：C:/tmp/v20/ex_names2.py → gen_names2.json；节点对应关系见 C:/tmp/v20/map3.txt。
// 约定：
//   · NAMES[屏][节点id] = 该节点（或它所在的块）在原型里的 data-name。
//     原型里 data-name 常常挂在容器上（如 02-today 的整块「七天与五维」面板），
//     而前端只有文本节点，所以就记在它的首行文字上。
//   · MENUS[屏] = { trigger: 节点id, id: 面板id, items: [{ t, go }] }。
//     go 为 null 表示原型里指向的那一屏在本产品里没有（15-effects 从未画过 / 报告页不存在），
//     该条按原样显示文字、不可点。

export const NAMES = {
  '01-landing': {
    // 首屏那颗「开始 →」：原型是 <a data-name="从这张门进去 · 落地页">（设计稿里指向 01-landing，
    // 在产品里它就是「开始测量」这颗门，所以落在 /assess）。
    '66:423': '从这张门进去 · 落地页',
    '66:25': '从这张门进去 · 落地页',
    '66:310': '今天 · 余额与处方',
    '66:311': '训练 · 一次一条',
    '66:312': '趋势 · 三十天',
    '66:313': '依据 · 哪些敢说',
    '66:314': '更多 · 解读与设置',
    '66:322': '先测一次 · 六分钟',
    '66:382': '先测一次',
    '66:390': '了解 AI 解读',
  },
  '02-today': {
    '66:30': '今天 · 余额与处方',
    '66:31': '训练 · 一次一条',
    '66:32': '趋势 · 三十天',
    '66:33': '依据 · 哪些敢说',
    '66:34': '更多 · 设置与导出',
    '66:64': '七天与五维 · 只读，不做进度条',
    '66:65': '开始今天的训练 · 四分钟',
    '66:66': '开始今天的训练 · 四分钟',
  },
  '03-trend': {
    '66:73': '今天 · 余额与处方',
    '66:74': '训练 · 一次一条',
    '66:75': '趋势 · 三十天',
    '66:76': '依据 · 哪些敢说',
    '66:77': '更多',
    '66:100': '回今天',
  },
  // 依据屏（04-evidence）不走 layout.js，它的节点键是 evidence-layout.js 里的数组下标。
  // 原型 04-evidence.html 的 data-name 只有这 6 条（导航四条 + 更多 + 回今天）。
  '04-evidence': {
    'ev:1': '今天 · 余额与处方',
    'ev:2': '训练 · 一次一条',
    'ev:3': '趋势 · 三十天',
    'ev:4': '依据 · 哪些敢说',
    'ev:5': '更多',
    'ev:55': '回今天',
  },
  '05-ai': {
    '66:155': '今天 · 余额与处方',
    '66:156': '训练 · 一次一条',
    '66:157': '趋势 · 三十天',
    '66:158': '依据 · 哪些敢说',
    '66:159': '更多',
    '66:176': '换一个模型',
  },
  '07-mobile': {
    '66:307': '开始 · 四分钟',
    '66:438': '今天',
    '66:439': '训练',
    '66:440': '趋势',
    '66:441': '依据',
  },
  '08-switch': {
    '66:180': '回到训练台',
    '66:188': '按 F',
    '66:190': '按 J',
  },
  '11-train': {
    '66:196': '今天 · 余额与处方',
    '66:197': '训练 · 一次一条',
    '66:198': '趋势 · 三十天',
    '66:199': '依据 · 哪些敢说',
    '66:200': '更多',
    '66:208': '工作记忆 · 今天推荐',
    '66:215': '开始工作记忆 · 四分钟',
    '66:219': '注意控制 · 90 秒',
    '66:226': '开始注意控制 · 90 秒',
    '66:229': '加工速度 · 四分钟',
    '66:236': '开始加工速度 · 四分钟',
  },
  '12-flanker': {
    '66:249': '回到训练台',
    '66:257': '按 F · 向左',
    '66:259': '按 J · 向右',
  },
  '13-nback': {
    '66:239': '回到训练台',
    '66:246': '一样 · 按空格',
    '66:449': '一样 · 按空格',
  },
  '14-settle': {
    '66:265': '今天 · 余额与处方',
    '66:266': '训练 · 一次一条',
    '66:267': '趋势 · 三十天',
    '66:268': '依据 · 哪些敢说',
    '66:269': '更多',
    '66:289': '看三十天趋势',
    '66:290': '回今天',
  },
};

/** 原型里每个屏「更多」下拉的条目（`交互细节 / 使用细节 / 操作细节` 三屏措辞不同，照抄）。 */
const MORE_STD = (detailWord) => [
  { t: 'AI 解读', go: '/ai' },
  { t: '手机上用', go: '/m' },
  { t: detailWord, go: null }, // 15-effects：原型从未画这一屏
];

export const MENUS = {
  '01-landing': { trigger: '66:314', id: 'm-more', items: MORE_STD('交互细节') },
  '02-today': {
    trigger: '66:34',
    id: 'm-more',
    // 这一屏的「更多」是另一套四条（原型 02-today.html 的 #m-more）
    items: [
      { t: '导出 90 天记录', go: null }, // 原型指向 #/report，本产品没有这一屏
      { t: '换一个模型解读', go: '/ai' },
      { t: '设备与数据', go: '/today' },
      { t: '怎么算的', go: '/evidence' },
    ],
  },
  '03-trend': { trigger: '66:77', id: 'm-more', items: MORE_STD('使用细节') },
  '04-evidence': { trigger: 'ev:5', id: 'm-more', items: MORE_STD('交互细节') },
  '05-ai': { trigger: '66:159', id: 'm-more', items: MORE_STD('交互细节') },
  '11-train': { trigger: '66:200', id: 'm-more', items: MORE_STD('交互细节') },
  '14-settle': { trigger: '66:269', id: 'm-more', items: MORE_STD('操作细节') },
};

export const nameOf = (screenName, id) => NAMES[screenName]?.[id] ?? '';

/**
 * 每个屏上「点一下去哪」。
 *
 * 原型里的 href 是 02-today.html / 13-nback.html 这种设计稿之间的跳转，不是产品路由
 * （例：原型「开始今天的训练」指向 11-train.html，但产品里测量必须从「开始」进 /assess，
 * 否则整条测量链路没有入口）。所以这里只取原型的**意图**，落成产品的真实路由：
 * 导航四条、返回、训练三卡各去各的屏，其余保持不动。
 * 动效标记（悬停显名 / 磁吸 / 倾斜）用原型同样的对象。
 */
const NAV4 = (idToday, idTrain, idTrend, idEvidence) => ({
  [idToday]: '/today',
  [idTrain]: '/train',
  [idTrend]: '/trend',
  [idEvidence]: '/evidence',
});

export const ACTIONS = {
  '01-landing': {
    ...NAV4('66:310', '66:311', '66:312', '66:313'),
    '66:423': '/assess',
    '66:25': '/assess',
    '66:322': '/assess',
    '66:382': '/assess',
    '66:390': '/ai',
  },
  '02-today': {
    ...NAV4('66:30', '66:31', '66:32', '66:33'),
    '66:65': '/assess',
  },
  '03-trend': {
    ...NAV4('66:73', '66:74', '66:75', '66:76'),
    '66:100': '/today',
  },
  '04-evidence': {
    ...NAV4('ev:1', 'ev:2', 'ev:3', 'ev:4'),
    'ev:55': '/today',
  },
  '05-ai': { ...NAV4('66:155', '66:156', '66:157', '66:158') },
  '07-mobile': {
    '66:307': '/assess',
    '66:438': '/m',
    '66:439': '/train',
    '66:440': '/trend',
    '66:441': '/evidence',
  },
  '08-switch': { '66:180': '/train' },
  '11-train': {
    ...NAV4('66:196', '66:197', '66:198', '66:199'),
    '66:215': '/train/nback',
    '66:226': '/train/flanker',
    '66:236': '/train/switch',
  },
  '12-flanker': { '66:249': '/train' },
  '13-nback': { '66:239': '/train' },
  '14-settle': {
    ...NAV4('66:265', '66:266', '66:267', '66:268'),
    '66:289': '/trend',
    '66:290': '/today',
  },
};

/**
 * 文字节点本身比「够得着」的最小尺寸还小的地方：得在它上面铺一块透明的点击区。
 *
 * 02-today 的「开始」在设计稿里是球面里的一行 121×15 的字，真正的按钮是烘焙进底图的那颗球；
 * 文字节点当不了 44×44 的触控目标（WCAG 2.5.5）。这里把可点区域扩到 88×88 透明层，
 * 文字仍是设计稿那一行，不动位置也不动颜色。
 */
const HIT_AREA = {
  '02-today': [{ id: '66:65', size: 88 }],
};

/** 原型里带 magnet / tilt 的对象（`02-today.html` 的 `orb magnet` 与 `panel glass`）。 */
const MAGNET = { '02-today': ['66:65'] };
const TILT = { '02-today': ['66:64'], '05-ai': ['66:161'] };

/**
 * 给一个文本节点挂上原型自带的交互。渲染器逐节点调用，视图不用重复写。
 * @returns {boolean} 是否挂上了可点行为
 */
export function decoratePrototype(el, screenName, n) {
  const nm = NAMES[screenName]?.[n.id];
  if (nm) el.dataset.name = nm;

  const inHit = HIT_AREA[screenName]?.some((h) => h.id === n.id);
  const go = ACTIONS[screenName]?.[n.id];
  if (go && !inHit) {
    el.dataset.go = go;
    el.dataset.fx = 'hover';
    el.style.cursor = 'pointer';
    el.setAttribute('role', 'link');
    el.setAttribute('tabindex', '0');
  } else if (nm) {
    // 有悬停名但不可点的（如按键提示 F / J / 4:00）：只挂 data-label 显名，
    // 不挂 data-fx='hover'——'hover' 是「可点」的标记，别把它当纯标签用，
    // 否则无障碍门禁会要求这块只有 15px 高的字自己撑起 24px 的点击区。
    el.dataset.label = '1';
  }

  if (MAGNET[screenName]?.includes(n.id)) el.dataset.fx = 'magnet';
  if (TILT[screenName]?.includes(n.id)) el.dataset.fx = 'tilt';
  return Boolean(go);
}

/**
 * 把「更多」下拉挂到屏上。
 * 触发点的位置直接取该文本节点在设计稿里的坐标（layout.js 的本地坐标），
 * 不另算一套弹层定位，保证和定稿的位置一致。
 */
export function mountMenu(stage, screenName, nodes) {
  const spec = MENUS[screenName];
  if (!spec) return;
  const node = nodes.find((n) => n.id === spec.trigger);
  const trigger = stage.querySelector(`[data-node="${spec.trigger}"]`);
  if (!node || !trigger) return;

  trigger.dataset.fx = 'menu';
  trigger.setAttribute('aria-controls', spec.id);
  trigger.setAttribute('aria-haspopup', 'true');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('tabindex', '0');
  trigger.setAttribute('role', 'button');

  const panel = document.createElement('div');
  panel.className = 'fx-menu';
  panel.id = spec.id;
  panel.setAttribute('role', 'menu');
  panel.style.left = `${node.x}px`;
  panel.style.top = `${node.y + node.h + 6}px`;
  // 触发点在右上角时贴右边缘，避免弹层出屏
  if (node.x > 1000) {
    panel.style.left = '';
    panel.style.right = `${1440 - (node.x + node.w)}px`;
  }

  for (const item of spec.items) {
    const row = document.createElement(item.go ? 'button' : 'span');
    row.className = 'fx-menu__item';
    row.textContent = item.t;
    if (item.go) {
      row.type = 'button';
      row.setAttribute('role', 'menuitem');
      row.dataset.go = item.go;
    } else {
      row.setAttribute('role', 'menuitem');
      row.setAttribute('aria-disabled', 'true');
      row.dataset.off = '1';
    }
    panel.append(row);
  }
  stage.append(panel);
}


/**
 * 给「文字比按钮小」的位置铺透明点击区。渲染器在文字层之后调用。
 */
export function mountHitAreas(stage, screenName, nodes) {
  const list = HIT_AREA[screenName];
  if (!list) return;
  const text = stage.querySelector('.screen__text');
  if (!text) return;
  for (const h of list) {
    const n = nodes.find((x) => x.id === h.id);
    if (!n) continue;
    const size = h.size ?? 44;
    const el = document.createElement('div');
    el.className = 'fx-hit';
    // 不要用 data-node：同一个 id 会同时出现在文字节点与这层透明点击区上，
    // 按 id 定位的工具（fx 门禁 / 截图脚本）会遇到「匹配到两个元素」。
    el.dataset.hitFor = h.id;
    el.dataset.go = ACTIONS[screenName][h.id];
    el.dataset.name = NAMES[screenName]?.[h.id] ?? '';
    el.setAttribute('role', 'button');
    el.setAttribute('tabindex', '0');
    el.setAttribute('aria-label', NAMES[screenName]?.[h.id] ?? '');
    const w = Math.max(size, n.w);
    const box = Math.max(size, n.h);
    el.style.cssText = [
      `left:${n.x - (w - n.w) / 2}px`,
      `top:${n.y - (box - n.h) / 2}px`,
      `width:${w}px`,
      `height:${box}px`,
      'cursor:pointer',
    ].join(';');
    text.appendChild(el);
  }
}
