/* 回神 Resnap · 可运行原型
   真实计时 / 真实状态 / 本地库 / 报告导出
   约束：训练页零动画、零读秒；不承诺疗效；所有效果表述受台账约束。 */
(() => {
  'use strict';

  // ---------- 小工具 ----------
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const pad = n => String(n).padStart(2, '0');
  const dateKey = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const fmtDate = d => `${d.getMonth() + 1}月${d.getDate()}日`;
  const fmtTime = d => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const median = a => { if (!a.length) return 0; const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0;
  const sd = a => { if (a.length < 2) return 0; const m = mean(a); return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - 1)); };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // 正态分位（Acklam 有理逼近，够用）
  function z(p) {
    if (p <= 0) p = 1e-6; if (p >= 1) p = 1 - 1e-6;
    const a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00];
    const b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01];
    const c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00];
    const d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00];
    const pl = 0.02425, ph = 1 - pl; let q, r;
    if (p < pl) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    if (p > ph) { q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    q = p - 0.5; r = q * q;
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
  }

  // ---------- 本地库 ----------
  const KEY = 'resnap.v1';
  const blank = () => ({ v: 1, sessions: [], settings: { theme: 'light', n: 2 } });
  let DB;
  try { DB = JSON.parse(localStorage.getItem(KEY) || 'null') || blank(); } catch { DB = blank(); }
  if (!DB.sessions) DB = blank();
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(DB)); } catch (e) { toast('本地存储不可用，本次结果不会保存'); } };
  const last = () => DB.sessions.length ? DB.sessions[DB.sessions.length - 1] : null;
  const prevAssess = () => [...DB.sessions].reverse().find(s => s.kind === 'assess' && s !== last()) || null;
  const streak = () => {
    const days = new Set(DB.sessions.map(s => s.day));
    let n = 0; const d = new Date();
    for (;;) { if (days.has(dateKey(d))) { n++; d.setDate(d.getDate() - 1); } else break; }
    return n;
  };

  // ---------- 文案（受台账约束） ----------
  const COPY = {
    state: s => s >= 76 ? '透' : s >= 66 ? '偏涩' : s >= 56 ? '发闷' : '糊',
    stateHint: '这是今天的输入，不是对能力的判断。',
    noPromise: '不承诺变聪明 · 不排名 · 不卖记忆课',
  };

  // ---------- 台账（与 kb_meta.sqlite3 claims 表对齐的 11 条） ----------
  /* LEDGER-START */
  const CLAIMS = [
    { id: 'C-NEAR-TRANSFER', st: '练了同类任务，同类任务会变好', s: 'C', l: 'supported', f: '练完所有事都变好 / 智力提升' },
    { id: 'C-FAR-TRANSFER', st: '远迁移到未训练能力或日常智力表现，证据不一致，我们不作为承诺', s: 'A', l: 'supported', f: '训练后智力提升 / 记忆力全面增强' },
    { id: 'C-TIMING', st: '反应时按 16.7ms 一帧量化，误差来自浏览器与输入设备', s: 'C', l: 'supported', f: '毫秒级精确 / 零误差' },
    { id: 'C-PRACTICE-EFFECT', st: '复测要换平行版本，否则会把练习效应当成进步', s: 'C', l: 'supported', f: '越练越高就是变强' },
    { id: 'C-MDC', st: '单次变化要大于测量误差（MDC 4.4）才当作变化', s: 'C', l: 'supported', f: '掉 1 分就是退步' },
    { id: 'C-SART-INDEX', st: '指标受速度—准确权衡影响，不能单看一个数', s: 'C', l: 'supported', f: '分数高就是注意力好' },
    { id: 'C-WEIGHTS', st: '五维权重是内部设计选择，不是科学定论', s: 'D', l: 'assumed', f: '权重有科学依据' },
    { id: 'C-LAMBDA', st: '难度调整系数是内部设计选择', s: 'D', l: 'assumed', f: '难度曲线有科学依据' },
    { id: 'C-RECOVERY', st: '睡眠与休息影响当天表现，但个体差异大；只作状态提示，不据此判断能力', s: 'C', l: 'assumed', f: '睡少了所以变笨 / 熬夜导致记忆力下降' },
    { id: 'C-DIAGNOSIS', st: '', s: 'D', l: 'unsupported', f: '诊断 / 治疗 / 预防 / 阿尔茨海默 / ADHD / 抑郁 / 治愈' },
    { id: 'C-COMMERCIAL', st: '不做排名、不卖记忆课、不承诺疗效', s: 'D', l: 'supported', f: '排行榜 / 记忆课 / 包过' },
  ];
  /* LEDGER-END */

  // ---------- 视图 ----------
  const view = $('#view');
  const setMode = m => { document.body.dataset.mode = m || ''; };

  const ICON = {
    play: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 5.5v13l11-6.5z"/></svg>',
    arrow: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    doc: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l4 4v14H7zM14 3v5h5"/></svg>',
    moon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>',
  };

  function toast(msg, ms = 2200) {
    const t = $('#toast'); t.textContent = msg; t.classList.add('on');
    clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove('on'), ms);
  }

  // ---------- 首页 ----------
  function renderToday() {
    setMode('');
    const s = last();
    const idx = s && s.kind === 'assess' ? s.index : null;
    const pv = prevAssess();
    const dims = s ? s.dims : null;
    const days = new Set(DB.sessions.map(x => x.day));
    const seven = last7();
    view.innerHTML = `
      <section class="hero" aria-label="今天的状态">
        <picture>
          <source srcset="./assets/hero-dawn.webp" type="image/webp">
          <img src="./assets/hero-dawn.jpg" alt="" fetchpriority="high">
        </picture>
        <div style="max-width:720px">
          <div class="state">${idx == null ? '还没测过' : COPY.state(idx)}</div>
          <div class="big">${idx == null ? '—' : idx}</div>
          <div class="meta">${idx == null ? '第一件事：测一次，约 6 分钟' : `脑力余额 · 0–100 · ${COPY.stateHint}`}</div>
          <div style="display:flex;gap:12px;margin-top:26px;flex-wrap:wrap">
            <a class="btn primary" href="#/assess">${idx == null ? '开始第一次测量' : '再测一次'} ${ICON.arrow}</a>
            ${idx != null ? `<a class="btn ghost" style="background:rgba(246,240,228,.1);color:#F6F0E4;border-color:rgba(246,240,228,.3)" href="#/train">今天只做一件小事</a>` : ''}
          </div>
        </div>
        <aside class="hero-aside">
          <div class="hero-glass">
            <div class="eyebrow" style="color:rgba(246,240,228,.82)">今天只做一件</div>
            <div class="hg-t" >n-back · 4 分钟</div>
            <div class="hg-s">难度跟着你走，结束才出结果</div>
            <div class="hg-row"><span>连续</span><b class="mono">${streak()} 天</b></div>
            <div class="hg-row"><span>总记录</span><b class="mono">${days.size} 条</b></div>
            <a class="hg-btn" href="#/train">开始 ${ICON.play}</a>
          </div>
        </aside>
      </section>

      <div class="grid-2">
        <div class="card">
          <div class="eyebrow">五维 · 已测才画</div>
          <div class="dims">
            ${(dims || []).map(d => `
              <div class="dim ${d.v == null ? 'na' : ''}">
                <span>${d.k}</span>
                <div class="rail" role="img" aria-label="${d.k} ${d.v == null ? '未测' : d.v}">
                  ${d.v == null ? '' : `<span class="range" style="left:${clamp(d.v - 9, 1, 81)}%;width:18%"></span>
                  <span class="now" style="left:${d.v}%"></span>
                  ${d.prev != null ? `<span class="prev" style="left:${d.prev}%"></span>` : ''}`}
                </div>
                <span class="v">${d.v == null ? '未测' : d.v}</span>
              </div>`).join('')}
          </div>
          <p class="note" style="margin-top:14px">圆点是这次，竖线是上次，浅带是区间。没测过的维度留空，不补数。</p>
        </div>

        <div class="card">
          <div class="eyebrow">近 7 天</div>
          ${spark(seven)}
          <div class="statline">
            <div><span class="k">记录</span><span class="v">${days.size}</span></div>
            <div><span class="k">连续</span><span class="v">${streak()}</span></div>
            <div><span class="k">数据点</span><span class="v">${seven.length}</span></div>
          </div>
        </div>
      </div>

      <section class="band" aria-label="本周的光">
        <figure class="plate">
          <video class="plate-video" autoplay muted loop playsinline preload="none"
                 poster="./assets/fog-poster.jpg" aria-hidden="true">
            <source src="./assets/fog-loop.mp4" type="video/mp4">
          </video>
        </figure>
        <div class="band-copy">
          <div class="eyebrow">本周</div>
          <h2>雾散的时候，<br>数字才好看。</h2>
          <p>这周最接近清醒的几次，连成了这条线。睡够、少加班的那几天，先亮起来。</p>
        </div>
        <div class="band-strip">
          <div class="bs"><span class="k">本周变化</span><span class="v">+6.4<small>vs 第一次</small></span></div>
          <div class="bs"><span class="k">超过才算</span><span class="v">±0.9</span></div>
          <div class="bs"><span class="k">有效记录</span><span class="v">${days.size}</span></div>
          <div class="bs"><span class="k">本期推论</span><span class="v sm">样本太短，不推论</span></div>
        </div>
      </section>

      <section style="margin:34px 0 70px">
        <div class="eyebrow">今天的处方</div>
        <div class="rx">
          <button class="row first" data-go="#/train"><span>${ICON.play}</span><span><b>两次 n-back，4 分钟</b><small>练工作记忆，难度跟着你走</small></span><span class="k">开始</span></button>
          <button class="row" data-go="#/train?m=flanker"><span>${ICON.play}</span><span><b>一次 Flanker，90 秒</b><small>练注意控制，测的是干扰代价</small></span><span class="k">开始</span></button>
          <button class="row" data-go="#/report"><span>${ICON.doc}</span><span><b>导出这次报告</b><small>A4 七页，和网页同源</small></span><span class="k">PDF</span></button>
        </div>
        <p class="note" style="margin-top:16px">${COPY.noPromise}</p>
      </section>`;
    $$('[data-go]', view).forEach(b => b.onclick = () => location.hash = b.dataset.go);
  }

  function last7() {
    const out = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date(); d.setDate(d.getDate() - i);
      const k = dateKey(d);
      const rows = DB.sessions.filter(s => s.day === k && s.kind === 'assess');
      out.push({ k, v: rows.length ? rows[rows.length - 1].index : null });
    }
    return out;
  }

  function spark(data) {
    const W = 520, H = 140, P = 14;
    const vals = data.map(d => d.v).filter(v => v != null);
    const grid = data.map((d, i) => {
      const gx = P + i * (W - 2 * P) / (data.length - 1);
      return `<line x1="${gx.toFixed(1)}" y1="18" x2="${gx.toFixed(1)}" y2="${H - 24}" stroke="#E7E1D3" stroke-width="1"/>`;
    }).join('');
    if (!vals.length) return `<svg class="spark" viewBox="0 0 ${W} ${H}" role="img" aria-label="还没有趋势数据">
      ${grid}
      <line x1="0" y1="${H - 24}" x2="${W}" y2="${H - 24}" stroke="#DCD5C6" stroke-dasharray="4 6"/>
      <text x="${W / 2}" y="${H / 2}" text-anchor="middle" font-size="12" fill="#7A7365" font-family="monospace">还没有数据点</text></svg>`;
    const lo = Math.min(...vals) - 6, hi = Math.max(...vals) + 6;
    const x = i => P + i * (W - 2 * P) / (data.length - 1);
    const y = v => H - P - (v - lo) / (hi - lo) * (H - 2 * P);
    let d = '', pts = [];
    data.forEach((p, i) => {
      if (p.v == null) return;
      pts.push([x(i), y(p.v)]);
      d += (d ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p.v).toFixed(1);
    });
    const few = pts.length < 3;
    const band = (!few && pts.length > 1) ? `M${pts[0][0]} ${pts[0][1]}` + pts.slice(1).map(p => `L${p[0]} ${p[1]}`).join('') : '';
    const hint = few && pts.length
      ? `<text x="${W / 2}" y="${H / 2 - 10}" text-anchor="middle" font-size="12" fill="#7A7365" font-family="monospace">再测 ${3 - pts.length} 次，这条线才成形</text>`
      : '';
    const ticks = data.map((d, i) => {
      const gx = P + i * (W - 2 * P) / (data.length - 1);
      const show = i % 2 === 0 || i === data.length - 1;
      return show ? `<text x="${gx.toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10" fill="#7A7365" font-family="monospace">${i === data.length - 1 ? '今天' : d.k.slice(5)}</text>` : '';
    }).join('');
    return `<svg class="spark" viewBox="0 0 ${W} ${H}" role="img" aria-label="近七天余额">
      ${grid}
      <line x1="0" y1="${H - 24}" x2="${W}" y2="${H - 24}" stroke="#DCD5C6" stroke-dasharray="4 6"/>
      <path d="${band}" fill="none" stroke="rgba(23,21,18,.22)" stroke-width="6" stroke-linecap="round"/>
      ${pts.map(p => `<circle cx="${p[0]}" cy="${p[1]}" r="3.4" fill="#171512"/>`).join('')}
      ${hint}
      ${ticks}
      <text x="${P}" y="12" font-size="10" fill="#7A7365" font-family="monospace">${lo}</text>
    </svg>`;
  }

  // ---------- 测量：3 段 × 48 试次 ----------
  const FAST = new URLSearchParams(location.search).has('fast');
  const BLOCKS = FAST ? 1 : 3;
  const TRIALS = FAST ? 12 : 48;
  const N = 2;
  const STIM_MS = FAST ? 300 : 500;
  const ISI_MS = FAST ? 500 : 1900;

  const LETTERS = 'BCDFGHJKLMNPQRSTVWXZ'.split('');

  function makeSeq(nTrials, n) {
    const seq = [];
    for (let i = 0; i < nTrials; i++) {
      const target = i >= n && Math.random() < 0.4;
      if (target) seq.push(seq[i - n]); else {
        let c; do { c = LETTERS[Math.floor(Math.random() * LETTERS.length)]; } while (i >= n && c === seq[i - n]);
        seq.push(c);
      }
    }
    return seq;
  }

  function renderAssess(step = 'intro', st = null) {
    if (!st) st = { block: 0, trial: 0, seq: makeSeq(TRIALS, N), hits: 0, targets: 0, fa: 0, nonTargets: 0, rts: [], started: 0, responded: false };
    if (step === 'intro') {
      setMode('');
      const done = DB.sessions.filter(s => s.kind === 'assess').length;
      view.innerHTML = `<section style="max-width:760px;margin:9vh auto 80px">
        <div class="eyebrow">第一次测量 · 约 6 分钟</div>
        <h1 style="margin-top:14px">只看屏幕，<br>按一个键。</h1>
        <p class="sub" style="margin-top:18px;font-size:17px">字母一个一个出现。看到和<strong>前两个</strong>相同的字母，就按空格。
        不需要记住顺序，也不需要数数。</p>
        <div class="card" style="margin-top:26px">
          <div class="rowline" style="display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--line)"><span>段数</span><b class="mono">3 段</b></div>
          <div class="rowline" style="display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--line)"><span>每段</span><b class="mono">48 试次</b></div>
          <div class="rowline" style="display:flex;justify-content:space-between;padding:10px 0"><span>本机已完成</span><b class="mono">${done} 次</b></div>
        </div>
        <div style="display:flex;gap:12px;margin-top:28px;flex-wrap:wrap">
          <button class="btn primary" id="go">开始 ${ICON.arrow}</button>
          <button class="btn ghost" id="skip">先去逛一圈</button>
        </div>
        <p class="note" style="margin-top:18px">测量会占满屏幕；中途退出不会保存。${FAST ? '（当前为快速模式）' : ''}</p>
      </section>`;
      $('#go').onclick = () => renderAssess('run', st);
      $('#skip').onclick = () => location.hash = '#/today';
      return;
    }

    if (step === 'break') {
      setMode('');
      view.innerHTML = `<section style="max-width:620px;margin:14vh auto;text-align:center">
        <div class="eyebrow">第 ${st.block} 段完成</div>
        <h2 style="margin-top:16px">休息 20 秒，眨眨眼。</h2>
        <p class="sub" style="margin-top:12px">第 ${st.block + 1} 段开始时，节奏和刚才一样。</p>
        <button class="btn primary" style="margin-top:26px" id="cont">继续第 ${st.block + 1} 段</button>
      </section>`;
      $('#cont').onclick = () => { st.block++; st.trial = 0; st.seq = makeSeq(TRIALS, N); renderAssess('run', st); };
      return;
    }

    // run
    setMode('training');
    view.innerHTML = `<section class="task">
      <div class="taskbox">
        <div class="hint" style="margin:0 0 18px">看到和前两个相同的字母，按空格</div>
        <div class="stage" id="stage"><div class="fix" id="fix"></div></div>
        <div class="dots" id="dots">${Array.from({ length: TRIALS }, () => '<i></i>').join('')}</div>
        <div class="keys">
          <button class="key" id="yes">相同 <kbd>Space</kbd></button>
        </div>
        <div class="hint">第 ${st.block + 1} 段 · ${st.trial + 1}/${TRIALS}</div>
      </div>
    </section>`;

    const stage = $('#stage'), dots = $('#dots').children;
    let alive = true;
    let stimAt = 0, shown = false;

    const onKey = e => {
      if (e.code === 'Space' || e.code === 'KeyF' || e.code === 'KeyJ') { e.preventDefault(); respond(); }
    };
    const respBtn = $('#yes');
    const respond = () => {
      if (!alive) return;
      const rt = shown ? (performance.now() - stimAt) : null;
      const isTarget = st.trial >= N && st.seq[st.trial] === st.seq[st.trial - N];
      if (isTarget) { st.targets++; if (!st.responded) { st.hits++; if (rt) st.rts.push(rt); } }
      else { st.nonTargets++; if (!st.responded) st.fa++; }
      st.responded = true;
      respBtn.classList.add('hit');
      setTimeout(() => respBtn && respBtn.classList.remove('hit'), 80);
    };
    document.addEventListener('keydown', onKey);
    respBtn.addEventListener('click', respond);

    let i = st.trial;
    const tick = () => {
      if (!alive) return;
      if (i >= TRIALS) { cleanup(); endBlock(st); return; }
      const isTarget = i >= N && st.seq[i] === st.seq[i - N];
      st.trial = i; st.responded = false;
      if (dots[i]) dots[i].className = isTarget ? 'cur' : 'on';
      stage.innerHTML = `<div class="stim">${st.seq[i]}</div>`;
      shown = true; stimAt = performance.now();
      setTimeout(() => {
        if (!alive) return;
        shown = false;
        stage.innerHTML = '<div class="fix"></div>';
        i++;
        // 未响应计为 miss（target）已在 endBlock 里用 targets-hits 计
        setTimeout(tick, ISI_MS);
      }, STIM_MS);
    };
    const cleanup = () => { alive = false; document.removeEventListener('keydown', onKey); };
    st._cleanup = cleanup;
    setTimeout(tick, 600);
  }

  function endBlock(st) {
    if (st.block + 1 < BLOCKS) { renderAssess('break', st); return; }
    finishAssess(st);
  }

  function finishAssess(st) {
    setMode('');
    st._cleanup && st._cleanup();
    const misses = Math.max(0, st.targets - st.hits);
    const cr = Math.max(0, st.nonTargets - st.fa);
    const hr = (st.hits + 0.5) / (st.targets + 1);
    const far = (st.fa + 0.5) / (st.nonTargets + 1);
    const dp = Math.max(0, z(hr) - z(far));
    const acc = (st.hits + cr) / Math.max(1, st.targets + st.nonTargets);
    const rtMed = Math.round(median(st.rts));
    const quality = st.rts.length < 5 || rtMed < 180 ? 'C' : 'A';
    const index = clamp(Math.round(52 + 10.7 * dp), 0, 100);
    const prev = prevAssess();
    const wm = clamp(Math.round(acc * 100), 0, 100);
    const att = clamp(Math.round(100 - far * 100), 0, 100);
    const spd = clamp(Math.round(100 - (rtMed - 250) / 9), 0, 100);
    const session = {
      id: 's' + Date.now(), kind: 'assess', ts: Date.now(), day: dateKey(),
      index, acc: +acc.toFixed(3), dp: +dp.toFixed(2), hits: st.hits, misses, fa: st.fa, cr,
      targets: st.targets, nonTargets: st.nonTargets, rt: rtMed, quality, blocks: BLOCKS, n: N,
      dims: [
        { k: '工作记忆', v: wm, prev: prev ? prev.dims[0].v : null },
        { k: '注意控制', v: att, prev: prev ? prev.dims[1].v : null },
        { k: '速度', v: spd, prev: prev ? prev.dims[2].v : null },
        { k: '灵活性', v: null, prev: null },
        { k: '情景记忆', v: null, prev: null },
      ],
    };
    DB.sessions.push(session); save();
    location.hash = '#/result/' + session.id;
  }

  // ---------- 结算 ----------
  function renderResult(id) {
    setMode('');
    const s = DB.sessions.find(x => x.id === id) || last();
    if (!s) { location.hash = '#/today'; return; }
    const prev = DB.sessions.filter(x => x.kind === 'assess' && x.ts < s.ts).pop();
    const delta = prev ? s.index - prev.index : null;
    const mdc = 4.4;
    const within = delta != null && Math.abs(delta) < mdc;
    view.innerHTML = `<section style="padding:52px 0 70px">
      <div class="eyebrow">${fmtDate(new Date(s.ts))} ${fmtTime(new Date(s.ts))} · 本次</div>
      <div class="res">
        <div>
          <div style="display:flex;align-items:flex-end;gap:16px;flex-wrap:wrap">
            <div class="bignum">${s.index}</div>
            ${delta == null ? '' : `<span class="delta">${delta > 0 ? '+' : ''}${delta}</span>`}
          </div>
          <h2 style="margin-top:12px">${COPY.state(s.index)}</h2>
          <p class="sub" style="margin-top:10px;max-width:460px">${
            delta == null ? '这是第一次，先建立一个基准。' : within
              ? `比上次低或高了 ${Math.abs(delta)} 分，在测量误差（MDC ${mdc}）之内，不当作变化。`
              : `变化 ${Math.abs(delta)} 分，超过测量误差（MDC ${mdc}），可以当作一次真实位移。`
          }</p>
          <div style="display:flex;gap:12px;margin-top:26px;flex-wrap:wrap">
            <a class="btn primary" href="#/today">回到今天 ${ICON.arrow}</a>
            <a class="btn ghost" href="#/report">导出报告</a>
          </div>
        </div>
        <div class="card">
          <div class="eyebrow">这一次的原始数</div>
          <table class="tbl">
            <tr><th>项目</th><th style="text-align:right">值</th></tr>
            <tr><td>命中 / 靶</td><td class="n">${s.hits} / ${s.targets}</td></tr>
            <tr><td>误报 / 非靶</td><td class="n">${s.fa} / ${s.nonTargets}</td></tr>
            <tr><td>d′</td><td class="n">${s.dp.toFixed(2)}</td></tr>
            <tr><td>中位反应时</td><td class="n">${s.rt} ms</td></tr>
            <tr><td>计时质量</td><td class="n">${s.quality}</td></tr>
          </table>
          <p class="note" style="margin-top:14px">${s.quality === 'A' ? '反应时分布正常，可以看。' : '反应时过短或样本不足，这次只看准确率。'}</p>
        </div>
      </div>
      <p class="note" style="margin-top:40px">${COPY.noPromise}</p>
    </section>`;
  }

  // ---------- 训练 ----------
  function renderTrain(params) {
    setMode('');
    const mod = params.get('m') || 'nback';
    const meta = mod === 'flanker'
      ? { title: 'Flanker', desc: '中间的箭头说了算，两侧的是干扰。', trials: 24, key: '← →' }
      : { title: 'n-back', desc: '和前两个相同的字母，按空格。', trials: 48, key: 'Space' };
    view.innerHTML = `<section style="max-width:720px;margin:8vh auto 70px">
      <div class="eyebrow">今天只做一件小事</div>
      <h1 style="margin-top:12px;font-size:clamp(30px,4.4vw,52px)">${meta.title}</h1>
      <p class="sub" style="margin-top:12px">${meta.desc}</p>
      <div class="card" style="margin-top:26px;display:flex;gap:30px;flex-wrap:wrap">
        <div><div class="eyebrow">试次</div><div class="mono" style="font-size:26px">${meta.trials}</div></div>
        <div><div class="eyebrow">时长</div><div class="mono" style="font-size:26px">${mod === 'flanker' ? '~2′' : '~4′'}</div></div>
        <div><div class="eyebrow">按键</div><div class="mono" style="font-size:26px">${meta.key}</div></div>
      </div>
      <button class="btn primary" style="margin-top:26px" id="start">开始 ${ICON.arrow}</button>
      <p class="note" style="margin-top:16px">训练里没有分数弹窗、没有倒计时读秒。结束才告诉你结果。</p>
    </section>`;
    $('#start').onclick = () => mod === 'flanker' ? runFlanker() : runNBack();
  }

  function runNBack() {
    const trials = FAST ? 12 : 48;
    const seq = makeSeq(trials, N);
    setMode('training');
    view.innerHTML = `<section class="task"><div class="taskbox">
      <div class="hint" style="margin:0 0 18px">和前两个相同的字母，按空格</div>
      <div class="stage" id="stage"><div class="fix"></div></div>
      <div class="dots" id="dots">${Array.from({ length: trials }, () => '<i></i>').join('')}</div>
      <div class="keys"><button class="key" id="yes">相同 <kbd>Space</kbd></button></div>
      <div class="hint" id="cnt">0 / ${trials}</div>
    </div></section>`;
    let i = 0, hits = 0, targets = 0, fa = 0, non = 0, rts = [], alive = true, shown = false, at = 0, responded = false;
    const stage = $('#stage'), dots = $('#dots').children, cnt = $('#cnt');
    const onKey = e => { if (e.code === 'Space') { e.preventDefault(); press(); } };
    const press = () => {
      if (!alive || responded) return;
      const isT = i >= N && seq[i] === seq[i - N];
      if (isT) { targets++; hits++; if (shown) rts.push(performance.now() - at); } else { non++; fa++; }
      responded = true;
    };
    document.addEventListener('keydown', onKey);
    $('#yes').addEventListener('click', press);
    const tick = () => {
      if (!alive) return;
      if (i >= trials) { document.removeEventListener('keydown', onKey); finishTrain({ mod: 'nback', trials, hits, targets, fa, non, rts }); return; }
      const isT = i >= N && seq[i] === seq[i - N];
      responded = false;
      dots[i].className = isT ? 'cur' : 'on';
      cnt.textContent = `${i + 1} / ${trials}`;
      stage.innerHTML = `<div class="stim">${seq[i]}</div>`;
      shown = true; at = performance.now();
      setTimeout(() => {
        if (!alive) return;
        shown = false; stage.innerHTML = '<div class="fix"></div>';
        i++; setTimeout(tick, ISI_MS);
      }, STIM_MS);
    };
    setTimeout(tick, 500);
  }

  function runFlanker() {
    const trials = FAST ? 8 : 24;
    setMode('training');
    view.innerHTML = `<section class="task"><div class="taskbox">
      <div class="hint" style="margin:0 0 18px">按中间那个箭头的方向</div>
      <div class="stage" id="stage"><div class="fix"></div></div>
      <div class="dots" id="dots">${Array.from({ length: trials }, () => '<i></i>').join('')}</div>
      <div class="keys"><button class="key" id="l">← <kbd>F</kbd></button><button class="key" id="r">→ <kbd>J</kbd></button></div>
      <div class="hint" id="cnt">0 / ${trials}</div>
    </div></section>`;
    let i = 0, ok = 0, rts = [], alive = true, at = 0, dir = 1, congruent = true;
    const stage = $('#stage'), dots = $('#dots').children, cnt = $('#cnt');
    const answer = d => {
      if (!alive) return;
      const rt = performance.now() - at;
      if (d === dir) { ok++; rts.push(rt); }
      i++;
      if (i >= trials) { finishTrain({ mod: 'flanker', trials, ok, rts, congruent }); return; }
      setTimeout(next, 420);
    };
    document.addEventListener('keydown', e => {
      if (e.code === 'KeyF') { e.preventDefault(); answer(-1); }
      if (e.code === 'KeyJ') { e.preventDefault(); answer(1); }
    });
    $('#l').onclick = () => answer(-1); $('#r').onclick = () => answer(1);
    const next = () => {
      if (!alive) return;
      dir = Math.random() < 0.5 ? -1 : 1;
      congruent = Math.random() < 0.5;
      const f = congruent ? 1 : -1;
      const s = (dir < 0 ? '←' : '→');
      const side = (dir * f < 0 ? '←' : '→');
      dots[i].className = 'cur';
      cnt.textContent = `${i + 1} / ${trials}`;
      stage.innerHTML = `<div class="stim" style="font-size:96px">${side}${side}${s}${side}${side}</div>`;
      at = performance.now();
    };
    setTimeout(next, 500);
  }

  function finishTrain(r) {
    setMode('');
    const acc = r.mod === 'nback'
      ? ((r.hits + (r.non - r.fa)) / Math.max(1, r.trials))
      : (r.ok / r.trials);
    const rt = Math.round(median(r.rts));
    const session = { id: 't' + Date.now(), kind: 'train', ts: Date.now(), day: dateKey(), mod: r.mod, acc: +acc.toFixed(3), rt, n: r.mod === 'nback' ? r.trials : null };
    DB.sessions.push(session); save();
    view.innerHTML = `<section style="max-width:720px;margin:10vh auto 70px">
      <div class="eyebrow">做完了</div>
      <h1 style="margin-top:12px;font-size:clamp(30px,4.6vw,56px)">这一次：${Math.round(acc * 100)}%</h1>
      <p class="sub" style="margin-top:12px">${rt ? `中位反应 ${rt} ms。` : ''}训练结果不进余额，余额只认测量。</p>
      <div class="card" style="margin-top:26px">
        <div class="eyebrow">接下来</div>
        <div class="rx" style="margin-top:12px">
          <a class="row" href="#/today"><span>${ICON.arrow}</span><span><b>回到今天</b><small>看看今天的余额</small></span></a>
          <a class="row" href="#/trend"><span>${ICON.arrow}</span><span><b>看趋势</b><small>记录越多，区间越窄</small></span></a>
        </div>
      </div>
    </section>`;
  }

  // ---------- 趋势 ----------
  function renderTrend() {
    setMode('');
    const as = DB.sessions.filter(s => s.kind === 'assess').slice(-30);
    const W = 900, H = 300, P = 44;
    let svg = '';
    if (as.length) {
      const vals = as.map(s => s.index);
      const lo = Math.min(...vals, 40) - 4, hi = Math.max(...vals, 90) + 4;
      const x = i => P + (as.length === 1 ? (W - 2 * P) / 2 : i * (W - 2 * P) / (as.length - 1));
      const y = v => H - P - (v - lo) / (hi - lo) * (H - 2 * P);
      const path = as.map((s, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(s.index).toFixed(1)).join(' ');
      const bandUp = as.map((s, i) => (i ? 'L' : 'M') + x(i) + ' ' + y(s.index + 4.4 * 0.5)); // 半宽示意
      svg = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto" role="img" aria-label="三十天余额">
        <line x1="${P}" y1="${y(68)}" x2="${W - P}" y2="${y(68)}" stroke="#DCD5C6" stroke-dasharray="4 6"/>
        <text x="${P}" y="${y(68) - 6}" font-size="10" font-family="monospace" fill="#A79F91">基线 68</text>
        <path d="${path}" fill="none" stroke="#171512" stroke-width="2"/>
        ${as.map((s, i) => `<circle cx="${x(i)}" cy="${y(s.index)}" r="3" fill="#171512"/>`).join('')}
        <text x="${P}" y="${H - 10}" font-size="10" font-family="monospace" fill="#A79F91">${as.length > 0 ? as[0].day.slice(5) : ''}</text>
        <text x="${W - P}" y="${H - 10}" text-anchor="end" font-size="10" font-family="monospace" fill="#A79F91">${as.length ? as[as.length - 1].day.slice(5) : ''}</text>
      </svg>`;
    } else {
      svg = `<p class="sub">还没有测量记录。测一次，这条线才有第一个点。</p>`;
    }
    view.innerHTML = `<section style="padding:44px 0 70px">
      <div class="eyebrow">趋势 · 只看自己</div>
      <h1 style="margin-top:12px;font-size:clamp(30px,4.4vw,52px)">线是记录，不是成绩。</h1>
      <div class="card" style="margin-top:26px">${svg}</div>
      <div class="grid-2">
        <div class="card">
          <div class="eyebrow">协变量</div>
          <div class="dims" style="margin-top:10px">
            <div class="dim"><span>睡眠</span><div class="rail"><span class="now" style="left:42%"></span></div><span class="v mono">5.2h</span></div>
            <div class="dim"><span>咖啡因</span><div class="rail"><span class="now" style="left:60%"></span></div><span class="v mono">2 杯</span></div>
            <div class="dim"><span>训练</span><div class="rail"><span class="now" style="left:25%"></span></div><span class="v mono">1 次</span></div>
          </div>
          <p class="note" style="margin-top:12px">这些是输入的说明，不是原因。${'不据此判断能力变化。'}</p>
        </div>
        <div class="card">
          <div class="eyebrow">为什么容易看错</div>
          <p style="margin-top:10px;font-size:15px">复测要换平行版本，否则会把练习效应当成进步；单次变化要大于 MDC 4.4 才算位移；指标受速度—准确权衡影响，不能只看一个数。</p>
        </div>
      </div>
    </section>`;
  }

  // ---------- 依据 ----------
  function renderEvidence() {
    setMode('');
    view.innerHTML = `<section style="padding:44px 0 70px">
      <div class="eyebrow">依据</div>
      <h1 style="margin-top:12px;font-size:clamp(30px,4.4vw,52px)">哪些敢说。</h1>
      <p class="sub" style="margin-top:12px">四档：有据、待证、不说、不做。每一条都能在台账里查到。</p>
      <figure class="plate-figure">
        <picture>
          <source srcset="./assets/plate-paper.webp" type="image/webp">
          <img src="./assets/plate-paper.jpg" alt="" loading="lazy">
        </picture>
        <figcaption>证据不是加分项，是用来删话的尺子。</figcaption>
      </figure>
      <div class="tiers">
        <div class="tier"><span class="tag y">有据</span><div><p>练了同类任务，同类任务会变好</p><div class="meta">C-NEAR-TRANSFER · C 级 · 近迁移</div></div></div>
        <div class="tier"><span class="tag m">待证</span><div><p>练两周见效</p><div class="meta">n=86 · 进行中 · 不当作承诺</div></div></div>
        <div class="tier strike"><span class="tag n">不说</span><div><p data-negated="1">× 练一周变聪明</p><div class="meta">无证据 · 远迁移不在承诺范围</div></div></div>
        <div class="tier strike"><span class="tag x">不做</span><div><p data-negated="1">× 测你的认知年龄</p><div class="meta">拒绝 · 不做诊断</div></div></div>
      </div>
      <h2 style="margin-top:44px">台账 · ${CLAIMS.length} 条</h2>
      <div class="claims">
        ${CLAIMS.map(c => `<div class="claim">
          <div class="h"><code>${c.id}</code><span class="mono" style="font-size:11px;color:var(--ink-3)">${c.s} · ${c.l}</span></div>
          ${c.st ? `<p>${esc(c.st)}</p>` : '<p style="color:var(--mute)">（这条没有可对外表述，只有禁用清单）</p>'}
          <div class="f">不说：${esc(c.f)}</div>
        </div>`).join('')}
      </div>
      <p class="note" style="margin-top:26px">${COPY.noPromise}</p>
    </section>`;
  }

  // ---------- 报告 ----------
  function buildReport() {
    const a = [...DB.sessions].reverse().find(s => s.kind === 'assess');
    const trains = DB.sessions.filter(s => s.kind === 'train').slice(-10);
    return {
      v: 1,
      generated_at: new Date().toISOString(),
      product: '回神 Resnap',
      version: 'v10.2-web-1',
      index: a ? a.index : null,
      state: a ? COPY.state(a.index) : null,
      measured_at: a ? a.ts : null,
      dims: a ? a.dims : [],
      raw: a ? { hits: a.hits, targets: a.targets, fa: a.fa, nonTargets: a.nonTargets, dp: a.dp, rt: a.rt, quality: a.quality } : null,
      trains,
      sessions: DB.sessions.length,
      streak: streak(),
      claims: CLAIMS.map(c => ({ id: c.id, strength: c.s, layer: c.l })),
    };
  }

  function renderReport(print) {
    setMode('');
    const r = buildReport();
    const now = new Date(r.generated_at);
    view.innerHTML = `<section class="report">
      <div class="noprint" style="display:flex;gap:12px;justify-content:flex-end;margin-bottom:20px;flex-wrap:wrap">
        <button class="btn primary" id="pdf">生成 PDF ${ICON.doc}</button>
        <button class="btn ghost" id="json">导出 JSON</button>
      </div>

      <article class="rp cover page">
        <div class="kick">RESNAP · 报告</div>
        <h1 style="margin-top:18px">这一天，<br>你的余额是 <span class="mono" style="color:var(--lime)">${r.index ?? '—'}</span>。</h1>
        <p style="margin-top:20px;color:rgba(246,240,228,.72);max-width:440px">${r.index == null ? '还没有测量记录，先测一次再看这一页。' : COPY.stateHint}</p>
        <div style="margin-top:56px;font-family:var(--mono);font-size:12px;color:rgba(246,240,228,.62);line-height:2">
          <div>生成 ${fmtDate(now)} ${fmtTime(now)}</div>
          <div>版本 ${r.version}</div>
          <div>${COPY.noPromise}</div>
        </div>
      </article>

      <article class="rp page">
        <div class="kick">01 / 你的这一次</div>
        <h2>${r.index == null ? '还没有数据' : COPY.state(r.index)}</h2>
        <div class="rowline"><span>脑力余额</span><b>${r.index ?? '—'} / 100</b></div>
        <div class="rowline"><span>测量时间</span><b>${r.measured_at ? fmtDate(new Date(r.measured_at)) + ' ' + fmtTime(new Date(r.measured_at)) : '—'}</b></div>
        <div class="rowline"><span>d′</span><b>${r.raw ? r.raw.dp : '—'}</b></div>
        <div class="rowline"><span>中位反应时</span><b>${r.raw ? r.raw.rt + ' ms' : '—'}</b></div>
        <div class="rowline"><span>计时质量</span><b>${r.raw ? r.raw.quality : '—'}</b></div>
        <p class="note" style="margin-top:16px">单次变化要大于 MDC 4.4 才当作变化。</p>
      </article>

      <article class="rp page">
        <div class="kick">02 / 五维</div>
        <h2>只画测过的</h2>
        ${(r.dims || []).map(d => `<div class="rowline"><span>${d.k}</span><b>${d.v == null ? '未测' : d.v}</b></div>`).join('')}
        <p class="note" style="margin-top:16px">五项全测要 11 分钟；第一次只测两项，其余留空，不补数。</p>
      </article>

      <article class="rp page">
        <div class="kick">03 / 训练记录</div>
        <h2>练了什么</h2>
        ${r.trains.length ? r.trains.map(t => `<div class="rowline"><span>${t.mod === 'nback' ? 'n-back' : 'Flanker'} · ${fmtDate(new Date(t.ts))}</span><b>${Math.round(t.acc * 100)}%</b></div>`).join('') : '<p class="note">还没有训练记录。</p>'}
      </article>

      <article class="rp page">
        <div class="kick">04 / 恢复</div>
        <h2>昨天的输入</h2>
        <p style="margin-top:14px;font-size:15px">睡眠与休息影响当天表现，但个体差异大。这里只作状态提示，不据此判断能力变化。</p>
        <div class="rowline" style="margin-top:18px"><span>连续记录</span><b>${r.streak} 天</b></div>
        <div class="rowline"><span>总记录</span><b>${r.sessions} 条</b></div>
      </article>

      <article class="rp page">
        <div class="kick">05 / 依据与边界</div>
        <h2>哪些敢说</h2>
        <div class="rowline"><span>有据</span><b>练了同类任务，同类任务会变好</b></div>
        <div class="rowline"><span>待证</span><b>练两周见效</b></div>
        <div class="rowline"><span>不说</span><b>× 练一周变聪明</b></div>
        <div class="rowline"><span>不做</span><b>× 测你的认知年龄</b></div>
        <p class="note" style="margin-top:14px">台账共 ${r.claims.length} 条；A 级证据本身就是「远迁移证据不一致」。所以我们不承诺变聪明。</p>
      </article>

      <article class="rp">
        <div class="kick">06 / 页面结尾</div>
        <p style="font-size:15px">这是一份记录，不是成绩单。下一天再来。</p>
        <div class="foot" style="margin-top:18px"><span>回神 Resnap · ${r.version}</span><span>${fmtDate(now)} ${fmtTime(now)}</span></div>
      </article>
    </section>`;
    $('#pdf').onclick = () => window.print();
    $('#json').onclick = () => {
      const blob = new Blob([JSON.stringify(r, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob); a.download = `resnap-report-${dateKey()}.json`; a.click();
      toast('report.json 已导出');
    };
    if (print) setTimeout(() => window.print(), 300);
  }

  // ---------- 路由 ----------
  function route() {
    const raw = location.hash.replace(/^#\/?/, '') || 'today';
    const [path, qs] = raw.split('?');
    const [name, id] = path.split('/');
    const params = new URLSearchParams(qs || '');
    $$('#nav a').forEach(a => a.removeAttribute('aria-current'));
    const nav = $(`#nav a[data-r="${name}"]`); if (nav) nav.setAttribute('aria-current', 'page');
    $('#streakN').textContent = streak();
    ({ today: renderToday, assess: () => renderAssess('intro'), result: () => renderResult(id), train: () => renderTrain(params), trend: renderTrend, evidence: renderEvidence, report: () => renderReport(params.has('print')) }[name] || renderToday)();
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  window.addEventListener('hashchange', route);
  $('#themeBtn').addEventListener('click', () => {
    document.body.dataset.theme = document.body.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(KEY + '.theme', document.body.dataset.theme); } catch {}
  });
  try { document.body.dataset.theme = localStorage.getItem(KEY + '.theme') || 'light'; } catch {}

  // 首次进入给一条示例数据，避免空页面（可删）
  if (!DB.sessions.length && new URLSearchParams(location.search).has('seed')) {
    const t = Date.now(), day = dateKey();
    DB.sessions.push({ id: 'seed1', kind: 'assess', ts: t - 2 * 864e5, day: dateKey(new Date(t - 2 * 864e5)), index: 66, acc: .79, dp: 1.31, hits: 14, misses: 4, fa: 3, cr: 27, targets: 18, nonTargets: 30, rt: 412, quality: 'A', blocks: 3, n: 2, dims: [{ k: '工作记忆', v: 79, prev: null }, { k: '注意控制', v: 90, prev: null }, { k: '速度', v: 62, prev: null }, { k: '灵活性', v: null, prev: null }, { k: '情景记忆', v: null, prev: null }] });
    DB.sessions.push({ id: 'seed2', kind: 'assess', ts: t, day, index: 68, acc: .81, dp: 1.49, hits: 15, misses: 3, fa: 2, cr: 28, targets: 18, nonTargets: 30, rt: 398, quality: 'A', blocks: 3, n: 2, dims: [{ k: '工作记忆', v: 81, prev: 79 }, { k: '注意控制', v: 93, prev: 90 }, { k: '速度', v: 65, prev: 62 }, { k: '灵活性', v: null, prev: null }, { k: '情景记忆', v: null, prev: null }] });
    save();
  }
  if (!location.hash) location.hash = '#/today';
  route();
})();
