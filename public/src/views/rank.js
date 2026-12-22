// 健脑房 v27 —— 极简实时排行榜（折叠改昵称 + 纯棱镜徽章悬停 + 语义 table + 吸底位置）

import { api } from '../api.js';
import { openAuthModal } from './auth-modal.js';
import { editorialShell, h } from './shell.js';
import { playKeyClick } from '../fx/audio.js';
import { iconSvg, tierBadgeSvg } from './visuals.js';

const TABS = [
  ['all', '总榜', '六维综合脑力段位'],
  ['nback', '记图形', '背外侧前额叶 · 工作记忆'],
  ['flanker', '看箭头', '前扣带回 ACC · 抗干扰'],
  ['switch', '切规则', '前额—顶叶 · 任务切换'],
  ['breath', '深呼吸', '迷走神经 · 自主放松'],
  ['stroop', '认颜色', '前额叶 · 冲动抑制'],
  ['trail', '连连看', '顶叶—视觉皮层 · 空间扫描'],
];

export default function rankView() {
  let activeGame = 'all';
  let includeSeeds = true;
  let editingNick = false;
  let currentNick = '匿名玩家';

  const boardHost = h('div', { class: 'rk-host' }, h('p', { class: 'rs-muted', style: 'padding:32px 0;' }, '正在读取榜单…'));
  const myRankEl = h('strong', { class: 'rx-stamp__num' }, '—');
  const mySubEl = h('span', { class: 'rx-stamp__label' }, '未上榜');

  const nickInput = h('input', {
    class: 'rk-nick-in',
    type: 'text',
    'aria-label': '匿名昵称',
    placeholder: '2–16 字昵称',
    maxlength: '16',
  });
  const nickNote = h('span', { class: 'rk-nick-note', role: 'status' }, '');

  const nickPill = h(
    'button',
    {
      type: 'button',
      class: 'rk-nick-pill',
      'data-fx': 'magnet-soft',
      'data-fx-label': '修改昵称',
      'data-fx-sub': '点击自定义你的榜单代号',
      onClick: () => {
        playKeyClick();
        editingNick = true;
        nickPill.style.display = 'none';
        nickForm.style.display = 'inline-flex';
        nickInput.focus();
      },
    },
    `昵称：${currentNick}`,
  );

  const nickForm = h(
    'form',
    {
      class: 'rk-nick-form',
      style: 'display:none;',
      onSubmit: async (e) => {
        e.preventDefault();
        const val = nickInput.value.trim();
        if (val.length < 2) { nickNote.textContent = '至少 2 字'; return; }
        playKeyClick();
        try {
          await api.putNickname(val);
          currentNick = val;
          nickPill.textContent = `昵称：${currentNick}`;
          editingNick = false;
          nickForm.style.display = 'none';
          nickPill.style.display = 'inline-flex';
          nickNote.textContent = '';
          loadBoard(activeGame);
        } catch {
          nickNote.textContent = '保存失败';
        }
      },
    },
    nickInput,
    h('button', { type: 'submit', class: 'rk-nick-btn' }, '保存'),
    h('button', {
      type: 'button',
      class: 'rk-nick-cancel',
      onClick: () => {
        editingNick = false;
        nickForm.style.display = 'none';
        nickPill.style.display = 'inline-flex';
        nickNote.textContent = '';
      },
    }, '取消'),
    nickNote,
  );

  const loadBoard = async (game) => {
    activeGame = game;
    try {
      const data = await api.leaderboard(game, includeSeeds);
      const isAuthed = Boolean(data.authenticated);
      boardHost.classList.toggle('is-locked', !isAuthed);
      nickPill.style.display = isAuthed ? 'inline-flex' : 'none';
      if (!isAuthed) nickForm.style.display = 'none';
      if (data.nickname) {
        currentNick = data.nickname;
        if (!editingNick) nickInput.value = data.nickname;
        nickPill.textContent = `昵称：${currentNick}`;
      }
      if (!isAuthed) {
        myRankEl.replaceChildren(iconSvg('lock', 28, 'rs-ico rk-lock-ico'));
        mySubEl.textContent = '登录解锁排位';
      } else if (data.me) {
        myRankEl.textContent = `#${data.me.rank}`;
        mySubEl.textContent = `超 ${data.me.percentile}%`;
      } else {
        myRankEl.textContent = '—';
        mySubEl.textContent = '未上榜';
      }

      const items = Array.isArray(data.items) ? data.items : [];
      if (!items.length) {
        if (!isAuthed) {
          boardHost.replaceChildren(
            h(
              'div',
              { class: 'rp-card', style: 'text-align:center;padding:40px 24px;' },
              h('p', { class: 'rs-h3' }, '登录后查看完整真人排行榜'),
              h('button', { type: 'button', class: 'rs-btn rs-btn--primary', style: 'margin-top:16px;', onClick: () => openAuthModal('login') }, h('span', { class: 'rs-btn__label' }, '立即登录 →')),
            ),
          );
          return;
        }
        boardHost.classList.remove('is-locked');
        boardHost.replaceChildren(
          h(
            'div',
            { class: 'rp-card', style: 'text-align:center;padding:40px 24px;' },
            h('p', { class: 'rs-h3' }, '暂无真实上榜记录'),
            h('a', { class: 'rs-btn rs-btn--primary', href: '#/challenge', style: 'margin-top:16px;' }, h('span', { class: 'rs-btn__label' }, '开始三关挑战 →')),
          ),
        );
        return;
      }

      const visibleItems = isAuthed ? items : items.slice(0, 10);
      const table = h(
        'table',
        { class: 'rk-table' },
        h(
          'thead',
          {},
          h(
            'tr',
            {},
            h('th', { scope: 'col' }, '排名'),
            h('th', { scope: 'col' }, '玩家'),
            h('th', { scope: 'col', class: 'rk-col-num' }, '分数'),
            h('th', {
              scope: 'col',
              class: 'rk-col-num',
              'data-fx-label': '常模分位',
              'data-fx-sub': '按难度分层常模实时换算，困难档可冲宗师',
            }, '分位'),
          ),
        ),
        h(
          'tbody',
          {},
          ...visibleItems.map((r, idx) => {
            const blurCls = !isAuthed
              ? (idx >= 6 ? 'rk-row--blur-heavy' : idx >= 3 ? 'rk-row--blur-soft' : '')
              : '';
            const rowCls = [r.is_me ? 'is-me' : '', blurCls].filter(Boolean).join(' ') || undefined;
            return h(
            'tr',
            {
              class: rowCls,
              'aria-hidden': (!isAuthed && idx >= 3) ? 'true' : undefined,
              'data-reveal': idx < 8 ? 'up' : undefined,
              'data-reveal-delay': idx < 8 ? String(idx * 28) : undefined,
            },
            h(
              'td',
              {},
              h(
                'span',
                { class: `rk-pos${r.rank <= 3 ? ' is-top' : ''}` },
                r.rank <= 3 ? iconSvg('trophy', 15) : null,
                String(r.rank).padStart(2, '0'),
              ),
            ),
            h(
              'td',
              {},
              h(
                'span',
                { class: 'rk-name' },
                r.tier?.name
                  ? h(
                    'span',
                    {
                      class: 'rk-tier-ico',
                      'data-fx-label': `${r.tier.name}段位`,
                      'data-fx-sub': `综合 ${Math.round(r.score)} 分 · 超过 ${r.percentile}%`,
                      'aria-label': `${r.tier.name}段位`,
                    },
                    tierBadgeSvg(r.tier.name, 18),
                  )
                  : null,
                r.nickname,
                r.is_me ? h('em', { class: 'rk-me-tag' }, '你') : null,
                r.is_seed
                  ? h('span', {
                    class: 'rk-seed-dot',
                    'data-fx-label': '常模基线',
                    'data-fx-sub': '难度分层常模参考样本',
                    'aria-label': '常模基线',
                  })
                  : null,
              ),
            ),
            h('td', { class: 'rk-col-num' }, h('strong', { class: 'rk-score' }, String(Math.round(r.score)))),
            h('td', { class: 'rk-col-num' }, h('span', { class: 'rk-pct' }, `${r.percentile}%`)),
          );
          }),
        ),
      );

      const lockVeil = !isAuthed
        ? h(
          'div',
          { class: 'rk-mosaic-veil', role: 'region', 'aria-label': '登录解锁完整排行榜' },
          h(
            'div',
            { class: 'rk-unlock-card', 'data-fx': 'tilt', 'data-fx-spot': '1' },
            h('span', { class: 'rk-unlock-card__kicker' }, '完整榜单仅对登录用户开放'),
            h('h2', { class: 'rk-unlock-card__title' }, '登录后查看全站排名与段位'),
            h('p', { class: 'rk-unlock-card__desc' }, '同步你的六维历史成绩，与真实玩家同榜竞技，换设备不丢记录。'),
            h(
              'div',
              { class: 'rk-unlock-card__acts' },
              h(
                'button',
                {
                  type: 'button',
                  class: 'rs-btn rs-btn--primary',
                  'data-fx': 'magnet',
                  onClick: () => openAuthModal('login'),
                },
                h('span', { class: 'rs-btn__label' }, '立即登录 →'),
              ),
              h(
                'button',
                {
                  type: 'button',
                  class: 'rs-btn',
                  'data-fx': 'magnet-soft',
                  onClick: () => openAuthModal('register'),
                },
                h('span', { class: 'rs-btn__label' }, '免费注册'),
              ),
            ),
          ),
        )
        : null;

      const stickyMe = (isAuthed && data.me)
        ? h(
          'div',
          { class: 'rk-my-sticky', 'data-fx-spot': '1', 'aria-label': '我的当前排名' },
          h(
            'span',
            { class: 'rk-name' },
            h('strong', { class: 'rk-pos is-top' }, `#${data.me.rank}`),
            data.me.tier?.name ? tierBadgeSvg(data.me.tier.name, 18) : null,
            data.me.nickname,
          ),
          h(
            'span',
            { class: 'rk-name' },
            h('strong', { class: 'rk-score' }, String(Math.round(data.me.score))),
            h('span', { class: 'rk-pct' }, `${data.me.percentile}%`),
            h('a', { class: 'rx-tl-act', href: game === 'all' ? '#/challenge' : `#/train/${game}`, 'data-fx': 'magnet-soft' }, '冲榜 →'),
          ),
        )
        : null;

      boardHost.replaceChildren(table, lockVeil || '', stickyMe || '');
    } catch {
      boardHost.replaceChildren(h('p', { class: 'rs-muted' }, '榜单暂不可用。'));
    }
  };

  const head = h(
    'header',
    { class: 'rx-head' },
    h(
      'div',
      { 'data-reveal': 'left' },
      h('h1', { class: 'rx-title' }, '同频排行榜'),
      h('div', { class: 'rk-nick-bar' }, nickPill, nickForm),
    ),
    h(
      'div',
      {
        class: 'rx-stamp',
        'data-fx': 'tilt',
        'data-fx-spot': '1',
        'data-reveal': 'right',
        'data-fx-label': '我的位次',
        'data-fx-sub': '点击下方直接开局冲分',
      },
      mySubEl,
      myRankEl,
      h('a', { class: 'rx-link', href: '#/challenge', 'data-fx': 'magnet-soft' }, '去挑战 →'),
    ),
  );

  const tabsEl = h(
    'div',
    { class: 'rk-tabs', role: 'tablist', 'aria-label': '榜单维度切换', 'data-reveal-scroller': '1' },
    ...TABS.map(([code, label, sub]) => h(
      'button',
      {
        type: 'button',
        role: 'tab',
        'aria-selected': code === activeGame ? 'true' : 'false',
        class: `tr-filter${code === activeGame ? ' is-on' : ''}`,
        'data-fx-label': label,
        'data-fx-sub': sub,
        onClick: (e) => {
          playKeyClick();
          tabsEl.querySelectorAll('.tr-filter').forEach((b) => {
            b.classList.remove('is-on');
            b.setAttribute('aria-selected', 'false');
          });
          e.currentTarget.classList.add('is-on');
          e.currentTarget.setAttribute('aria-selected', 'true');
          loadBoard(code);
        },
      },
      label,
    )),
  );

  const seedToggle = h(
    'button',
    {
      type: 'button',
      class: 'rs-ctx-chip is-on',
      'aria-pressed': 'true',
      'data-fx-label': '常模基线开关',
      'data-fx-sub': '切换显示参考常模或仅看真实玩家',
      onClick: () => {
        playKeyClick();
        includeSeeds = !includeSeeds;
        seedToggle.classList.toggle('is-on', includeSeeds);
        seedToggle.setAttribute('aria-pressed', includeSeeds ? 'true' : 'false');
        seedToggle.textContent = includeSeeds ? '含基线' : '仅真人';
        loadBoard(activeGame);
      },
    },
    '含基线',
  );

  const seedLegend = h('span', { class: 'rk-seed-legend' }, h('span', { class: 'rk-seed-dot', 'aria-hidden': 'true' }), '空心圆点为常模基线');
  const bar = h('div', { class: 'rk-bar', 'data-reveal': 'up' }, tabsEl, h('div', { class: 'rk-bar__right' }, seedLegend, seedToggle));

  loadBoard('all');
  return editorialShell('/rank', [h('div', { class: 'rx-page' }, head, bar, boardHost)]);
}
