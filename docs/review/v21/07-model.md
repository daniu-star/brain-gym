# 回神 Resnap · v21 AI/模型链路复核（只读）

范围：facts→prompt→模型→validate→fallback→AiEvent→05-ai 上屏。方法：读码 + FastAPI TestClient 临时库 + Gemini 对抗 3 组（违规/绕过/合规）。
路径：services_ai.py/services.py/models.py=`apps/api/app/`；routers/ai.py=`apps/api/app/routers/`；ai.js=`apps/web/src/views/`；api.js/main.js=`apps/web/src/`；layout.js=`apps/web/src/core/`；docs 同文件名。
结论：4 P0 + 7 P1 + 4 P2；红线指标目前不可作为放行依据。

【P0】结论/医疗/「必须带可能」未强制：validate 只查 11 个禁用词子串+数字白名单；实测「你的记忆力下降了。」「建议尽快就医。」「这可能是认知障碍的早期信号。」「你今天的表现和睡眠有关。」（无「可能」）全 PASS｜证据：services_ai.py:159-179（仅 L173-175 词表、L176-178 数字）、:110-111；PRD-健脑房.md:373；Gemini 3 条违规 2 条 PASS｜建议修法：词表补「就医/医院/医生/ADHD/认知年龄/障碍/下降/衰退/诊断/治疗/筛查/证明/实质性」；因果/归因句必须含「可能/也许/不一定/尚不能确定」否则整段 block；加对抗集回归。

【P0】数字口径只抓 ASCII 数字、只比值不看单位/语境：83%、+6.4、MDC 四点四、六小时四十分、十二月十四日、近两周三次全放行；dim 100 当「比上次高 100 分」、周计数 3 当「高 3 分」、delta 方向反了也放行｜证据：services_ai.py:99-101、:182-184（`\d+(?:\.\d+)?`）；PRD-健脑房.md:372；实测 5 类 PASS｜建议修法：抽取覆盖中文数字/百分号/正负号/日期并归一化；数字须命中 fact 的 value+unit（分/次/天不可互换）；dim 不得作 delta；中文数字转阿拉伯后同校验。

【P0】负 delta 事实不可引用：allowed 存 '-4'、_numbers 只取 '4'，模型照抄「与上次相差 -4」即被判未授权；|d|≥4.4 时 fallback 含「4.4」且不在 allowed，校验失败后仍由 ai_check 原样返回上屏｜证据：services_ai.py:78-79、:99-101、:150-155；routers/ai.py:106-113；test_ai.py:103-106 只测 d=+4｜建议修法：allowed 加 abs(value) 并统一 ±；fallback 去掉 4.4 字样（用 F-DELTA note/「超过门槛」）；补 d=-4、+7、+8 与 no-key 单测。

【P0】红线分母可被客户端伪造：model_attempted 由前端传，false 时任意违规句记 rule 且响应仍 source:"model"（实测「你的记忆力下降了，建议就医」→200/ok/0 problems）；超时/空返回/坏 JSON/401/429/422 全记 rule 或直接不入账；正常路径无 BYOK 入口→willCallModel 恒 false→attempted 恒 0｜证据：routers/ai.py:44、:97-100、:114-115；ai.js:90-96、:99-113；main.js:218；实测 422 五例 attempted=0｜建议修法：模型调用与判定收归服务端（或服务端签发 attempt id）；false 但 sentences 非空记 rule_suspect；网络/解析/422 记 failed 纳入分母；BYOK 入口进正常设置页。

【P1】eids 只查是否在 allowed_eids：空 eids 通过，「建议就医」可挂 F-STATUS、「记忆力下降」可挂 F-INDEX；prompt 规则 3「每句必须列 eid」无代码强制｜证据：services_ai.py:164-172、ai.js:38；Gemini 3 条 eids=[] 或 F-STATUS 均 PASS｜建议修法：每句 eids 非空且按 kind 限定（STATUS/QUALITY 只配状态句，INDEX/DELTA 只配数字/变化句）；或加句-事实 entailment；空 eids 直接 block。

【P1】prompt 只喂「eid: text」，note/门槛 4.4/date/allowed_numbers/claims status 全不给模型；模型不知道「正常区间/误差范围」，会自行推断门槛（Gemini evade 第 2 条「越过了门槛」PASS）；规则 fallback 反而带 note｜证据：ai.js:42-43、services_ai.py:67-79、:93-95；PRD-健脑房.md:287｜建议修法：事实行带 note/unit/allowed；prompt 限定「只能逐字用 text 与 note，不得推断门槛/正常区间」；claims 带 status，assumed 只能作背景。

【P1】40 字/句只在 prompt，服务端允许 200 字×3，前端 join('') 无截断：66:172 定宽 554×172、26px/lh43，原型 82 字=4 行；3×40=120 字≈258px，3×200=600 字≈1247px，覆盖 66:173(y620)/66:176(y706) 并被 900px 屏裁切｜证据：ai.js:36、:74；routers/ai.py:34；layout.js:2227-2240；copy-micro.md:151（≤22 字）｜建议修法：prompt/validate 统一 ≤22 字/句，Sentence.text max_length=22；前端 paint 加 max-height/clamp+省略；单测 200×3 必拒。

【P1】失败率先取 limit 再统计：默认 20 条窗口，21 条时最早 blocked 被挤出→0%；n=20 单次被拦=5% 即报警，19 次 5.26% 不报警；admin 用 200 阈值｜证据：routers/ai.py:127-133、:141、:162；实测三组｜建议修法：按 24h/7d 全量 count 不截断；n≥200（至少 50）才判红线；端上/运维同阈值；返回窗口与 n；补滑动测试。

【P1】JSON 兜底：askModel 只查 Array.isArray，逐句 text/eids 类型长度不校验；结构不符→Pydantic 422→无 AiEvent（实测 5 类 422 attempted=0）；模型直连 fetch 无 AbortController/超时；空数组 [] 会当 model 成功（0 句）｜证据：ai.js:46-65；routers/ai.py:33-45；实测｜建议修法：客户端逐句校验并丢弃坏句；解析/空返回也发 modelAttempted:true 让服务端记 failed；askModel 加 8s abort；服务端 422 转 failed 事件。

【P1】BYOK 仅 ?debug=1 出现（正常路径无入口、无 /me/ai 设置页）；Key 明文 localStorage resnap.byok，endpoint 可填任意 URL 并 Bearer 发送；模型直连 payload 仅 system+facts（无 anon_key/原始试次/设备），anon_key 只发自家 /me/*；与 PRD「IndexedDB+WebCrypto AES-GCM/设置·高级」不符｜证据：main.js:218、:232-245；ai.js:14-26、:46-58；PRD-健脑房.md:374、:687；PRD-v2.0.md:358；ENGINEERING.md:130｜建议修法：正常设置页入口；WebCrypto AES-GCM 存 IndexedDB；endpoint 白名单/仅 https+二次确认；Key 只回显后 4 位；同步注释文档。

【P1】fallback 文案非语料：STATUS_HINT/QUALITY_HINT 无出处；propose「这次余额 83，状态词是『透』」「先当没变」现编，且与语料「先别下结论」相反；「AI 说·不是测量结果」标签未实现；「依据 3 条」写死｜证据：services_ai.py:21-32、:127-155；copy-micro.md:137、:173；PRD-健脑房.md:287；layout.js:2143-2266（05-ai 无「AI 说」文本节点）｜建议修法：fallback 逐条映射 copy-micro（变化不显著/单次波动/无 Key/质量 C）；加「AI 说」常驻标签；「依据 N 条」按 eids 动态；文案 CI 扫描禁自造。

【P2】来源标识失真：paint 里 list.source ?? 'rule' 对数组恒 undefined→data-source 恒 rule 且全仓库无消费方；ai_check 在 model_attempted=false 时仍返回 source:"model"；前端/埋点无法区分模型与规则｜证据：ai.js:75、:114；routers/ai.py:97-100、:114-115；grep data-source 仅 ai.js:75｜建议修法：paint 接收 {list,source} 并写 data-source；ok 但 rule 时返回 source:"rule"；加「AI 说/规则文案」可见标识；E2E 断言 source。

【P2】成本/重试放大：每次进入 05-ai 都调模型（无缓存/去重/节流），facts+check 两次请求；单次输入 685 字符≈0.7k tokens（fixture：claim 205+事实 265+规则 676），check POST 8s+5xx/429 重试 2 次而服务端不认 Idempotency-Key→重复 AiEvent；无 token 用量记录；max_tokens 300 对 3×22 字过宽｜证据：ai.js:32-58、:68-114；api.js:8-9、:49-68；routers/ai.py:88-104｜建议修法：facts hash 缓存+同日复用；check 幂等键落库去重；模型 8s abort+最多 1 次重试；AiEvent 记 token；max_tokens 收到 120。

【P2】/admin/ai/health 无鉴权（返回全局 model/blocked/rule 计数），/me/ai/events 用 query anon_key 可枚举；problems/eid 无长度上限，实测 50KB eid 入库并回显（problems[0] 长 50010）｜证据：routers/ai.py:102-103、:142-144、:148-162；main.py:38-50；实测｜建议修法：admin 加 token/IP allowlist；events 改 POST/签名；eid 正则 ≤16 字；problems 每条截 200 字、总数 ≤6；CORS 收紧。

【P2】事实口径不一致：F-INDEX/F-DELTA 用 _latest_two（不限 quality、不按天去重，可拿 C 级/同日重测算 delta），F-WEEK 用 recent_points（排除 C、一天一次）→「与上次相差」可能与无效读数比；quality C 仍出 F-INDEX 数值｜证据：routers/ai.py:48-58、:64-70；services_ai.py:184-202；services.py:130-133｜建议修法：_latest_two 复用 recent_points 口径；C 级快照只出 F-QUALITY，不出 F-INDEX/DELTA；补同日两次/C 级用例。
