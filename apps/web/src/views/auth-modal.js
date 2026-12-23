// 健脑房 —— 账号认证弹窗、游客合并选择与顶部身份胶囊

import { api, resetGuestAnonKey } from '../api.js';

const USERNAME_RE = /^[a-zA-Z0-9_.-]{3,24}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;

const ERR_CN = {
  invalid_credentials: '账号或密码不正确',
  too_many_login_attempts: '连续输错次数过多，请 15 分钟后再试',
  username_taken: '这个用户名已被注册，请换一个或直接登录',
  invalid_username: '用户名需为 3–24 位字母、数字、下划线或点号',
  invalid_email: '验证码仅支持发送到邮箱，请输入有效邮箱地址（如 name@qq.com）',
  invalid_request: '输入信息格式不正确，请检查后重试',
  email_already_registered: '该邮箱已注册，请直接登录或找回密码',
  email_not_registered: '该邮箱尚未注册',
  otp_required_for_email: '填写了邮箱需先获取并输入 6 位邮箱验证码',
  otp_cooldown_60s: '发送太频繁，请 60 秒后再试',
  otp_hourly_limit: '本小时验证码发送次数已达上限',
  invalid_otp_code: '验证码不正确（需为 6 位数字），请检查后重试',
  otp_expired_or_missing: '验证码已过期或未发送，请重新获取',
  otp_too_many_attempts: '验证码错误次数过多，请重新获取',
  password_length_invalid: '密码长度需在 6–128 位之间',
  otp_requires_email: '验证码登录请输入绑定邮箱（不支持用户名）',
  smtp_not_configured: '暂未配置发信邮箱，请先用用户名 + 密码注册',
};

function friendlyErr(err) {
  const raw = err?.code ?? err?.message ?? '';
  const code = typeof raw === 'string' ? raw.trim() : '';
  if (ERR_CN[code]) return ERR_CN[code];
  if (code.startsWith('smtp_send_failed') || code.startsWith('email_proxy_failed')) {
    return '验证码邮件发送失败，请稍后重试或改用用户名+密码';
  }
  if (!code || code === '[object Object]' || code.startsWith('http_')) {
    return '操作失败，请检查输入或稍后重试';
  }
  return code;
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

export function clearAllByokSecrets() {
  for (const k of [
    'resnap.byok',
    'resnap.byok.key',
    'resnap.byok.endpoint',
    'resnap.byok.model',
    'resnap.byok.provider',
  ]) {
    try { localStorage.removeItem(k); } catch { /* ignore */ }
  }
}

export async function performLogout({ clearByok = false } = {}) {
  try { await api.logout(); } catch { /* 离线也清本机 */ }
  resetGuestAnonKey();
  localStorage.removeItem('resnap.chat.history');
  localStorage.removeItem('resnap.today.ctx');
  sessionStorage.removeItem('resnap.last_war_report');
  if (clearByok) clearAllByokSecrets();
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

export function renderAccountCapsule(signal = null) {
  const btn = el('button', {
    type: 'button',
    class: 'rs-auth-pill',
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
  refreshAuthState().then((st) => {
    if (!signal?.aborted) paint(st);
  });
  const onChange = (e) => paint(e.detail || cachedAuth);
  if (signal) {
    window.addEventListener('resnap:auth-changed', onChange, { signal });
  } else {
    window.addEventListener('resnap:auth-changed', (e) => {
      if (!btn.isConnected) return;
      onChange(e);
    });
  }
  return btn;
}

let activeModalClose = null;

export function openAuthModal(initialTab = 'login') {
  if (activeModalClose) {
    try { activeModalClose(); } catch { /* ignore */ }
  }
  document.querySelector('.rs-auth-overlay')?.remove();

  const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  let tab = initialTab;
  let loginMode = 'password'; // 'password' | 'otp'
  let prefillIdent = '';
  let pendingMerge = null;
  let cooldownTimer = null;
  let checkUserTimer = null;

  const overlay = el('div', {
    class: 'rs-auth-overlay',
    role: 'dialog',
    'aria-modal': 'true',
    'aria-label': '账号管理',
    onClick: (e) => { if (e.target === overlay) close(); },
  });

  const dialog = el('div', { class: 'rs-auth-dialog' });
  overlay.append(dialog);

  const onKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
      return;
    }
    // 焦点陷阱：保持 Tab 仅在弹窗内部循环
    if (e.key === 'Tab') {
      const focusable = [...dialog.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])')];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };

  const close = () => {
    if (cooldownTimer) { clearInterval(cooldownTimer); cooldownTimer = null; }
    if (checkUserTimer) { clearTimeout(checkUserTimer); checkUserTimer = null; }
    window.removeEventListener('keydown', onKeyDown);
    const appEl = document.getElementById('app');
    if (appEl) appEl.removeAttribute('inert');
    overlay.remove();
    if (activeModalClose === close) activeModalClose = null;
    if (opener && opener.isConnected) opener.focus();
  };
  activeModalClose = close;
  window.addEventListener('keydown', onKeyDown);
  const appEl = document.getElementById('app');
  if (appEl) appEl.setAttribute('inert', '');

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
      { class: 'rs-auth-tabs', role: 'tablist', 'aria-label': '账号操作切换' },
      el('button', {
        type: 'button',
        role: 'tab',
        'aria-selected': tab === 'login' ? 'true' : 'false',
        class: `rs-auth-tab${tab === 'login' ? ' is-on' : ''}`,
        onClick: () => { tab = 'login'; render(); },
      }, '登录'),
      el('button', {
        type: 'button',
        role: 'tab',
        'aria-selected': tab === 'register' ? 'true' : 'false',
        class: `rs-auth-tab${tab === 'register' ? ' is-on' : ''}`,
        onClick: () => { tab = 'register'; render(); },
      }, '注册'),
      el('button', {
        type: 'button',
        role: 'tab',
        'aria-selected': tab === 'reset' ? 'true' : 'false',
        class: `rs-auth-tab${tab === 'reset' ? ' is-on' : ''}`,
        onClick: () => { tab = 'reset'; render(); },
      }, '找回密码'),
    );

    if (tab === 'login') {
      const idIn = el('input', {
        class: 'rp-input',
        type: loginMode === 'otp' ? 'email' : 'text',
        'aria-label': loginMode === 'otp' ? '绑定邮箱' : '用户名或邮箱',
        placeholder: loginMode === 'otp' ? '输入账号绑定的邮箱（如 name@qq.com）' : '用户名或邮箱',
        autocomplete: loginMode === 'otp' ? 'email' : 'username',
      });
      if (prefillIdent && (loginMode === 'password' || EMAIL_RE.test(prefillIdent))) {
        idIn.value = prefillIdent;
      }
      const pwIn = el('input', {
        class: 'rp-input',
        type: 'password',
        'aria-label': '密码',
        placeholder: '输入密码',
        autocomplete: 'current-password',
      });
      const otpIn = el('input', {
        class: 'rp-input',
        'aria-label': '6 位邮箱验证码',
        placeholder: '6 位邮箱验证码',
        maxlength: '6',
        inputmode: 'numeric',
      });
      let sendingOtp = false;
      const sendBtn = el('button', {
        type: 'button',
        class: 'rp-btn',
        onClick: async () => {
          if (sendingOtp) return;
          const email = idIn.value.trim();
          if (!email) { setMsg('请先填写绑定邮箱', true); idIn.focus(); return; }
          if (!EMAIL_RE.test(email)) {
            setMsg('验证码仅支持发送到邮箱，请输入有效邮箱地址（如 name@qq.com）；若使用用户名，请改用密码登录。', true);
            idIn.focus();
            return;
          }
          sendingOtp = true;
          sendBtn.disabled = true;
          sendBtn.textContent = '发送中…';
          try {
            const res = await api.sendOtp(email, 'login');
            startCooldown(sendBtn);
            setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '验证码已发送至邮箱，10 分钟内有效。');
          } catch (err) {
            sendBtn.disabled = false;
            sendBtn.textContent = '获取验证码';
            setMsg(friendlyErr(err), true);
          } finally {
            sendingOtp = false;
          }
        },
      }, '获取验证码');

      const submitBtn = el('button', { type: 'submit', class: 'rp-btn rp-btn--primary rs-auth-submit' }, '立即登录');

      const modeToggle = el('button', {
        type: 'button',
        class: 'rs-auth-link',
        onClick: () => {
          prefillIdent = idIn.value.trim();
          loginMode = loginMode === 'password' ? 'otp' : 'password';
          render();
        },
      }, loginMode === 'password' ? '改用邮箱验证码登录' : '改用密码登录');

      const form = el('form', {
        class: 'rs-auth-form',
        novalidate: 'novalidate',
        onSubmit: async (e) => {
          e.preventDefault();
          const identifier = idIn.value.trim();
          if (!identifier) { setMsg(loginMode === 'otp' ? '请输入绑定邮箱' : '请输入用户名或邮箱', true); idIn.focus(); return; }
          if (loginMode === 'otp') {
            if (!EMAIL_RE.test(identifier)) {
              setMsg('验证码登录请输入绑定邮箱（不支持用户名）', true);
              idIn.focus();
              return;
            }
            if (!/^\d{6}$/.test(otpIn.value.trim())) {
              setMsg('请输入 6 位数字验证码', true);
              otpIn.focus();
              return;
            }
          } else if (!pwIn.value) {
            setMsg('请输入密码', true);
            pwIn.focus();
            return;
          }
          submitBtn.disabled = true;
          submitBtn.textContent = '登录中…';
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
            submitBtn.textContent = '立即登录';
          }
        },
      },
      idIn,
      loginMode === 'password' ? pwIn : el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
      submitBtn,
      el('div', { class: 'rs-auth-foot' }, modeToggle));

      const subNote = loginMode === 'otp'
        ? el('p', { class: 'rs-auth-sub' }, '请输入注册时绑定的邮箱获取验证码；未绑定邮箱的账号请切回「密码登录」。')
        : null;
      dialog.replaceChildren(...[head, tabs, subNote, form, msg].filter(Boolean));
      requestAnimationFrame(() => (idIn.value && loginMode === 'password' ? pwIn : idIn).focus());
      return;
    }

    if (tab === 'register') {
      const userIn = el('input', { class: 'rp-input', 'aria-label': '用户名', placeholder: '用户名（3–24 位字母/数字/下划线）', autocomplete: 'username' });
      const userHint = el('div', { class: 'rs-auth-field-hint', 'aria-live': 'polite' }, '');
      const nickIn = el('input', { class: 'rp-input', 'aria-label': '榜单昵称', placeholder: '榜单昵称（选填，默认同用户名）' });
      const pwIn = el('input', { class: 'rp-input', type: 'password', 'aria-label': '设置密码', placeholder: '设置密码（至少 6 位）', autocomplete: 'new-password' });
      const mailIn = el('input', { class: 'rp-input', type: 'email', 'aria-label': '绑定邮箱', placeholder: '邮箱（选填，用于找回密码与验证码登录）', autocomplete: 'email' });
      const otpIn = el('input', { class: 'rp-input', 'aria-label': '邮箱 6 位验证码', placeholder: '邮箱 6 位验证码（填邮箱时需验证）', maxlength: '6', inputmode: 'numeric' });
      const quickLoginWrap = el('div', { class: 'rs-auth-quick-act' });

      const showGoLogin = (name) => {
        quickLoginWrap.replaceChildren(
          el('button', {
            type: 'button',
            class: 'rs-auth-link',
            onClick: () => {
              prefillIdent = name;
              loginMode = 'password';
              tab = 'login';
              render();
            },
          }, `「${name}」已注册？点此直接去登录 →`),
        );
      };

      const checkUsernameLive = (val) => {
        if (checkUserTimer) { clearTimeout(checkUserTimer); checkUserTimer = null; }
        quickLoginWrap.replaceChildren();
        const clean = val.trim();
        if (!clean) {
          userHint.textContent = '';
          userHint.className = 'rs-auth-field-hint';
          return;
        }
        if (!USERNAME_RE.test(clean)) {
          userHint.textContent = '用户名需为 3–24 位字母、数字、下划线或点号（暂不支持中文）';
          userHint.className = 'rs-auth-field-hint is-err';
          return;
        }
        userHint.textContent = '正在检查用户名…';
        userHint.className = 'rs-auth-field-hint';
        checkUserTimer = setTimeout(async () => {
          try {
            const res = await api.checkUsername(clean);
            if (userIn.value.trim() !== clean) return;
            if (res.available) {
              userHint.textContent = '✓ 该用户名可以注册';
              userHint.className = 'rs-auth-field-hint is-ok';
            } else if (res.reason === 'username_taken') {
              userHint.textContent = '该用户名已被注册（区分大小写忽略）';
              userHint.className = 'rs-auth-field-hint is-err';
              showGoLogin(clean);
            } else {
              userHint.textContent = '用户名格式不符合要求';
              userHint.className = 'rs-auth-field-hint is-err';
            }
          } catch {
            if (userIn.value.trim() === clean) userHint.textContent = '';
          }
        }, 300);
      };

      userIn.addEventListener('input', () => {
        setMsg('');
        checkUsernameLive(userIn.value);
      });

      let sendingOtp = false;
      const sendBtn = el('button', {
        type: 'button',
        class: 'rp-btn',
        onClick: async () => {
          if (sendingOtp) return;
          const email = mailIn.value.trim();
          if (!email) { setMsg('请先填写邮箱', true); mailIn.focus(); return; }
          if (!EMAIL_RE.test(email)) {
            setMsg('邮箱格式不正确，请输入有效邮箱（如 name@qq.com）', true);
            mailIn.focus();
            return;
          }
          sendingOtp = true;
          sendBtn.disabled = true;
          sendBtn.textContent = '发送中…';
          try {
            const res = await api.sendOtp(email, 'register');
            startCooldown(sendBtn);
            setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '验证码已发送，请查收邮件。');
          } catch (err) {
            sendBtn.disabled = false;
            sendBtn.textContent = '获取验证码';
            setMsg(friendlyErr(err), true);
          } finally {
            sendingOtp = false;
          }
        },
      }, '获取验证码');

      const submitBtn = el('button', { type: 'submit', class: 'rp-btn rp-btn--primary rs-auth-submit' }, '注册并保留当前记录');
      let submitting = false;
      const form = el('form', {
        class: 'rs-auth-form',
        novalidate: 'novalidate',
        onSubmit: async (e) => {
          e.preventDefault();
          if (submitting) return;
          const username = userIn.value.trim();
          const email = mailIn.value.trim();
          const otp = otpIn.value.trim();
          if (!USERNAME_RE.test(username)) {
            setMsg('用户名需为 3–24 位字母、数字、下划线或点号', true);
            userIn.focus();
            return;
          }
          if (pwIn.value.length < 6 || pwIn.value.length > 128) {
            setMsg('密码长度需在 6–128 位之间', true);
            pwIn.focus();
            return;
          }
          if (email && !EMAIL_RE.test(email)) {
            setMsg('邮箱格式不正确（如暂不绑定可留空）', true);
            mailIn.focus();
            return;
          }
          if (email && cachedAuth.smtp_enabled && !/^\d{6}$/.test(otp)) {
            setMsg('填写了邮箱请先获取并填写 6 位验证码（也可留空邮箱直接注册）', true);
            otpIn.focus();
            return;
          }
          submitting = true;
          submitBtn.disabled = true;
          submitBtn.textContent = '注册中…';
          try {
            await api.register({
              username,
              nickname: nickIn.value.trim() || undefined,
              password: pwIn.value,
              email: email || undefined,
              otp_code: otp || undefined,
            });
            await refreshAuthState(true);
            location.reload();
          } catch (err) {
            setMsg(friendlyErr(err), true);
            if (err?.code === 'username_taken') showGoLogin(username);
            submitBtn.disabled = false;
            submitBtn.textContent = '注册并保留当前记录';
          } finally {
            submitting = false;
          }
        },
      },
      userIn,
      userHint,
      nickIn,
      pwIn,
      mailIn,
      el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
      submitBtn);

      dialog.replaceChildren(
        head,
        tabs,
        el('p', { class: 'rs-auth-sub' }, '注册后，当前浏览器的游客记录会自动升级到你的账号下，跨设备不丢档。'),
        form,
        quickLoginWrap,
        msg,
      );
      requestAnimationFrame(() => userIn.focus());
      return;
    }

    // 4. 找回密码
    const mailIn = el('input', { class: 'rp-input', type: 'email', 'aria-label': '注册绑定邮箱', placeholder: '注册时绑定的邮箱' });
    const otpIn = el('input', { class: 'rp-input', 'aria-label': '6 位重置验证码', placeholder: '6 位重置验证码', maxlength: '6', inputmode: 'numeric' });
    const newPwIn = el('input', { class: 'rp-input', type: 'password', 'aria-label': '新密码', placeholder: '新密码（至少 6 位）', autocomplete: 'new-password' });
    let sendingReset = false;
    const sendBtn = el('button', {
      type: 'button',
      class: 'rp-btn',
      onClick: async () => {
        if (sendingReset) return;
        const email = mailIn.value.trim();
        if (!email) { setMsg('请先填写邮箱', true); mailIn.focus(); return; }
        if (!EMAIL_RE.test(email)) {
          setMsg('邮箱格式不正确，请输入有效邮箱地址（如 name@qq.com）', true);
          mailIn.focus();
          return;
        }
        sendingReset = true;
        sendBtn.disabled = true;
        sendBtn.textContent = '发送中…';
        try {
          const res = await api.sendOtp(email, 'reset');
          startCooldown(sendBtn);
          setMsg(res.dev_code ? `开发预览验证码：${res.dev_code}` : '重置验证码已发往你的邮箱。');
        } catch (err) {
          sendBtn.disabled = false;
          sendBtn.textContent = '获取验证码';
          setMsg(friendlyErr(err), true);
        } finally {
          sendingReset = false;
        }
      },
    }, '获取验证码');

    const submitBtn = el('button', { type: 'submit', class: 'rp-btn rp-btn--primary rs-auth-submit' }, '确认重置并登录');
    const form = el('form', {
      class: 'rs-auth-form',
      novalidate: 'novalidate',
      onSubmit: async (e) => {
        e.preventDefault();
        const email = mailIn.value.trim();
        if (!EMAIL_RE.test(email)) { setMsg('请输入有效的绑定邮箱', true); mailIn.focus(); return; }
        if (!/^\d{6}$/.test(otpIn.value.trim())) { setMsg('请输入 6 位数字验证码', true); otpIn.focus(); return; }
        if (newPwIn.value.length < 6 || newPwIn.value.length > 128) { setMsg('新密码长度需在 6–128 位之间', true); newPwIn.focus(); return; }
        submitBtn.disabled = true;
        submitBtn.textContent = '重置中…';
        try {
          await api.resetPassword({
            email,
            otp_code: otpIn.value.trim(),
            new_password: newPwIn.value,
          });
          await refreshAuthState(true);
          location.reload();
        } catch (err) {
          setMsg(friendlyErr(err), true);
          submitBtn.disabled = false;
          submitBtn.textContent = '确认重置并登录';
        }
      },
    },
    mailIn,
    el('div', { class: 'rs-auth-otp-row' }, otpIn, sendBtn),
    newPwIn,
    submitBtn);

    dialog.replaceChildren(head, tabs, form, msg);
    requestAnimationFrame(() => mailIn.focus());
  };

  render();
  document.body.append(overlay);
}
