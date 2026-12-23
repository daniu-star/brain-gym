// 健脑房 v39 —— 移动端「我的」个人中心与画像管理（#/me）

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { editorialShell, h } from './shell.js';
import { openAuthModal, refreshAuthState } from './auth-modal.js';

export default function meView() {
  let disposed = false;
  const host = h('div', { class: 'me-wrap' }, h('div', { class: 'pl-loading' }, '正在加载个人档案…'));

  let authState = null;
  let profileRes = null;
  let planRes = null;
  let pwaMsg = '';

  const render = () => {
    const p = profileRes?.profile || {};
    const hasPlan = Boolean(planRes?.has_plan);
    const plan = planRes?.plan;
    const stats = planRes?.stats || {};

    const accountCard = h(
      'section',
      { class: 'me-card me-card--account' },
      h('div', { class: 'me-account__main' },
        h('span', { class: 'rx-kicker' }, authState?.authenticated ? '已登录账号' : '游客体验态'),
        h('h1', { class: 'me-title' }, authState?.authenticated ? (authState.nickname || authState.username) : '健脑房访客'),
        h('p', { class: 'me-sub' }, authState?.authenticated
          ? `账号 @${authState.username} · 云端跨设备同步中`
          : '登录后可跨设备同步长期方案与排行榜，不丢打卡记录。'),
      ),
      h('button', {
        type: 'button',
        class: 'rs-btn rs-btn--primary',
        onClick: () => {
          playKeyClick();
          openAuthModal(authState?.authenticated ? 'account' : 'login');
        },
      }, authState?.authenticated ? '管理账号' : '登录 / 注册'),
    );

    const elderOn = Boolean(p.elder_ui) || document.documentElement.dataset.elder === '1';
    const profileCard = h(
      'section',
      { class: 'me-card' },
      h('div', { class: 'me-card__head' },
        h('div', {},
          h('span', { class: 'rx-kicker' }, '个人特征画像'),
          h('h2', { class: 'me-h2' }, p.configured ? `${p.age_label || ''} · ${p.role_label || ''}` : '尚未建立个人特征档案'),
        ),
        h('a', { class: 'rs-btn rs-btn--ghost', href: '#/onboarding' }, p.configured ? '修改特征 / 重建方案' : '45 秒建档定制 →'),
      ),
      p.configured
        ? h('div', { class: 'me-tags' },
          h('span', { class: 'pl-tag' }, `年龄：${p.age_label || '—'}`),
          h('span', { class: 'pl-tag' }, `性别：${p.gender_label || '不便透露'}`),
          h('span', { class: 'pl-tag' }, `目标：${p.goal_label || '—'}`),
          h('span', { class: 'pl-tag' }, `节奏：每日 ${p.daily_minutes} 分 · 每周 ${p.weekly_days} 天`),
        )
        : h('p', { class: 'me-sub' }, '设定年龄段、性别作息与健脑目标后，系统为你匹配同龄常模、可实操健脑动作与 14/28/56 天周期方案。'),
      h('label', { class: 'me-elder-row' },
        h('input', {
          type: 'checkbox',
          checked: elderOn ? 'checked' : undefined,
          onChange: async (e) => {
            const on = Boolean(e.target.checked);
            if (on) document.documentElement.dataset.elder = '1';
            else delete document.documentElement.dataset.elder;
            try { localStorage.setItem('resnap.elder', on ? '1' : '0'); } catch { /* ignore */ }
            if (p.configured) {
              api.putProfile({
                age_group: p.age_group,
                gender: p.gender,
                role_scene: p.role_scene,
                primary_goal: p.primary_goal,
                daily_minutes: p.daily_minutes,
                weekly_days: p.weekly_days,
                pain_points: p.pain_points || [],
                elder_ui: on,
                cycle_care: Boolean(p.cycle_care),
              }).catch(() => {});
            }
          },
        }),
        h('span', {}, '适老化舒适大字模式（放大全局字号与按钮间距，长时间护眼）'),
      ),
    );

    const planCard = h(
      'section',
      { class: 'me-card' },
      h('div', { class: 'me-card__head' },
        h('div', {},
          h('span', { class: 'rx-kicker' }, '当前长期方案'),
          h('h2', { class: 'me-h2' }, hasPlan ? plan.title : '还没有激活的周期方案'),
        ),
        h('a', { class: 'rs-btn rs-btn--primary', href: hasPlan ? '#/plan' : '#/onboarding' }, hasPlan ? '进入方案 →' : '立即定制 →'),
      ),
      hasPlan
        ? h('p', { class: 'me-sub' }, `进度：第 ${planRes.today_index}/${plan.duration_days} 天 · 已完成 ${stats.completed_days || 0} 天（${stats.completion_pct || 0}%）· 实操打卡 ${stats.habits_done || 0} 次`)
        : h('p', { class: 'me-sub' }, '像 Keep 一样制定 14 / 28 / 56 天进阶课表，跟踪真实提升是否跑赢预期区间。'),
    );

    const pwaInstallBtn = h('button', {
      type: 'button',
      class: 'rs-btn rs-btn--ghost me-pwa-btn',
      onClick: async () => {
        playKeyClick();
        const promptEvt = window.__pwaPrompt;
        if (promptEvt) {
          promptEvt.prompt();
          await promptEvt.userChoice.catch(() => {});
          window.__pwaPrompt = null;
          pwaMsg = '已发起添加到桌面，请按系统弹窗确认。';
        } else {
          pwaMsg = '手机浏览器请点底栏/右上角「分享 / 菜单」→ 选择「添加到主屏幕」，即可全屏如原生 App 启动。';
        }
        render();
      },
    }, '安装到手机桌面（PWA）');

    const linksCard = h(
      'section',
      { class: 'me-card' },
      h('span', { class: 'rx-kicker' }, '数据、洞察与工具'),
      h('div', { class: 'me-links' },
        ...[
          ['#/trend', '30 天趋势与六维雷达', '黄金认知窗口 · N-of-1 生活对照'],
          ['#/strategy', '今日策略复盘', '皮层热图 · 对症行动 · 今日食单'],
          ['#/report', '周期报告', '周报与月度复盘汇总'],
          ['#/ai', '事实核验室与 BYOK', 'AI 教练规则说明与自有 Key 配置'],
          ['#/settings', '账号安全与数据管理', '历史剔除 · 恢复码 · 全量导出与注销'],
          ['#/consent', '使用指南', '了解健脑房训练机制与科学红线'],
        ].map(([href, title, sub]) => h('a', { class: 'me-link-row', href },
          h('div', {}, h('strong', {}, title), h('span', {}, sub)),
          h('span', { class: 'me-link-arrow' }, '→'),
        )),
      ),
      h('div', { class: 'me-pwa-row' }, pwaInstallBtn),
      pwaMsg ? h('p', { class: 'me-pwa-msg' }, pwaMsg) : null,
    );

    host.replaceChildren(accountCard, profileCard, planCard, linksCard);
  };

  Promise.all([
    refreshAuthState().catch(() => null),
    api.profile().catch(() => null),
    api.currentPlan().catch(() => null),
  ]).then(([st, pr, pl]) => {
    if (disposed) return;
    authState = st;
    profileRes = pr;
    planRes = pl;
    render();
  });

  const shell = editorialShell('/me', [host]);
  shell.__cleanup = () => { disposed = true; shell.__abort?.abort(); };
  return shell;
}
