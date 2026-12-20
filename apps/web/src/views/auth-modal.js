// 健脑房 —— 账号认证弹窗、游客合并选择与顶部身份胶囊

import { api, resetGuestAnonKey } from '../api.js';

const ERR_CN = {
  invalid_credentials: '账号或密码不正确',
  too_many_login_attempts: '连续输错次数过多，请 15 分钟后再试',
  username_taken: '这个用户名已被占用，换一个试试',
  invalid_username: '用户名需为 3–24 位字母、数字、下划线或点号',
  invalid_email: '邮箱格式不正确',
  email_already_registered: '该邮箱已注册，请直接登录或找回密码',
  email_not_registered: '该邮箱尚未注册',
  otp_required_for_email: '请先获取并填写邮箱 6 位验证码',
  otp_cooldown_60s: '发送太频繁，请 60 秒后再试',
  otp_hourly_limit: '本小时验证码发送次数已达上限',
  invalid_otp_code: '验证码不正确，请检查后重试',
  otp_expired_or_missing: '验证码已过期或未发送，请重新获取',
  otp_too_many_attempts: '验证码错误次数过多，请重新获取',
  password_length_invalid: '密码长度需在 6–128 位之间',
  otp_requires_email: '验证码登录请输入绑定邮箱',
  smtp_not_configured: '暂未配置发信邮箱，请先用用户名 + 密码注册',
};

function friendlyErr(err) {
  const code = err?.code || err?.message || '';
  if (ERR_CN[code]) return ERR_CN[code];
  if (code.startsWith('smtp_send_failed') || code.startsWith('email_proxy_failed')) {
    return '验证码邮件发送失败，请稍后重试或改用用户名+密码';
  }
  return code || '操作失败，请稍后重试';
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
    else node.setAttribute(k, String(v));
  }
  for (const c of children.flat()) {
    if (c === undefined || c === null || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

let cachedAuth = {
  loaded: false,
  authenticated: false,
  account_type: 'guest',
  username: null,
  email: null,
  nickname: null,
  smtp_enabled: false,
  records: { game_count: 0, challenge_count: 0, session_count: 0, total: 0 },
};

let inflight = null;

export function getAuthState() {
  return cachedAuth;
}

export async function refreshAuthState(force = false) {
  if (cachedAuth.loaded && !force) return cachedAuth;
  if (inflight && !force) return inflight;
  inflight = (async () => {
    try {
      const data = await api.authMe();
      cachedAuth = { loaded: true, ...data };
      window.dispatchEvent(new CustomEvent('resnap:auth-changed', { detail: cachedAuth }));
    } catch {
      cachedAuth = { ...cachedAuth, loaded: true };
    } finally {
      inflight = null;
    }
    return cachedAuth;
  })();
  return inflight;
}

export async function performLogout({ clearByok = false } = {}) {
  try { await api.logout(); } catch { /* 离线也清本机 */ }
  resetGuestAnonKey();
  localStorage.removeItem('resnap.chat.history');
  sessionStorage.removeItem('resnap.last_war_report');
  if (clearByok) {
    localStorage.removeItem('resnap.byok.key');
    localStorage.removeItem('resnap.byok.endpoint');
    localStorage.removeItem('resnap.byok.model');
  }
  cachedAuth = {
    loaded: true,
    authenticated: false,
    account_type: 'guest',
    username: null,
    email: null,
    nickname: null,
    smtp_enabled: cachedAuth.smtp_enabled,
    records: { game_count: 0, challenge_count: 0, session_count: 0, total: 0 },
  };
  window.dispatchEvent(new CustomEvent('resnap:auth-changed', { detail: cachedAuth }));
  location.reload();
}

export function renderAccountCapsule() {
  const btn = el('button', {
    type: 'button',
    class: 'rs-auth-pill',
    'data-fx': 'magnet-soft',
    onClick: () => openAuthModal(cachedAuth.authenticated ? 'account' : 'login'),
  });

  const paint = (st) => {
    btn.classList.toggle('is-authed', Boolean(st.authenticated));
    if (st.authenticated) {
      const name = (st.nickname || st.username || '已登录').slice(0, 10);
      btn.setAttribute('aria-label', `当前账号：${name}`);
      btn.setAttribute('data-fx-label', name);
      btn.setAttribute('data-fx-sub', '账号与历史管理');
      btn.replaceChildren(
        el('span', { class: 'rs-auth-pill__dot', 'aria-hidden': 'true' }),
        el('span', { class: 'rs-auth-pill__name' }, name),
      );
    } else {
      btn.setAttribute('aria-label', '登录或注册账号');
      btn.setAttribute('data-fx-label', '登录');
      btn.setAttribute('data-fx-sub', '跨设备保存记录与榜单');
      btn.replaceChildren(el('span', { class: 'rs-auth-pill__name' }, '登录'));
    }
  };

  paint(cachedAuth);
  refreshAuthState().then(paint);
  const onChange = (e) => paint(e.detail || cachedAuth);
  window.addEventListener('resnap:auth-changed', onChange);
  return btn;
}

export function openAuthModal(initialTab = 'login') {
  document.querySelector('.rs-auth-overlay')?.remove();

  let tab = initialTab;
  let loginMode = 'password'; // 'password' | 'otp'
  let pendingMerge = null;
  let cooldownTimer = null;

  const overlay = el('div', {
    class: 'rs-auth-overlay',
    role: 'dialog',
    'aria-modal': 'true',
    'aria-label': '账号管理',
    onClick: (e) => { if (e.target === overlay) close(); },
  });

  const dialog = el('div', { class: 'rs-auth-dialog' });
  overlay.append(dialog);

  const close = () => {
    if (cooldownTimer) clearInterval(cooldownTimer);
    overlay.remove();
  };

  const onEsc = (e) => {
    if (e.key === 'Escape') {
      window.removeEventListener('keydown', onEsc);
      close();
    }
  };
  window.addEventListener('keydown', onEsc);

  const startCooldown = (btn, sec = 60) => {
    if (cooldownTimer) clearInterval(cooldownTimer);
    let left = sec;
    btn.disabled = true;
    btn.textContent = `${left}s 后重发`;
    cooldownTimer = setInterval(() => {
      left -= 1;
      if (left <= 0) {
        clearInterval(cooldownTimer);
        cooldownTimer = null;
        btn.disabled = false;
        btn.textContent = '获取验证码';
      } else {
        btn.textContent = `${left}s 后重发`;
      }
    }, 1000);
  };

  const render = () => {
    const msg = el('p', { class: 'rs-auth-msg', role: 'status' }, '');
    const setMsg = (text, isErr = false) => {
      msg.textContent = text;
      msg.classList.toggle('is-err', isErr);
    };

    const head = el(
      'div',
      { class: 'rs-auth-head' },
      el('h2', { class: 'rs-auth-title' },
        pendingMerge ? '发现本机游客记录'
          : tab === 'account' ? '我的账号'
            : tab === 'register' ? '创建健脑房账号'
              : tab === 'reset' ? '重置密码'
                : '登录健脑房'),
      el('button', { type: 'button', class: 'rs-auth-close', 'aria-label': '关闭', onClick: close }, '×'),
    );

    // 1. 游客合并确认页
    if (pendingMerge) {
      const m = pendingMerge;
      const doMerge = async (action) => {
        try {
          setMsg(action === 'merge' ? '正在合并历史记录…' : '正在清理游客临时记录…');
          await api.mergeGuest(m.guest_anon_key, action);
          await refreshAuthState(true);
          location.reload();
        } catch (err) {
          setMsg(friendlyErr(err), true);
        }
      };
      dialog.replaceChildren(
        head,
        el('p', { class: 'rs-auth-sub' },
          `当前浏览器还有 ${m.total} 条未登录记录（${m.game_count} 局训练、${m.challenge_count} 次三关）。是否合并到刚登录的账号？`),
        el('div', { class: 'rs-auth-actions' },
          el('button', { type: 'button', class: 'rp-btn rp-btn--primary', onClick: () => doMerge('merge') }, '合并到我的账号'),
          el('button', { type: 'button', class: 'rp-btn', onClick: () => doMerge('discard') }, '丢弃游客记录，仅切换'),
        ),
        msg,
      );
      return;
    }

    // 2. 已登录账号概览页
    if (tab === 'account' && cachedAuth.authenticated) {
      const clearKeyChk = el('input', { type: 'checkbox' });
      dialog.replaceChildren(
        head,
        el('div', { class: 'rs-auth-card' },
          el('div', { class: 'rs-auth-row' }, el('span', {}, '昵称'), el('strong', {}, cachedAuth.nickname || cachedAuth.username)),
          el('div', { class: 'rs-auth-row' }, el('span', {}, '用户名'), el('strong', {}, `@${cachedAuth.username}`)),
          cachedAuth.email
            ? el('div', { class: 'rs-auth-row' }, el('span', {}, '绑定邮箱'), el('strong', {}, cachedAuth.email))
            : null,
          el('div', { class: 'rs-auth-row' }, el('span', {}, '云端记录'), el('strong', {}, `${cachedAuth.records?.total || 0} 条`)),
        ),
        el('label', { class: 'rs-auth-chk' }, clearKeyChk, ' 退出时同时清除本机大模型 Key（共用电脑建议勾选）'),
        el('div', { class: 'rs-auth-actions' },
          el('a', { class: 'rp-btn', href: '#/settings', onClick: close }, '管理历史记录'),
          el('button', {
            type: 'button',
            class: 'rp-btn rp-btn--danger',
            onClick: () => performLogout({ clearByok: clearKeyChk.checked }),
          }, '退出登录'),
        ),
        msg,
      );
      return;
    }

    // 3. 登录 / 注册 / 找回 顶部切换
    const tabs = el(
      'div',
      { class: 'rs-auth-tabs' },
      el('button', {
        type: 'button',
        class: `rs-auth-tab${tab === 'login' ? ' is-on' : ''}`,
        onClick: () => { tab = 'login'; render(); },
      }, '登录'),
      el('button', {
        type: 'button',
        class: `rs-auth-tab${tab === 'register' ? ' is-on' : ''}`,
        onClick: () => { tab = 'register'; render(); },
      }, '注册'),
      el('button', {
        type: 'button',
        class: `rs-auth-tab${tab === 'reset' ? ' is-on' : ''}`,
        onClick: () => { tab = 'reset'; render(); },
      }, '找回密码'),
    );

    if (tab === 'login') {
      const idIn = el('input', {
        class: 'rp-input',
        placeholder: loginMode === 'otp' ? '输入绑定邮箱' : '用户名或邮箱',
        autocomplete: 'username',
      });
      const pwIn = el('input', {
        class: 'rp-input',
        type: 'password',
        placeholder: '输入密码',
        autocomplete: 'current-password',
      });
      const otpIn = el('input', { class: 'rp-input', placeholder: '6 位邮箱验证码', maxlength: '6' });
      const sendBtn = el('button', {
        type: 'button',
        class: 'rp-btn',
        onClick: async () => {
          const email = idIn.value.trim();
          if (!email) { setMsg('请先填写邮箱', true); return; }
          try {
            const res = await api.sendOtp(email, 'login');
            startCooldown(sendBtn);
            setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '验证码已发送至邮箱，10 分钟内有效。');
          } catch (err) {
            setMsg(friendlyErr(err), true);
          }
        },
      }, '获取验证码');

      const submitBtn = el('button', {
        type: 'button',
        class: 'rp-btn rp-btn--primary',
        onClick: async () => {
          const identifier = idIn.value.trim();
          if (!identifier) { setMsg('请输入用户名或邮箱', true); return; }
          submitBtn.disabled = true;
          try {
            const payload = loginMode === 'otp'
              ? { identifier, otp_code: otpIn.value.trim(), merge_guest: 'ask' }
              : { identifier, password: pwIn.value, merge_guest: 'ask' };
            const res = await api.login(payload);
            if (res.pending_guest_merge) {
              pendingMerge = res.pending_guest_merge;
              render();
              return;
            }
            await refreshAuthState(true);
            location.reload();
          } catch (err) {
            setMsg(friendlyErr(err), true);
            submitBtn.disabled = false;
          }
        },
      }, '立即登录');

      const modeToggle = el('button', {
        type: 'button',
        class: 'rs-auth-link',
        onClick: () => { loginMode = loginMode === 'password' ? 'otp' : 'password'; render(); },
      }, loginMode === 'password' ? '改用邮箱验证码登录' : '改用密码登录');

      dialog.replaceChildren(
        head,
        tabs,
        el('div', { class: 'rs-auth-form' },
          idIn,
          loginMode === 'password'
            ? pwIn
            : el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
          submitBtn,
          el('div', { class: 'rs-auth-foot' }, modeToggle),
        ),
        msg,
      );
      return;
    }

    if (tab === 'register') {
      const userIn = el('input', { class: 'rp-input', placeholder: '用户名（3–24 位字母/数字/下划线）', autocomplete: 'username' });
      const nickIn = el('input', { class: 'rp-input', placeholder: '榜单昵称（选填，默认同用户名）' });
      const pwIn = el('input', { class: 'rp-input', type: 'password', placeholder: '设置密码（至少 6 位）', autocomplete: 'new-password' });
      const mailIn = el('input', { class: 'rp-input', type: 'email', placeholder: '邮箱（选填，用于找回密码与验证码登录）', autocomplete: 'email' });
      const otpIn = el('input', { class: 'rp-input', placeholder: '邮箱 6 位验证码（填邮箱时需验证）', maxlength: '6' });
      const sendBtn = el('button', {
        type: 'button',
        class: 'rp-btn',
        onClick: async () => {
          const email = mailIn.value.trim();
          if (!email) { setMsg('请先填写邮箱', true); return; }
          try {
            const res = await api.sendOtp(email, 'register');
            startCooldown(sendBtn);
            setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '验证码已发送，请查收邮件。');
          } catch (err) {
            setMsg(friendlyErr(err), true);
          }
        },
      }, '获取验证码');

      const submitBtn = el('button', {
        type: 'button',
        class: 'rp-btn rp-btn--primary',
        onClick: async () => {
          submitBtn.disabled = true;
          try {
            await api.register({
              username: userIn.value.trim(),
              nickname: nickIn.value.trim() || undefined,
              password: pwIn.value,
              email: mailIn.value.trim() || undefined,
              otp_code: otpIn.value.trim() || undefined,
            });
            await refreshAuthState(true);
            location.reload();
          } catch (err) {
            setMsg(friendlyErr(err), true);
            submitBtn.disabled = false;
          }
        },
      }, '注册并保留当前记录');

      dialog.replaceChildren(
        head,
        tabs,
        el('p', { class: 'rs-auth-sub' }, '注册后，当前浏览器的游客记录会自动升级到你的账号下，跨设备不丢档。'),
        el('div', { class: 'rs-auth-form' },
          userIn,
          nickIn,
          pwIn,
          mailIn,
          el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
          submitBtn,
        ),
        msg,
      );
      return;
    }

    // 4. 找回密码
    const mailIn = el('input', { class: 'rp-input', type: 'email', placeholder: '注册时绑定的邮箱' });
    const otpIn = el('input', { class: 'rp-input', placeholder: '6 位重置验证码', maxlength: '6' });
    const newPwIn = el('input', { class: 'rp-input', type: 'password', placeholder: '新密码（至少 6 位）', autocomplete: 'new-password' });
    const sendBtn = el('button', {
      type: 'button',
      class: 'rp-btn',
      onClick: async () => {
        const email = mailIn.value.trim();
        if (!email) { setMsg('请先填写邮箱', true); return; }
        try {
          const res = await api.sendOtp(email, 'reset');
          startCooldown(sendBtn);
          setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '重置验证码已发往你的邮箱。');
        } catch (err) {
          setMsg(friendlyErr(err), true);
        }
      },
    }, '获取验证码');

    const submitBtn = el('button', {
      type: 'button',
      class: 'rp-btn rp-btn--primary',
      onClick: async () => {
        submitBtn.disabled = true;
        try {
          await api.resetPassword({
            email: mailIn.value.trim(),
            otp_code: otpIn.value.trim(),
            new_password: newPwIn.value,
          });
          await refreshAuthState(true);
          location.reload();
        } catch (err) {
          setMsg(friendlyErr(err), true);
          submitBtn.disabled = false;
        }
      },
    }, '确认重置并登录');

    dialog.replaceChildren(
      head,
      tabs,
      el('div', { class: 'rs-auth-form' },
        mailIn,
        el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
        newPwIn,
        submitBtn,
      ),
      msg,
    );
  };

  render();
  document.body.append(overlay);
}
