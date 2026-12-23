// 健脑房 v27 —— 极简雕塑训练场（1 焦点房去卡中卡 + 6 栅格无孤儿 5 雕塑房 + 悬停显脑区）

import { editorialShell, h } from './shell.js';
import { playKeyClick } from '../fx/audio.js';
import { api } from '../api.js';
import { gameMiniSvg, dimGlyphSvg } from './visuals.js';

const GAMES = [
  {
    id: 'nback',
    moods: ['all', 'work'],
    role: '工作记忆',
    brain: '背外侧前额叶 · 工作记忆',
    time: '1–2 分',
    title: '记图形',
    desc: '短时记忆刷新，切窗不易忘。',
    href: '#/train/nback',
  },
  {
    id: 'flanker',
    moods: ['all', 'sleepy', 'work'],
    role: '抗干扰',
    brain: '前扣带回 ACC · 抗干扰',
    time: '40 秒',
    title: '看箭头',
    desc: '滤除四周干扰，锁定中心方向。',
    href: '#/train/flanker',
  },
  {
    id: 'switch',
    moods: ['all', 'meeting', 'work'],
    role: '规则切换',
    brain: '前额—顶叶网络 · 任务切换',
    time: '50 秒',
    title: '切规则',
    desc: '清掉上件事余韵，顺滑换挡。',
    href: '#/train/switch',
  },
  {
    id: 'breath',
    moods: ['all', 'meeting'],
    role: '自主放松',
    brain: '迷走神经 · 脑岛自主放松',
    time: '45 秒',
    title: '深呼吸',
    desc: '吸 4 秒、呼 6 秒，松下紧绷。',
    href: '#/train/breath',
  },
  {
    id: 'stroop',
    moods: ['all', 'sleepy'],
    role: '冲动抑制',
    brain: '前额叶 · 冲动抑制',
    time: '40 秒',
    title: '认颜色',
    desc: '别念字、选墨色，午后提神。',
    href: '#/train/stroop',
  },
  {
    id: 'trail',
    moods: ['all', 'sleepy', 'meeting'],
    role: '空间扫描',
    brain: '顶叶—视觉皮层 · 视空间扫描',
    time: '45 秒',
    title: '连连看',
    desc: '交替连线，散一散盯屏的累。',
    href: '#/train/trail',
  },
];

const FILTERS = [
  ['all', '全部'],
  ['meeting', '刚散会'],
  ['sleepy', '犯困中'],
  ['work', '开工前'],
];

function defaultSpotlightId() {
  const hr = new Date().getHours();
  if (hr >= 13 && hr < 17) return 'stroop';
  if (hr >= 18 || hr < 6) return 'breath';
  return 'nback';
}

export default function trainView() {
  let mood = 'all';
  let pkGame = 'flanker';
  const stage = h('div', { class: 'tr-stage' });

  const pkMsg = h('span', { class: 'pk-lobby-banner__msg' }, '');
  const pkGameBtns = [
    ['flanker', '看箭头'],
    ['switch', '切规则'],
    ['stroop', '认颜色'],
  ].map(([gid, label]) => h(
    'button',
    {
      type: 'button',
      class: `pk-pill${gid === pkGame ? ' is-on' : ''}`,
      'aria-pressed': gid === pkGame ? 'true' : 'false',
      onClick: (e) => {
        playKeyClick();
        pkGame = gid;
        pkGameBtns.forEach((b) => {
          b.classList.remove('is-on');
          b.setAttribute('aria-pressed', 'false');
        });
        e.currentTarget.classList.add('is-on');
        e.currentTarget.setAttribute('aria-pressed', 'true');
      },
    },
    label,
  ));

  const createBtn = h(
    'button',
    {
      type: 'button',
      class: 'rs-btn rs-btn--primary pk-lobby-create',
      onClick: async () => {
        playKeyClick();
        pkMsg.textContent = '';
        createBtn.disabled = true;
        createBtn.textContent = '创建房间中…';
        try {
          const res = await api.createPkRoom({ game_id: pkGame, total_trials: 12 });
          location.hash = `#/pk/${res.code}`;
        } catch {
          pkMsg.textContent = '创建失败，请稍后重试。';
          createBtn.disabled = false;
          createBtn.textContent = '创建擂台二维码 →';
        }
      },
    },
    '创建擂台二维码 →',
  );

  const codeInput = h('input', {
    type: 'text',
    class: 'pk-room-input',
    maxlength: '6',
    placeholder: '6 位房间码',
    'aria-label': '输入 6 位 1v1 房间码',
    autocomplete: 'off',
  });
  const joinForm = h(
    'form',
    {
      class: 'pk-room-join',
      onSubmit: (e) => {
        e.preventDefault();
        const code = String(codeInput.value || '').trim().toUpperCase().replace(/[^A-Z0-9]/g, '');
        if (code.length < 4) {
          pkMsg.textContent = '请输入 6 位房间码';
          codeInput.focus();
          return;
        }
        playKeyClick();
        location.hash = `#/pk/${code}`;
      },
    },
    codeInput,
    h('button', { type: 'submit', class: 'rs-btn rs-btn--ghost pk-join-btn' }, '加入'),
  );

  const pkBanner = h(
    'section',
    { class: 'pk-lobby-banner', 'data-reveal': 'up', 'aria-label': '1v1 实时分屏擂台' },
    h(
      'div',
      { class: 'pk-lobby-banner__copy' },
      h('div', { class: 'pk-lobby-banner__kicker' }, '实时分屏 · 扫码对决 / AI 修仙擂台'),
      h('h2', { class: 'pk-lobby-banner__title' }, '1v1 实时分屏擂台'),
      h('p', { class: 'pk-lobby-banner__desc' }, '一键生成二维码邀好友同题竞速，或随时迎战炼气、筑基、金丹三阶 AI，分屏互看实时进度与得分。'),
      h('div', { class: 'pk-lobby-banner__games', role: 'group', 'aria-label': '选择对决玩法' }, ...pkGameBtns),
    ),
    h(
      'div',
      { class: 'pk-lobby-banner__acts' },
      createBtn,
      joinForm,
      pkMsg,
    ),
    h(
      'div',
      { class: 'pk-ai-bar', role: 'group', 'aria-label': 'AI 挑战难度选择' },
      h('span', { class: 'pk-ai-bar__label' }, '无人扫码？直接单挑 AI：'),
      h(
        'div',
        { class: 'pk-ai-bar__tiers' },
        ...[
          ['lianqi', '炼气', '热身·约55分'],
          ['zhuji', '筑基', '均衡·约75分'],
          ['jindan', '金丹', '极速·约92分'],
        ].map(([tid, label, sub]) => h(
          'button',
          {
            type: 'button',
            class: `pk-ai-tier is-${tid}`,
            onClick: () => {
              playKeyClick();
              location.hash = `#/pk/ai?game=${encodeURIComponent(pkGame)}&tier=${tid}`;
            },
          },
          h('strong', {}, `${label} AI`),
          h('span', {}, sub),
        )),
      ),
    ),
  );

  const renderStage = () => {
    stage.innerHTML = '';
    const pool = GAMES.filter((g) => g.moods.includes(mood));
    const pickId = mood === 'all' ? defaultSpotlightId() : pool[0]?.id;
    const hero = pool.find((g) => g.id === pickId) || pool[0] || GAMES[0];
    const rest = pool.filter((g) => g.id !== hero.id);

    const spotlight = h(
      'section',
      {
        class: 'tr-spot',
        'data-fx': 'tilt',
        'data-fx-spot': '1',
        'data-reveal': 'up',
      },
      h(
        'div',
        { class: 'tr-spot__left' },
        h('div', { class: 'tr-spot__kicker' }, `此刻最宜 · ${hero.brain}`),
        h('h2', { class: 'tr-spot__title' }, hero.title),
        h('p', { class: 'tr-spot__desc' }, hero.desc),
        h(
          'div',
          { class: 'tr-spot__acts' },
          h(
            'a',
            {
              class: 'rs-btn rs-btn--primary',
              href: hero.href,
              'data-fx': 'magnet',
              'data-fx-label': hero.title,
              'data-fx-sub': `${hero.brain} · 约 ${hero.time}`,
            },
            h('span', { class: 'rs-btn__label' }, '开始一局 →'),
          ),
        ),
      ),
      h(
        'a',
        {
          class: 'tr-spot__visual',
          href: hero.href,
          'data-fx-label': `${hero.title} · ${hero.role}`,
          'data-fx-sub': `${hero.brain} · 约 ${hero.time}`,
          'aria-label': `开始${hero.title}（${hero.brain}）`,
        },
        gameMiniSvg(hero.id),
      ),
    );

    // 6 栅格无孤儿雕塑房（5 项时上 2 大 + 下 3 均，彻底消灭右下角空洞）
    const directory = h(
      'section',
      {
        class: `tr-dir tr-dir--n${rest.length}`,
        'data-fx-spot-group': '1',
        'data-reveal-group': '1',
      },
      ...rest.map((g, i) => h(
        'a',
        {
          class: 'tr-room',
          href: g.href,
          'data-fx': 'tilt',
          'data-tilt-scale': 'subtle',
          'data-fx-spot': '1',
          'data-reveal': 'up',
          'data-reveal-delay': String(i * 44),
          'data-fx-label': g.title,
          'data-fx-sub': `${g.brain} · ${g.desc}`,
          'aria-label': `${g.title}，${g.brain}，${g.time}`,
        },
        h(
          'div',
          { class: 'tr-room__top' },
          dimGlyphSvg(g.id, 40),
          h('span', { class: 'tr-room__time' }, g.time),
        ),
        h(
          'div',
          { class: 'tr-room__body' },
          h('span', { class: 'tr-room__brain' }, g.brain),
          h(
            'div',
            { class: 'tr-room__foot' },
            h('strong', { class: 'tr-room__title' }, g.title),
            h('span', { class: 'tr-room__arrow', 'aria-hidden': 'true' }, '→'),
          ),
          h('p', { class: 'tr-room__desc' }, g.desc),
        ),
      )),
    );

    stage.append(spotlight, directory);
  };

  const filterBar = h(
    'div',
    { class: 'tr-filters', role: 'tablist', 'aria-label': '按场景筛选训练' },
    ...FILTERS.map(([code, label]) => h(
      'button',
      {
        type: 'button',
        role: 'tab',
        'aria-selected': code === mood ? 'true' : 'false',
        class: `tr-filter${code === mood ? ' is-on' : ''}`,
        'data-fx': 'magnet-soft',
        onClick: (e) => {
          playKeyClick();
          mood = code;
          filterBar.querySelectorAll('.tr-filter').forEach((b) => {
            b.classList.remove('is-on');
            b.setAttribute('aria-selected', 'false');
          });
          e.currentTarget.classList.add('is-on');
          e.currentTarget.setAttribute('aria-selected', 'true');
          renderStage();
        },
      },
      label,
    )),
  );

  const head = h(
    'header',
    { class: 'tr-head', 'data-reveal': 'down' },
    h('h1', { class: 'tr-h1' }, '挑一局，换换脑子'),
    filterBar,
  );

  renderStage();
  return editorialShell('/train', [head, pkBanner, stage]);
}
