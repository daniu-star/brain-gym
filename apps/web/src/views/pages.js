// 健脑房 v26 —— 四个语义化文档页：/consent、/settings、/report、/share/:slug
// 升级：统一品牌与红线口径 + 跨设备匿名恢复码导入导出 + 完整删号清理反馈

import { api, anonKey, setAnonKey, resetGuestAnonKey, localIsoDate } from '../api.js';
import { getByok, setByok } from './ai.js';
import { openAuthModal, performLogout, refreshAuthState } from './auth-modal.js';
import { editorialShell, formatLocalStamp, h } from './shell.js';

const DIM_CN = {
  wm: '工作记忆 · 记图形',
  ac: '注意控制 · 看箭头',
  spd: '加工速度 · 认颜色',
  flex: '规则切换 · 切规则',
  mem: '情景记忆',
};
const COV_CN = {
  sleep: '睡眠（小时）',
  coffee: '咖啡（杯）',
  train: '运动（次）',
  overtime: '加班（小时）',
};

function docShell(active, title, subtitle, ...body) {
  const route = active.replace(/^#/, '');
  return editorialShell(route, [
    h('div', { style: 'padding-top:20px;max-width:860px;margin:0 auto;' },
      h('h1', { class: 'rs-h2' }, title),
      subtitle ? h('p', { class: 'rs-muted', style: 'margin-bottom:24px;' }, subtitle) : null,
      ...body,
    ),
  ]);
}

// ---------------------------------------------------------------- /consent
export function consentView() {
  const statusEl = h('p', { class: 'rp-note', role: 'status' }, '');
  const onAgree = async () => {
    try { localStorage.setItem('resnap.consent', '1'); } catch { /* ignore */ }
    try { await api.consent(); } catch { /* 离线也允许本地继续 */ }
    statusEl.textContent = '已记录知情同意，正在进入…';
    location.hash = '#/';
  };
  return docShell(
    '#/consent',
    '欢迎来到健脑房',
    '每天两分半，用轻量化分脑区训练看清此刻状态，保持工作与学习的专注手感。',
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '三步上手'),
      h(
        'ul',
        { class: 'rp-list' },
        h('li', {}, '每日三关连闯：依次完成记图形、看箭头、认颜色，快速生成当日综合段位与对症策略。'),
        h('li', {}, '六大脑区单练：支持简单、普通、困难三档难度，午后犯困或刚散会时随时挑一局换脑提神。'),
        h('li', {}, '账户与榜单：游客可在本地畅玩并随时复制恢复码；注册登录后可跨设备同步并解锁全站完整排行榜。'),
      ),
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '段位与排行榜'),
      h('p', { class: 'rs-body' }, '每局成绩按难度分层常模实时换算分位，困难档冲刺可解锁「宗师」段位；榜单支持自定义昵称与切换「仅真人」。'),
    ),
    h(
      'div',
      { class: 'rp-actions' },
      h('button', { class: 'rp-btn rp-btn--primary', type: 'button', onClick: onAgree }, '进入健脑房'),
      h('a', { class: 'rp-btn', href: '#/challenge' }, '开始三关挑战'),
    ),
    statusEl,
  );
}

// ---------------------------------------------------------------- /settings
export function settingsView() {
  const msg = h('p', { class: 'rp-note', role: 'status' }, '');

  // 0. 账号身份卡片（支持登录 / 注册 / 切换 / 退出）
  const authSummaryEl = h('p', { class: 'rs-muted' }, '正在检查账号状态…');
  const authActionsEl = h('div', { class: 'rp-actions' });
  const paintAuthCard = (st) => {
    if (st?.authenticated) {
      authSummaryEl.textContent = `已登录：${st.nickname || st.username}（@${st.username}${st.email ? ` · ${st.email}` : ''}）· 记录与其他用户完全隔离`;
      authActionsEl.replaceChildren(
        h('button', { class: 'rp-btn', type: 'button', onClick: () => openAuthModal('account') }, '账号详情'),
        h('button', { class: 'rp-btn rp-btn--danger', type: 'button', onClick: () => performLogout() }, '退出登录'),
      );
    } else {
      authSummaryEl.textContent = '当前为游客体验态（仅存本机浏览器）。登录后可跨设备同步并防止共用电脑串号。';
      authActionsEl.replaceChildren(
        h('button', { class: 'rp-btn rp-btn--primary', type: 'button', onClick: () => openAuthModal('login') }, '登录 / 切换账号'),
        h('button', { class: 'rp-btn', type: 'button', onClick: () => openAuthModal('register') }, '注册并保留当前记录'),
      );
    }
  };
  refreshAuthState().then(paintAuthCard);

  // 1. 近期训练历史记录管理（支持单局异常记录剔除）
  const historyListEl = h('div', { class: 'rs-history-list' }, h('p', { class: 'rs-muted' }, '正在加载历史记录…'));
  const loadHistory = async () => {
    try {
      const res = await api.history('all', 30);
      const items = res.items || [];
      if (!items.length) {
        historyListEl.replaceChildren(h('p', { class: 'rs-muted' }, '暂无训练记录，完成任意一局后会显示在这里。'));
        return;
      }
      const diffCn = { easy: '简单', normal: '普通', hard: '困难' };
      historyListEl.replaceChildren(...items.map((it) => h(
        'div',
        { class: 'rs-history-row' },
        h('div', { class: 'rs-history-row__main' },
          h('strong', {}, `${it.game_name} · ${it.score} 分`),
          h('span', { class: 'rs-history-row__meta' },
            `${diffCn[it.difficulty] || it.difficulty} · 超过 ${Math.round(it.percentile)}% · ${formatLocalStamp(it.created_at)}`),
        ),
        h('button', {
          type: 'button',
          class: 'rs-history-del',
          onClick: async () => {
            try {
              await api.deleteHistoryItem(it.id);
              msg.textContent = `已剔除「${it.game_name} ${it.score} 分」记录，基线与段位已自动更新。`;
              loadHistory();
            } catch (e) {
              msg.textContent = `剔除失败：${e.message}`;
            }
          },
        }, '剔除'),
      )));
    } catch {
      historyListEl.replaceChildren(h('p', { class: 'rs-muted' }, '暂未能拉取云端历史记录。'));
    }
  };
  loadHistory();

  // 2. 跨设备恢复码（游客备用）
  const curCode = anonKey();
  const importIn = h('input', { class: 'rp-input', placeholder: '粘贴旧设备的匿名恢复码（anon-...）' });
  const copyCode = async () => {
    try {
      await navigator.clipboard?.writeText(anonKey());
      msg.textContent = '恢复码已复制！在新设备「设置」页粘贴导入即可同步全部记录与榜单昵称。';
    } catch {
      msg.textContent = `你的恢复码：${anonKey()}`;
    }
  };
  const restoreCode = () => {
    const val = importIn.value.trim();
    if (!setAnonKey(val)) {
      msg.textContent = '恢复码格式无效（需 8–64 位字符）。';
      return;
    }
    msg.textContent = '已切换至新恢复码，正在刷新你的档案与榜单数据…';
    setTimeout(() => location.reload(), 600);
  };

  // 2. BYOK（只存本机；官方 DeepSeek 下线别名 deepseek-chat/reasoner 自动迁移至 deepseek-flash）
  const rawEp = localStorage.getItem('resnap.byok.endpoint') || 'https://api.deepseek.com/v1/chat/completions';
  const epIn = h('input', { id: 'rp-byok-ep', class: 'rp-input', 'aria-label': '模型接口地址', placeholder: 'https://api.deepseek.com/v1/chat/completions', value: rawEp });
  const rawSavedModel = (localStorage.getItem('resnap.byok.model') || '').trim();
  const isOfficialDs = /^https:\/\/api\.deepseek\.com(\/|$)/i.test(rawEp);
  const effectiveModel = (isOfficialDs && (rawSavedModel === 'deepseek-chat' || rawSavedModel === 'deepseek-reasoner'))
    ? 'deepseek-flash'
    : (rawSavedModel || 'deepseek-flash');
  const mdIn = h('input', { id: 'rp-byok-md', class: 'rp-input', 'aria-label': '模型名称', placeholder: '默认 deepseek-flash（DeepSeek V4.1 Flash）', value: effectiveModel });
  const kyIn = h('input', { id: 'rp-byok-key', class: 'rp-input', 'aria-label': 'API Key', type: 'password', placeholder: 'API Key（仅存本机，代理零日志）', value: getByok() });

  const saveByok = () => {
    const ep = epIn.value.trim();
    const md = mdIn.value.trim();
    const ky = kyIn.value.trim();
    if (ep) localStorage.setItem('resnap.byok.endpoint', ep); else localStorage.removeItem('resnap.byok.endpoint');
    if (md) localStorage.setItem('resnap.byok.model', md); else localStorage.removeItem('resnap.byok.model');
    setByok(ky);
    msg.textContent = 'BYOK 配置已保存在本机。';
  };

  // 3. 今日协变量记录（使用本地自然日，修复 UTC 跨午夜错位）
  const todayStr = localIsoDate();
  const covCode = h(
    'select',
    { class: 'rp-input', 'aria-label': '协变量类型' },
    h('option', { value: 'sleep' }, '昨晚睡眠（小时）'),
    h('option', { value: 'coffee' }, '今日咖啡（杯）'),
    h('option', { value: 'train' }, '今日运动（次）'),
    h('option', { value: 'overtime' }, '今日加班（小时）'),
  );
  const covVal = h('input', { class: 'rp-input', 'aria-label': '情境数值', type: 'number', step: '0.5', min: '0', max: '24', placeholder: '数值，如 7.5' });
  const saveCov = async () => {
    const val = Number(covVal.value);
    if (!Number.isFinite(val) || val < 0) { msg.textContent = '请输入有效数值。'; return; }
    try {
      await api.putCovariate({ day: todayStr, code: covCode.value, value: val });
      msg.textContent = `已记录今日 ${COV_CN[covCode.value] || covCode.value} = ${val}（用于策略对照，不改变游戏得分）。`;
    } catch (e) {
      msg.textContent = `记录失败：${e.message}`;
    }
  };

  // 4. 导出与彻底删除
  const doExport = async () => {
    try {
      const data = await api.exportAll();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = h('a', { href: url, download: `braingym-export-${todayStr}.json` });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      msg.textContent = '已导出全部数据（含游戏成绩、三关战报、策略历史与情境记录）。';
    } catch (e) {
      msg.textContent = `导出失败：${e.message}`;
    }
  };

  let clearArmed = false;
  const clearBtn = h('button', { class: 'rp-btn', type: 'button' }, '清空训练历史（保留账号）');
  clearBtn.addEventListener('click', async () => {
    if (!clearArmed) {
      clearArmed = true;
      clearBtn.textContent = '再次点击确认清空历史';
      return;
    }
    try {
      await api.clearHistory();
      sessionStorage.removeItem('resnap.last_war_report');
      msg.textContent = '已清空全部训练与策略历史，账号与登录态已保留。';
      clearArmed = false;
      clearBtn.textContent = '清空训练历史（保留账号）';
      loadHistory();
    } catch (e) {
      msg.textContent = `清空失败：${e.message}`;
    }
  });

  let armed = false;
  const delPwIn = h('input', { class: 'rp-input', type: 'password', placeholder: '注销已登录账号时请输入登录密码确认', style: 'max-width:260px;' });
  const delBtn = h('button', { class: 'rp-btn rp-btn--danger', type: 'button' }, '彻底注销账号');
  delBtn.addEventListener('click', async () => {
    if (!armed) {
      armed = true;
      delBtn.textContent = '再次点击确认注销';
      return;
    }
    try {
      const st = await refreshAuthState();
      if (st?.authenticated) {
        await api.deleteAccount({ password: delPwIn.value, confirm: 'DELETE' });
      } else {
        await api.removeMe();
      }
      resetGuestAnonKey();
      localStorage.removeItem('resnap.consent');
      localStorage.removeItem('resnap.chat.history');
      sessionStorage.removeItem('resnap.last_war_report');
      msg.textContent = '已彻底注销账号并清空本机与云端记录。';
      setTimeout(() => location.reload(), 600);
    } catch (e) {
      msg.textContent = e.code === 'password_confirm_failed' ? '密码不正确，请输入当前账号密码确认注销。' : `注销失败：${e.message}`;
      armed = false;
      delBtn.textContent = '彻底注销账号';
    }
  });

  return docShell(
    '#/settings',
    '设置与数据',
    `当前设备标识：${curCode.slice(0, 14)}…`,
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '账号与登录管理'),
      authSummaryEl,
      authActionsEl,
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '历史训练记录（近 30 局）'),
      h('p', { class: 'rp-muted' }, '若某局中途被打断，可直接剔除异常局，系统会自动重算你的近 7 日基线与段位。'),
      historyListEl,
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '游客恢复码（备用）'),
      h('p', { class: 'rp-muted' }, '未注册游客也可复制恢复码到新设备同步，建议直接注册账号更省心。'),
      h('div', { class: 'rp-form rp-form--row' },
        h('button', { class: 'rp-btn', type: 'button', onClick: copyCode }, '复制恢复码'),
        importIn,
        h('button', { class: 'rp-btn rp-btn--primary', type: 'button', onClick: restoreCode }, '导入恢复'),
      ),
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '自带大模型（BYOK）'),
      h('p', { class: 'rp-muted' }, '密钥保存在当前浏览器，支持一键连接 DeepSeek、Kimi、Qwen、OpenAI 等兼容接口。'),
      h('div', { class: 'rp-form' }, epIn, mdIn, kyIn, h('button', { class: 'rp-btn rp-btn--primary', type: 'button', onClick: saveByok }, '保存配置')),
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '今日情境记录'),
      h('p', { class: 'rp-muted' }, '记录睡眠、咖啡、运动与加班时长，帮助对比不同状态下的专注波动。'),
      h('div', { class: 'rp-form rp-form--row' }, covCode, covVal, h('button', { class: 'rp-btn', type: 'button', onClick: saveCov }, '保存记录')),
    ),
    h(
      'section',
      { class: 'rp-card' },
      h('h2', { class: 'rp-card__h2' }, '导出、清空与注销'),
      h(
        'div',
        { class: 'rp-actions' },
        h('button', { class: 'rp-btn', type: 'button', onClick: doExport }, '导出 JSON 数据'),
        clearBtn,
      ),
      h(
        'div',
        { class: 'rp-form rp-form--row', style: 'margin-top:12px;' },
        delPwIn,
        delBtn,
      ),
    ),
    msg,
  );
}

// ---------------------------------------------------------------- /report
export function reportView() {
  const body = h('div', { class: 'rp-card' }, h('p', { class: 'rp-muted' }, '正在加载报告数据…'));

  const load = async (k) => {
    body.replaceChildren(h('p', { class: 'rp-muted' }, '正在加载…'));
    try {
      const r = await api.report(k);
      const rows = Object.entries(r.dims || {}).map(([code, d]) => h(
        'tr',
        {},
        h('td', {}, DIM_CN[code] || code),
        h('td', {}, String(d.n ?? 0)),
        h('td', {}, d.first ?? '—'),
        h('td', {}, d.last ?? '—'),
        h('td', {}, d.delta === null || d.delta === undefined ? '—' : (d.delta > 0 ? `+${d.delta}` : String(d.delta))),
      ));
      body.replaceChildren(
        h('h2', { class: 'rp-card__h2' }, k === 'week' ? '近 7 天周报' : '近 30 天月报'),
        h(
          'div',
          { class: 'rp-kpis' },
          h('div', { class: 'rp-kpi' }, h('span', {}, '测量会话'), h('strong', {}, String(r.measured_sessions ?? 0))),
          h('div', { class: 'rp-kpi' }, h('span', {}, '有效天数'), h('strong', {}, String(r.valid_days ?? 0))),
          h('div', { class: 'rp-kpi' }, h('span', {}, '末次得分'), h('strong', {}, r.last_index ?? '—')),
          h('div', { class: 'rp-kpi' }, h('span', {}, '区间变化'), h('strong', {}, r.delta == null ? '—' : (r.delta > 0 ? `+${r.delta}` : String(r.delta)))),
        ),
        h(
          'table',
          { class: 'rp-table' },
          h('thead', {}, h('tr', {}, h('th', {}, '维度'), h('th', {}, '样本天'), h('th', {}, '首次'), h('th', {}, '末次'), h('th', {}, '差值'))),
          h('tbody', {}, ...rows),
        ),
        h('p', { class: 'rp-muted' }, '说明：相邻两次差值未超过日常波动门槛（4.4 分）视为平稳区间。'),
      );
    } catch (e) {
      body.replaceChildren(h('p', { class: 'rp-muted' }, `暂时无法拉取报告：${e.message}`));
    }
  };

  load('week');

  return docShell(
    '#/report',
    '周期脑力报告',
    '按「每日有效记录」汇总，支持直接打印为 A4 PDF。',
    h(
      'div',
      { class: 'rp-actions rp-no-print', style: 'margin-bottom:16px;' },
      h('button', { class: 'rp-btn', type: 'button', onClick: () => load('week') }, '7 天周报'),
      h('button', { class: 'rp-btn', type: 'button', onClick: () => load('month') }, '30 天月报'),
      h('button', { class: 'rp-btn rp-btn--primary', type: 'button', onClick: () => window.print() }, '打印 / 存为 A4 PDF'),
    ),
    body,
  );
}

// ---------------------------------------------------------------- /share/:slug
export function shareView({ params }) {
  const slug = params?.slug || '';
  const card = h('section', { class: 'rp-card rp-share' }, h('p', { class: 'rp-muted' }, '正在读取分享卡…'));
  if (!slug) {
    card.replaceChildren(h('p', {}, '链接缺少分享卡编号。'));
  } else {
    api.share(slug)
      .then((c) => {
        card.replaceChildren(
          h('div', { class: 'rp-share__eyebrow' }, '健脑房 · 状态签'),
          h('div', { class: 'rp-share__num' }, String(c.index), h('span', { class: 'rp-share__status' }, c.status)),
          h('p', { class: 'rp-muted' }, `记录日期：${c.date}`),
          h('div', { class: 'rp-actions' }, h('a', { class: 'rp-btn rp-btn--primary', href: '#/challenge' }, '我也来挑战一次')),
        );
      })
      .catch(() => {
        card.replaceChildren(h('p', {}, '这张分享卡不存在或已被原作者删除。'));
      });
  }
  return docShell('#/share', '状态分享卡', '日常脑力状态记录。', card);
}
