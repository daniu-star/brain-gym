// 回神 Resnap —— 落地页（01-landing · 「无界晨光」人话叙事 + 30 秒即时尝鲜微测 + 曲线水晶球联动）

import { selectors } from '../store.js';
import { editorialShell, h, buildWaveSvg } from './shell.js';
import { playKeyClick } from '../fx/audio.js';

function statusWord(v) {
  if (v >= 75) return '清明';
  if (v >= 64) return '渐清';
  if (v >= 50) return '平缓';
  return '微涩';
}

/** 落地页内嵌 30 秒免跳转尝鲜微测（6 题箭头定焦），打通 60 秒 Aha 转化 */
function buildMiniTryWidget() {
  const TRIALS = [
    { arrows: '→ → ← → →', ans: -1 },
    { arrows: '← ← → ← ←', ans: 1 },
    { arrows: '← ← ← ← ←', ans: -1 },
    { arrows: '→ → → → →', ans: 1 },
    { arrows: '← → ← → ←', ans: -1 },
    { arrows: '→ ← → ← →', ans: 1 },
  ];
  let idx = -1;
  let hits = 0;
  let t0 = 0;
  const rts = [];

  const wrap = h('section', { class: 'rs-mini-try', 'data-reveal': '1', 'data-reveal-delay': '120' });
  const render = () => {
    wrap.innerHTML = '';
    if (idx < 0) {
      wrap.append(
        h(
          'div',
          {},
          h('div', { class: 'rs-bento__eyebrow', style: 'color:var(--accent-teal);margin-bottom:6px;' }, '30 秒先试手感'),
          h('div', { style: 'font-family:var(--serif);font-size:20px;font-weight:600;color:var(--ink-1);' }, '没空测 4 分钟？先点 6 下箭头试试脑子灵不灵'),
        ),
        h(
          'button',
          {
            type: 'button',
            class: 'rs-text-link',
            onClick: () => { playKeyClick(); idx = 0; hits = 0; rts.length = 0; t0 = performance.now(); render(); },
          },
          '6 题试玩 →',
        ),
      );
      return;
    }
    if (idx >= TRIALS.length) {
      const avg = rts.length ? Math.round(rts.reduce((a, b) => a + b, 0) / rts.length) : 0;
      wrap.append(
        h(
          'div',
          {},
          h('div', { class: 'rs-bento__eyebrow', style: 'color:var(--accent-amber);margin-bottom:6px;' }, '试玩完成'),
          h('div', { style: 'font-family:var(--serif);font-size:20px;font-weight:600;color:var(--ink-1);' }, `平均反应 ${avg} ms · 对了 ${hits}/${TRIALS.length}，要不要顺手测一下今天状态？`),
        ),
        h(
          'div',
          { class: 'rs-actions' },
          h('a', { class: 'rs-btn rs-btn--primary', href: '#/assess', 'data-fx': 'magnet' }, h('span', { class: 'rs-btn__label' }, '去测 4 分钟 →')),
          h('button', { type: 'button', class: 'rs-text-link', onClick: () => { idx = -1; render(); } }, '再来一局'),
        ),
      );
      return;
    }

    const pick = (dir) => {
      playKeyClick();
      rts.push(performance.now() - t0);
      if (dir === TRIALS[idx].ans) hits += 1;
      idx += 1;
      t0 = performance.now();
      render();
    };

    wrap.append(
      h(
        'div',
        {},
        h('div', { class: 'rs-bento__eyebrow', style: 'margin-bottom:6px;' }, `只看正中间那个箭头 · ${idx + 1} / ${TRIALS.length}`),
        h('div', { class: 'rs-mini-try__arrows' }, TRIALS[idx].arrows),
      ),
      h(
        'div',
        { class: 'rs-actions' },
        h('button', { type: 'button', class: 'rs-text-link', onClick: () => pick(-1) }, '← 朝左'),
        h('button', { type: 'button', class: 'rs-text-link', onClick: () => pick(1) }, '朝右 →'),
      ),
    );
  };
  render();
  return wrap;
}

export default function landingView() {
  const idx = selectors.index();
  const hasReal = idx !== null && idx !== undefined;
  const week = selectors.week() || [];
  const defaultNum = hasReal ? String(idx) : '68';
  const defaultStatus = hasReal ? (selectors.status() || '已测') : '渐清';
  const defaultCap = hasReal ? '今天的状态 · 0–100' : '';

  const orbNumEl = h('span', { class: 'rs-orb-num' }, defaultNum);
  const orbStatusEl = h('span', { class: 'rs-orb-status' }, defaultStatus);
  const orbCapEl = h('span', { class: 'rs-orb-cap', style: 'margin-top:24px;' }, defaultCap);
  const orbSphereEl = h('div', { class: 'rs-orb-free__sphere' }, orbNumEl, orbStatusEl);

  const heroLeft = h(
    'div',
    { 'data-reveal': '1' },
    h('div', { class: 'rs-story-num', style: 'color:var(--accent-teal);margin-bottom:18px;' }, '每天四分钟 · 给大脑留点白'),
    h(
      'h1',
      { class: 'rs-h1' },
      '脑子发沉？',
      h('br'),
      h('span', { class: 'rs-h1__accent', style: 'white-space:nowrap;' }, '四分钟，醒一醒。'),
    ),
    h(
      'p',
      { class: 'rs-lead' },
      '看屏幕久了，思绪容易散。',
      h('br'),
      '测一测此刻状态，只留给自己看。',
    ),
    h(
      'div',
      { class: 'rs-actions' },
      h(
        'a',
        {
          class: 'rs-btn rs-btn--primary',
          href: '#/assess',
          'data-fx': 'magnet',
        },
        h('span', { class: 'rs-btn__label' }, '测一测（4 分钟）'),
      ),
      h(
        'a',
        {
          class: 'rs-text-link',
          href: '#/train',
          'data-fx': 'hover',
        },
        '先玩一局 →',
      ),
    ),
  );

  const heroRight = h(
    'aside',
    {
      class: 'rs-orb-free',
      'data-fx': 'tilt',
      'data-reveal': '1',
      'data-reveal-delay': '100',
    },
    h('div', { class: 'rs-orb-free__orbit-outer', 'aria-hidden': 'true' }),
    h('div', { class: 'rs-orb-free__orbit-inner', 'aria-hidden': 'true' }),
    orbSphereEl,
    orbCapEl,
  );

  const waveEl = buildWaveSvg(hasReal ? week : [56, 59, 58, 62, 64, 66, 68], {
    isPreview: !hasReal,
    onScrub: (pt) => {
      orbNumEl.textContent = String(Math.round(pt.v));
      orbStatusEl.textContent = statusWord(pt.v);
      orbCapEl.textContent = `${pt.label}${hasReal ? '记录' : '预览'} · 0–100 清醒指数`;
      orbSphereEl.classList.add('is-scrubbing');
    },
    onLeave: () => {
      orbNumEl.textContent = defaultNum;
      orbStatusEl.textContent = defaultStatus;
      orbCapEl.textContent = defaultCap;
      orbSphereEl.classList.remove('is-scrubbing');
    },
  });

  const contourBand = h(
    'section',
    { class: 'rs-contour-band', 'data-reveal': '1', 'data-reveal-delay': '140' },
    h('div', { class: 'rs-bento__eyebrow', style: 'margin-bottom:8px;' }, '近 7 天状态起伏 · 滑一下曲线试试'),
    waveEl,
    h(
      'div',
      { class: 'rs-contour-meta' },
      h('span', {}, '记不漏 · 稳得住 · 转得快'),
      h('span', { style: 'color:var(--ink-3);' }, '每天两分半 · 轻松追踪专注状态'),
    ),
  );

  const stories = [
    {
      num: '01 · 轻测',
      title: ['4 分钟，', '给大脑量一次体温'],
      desc: '没倒计时催命，也没弹窗打扰。安静点几轮图形，看看今天是适合死磕难题，还是先清杂活。',
      img: './assets/media/glass-sunlight.webp',
      badge: '约 4 分钟 · 测完就有数',
      tip: '点击开始 4 分钟轻测',
      href: '#/assess',
      cta: '现在测一下 →',
      flip: false,
    },
    {
      num: '02 · 诚实读数',
      title: ['小波动很正常，', '不制造焦虑'],
      desc: '谁都有犯困的时候。正常起伏直接放过，只有连续好几天明显变化，才会认真提醒你。',
      img: './assets/media/forest-mist-dawn.webp',
      badge: '只和自己比 · 不内卷',
      tip: '查看近三十天变化曲线',
      href: '#/trend',
      cta: '看 30 天曲线 →',
      flip: true,
    },
    {
      num: '03 · 轻量小游戏',
      title: ['6 款摸鱼级小练习，', '三档难度随你选'],
      desc: '开完会发懵、下午犯困时，花 1 分钟切回专注。支持简单 / 普通 / 困难三档难度。',
      img: './assets/media/glass-bright-mist.webp',
      badge: '6 款游戏 · 简单 / 普通 / 困难',
      tip: '进入静室小游戏',
      href: '#/train',
      cta: '去玩一局 →',
      flip: false,
    },
  ];

  const gallery = h(
    'section',
    { class: 'rs-gallery-section' },
    ...stories.map((s) => h(
      'article',
      { class: `rs-editorial-row${s.flip ? ' rs-editorial-row--flip' : ''}` },
      h(
        'a',
        {
          class: 'rs-poster',
          href: s.href,
          'data-fx': 'tilt',
          'data-reveal': '1',
          'data-fx-label': s.tip,
        },
        h('img', { class: 'rs-poster__img', src: s.img, alt: s.title.join(''), loading: 'lazy', decoding: 'async' }),
        h('span', { class: 'rs-poster__badge' }, s.badge),
      ),
      h(
        'div',
        { 'data-reveal': '1', 'data-reveal-delay': '100' },
        h('div', { class: 'rs-story-num' }, s.num),
        h('h2', { class: 'rs-h2' }, s.title[0], h('br'), s.title[1]),
        h('p', { class: 'rs-body', style: 'margin-bottom:24px;' }, s.desc),
        h('a', { class: 'rs-text-link', href: s.href, 'data-fx': 'magnet' }, s.cta),
      ),
    )),
  );

  const manifesto = h(
    'section',
    {
      class: 'rs-manifesto',
      style: 'border-top:1px solid rgba(20,48,60,0.12);',
      'data-reveal': '1',
    },
    h('div', { class: 'rs-story-num', style: 'color:var(--accent-teal);' }, '免费 · 安静 · 不打扰'),
    h('h2', { class: 'rs-h2' }, '把清醒还给自己'),
    h(
      'p',
      { class: 'rs-lead' },
      '所有测量与练习永久免费，记录只留在你的本机与匿名存储里，随时可以一键带走或彻底清空。',
    ),
    h(
      'div',
      { class: 'rs-actions' },
      h(
        'a',
        { class: 'rs-btn rs-btn--primary', href: '#/assess', 'data-fx': 'magnet' },
        h('span', { class: 'rs-btn__label' }, '现在测一次 →'),
      ),
      h('a', { class: 'rs-text-link', href: '#/evidence' }, '查阅科学依据 →'),
    ),
  );

  return editorialShell(
    '/',
    [
      h('section', { class: 'rs-cinema-hero' }, heroLeft, heroRight),
      buildMiniTryWidget(),
      contourBand,
      gallery,
      manifesto,
    ],
    {
      video: './assets/media/fog-loop.mp4',
      poster: './assets/media/fog-poster.webp',
      photo: './assets/media/glass-sunlight.webp',
    },
  );
}
