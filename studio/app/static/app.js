/* 铁证 IronProof · Online AI Preview v0.3 — 前端交互（无依赖）
 *
 * 模式：
 *  - 在线 AI 版（/api/meta 的 ai.mode=live）：调用 /api/ai/d4、/api/ai/report 经 OpenCSG 网关实时生成，
 *    读取 /api/ledger 展示实时账本；经 G3 签批的 8D 草稿可导出 DRAFT DOCX
 *    （/api/reports/{report_id}/docx）；所有模型文本先经 esc() 转义再渲染。
 *  - 静态示例（GitHub Pages 等无后端环境）：自动降级，禁用 AI 按钮与导出，仅展示内置虚构示例。
 */
(function () {
  'use strict';

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function setText(sel, text) {
    var el = typeof sel === 'string' ? $(sel) : sel;
    if (el) el.textContent = text;
  }
  function fmtTokens(value) {
    var n = Number(value || 0);
    if (!isFinite(n)) n = 0;
    if (n >= 1000000) return (n / 1000000).toFixed(2) + 'M';
    if (n >= 1000) return (n / 1000).toFixed(1) + 'k';
    return String(Math.round(n));
  }
  function fmtCny(value) {
    var n = Number(value || 0);
    if (!isFinite(n)) n = 0;
    if (n === 0) return '¥0';
    if (n >= 1) return '¥' + n.toFixed(2);
    return '¥' + n.toFixed(4);
  }
  function fmtSec(ms) {
    var n = Number(ms || 0);
    if (!isFinite(n) || n < 0) n = 0;
    return (n / 1000).toFixed(1) + 's';
  }
  function fmtTime(iso) {
    var d = iso ? new Date(iso) : new Date();
    if (isNaN(d.getTime())) return '';
    return pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
  }

  /* ------------------------------------------------------------------
   * 0. 运行状态
   * ------------------------------------------------------------------ */
  var state = {
    mode: 'unknown',        // unknown | live | offline
    meta: null,
    busy: false,            // D4 / 8D 请求进行中
    busyKind: '',           // '' | 'd4' | 'report'
    ledgerLoading: false,
    ledgerLoaded: false,
    hypotheses: null,       // 实时 D4 校验后的假设（null = 内置静态示例）
    d4Id: null,
    picked: null,
    g3Signed: false,
    g3Gap: false,
    reports: {},            // lang -> { report, ai, gate, reportId, exportUrl, generatedAt }
    reportLang: 'zh',
    reportNotice: null      // { text, tone }
  };

  function isLive() { return state.mode === 'live'; }

  /* ------------------------------------------------------------------
   * 1. 示例倒计时：从 13:42:08 开始每秒递减（纯前端演示，非真实案件）
   * ------------------------------------------------------------------ */
  var TOTAL_SECONDS = 24 * 3600;
  var remaining = 13 * 3600 + 42 * 60 + 8;
  var heroTime = $('#hero-countdown');
  var wbTime = $('#wb-countdown');
  var heroRing = $('#hero-ring');
  var RING_CIRCUMFERENCE = 2 * Math.PI * 92; // r=92

  function fmtCountdown(sec) {
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = sec % 60;
    return pad(h) + ':' + pad(m) + ':' + pad(s);
  }
  function tick() {
    remaining = remaining > 0 ? remaining - 1 : 0;
    var text = fmtCountdown(remaining);
    if (heroTime) heroTime.textContent = text;
    if (wbTime) wbTime.textContent = text;
    if (heroRing) {
      heroRing.style.strokeDasharray = String(RING_CIRCUMFERENCE);
      heroRing.style.strokeDashoffset = String(RING_CIRCUMFERENCE * (1 - remaining / TOTAL_SECONDS));
    }
  }
  tick();
  setInterval(tick, 1000);

  /* ------------------------------------------------------------------
   * 2. 面板切换（顶部标签 / 左侧 8D 步骤）
   * ------------------------------------------------------------------ */
  var tabs = $$('.wb-tab');
  var panels = $$('.wb-panels .panel, .wb-main > .panel');
  var wfButtons = $$('#wf button');
  var PANEL_TO_STAGE = { card: 'D2', evidence: 'D2', rootcause: 'D4', report: 'D5', ledger: 'D8' };

  function setPanel(panelName, stage) {
    panels.forEach(function (p) {
      p.classList.toggle('is-active', p.getAttribute('data-panel') === panelName);
    });
    tabs.forEach(function (t) {
      t.classList.toggle('is-active', t.getAttribute('data-panel') === panelName);
    });
    var targetStage = stage || PANEL_TO_STAGE[panelName];
    wfButtons.forEach(function (b) {
      b.classList.toggle('is-current', b.getAttribute('data-stage') === targetStage);
    });
  }

  tabs.forEach(function (t) {
    t.addEventListener('click', function () {
      setPanel(t.getAttribute('data-panel'));
      if (t.getAttribute('data-panel') === 'ledger' && isLive()) loadLedger(true);
    });
  });
  wfButtons.forEach(function (b) {
    b.addEventListener('click', function () {
      setPanel(b.getAttribute('data-panel'), b.getAttribute('data-stage'));
      if (b.getAttribute('data-panel') === 'ledger' && isLive()) loadLedger(true);
    });
  });

  /* ------------------------------------------------------------------
   * 3. 证据台账 + 源文件定位查看器（内置虚构示例）
   * ------------------------------------------------------------------ */
  var EVIDENCE = {
    'E-01': {
      file: 'k01_complaint.eml · 正文第 2 段',
      kind: '邮件',
      html:
        '<h5>韩文原文（示例）</h5>' +
        '<div class="email">' +
          '<div class="email-head"><b>보낸 사람:</b> K Mobility 구매품질팀 &lt;quality@k-mobility.example&gt;<br><b>제목:</b> [긴급] 시트 프레임 용접부 균열 클레임</div>' +
          '<div class="email-body ko">' +
            '<p>안녕하세요. K Mobility 품질팀입니다.</p>' +
            '<p>최근 입고분(배치 LOT-2612-A) 시트 프레임 용접부에서 <span class="hl-red">균열 37EA</span>(입고 1,200EA 중)이 확인되었습니다. <span class="hl-mark">24시간 이내 봉쇄 조치</span>, 48시간 이내 초기 8D 제출을 요청드립니다.</p>' +
            '<p>사진 3장을 첨부합니다. 회신 부탁드립니다.</p>' +
          '</div>' +
        '</div>' +
        '<h5 style="margin-top:12px">中文翻译（供工程师核对）</h5>' +
        '<p>来料批次 LOT-2612-A 的座椅骨架焊缝发现开裂 <span class="hl-red">37 件</span>（共 1,200 件），请于 <span class="hl-mark">24 小时内完成围堵</span>、48 小时内提交初版 8D。</p>' +
        '<div class="src-meta">定位键：email_part = body.p2 · 客户名/邮箱均为虚构 · 原文与译文对照展示，冲突不覆盖</div>'
    },
    'E-02': {
      file: 'k01_inspection.xlsx · Sheet1!D14',
      kind: '表格',
      html:
        '<h5>检验汇总表（示例）</h5>' +
        '<table class="xl">' +
          '<thead><tr><th>行</th><th>A 项目</th><th>B 值</th><th>C 明细</th><th>D 汇总</th></tr></thead>' +
          '<tbody>' +
            '<tr><td class="mono">11</td><td>检验批次</td><td class="mono">LOT-2612-A</td><td></td><td></td></tr>' +
            '<tr><td class="mono">12</td><td>投入数</td><td class="mono">1200</td><td></td><td></td></tr>' +
            '<tr><td class="mono">13</td><td>缺陷现象</td><td>焊缝开裂</td><td></td><td></td></tr>' +
            '<tr><td class="mono">14</td><td>不良数</td><td class="mono">37（巡检明细）</td><td>=SUM 明细</td><td class="mono cell-hl">42</td></tr>' +
            '<tr><td class="mono">15</td><td>差异</td><td class="mono">+5</td><td></td><td></td></tr>' +
          '</tbody>' +
        '</table>' +
        '<div class="src-meta"><b>冲突：</b>邮件正文 37 件（E-01）与检验表汇总 42 件（D14）不一致。铁证并列展示并标记冲突，等待人工核实，不自动覆盖。</div>'
    },
    'E-03': {
      file: 'k01_photos/photo_2.jpg · 裂纹区',
      kind: '图片',
      html:
        '<div class="photo">' +
          '<svg viewBox="0 0 360 190" role="img" aria-label="示意：焊缝处的裂纹">' +
            '<defs>' +
              '<linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8E9AA6"/><stop offset="1" stop-color="#5C6773"/></linearGradient>' +
              '<linearGradient id="metal2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#B7C0C9"/><stop offset="1" stop-color="#6E7984"/></linearGradient>' +
            '</defs>' +
            '<rect width="360" height="190" fill="#1B2229"/>' +
            '<rect x="26" y="40" width="240" height="54" rx="6" fill="url(#metal2)" transform="rotate(-4 146 67)"/>' +
            '<rect x="92" y="96" width="242" height="58" rx="6" fill="url(#metal)" transform="rotate(3 213 125)"/>' +
            '<g fill="#E9EEF2" opacity=".92">' +
              '<circle cx="140" cy="94" r="5"/><circle cx="160" cy="93" r="5"/><circle cx="180" cy="93" r="5"/><circle cx="200" cy="94" r="5"/><circle cx="220" cy="95" r="5"/><circle cx="240" cy="96" r="5"/><circle cx="260" cy="97" r="5"/>' +
            '</g>' +
            '<path d="M232 88 l10 9 l-7 8 l12 7 l-6 9 l11 8" fill="none" stroke="#FF5A4F" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>' +
            '<ellipse cx="244" cy="112" rx="36" ry="30" fill="none" stroke="#FF5A4F" stroke-width="1.6" stroke-dasharray="5 4"/>' +
            '<rect x="284" y="86" width="62" height="22" rx="4" fill="#FF5A4F"/>' +
            '<text x="315" y="101" text-anchor="middle" font-size="12" font-weight="700" fill="#fff" font-family="sans-serif">裂纹区</text>' +
            '<text x="22" y="176" font-size="11" fill="rgba(255,255,255,.55)" font-family="monospace">photo_2.jpg · 示例示意图（非真实照片）</text>' +
          '</svg>' +
        '</div>' +
        '<div class="src-meta">定位键：image bbox (x=0.62, y=0.58, w=0.18, h=0.16) · 观察结论：焊点边缘可见裂纹 → 仅证明「现象」，不能直接断言根因</div>'
    },
    'E-04': {
      file: 'k01_photos/photo_3.jpg · 批次标签',
      kind: '图片',
      html:
        '<div class="batch-label"><span>物料标签 · 示例</span><b>LOT-2612-A</b><span>座椅骨架 后排左侧 ｜ 2026-12-21 ｜ 夜班 ｜ 数量 300</span></div>' +
        '<div class="src-meta">定位键：image bbox 标签区域 · OCR 文本与标签一致 · 用于批次追溯与围堵范围界定</div>'
    },
    'E-05': {
      file: 'k01_inspection.xlsx · Sheet2!B7 / B9',
      kind: '表格',
      html:
        '<h5>巡检记录 · 焊接参数（示例）</h5>' +
        '<table class="xl">' +
          '<thead><tr><th>行</th><th>A 时间</th><th>B 电流（kA）</th><th>C 下限</th><th>D 判定</th></tr></thead>' +
          '<tbody>' +
            '<tr><td class="mono">6</td><td class="mono">00:12</td><td class="mono">8.6</td><td class="mono">8.2</td><td>正常</td></tr>' +
            '<tr><td class="mono">7</td><td class="mono">02:14</td><td class="mono cell-hl">7.8</td><td class="mono">8.2</td><td><span class="hl-red">低于下限</span></td></tr>' +
            '<tr><td class="mono">8</td><td class="mono">03:05</td><td class="mono">8.5</td><td class="mono">8.2</td><td>正常</td></tr>' +
            '<tr><td class="mono">9</td><td class="mono">04:36</td><td class="mono cell-hl">8.0</td><td class="mono">8.2</td><td><span class="hl-red">低于下限</span></td></tr>' +
          '</tbody>' +
        '</table>' +
        '<div class="src-meta">2 条电流异常可支持「焊接参数波动」假设，但缺少焊机编号与完整日志 → 标记「待核」，不单独作为根因结论。</div>'
    },
    'E-06': {
      file: 'k01_8d_history_2025.pdf · p.3',
      kind: 'PDF',
      html:
        '<div class="pdf-card"><small>2025-08 · 历史 8D · 第 3 页</small><b>某车型后排座椅骨架焊缝虚焊</b><p><b>根因：</b>点焊夹具定位偏（定位销磨损），焊接位置偏移导致局部虚焊。<br><b>对策：</b>更换定位销；点检频次加倍；PFMEA 探测度调整。</p></div>' +
        '<div class="pdf-card"><small>2025-11 · 历史 8D · 第 2 页</small><b>靠背骨架焊点强度不足</b><p><b>根因：</b>电极帽磨损。<br><b>对策：</b>修磨周期缩短；电极帽寿命管理。</p></div>' +
        '<div class="src-meta">定位键：page=3, paragraph=2 · 内置虚构相似历史案例（相似度 0.82 / 0.64 为演示值；向量与关键词检索列入正式版，非已调用 rerank）</div>'
    }
  };

  var EV_SHORT = {
    'E-01': '邮件 · 第2段',
    'E-02': '检验表 · Sheet1!D14',
    'E-03': '照片2 · 裂纹区',
    'E-04': '照片3 · 批次标签',
    'E-05': '巡检电流',
    'E-06': '历史 8D · p.3'
  };

  var EV_FILES = {
    'E-01': 'static/demo/k01/k01_complaint.eml',
    'E-02': 'static/demo/k01/k01_inspection.xlsx',
    'E-03': 'static/demo/k01/k01_photos/photo_2.jpg',
    'E-04': 'static/demo/k01/k01_photos/photo_3.jpg',
    'E-05': 'static/demo/k01/k01_inspection.xlsx',
    'E-06': 'static/demo/k01/k01_8d_history_2025.pdf'
  };

  var srcViewer = $('#src-viewer');
  var evRows = $$('.ev-row');

  function renderEvidence(id) {
    var d = EVIDENCE[id];
    if (!d || !srcViewer) return;
    var link = EV_FILES[id]
      ? '<a class="src-dl" href="' + esc(EV_FILES[id]) + '" download title="下载虚构演示源文件，核对定位键">下载源文件 ↗</a>'
      : '';
    srcViewer.innerHTML =
      '<div class="src-head"><span class="mono">' + esc(d.file) + '</span><span class="src-kind">' + esc(d.kind) + '</span>' + link + '</div>' +
      '<div class="src-body">' + d.html + '</div>';
    evRows.forEach(function (r) {
      r.classList.toggle('is-active', r.getAttribute('data-ev') === id);
    });
  }

  function openEvidence(id) {
    if (!EVIDENCE[id]) return;
    setPanel('evidence', 'D2');
    renderEvidence(id);
    var panel = $('.panel[data-panel="evidence"]');
    if (panel && panel.scrollIntoView) {
      var rect = panel.getBoundingClientRect();
      if (rect.top < 0 || rect.top > window.innerHeight * 0.6) {
        panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }
  }

  document.addEventListener('click', function (e) {
    var chip = e.target.closest ? e.target.closest('[data-ev]') : null;
    if (chip) {
      e.preventDefault();
      openEvidence(chip.getAttribute('data-ev'));
    }
  });
  renderEvidence('E-01');

  /* ------------------------------------------------------------------
   * 4. 状态文案 / 通用 UI 辅助
   * ------------------------------------------------------------------ */
  var heroBar = $('#preview-bar');
  var d4Badge = $('#d4-ai-badge');
  var d4Status = $('#d4-ai-status');
  var d4AiMeta = $('#d4-ai-meta');
  var d4Notes = $('#d4-notes');
  var reportBadge = $('#report-ai-badge');
  var reportStatus = $('#report-ai-status');
  var reportAiMeta = $('#report-ai-meta');
  var reportNotes = $('#report-notes');
  var draftStamp = $('#draft-stamp');
  var draftSub = $('#draft-sub');

  var btnAiD4 = $('#btn-ai-d4');
  var btnAiReport = $('#btn-ai-report');
  var btnExport = $('#btn-export');
  var exportHint = $('#export-hint');
  var btnLedgerRefresh = $('#btn-ledger-refresh');
  var linkLedgerCsv = $('#link-ledger-csv');

  function setBanner(kind, title, text) {
    if (!heroBar) return;
    heroBar.classList.toggle('is-live', kind === 'live');
    heroBar.classList.toggle('is-offline', kind === 'offline');
    setText('#preview-bar-title', title);
    setText('#preview-bar-text', text);
  }

  function setStatusEl(el, text, tone) {
    if (!el) return;
    el.textContent = text;
    el.className = 'ai-status-text' + (tone ? ' is-' + tone : '');
  }
  function setD4Status(text, tone) { setStatusEl(d4Status, text, tone); }
  function setReportStatus(text, tone) { setStatusEl(reportStatus, text, tone); }

  function roleModel() {
    var meta = state.meta || {};
    var roles = (meta.ai && meta.ai.roles) || {};
    return (roles.REASONING && roles.REASONING.model) || (roles.FAST && roles.FAST.model) || '模型未配置';
  }

  function defaultD4Status() {
    if (state.mode === 'unknown') return '正在检测在线 AI 服务…';
    if (state.mode !== 'live') return '当前为静态示例（离线模式）：可查看内置 H1–H3 示例假设并进行示例签批；AI 实时调用仅在在线版启用。';
    return '已连接 OpenCSG 网关（' + roleModel() + '）· 点击「生成 D4 假设」实时生成 3–4 条带证据的根因假设与 5Why（约 20–40 秒）；输出经服务端校验。';
  }
  function defaultReportStatus() {
    if (state.mode === 'unknown') return '正在检测在线 AI 服务…';
    if (state.mode !== 'live') return '当前为静态示例（离线模式）：显示内置示例草稿；AI 实时起草仅在在线版启用。';
    return '已连接 OpenCSG 网关（' + roleModel() + '）· 当前显示静态示例，未调用 AI；点击「生成当前语言 8D」实时起草 D1–D8（约 20–40 秒）。';
  }

  function aiMetaText(ai) {
    if (!ai) return '';
    var parts = [
      '模型 ' + (ai.model || '-'),
      '角色 ' + (ai.role || '-'),
      fmtTokens(ai.total_tokens) + ' tokens（输入 ' + fmtTokens(ai.prompt_tokens) + ' / 输出 ' + fmtTokens(ai.completion_tokens) + '，其中推理 ' + fmtTokens(ai.reasoning_tokens) + '）',
      '耗时 ' + fmtSec(ai.latency_ms),
      '估算 ' + fmtCny(ai.cost_est_cny),
      '网关调用 ' + (ai.gateway_calls || 1) + ' 次' + (ai.repair_used ? '（含 1 次 JSON 修复重试）' : '')
    ];
    if (ai.trace_ids && ai.trace_ids.length) parts.push('trace ' + ai.trace_ids[ai.trace_ids.length - 1]);
    return parts.join(' · ');
  }

  /* ------------------------------------------------------------------
   * 5. D4 根因假设（实时 / 静态）
   * ------------------------------------------------------------------ */
  var FALLBACK_NAMES = {
    H1: 'H1 · 夹具定位销磨损',
    H2: 'H2 · 焊接电流波动',
    H3: 'H3 · 来料厚度 / 表面偏差'
  };
  var CONF_LABEL = { high: '高', medium: '中', low: '低' };

  var hypsWrap = $('#hyps');
  var g3Btn = $('#btn-g3');
  var gapBtn = $('#btn-insufficient');
  var g3Hint = $('#g3-hint');
  var g3Result = $('#g3-result');
  var statusBadge = $('#wb-status');
  var checkRoot = $('#check-root');
  var cardStatus = $('#card-status');
  var stampG3 = $('#stamp-g3');
  var d4Tag = $('#d4-tag');
  var wfD4Btn = wfButtons.filter(function (b) { return b.getAttribute('data-stage') === 'D4'; })[0];

  function hypName(id) {
    var list = state.hypotheses;
    if (list) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].id === id) {
          var s = String(list[i].statement || '');
          return id + ' · ' + (s.length > 26 ? s.slice(0, 26) + '…' : s);
        }
      }
    }
    return FALLBACK_NAMES[id] || id;
  }

  function evChip(id) {
    id = String(id || '');
    var label = EV_SHORT[id];
    if (!label) return '';
    return '<button class="ev" type="button" data-ev="' + esc(id) + '" title="点击查看来源定位"><b>' + esc(id) + '</b> ' + esc(label) + '</button>';
  }

  function renderHypHtml(h) {
    var id = String(h.id || '');
    var support = (h.support_evidence_ids || []).map(evChip).filter(Boolean).join('');
    var contra = (h.contradicting_evidence_ids || []).map(evChip).filter(Boolean).join('');
    var req = (h.required_data || []).join(' · ');
    var html = '<article class="hyp" data-hyp="' + esc(id) + '">';
    html += '<div class="hyp-top"><span class="hyp-id mono">' + esc(id) + '</span>' +
      '<span class="hyp-cat">' + esc(h.category || '') + '</span>' +
      '<span class="hyp-conf">置信：' + esc(CONF_LABEL[h.confidence] || h.confidence || '中') + ' · 假设</span></div>';
    html += '<h4>' + esc(h.statement || '') + '</h4>';
    html += '<p class="hyp-support"><b>支持证据</b>' + (support || '<span class="none">暂无直接证据</span>') + '</p>';
    if (contra) html += '<p class="hyp-contra"><b>相反证据</b>' + contra + '</p>';
    if (h.verification) html += '<p class="hyp-verify"><b>验证方式</b><span>' + esc(h.verification) + '</span></p>';
    if (req) html += '<p class="hyp-req"><b>证据缺口</b><span>' + esc(req) + '</span></p>';
    html += '<div class="hyp-actions"><button class="btn btn-outline btn-xs hyp-pick" type="button" data-pick="' + esc(id) + '">选为根因候选</button></div>';
    html += '</article>';
    return html;
  }

  function updateWhy(id) {
    var list = $('#why-list');
    if (!list) return;
    var hyps = state.hypotheses;
    var hyp = null;
    if (hyps) {
      for (var i = 0; i < hyps.length; i++) {
        if (hyps[i].id === id) { hyp = hyps[i]; break; }
      }
      if (!hyp) hyp = hyps[0];
    }
    if (hyp) {
      var steps = hyp.why_chain || [];
      if (!steps.length) {
        list.innerHTML = '<li class="why-stop"><b>为什么？</b><span>模型未给出 5Why 链，需工程师按验证计划补充；AI 不继续推断。</span></li>';
        return;
      }
      var html = '';
      steps.forEach(function (st) {
        var refs = (st.evidence_ids || []).map(function (ev) {
          return '<button class="why-ev" type="button" data-ev="' + esc(ev) + '" title="查看证据 ' + esc(ev) + '">' + esc(ev) + '</button>';
        }).join('');
        html += '<li' + (st.gap ? ' class="why-stop"' : '') + '><b>' + esc(st.question || '为什么？') + '</b><span>' + esc(st.answer || '') + refs + '</span></li>';
      });
      list.innerHTML = html;
      return;
    }
    // 内置静态回退（与初始 HTML 一致）
    if (id === 'H2') {
      list.innerHTML =
        '<li><b>为什么焊缝开裂？</b><span>焊接位置偏移、熔核不足（待验证）</span></li>' +
        '<li><b>为什么熔核不足？</b><span>焊接电流瞬时低于下限（假设 H2，见 E-05）</span></li>' +
        '<li class="why-stop"><b>为什么电流会波动？</b><span>证据缺口：需补充焊机编号、电流日志与参数窗口，AI 不继续推断。</span></li>';
    } else if (id === 'H3') {
      list.innerHTML =
        '<li><b>为什么焊缝开裂？</b><span>焊接不牢（待验证）</span></li>' +
        '<li class="why-stop"><b>为什么来料异常？</b><span>暂无直接证据：需来料 COA、厚度抽检与供应商变更记录，AI 不继续推断。</span></li>';
    } else {
      list.innerHTML =
        '<li><b>为什么焊缝开裂？</b><span>焊接位置偏移、熔核不足（待验证）</span></li>' +
        '<li><b>为什么位置偏移？</b><span>夹具定位销磨损（假设 H1，见 E-06 / E-05）</span></li>' +
        '<li class="why-stop"><b>为什么定位销会磨损？</b><span>证据缺口：需补充保养记录与定位销实测间隙，AI 不继续推断。</span></li>';
    }
  }

  function clearPickedUI() {
    $$('.hyp').forEach(function (h) { h.classList.remove('is-picked'); });
    $$('.hyp-pick').forEach(function (b) { b.textContent = '选为根因候选'; });
  }

  function syncGateUI() {
    var em = wfD4Btn ? wfD4Btn.querySelector('em') : null;
    var dot = wfD4Btn ? wfD4Btn.querySelector('.wf-dot') : null;
    var hypCount = state.hypotheses ? state.hypotheses.length : 3;
    var prefix = state.mode === 'live' ? 'AI 实时' : '示例假设';

    if (state.g3Gap) {
      if (statusBadge) statusBadge.textContent = 'D4 证据不足 · 待补证';
      if (stampG3) { stampG3.textContent = 'G3 根因 · 证据不足'; stampG3.classList.remove('done'); }
      if (checkRoot) { checkRoot.className = 'warn'; checkRoot.innerHTML = '<span>!</span> 根因待补证：需补充证据'; }
      if (cardStatus) cardStatus.textContent = 'D4 证据不足 · 待补证';
      if (em) em.textContent = '待补证';
      if (dot) { dot.classList.remove('done'); dot.classList.add('current'); }
      if (g3Hint) g3Hint.textContent = '已选择「证据不足」——这是合法结论，不是失败。补齐证据后可重新选择候选并签批。';
      if (d4Tag) d4Tag.textContent = prefix + ' · ' + hypCount + ' 条假设 · 证据不足';
    } else if (state.g3Signed) {
      if (statusBadge) statusBadge.textContent = 'D4 已签批（演示）';
      if (stampG3) { stampG3.textContent = 'G3 根因 · 已签批（演示）'; stampG3.classList.add('done'); }
      if (checkRoot) { checkRoot.className = 'ok'; checkRoot.innerHTML = '<span>✓</span> 根因已由工程师在 G3 签批（演示）'; }
      if (cardStatus) cardStatus.textContent = 'D4 已签批（演示）· 待 G4 报告签批';
      if (em) em.textContent = '已签批';
      if (dot) { dot.classList.remove('current'); dot.classList.add('done'); }
      if (g3Hint) g3Hint.textContent = 'G3 已签批（演示）。可重新选择其他候选进行对比——重新选择会清除本次签批，并作废旧 8D 草稿。';
      if (d4Tag) d4Tag.textContent = prefix + ' · ' + hypCount + ' 条假设 · 1 条已签批（演示）';
    } else {
      if (statusBadge) statusBadge.textContent = 'D4 根因待确认';
      if (stampG3) { stampG3.textContent = 'G3 根因 · 待签批'; stampG3.classList.remove('done'); }
      if (checkRoot) { checkRoot.className = 'todo'; checkRoot.innerHTML = '<span>○</span> 根因待工程师确认'; }
      if (cardStatus) cardStatus.textContent = 'D4 根因待确认';
      if (em) em.textContent = '待签批';
      if (dot) { dot.classList.remove('done'); dot.classList.add('current'); }
      if (g3Hint) {
        g3Hint.textContent = state.picked
          ? '已选：' + hypName(state.picked) + '。请确认证据缺口已核实，再点击「确认根因并签批 G3」；或选择「证据不足」。'
          : '先选择一个根因候选，再由工程师签批；或者选择「证据不足」。';
      }
      if (d4Tag) d4Tag.textContent = prefix + ' · ' + hypCount + ' 条假设 · 0 条已定根因';
    }
    syncButtons();
  }

  function resetGateResult() {
    if (!g3Result) return;
    g3Result.hidden = true;
    g3Result.className = 'g3-result';
    g3Result.innerHTML = '';
  }

  function pickHyp(id) {
    if (state.busy) return;
    state.picked = id;
    state.g3Signed = false;
    state.g3Gap = false;
    resetGateResult();
    $$('.hyp').forEach(function (h) { h.classList.toggle('is-picked', h.getAttribute('data-hyp') === id); });
    $$('.hyp-pick').forEach(function (b) {
      b.textContent = b.getAttribute('data-pick') === id ? '已选为根因候选' : '选为根因候选';
    });
    updateWhy(id);
    invalidateReports('已重新选择根因候选：此前的 8D 草稿已作废，请重新选择并签批后生成 8D。');
    syncGateUI();
  }

  if (hypsWrap) {
    hypsWrap.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('.hyp-pick') : null;
      if (!btn) return;
      pickHyp(btn.getAttribute('data-pick'));
    });
  }

  function stampTime() {
    var d = new Date();
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }

  if (g3Btn) {
    g3Btn.addEventListener('click', function () {
      if (!state.picked || state.busy || state.g3Signed) return;
      state.g3Signed = true;
      state.g3Gap = false;
      if (g3Result) {
        g3Result.hidden = false;
        g3Result.className = 'g3-result ok';
        g3Result.innerHTML =
          '<b>G3 根因已签批（演示）</b>' +
          '选定根因：' + esc(hypName(state.picked)) + '。' +
          (isLive()
            ? '生成 8D 草稿时，服务端将把 D4 写入为“已由工程师在 G3 签批”，并保留量产前需补齐证据的说明；此前的 8D 草稿已作废，请重新生成当前语言 8D。'
            : '系统将 D5–D7 措施逐条映射到该根因；未附带证据的事实将在定稿前被拦截（当前为静态示例）。') +
          '<span class="gate-stamp-live">G3 根因 · 工程师（演示）· ' + stampTime() + '</span>';
      }
      invalidateReports('G3 签批状态已更新：旧 8D 草稿已作废，请重新生成当前语言 8D 以更新 D4 根因栏。');
      syncGateUI();
    });
  }

  if (gapBtn) {
    gapBtn.addEventListener('click', function () {
      if (state.busy || state.g3Gap) return;
      state.g3Signed = false;
      state.g3Gap = true;
      if (g3Result) {
        g3Result.hidden = false;
        g3Result.className = 'g3-result gap';
        g3Result.innerHTML =
          '<b>AI 不猜。已转为「证据不足，补充数据」。</b>' +
          '当前不写入任何根因结论，仅保留假设与证据缺口。建议补充：<b>① 夹具定位销实测间隙　② 夹具保养记录　③ 焊机电流日志（含机台编号）</b>。' +
          '补齐后可重新运行 D4 或重新选择候选；此后生成的 8D 草稿中 D4 保持「根因未确认」。';
      }
      invalidateReports('G3 已标记「证据不足」：旧 8D 草稿已作废，请重新生成当前语言 8D（D4 将保持「根因未确认」）。');
      syncGateUI();
    });
  }

  /* ------------------------------------------------------------------
   * 6. 8D 报告（实时 / 静态）
   * ------------------------------------------------------------------ */
  var REPORTS = {
    zh: {
      title: '8D 纠正措施报告（静态示例）',
      sub: '案件 K-01 · K Mobility（虚构）· 座椅骨架焊缝开裂 · 示例版本 v3',
      sections: [
        ['D1 · 团队', '预设：8D 负责人为质量工程师（演示）；成员为工艺、生产、设备、采购。首次会议已完成，职责与时限已确认。', ['E-01']],
        ['D2 · 问题描述', '客户 K Mobility（虚构）反馈：后排左侧座椅骨架焊缝开裂 37 件（邮件）／检验表汇总 42 件（存在冲突，待核实）；要求 24 小时内围堵、48 小时内提交初版 8D。', ['E-01', 'E-02', 'E-03']],
        ['D3 · 围堵措施', '已隔离并全检在制品与出货待检品（LOT-2612-A）；通知客户协助库存筛选；对同工位夹具与焊接参数进行点检。', ['E-04']],
        ['D4 · 根因', '待 G3 签批（示例）：夹具定位销磨损导致焊接位置偏移、局部虚焊；支持证据为历史 8D 与巡检电流异常；需补充定位销实测间隙与保养记录验证。', ['E-06', 'E-05'], 'warn'],
        ['D5 · 纠正措施', '① 更换夹具定位销并复检定位精度；② 缩短定位销磨损点检周期；③ 焊接电流参数纳入班前点检与 SPC 监控。', []],
        ['D6 · 验证', '措施实施后连续追踪 3 个批次，对焊缝外观与焊点剥离强度进行验证，并记录结果。', []],
        ['D7 · 预防措施', '更新 PFMEA：焊点强度探测度由 4 调整为 3；在控制计划中新增定位销磨损点检项目与频次。', []],
        ['D8 · 结案', '客户确认措施有效后关闭案件；脱敏后纳入工厂知识库并横向展开至同平台车型。', []]
      ]
    },
    ko: {
      title: '8D 시정 조치 보고서 (정적 예시)',
      sub: '케이스 K-01 · K Mobility(가상) · 시트 프레임 용접부 균열 · 예시 버전 v3',
      sections: [
        ['D1 · 팀 구성', '예시: 8D 리더는 품질 엔지니어(데모), 팀원은 공정·생산·설비·구매 담당. 1차 회의 완료, 역할과 기한 확인.', ['E-01']],
        ['D2 · 문제 설명', '고객사 K Mobility(가상)는 후열 좌측 시트 프레임 용접부 균열 37건(이메일) / 검사 집계표 42건(불일치, 확인 필요)을 통보했습니다. 24시간 내 봉쇄, 48시간 내 초기 8D 제출을 요청했습니다.', ['E-01', 'E-02', 'E-03']],
        ['D3 · 봉쇄 조치', '재공품 및 출하 대기품(LOT-2612-A) 전수 선별, 고객사 재고 선별 지원, 동일 공정 지그 및 용접 파라미터 점검을 실시했습니다.', ['E-04']],
        ['D4 · 근본 원인', 'G3 승인 대기(예시): 지그 위치결정 핀 마모로 용접 위치 편차 및 부분 미용착이 발생했습니다. 과거 8D와 공정 파라미터 이상을 근거로 하며, 핀 간격 실측 및 보전 기록으로 검증이 필요합니다.', ['E-06', 'E-05'], 'warn'],
        ['D5 · 시정 조치', '① 지그 위치결정 핀 교체 및 정밀도 재확인; ② 핀 마모 점검 주기 단축; ③ 용접 전류 파라미터를 작업 전 점검 및 SPC로 관리.', []],
        ['D6 · 시행 및 검증', '대책 시행 후 3개 로트를 연속 추적하여 용접 외관 및 용접부 박리 강도를 검증하고 결과를 기록합니다.', []],
        ['D7 · 예방 조치', 'PFMEA 업데이트: 용접 강도 검출도 4 → 3; 관리계획서에 위치결정 핀 마모 점검 항목과 주기를 추가.', []],
        ['D8 · 팀 인정 및 종결', '고객 승인 후 종결하고, 비식별화 후 사내 지식베이스에 등록하여 유사 차종에 수평 전개합니다.', []]
      ]
    },
    en: {
      title: '8D Corrective Action Report (Static Sample)',
      sub: 'Case K-01 · K Mobility (fictional) · Seat frame weld cracks · Sample version v3',
      sections: [
        ['D1 · Team', 'Sample: 8D owner is the quality engineer (demo); team covers process, production, equipment and purchasing. Kickoff completed; roles and deadlines confirmed.', ['E-01']],
        ['D2 · Problem Description', 'Customer K Mobility (fictional) reported weld cracks on rear-left seat frames: 37 pcs (email) / 42 pcs (inspection summary) — conflict to be verified. 24h containment and initial 8D within 48h requested.', ['E-01', 'E-02', 'E-03']],
        ['D3 · Containment', '100% screening of WIP and shipment-hold lot LOT-2612-A; supporting customer inventory screening; checking the same welding station fixture and parameters.', ['E-04']],
        ['D4 · Root Cause', 'Pending G3 sign-off (sample): a worn fixture locating pin caused weld position offset and partial lack of fusion. Supported by the historical 8D and abnormal current readings; to be verified with measured pin clearance and maintenance records.', ['E-06', 'E-05'], 'warn'],
        ['D5 · Corrective Actions', '(1) Replace the locating pin and re-verify positioning accuracy; (2) shorten the pin wear inspection interval; (3) add welding current checks to the start-up checklist and SPC.', []],
        ['D6 · Validation', 'Track 3 consecutive lots after implementation; verify weld appearance and peel strength; record the results.', []],
        ['D7 · Prevention', 'Update PFMEA: weld strength detection 4 → 3; add locating pin wear checks (item and frequency) to the Control Plan.', []],
        ['D8 · Closure', 'Close the case after customer confirmation; anonymize and add to the plant knowledge base; horizontally deploy to same-platform models.', []]
      ]
    }
  };
  var LANG_NAMES = { zh: '中文', ko: '한국어', en: 'English' };

  var reportBody = $('#report-body');

  function renderStaticReport(lang) {
    var r = REPORTS[lang] || REPORTS.zh;
    if (!reportBody) return;
    var html = '<div class="rp-head"><h4>' + esc(r.title) + '</h4><p>' + esc(r.sub) + '</p></div>';
    r.sections.forEach(function (sec) {
      var refs = sec[2] && sec[2].length
        ? sec[2].map(function (e) { return '<span class="ref' + (sec[3] === 'warn' ? ' warn-ref' : '') + '">[' + esc(e) + ']</span>'; }).join(' ')
        : '';
      html += '<div class="rp-sec' + (lang === 'ko' ? ' ko' : '') + '"><h5>' + esc(sec[0]) + '</h5><p>' + esc(sec[1]) + (refs ? ' ' + refs : '') + '</p></div>';
    });
    reportBody.innerHTML = html;
  }

  function secStatusBadge(sec) {
    if (sec.id === 'D4') {
      if (sec.status === 'signed') return '<span class="sec-status ok">G3 已签批（演示）</span>';
      if (sec.status === 'pending_gate') return '<span class="sec-status warn">G3 未签批 · 根因未确认</span>';
    }
    return '';
  }

  function renderLiveReport(rep) {
    if (!reportBody) return;
    var html = '<div class="rp-head"><h4>' + esc(rep.title || '') + '</h4><p>' + esc(rep.subtitle || '') + '</p></div>';
    (rep.sections || []).forEach(function (sec) {
      var pending = sec.id === 'D4' && sec.status === 'pending_gate';
      var refs = (sec.evidence_ids || []).map(function (id) {
        if (!EV_SHORT[id]) return '';
        return '<button class="ref ev-ref' + ((pending || sec.id === 'D4') ? ' warn-ref' : '') + '" type="button" data-ev="' + esc(id) + '" title="查看证据来源 ' + esc(id) + '">[' + esc(id) + ']</button>';
      }).filter(Boolean).join(' ');
      html += '<div class="rp-sec' + (rep.lang === 'ko' ? ' ko' : '') + '">' +
        '<h5>' + esc(sec.heading || '') + secStatusBadge(sec) + '</h5>' +
        '<p>' + esc(sec.content || '') + (refs ? ' ' + refs : '') + '</p>' +
        '</div>';
    });
    reportBody.innerHTML = html;
  }

  function renderReportNotes(entry) {
    if (!reportNotes) return;
    if (!entry) {
      reportNotes.hidden = true;
      reportNotes.innerHTML = '';
      return;
    }
    var rep = entry.report || {};
    var gate = entry.gate || {};
    var html = '<div class="ai-note-line ok"><b>✓ 服务端校验</b><span>D1–D8 八节完整；证据引用仅限 E-01–E-06；' +
      (rep.g3_signed
        ? 'G3 已签批（演示），D4 按所选根因写入并注明量产前须补齐证据。'
        : '未经 G3 签批，D4 已强制为「根因未确认」。') + '</span></div>';
    (rep.validation_notes || []).forEach(function (note) {
      html += '<div class="ai-note-line warn"><b>!</b><span>' + esc(note) + '</span></div>';
    });
    html += '<div class="ai-note-line"><b>提示</b><span>' + esc(gate.note || '演示环境签批无登录鉴权。') + '</span></div>';
    reportNotes.innerHTML = html;
    reportNotes.hidden = false;
  }

  function syncReportMeta() {
    var entry = state.reports[state.reportLang];
    if (!entry || !entry.ai) {
      if (reportAiMeta) { reportAiMeta.hidden = true; reportAiMeta.textContent = ''; }
      return;
    }
    if (reportAiMeta) {
      reportAiMeta.textContent = 'AI 调用：' + aiMetaText(entry.ai) + ' · 生成于 ' + fmtTime(entry.generatedAt) + (entry.generatedAt ? '' : '');
      reportAiMeta.hidden = false;
    }
  }

  function renderCurrentReport() {
    var lang = state.reportLang;
    var entry = state.reports[lang] || null;
    if (entry) {
      renderLiveReport(entry.report);
      if (draftSub) draftSub.textContent = '未经 G4 签批 · AI 实时草稿';
      if (draftStamp) draftStamp.classList.add('is-live');
    } else {
      renderStaticReport(lang);
      if (draftSub) draftSub.textContent = '未经 G4 签批 · 静态示例';
      if (draftStamp) draftStamp.classList.remove('is-live');
    }
    renderReportNotes(entry);
    syncReportMeta();
    syncReportButtonLabel();
    syncExportButton();

    if (state.reportNotice) {
      setReportStatus(state.reportNotice.text, state.reportNotice.tone || 'warn');
    } else if (entry) {
      var gate = entry.gate || {};
      setReportStatus(
        '已生成 ' + (LANG_NAMES[lang] || lang) + ' AI 草稿（' + fmtTime(entry.generatedAt) + '）· ' +
        (gate.g3_signed ? 'D4 按 G3 签批记录生成，可导出 DRAFT DOCX' : 'D4 保持「根因未确认」，未签批不可导出 DOCX') +
        (entry.reportId ? ' · report_id ' + entry.reportId : '') +
        '；证据角标可点回原文定位，切换语言后可分别生成并对照。',
        'ok'
      );
    } else {
      setReportStatus(defaultReportStatus(), '');
    }
  }

  function syncReportButtonLabel() {
    if (!btnAiReport) return;
    var live = isLive();
    if (!live) {
      btnAiReport.textContent = '生成当前语言 8D（在线版启用）';
    } else if (state.busyKind === 'report') {
      btnAiReport.textContent = '正在生成 8D 草稿…';
    } else {
      btnAiReport.textContent = '生成 ' + (LANG_NAMES[state.reportLang] || state.reportLang) + ' 8D（AI 实时）';
    }
  }

  function syncExportButton() {
    if (!btnExport) return;
    var lang = state.reportLang;
    var langName = LANG_NAMES[lang] || lang;
    var entry = (isLive() && state.reports && state.reports[lang]) || null;
    var ready = !!(entry && entry.reportId && entry.report && entry.report.g3_signed && entry.gate && entry.gate.g3_signed);
    var label, hint;
    if (!isLive()) {
      label = '导出 8D DOCX（在线版启用）';
      hint = '静态示例不可导出；在线 AI 版中，经 G3 签批（演示）的当前语言 8D 草稿可导出带 DRAFT 水印的 DOCX（含证据索引与签批记录）；未签批不可导出。';
    } else if (!entry) {
      label = '导出 ' + langName + ' 8D DOCX（需先生成草稿）';
      hint = '请先用当前语言生成 8D 草稿；仅经 G3 签批（演示）的草稿可导出 DOCX，未签批请求会被服务端拒绝（409）。';
    } else if (!ready) {
      label = '导出 ' + langName + ' 8D DOCX（需 G3 签批）';
      hint = '当前草稿未经 G3 有效签批，不可导出 DOCX（服务端 409）；请选择根因并完成 G3 签批后重新生成 8D。';
    } else {
      label = '导出 ' + langName + ' 8D DOCX（DRAFT 草稿）';
      hint = '已就绪：仅含服务端已校验草稿与证据索引，每页页眉与斜向 DRAFT 水印；未完成 G4 最终签批，不得作为最终 8D 提交客户。';
    }
    btnExport.textContent = label;
    if (exportHint) exportHint.textContent = hint;
    if (ready) {
      btnExport.setAttribute('href', entry.exportUrl || ('api/reports/' + entry.reportId + '/docx'));
      btnExport.setAttribute('download', '');
      btnExport.classList.remove('is-disabled');
      btnExport.removeAttribute('aria-disabled');
      btnExport.removeAttribute('tabindex');
      btnExport.title = '下载经 G3 签批（演示）的 ' + langName + ' 8D DRAFT DOCX（report_id ' + entry.reportId + '）';
    } else {
      btnExport.removeAttribute('href');
      btnExport.removeAttribute('download');
      btnExport.classList.add('is-disabled');
      btnExport.setAttribute('aria-disabled', 'true');
      btnExport.setAttribute('tabindex', '-1');
      btnExport.title = hint;
    }
  }

  function invalidateReports(message) {
    var had = state.reports && Object.keys(state.reports).length > 0;
    state.reports = {};
    state.reportNotice = had ? { text: message, tone: 'warn' } : null;
    renderCurrentReport();
  }

  $$('.lang').forEach(function (b) {
    b.addEventListener('click', function () {
      if (state.busy) return;
      var lang = b.getAttribute('data-lang');
      if (lang === state.reportLang) return;
      state.reportLang = lang;
      $$('.lang').forEach(function (x) { x.classList.toggle('is-active', x === b); });
      state.reportNotice = null;
      renderCurrentReport();
    });
  });

  /* ------------------------------------------------------------------
   * 7. 调用账本（实时读取 / 静态示例）
   * ------------------------------------------------------------------ */
  function applyLedgerSummary(summary) {
    if (!summary) return;
    setText('#st-calls', String(summary.calls || 0));
    setText('#st-tokens', fmtTokens(summary.total_tokens));
    setText('#st-cost', fmtCny(summary.cost_est_cny));
    setText('#st-latency', fmtSec(summary.total_latency_ms));
    setText('#mini-calls', String(summary.calls || 0));
    setText('#mini-tokens', fmtTokens(summary.total_tokens));
    setText('#mini-cost', fmtCny(summary.cost_est_cny));
    setText('#mini-ledger-label', '模型账本（实时）');
    setText('#mini-note', '全部 AI 调用经 OpenCSG 网关；每次尝试（含失败、重试与降级）写入账本，成本为按配置价目估算。');
  }

  function renderLedger(data) {
    var entries = data.entries || [];
    var summary = data.summary || {};
    var limits = data.limits || {};
    state.ledgerLoaded = true;
    applyLedgerSummary(summary);

    setText('#ledger-tag', '实时账本 · 实测');
    var badge = $('#ledger-badge');
    if (badge) { badge.textContent = '实时账本'; badge.classList.remove('is-offline'); }
    setText('#ledger-source-text',
      '实时账本 · 今日 ' + (summary.today_calls || 0) + ' / ' + (limits.daily_call_budget || '—') + ' 次 · 今日 ' +
      fmtTokens(summary.today_tokens) + ' / ' + fmtTokens(limits.daily_token_budget || 0) + ' tokens · 失败 ' + (summary.errors || 0) +
      ' 次 · 平均延迟 ' + fmtSec(summary.avg_latency_ms) + '（UTC ' + (summary.today || '') + '）');
    setText('#ledger-note', '上表为服务端实时账本（失败、重试与降级每一次尝试均入账）：仅保存脱敏元数据，不含 Prompt 全文、客户原文或密钥；成本按配置价目估算，非平台账单。' + (data.notice ? '' : ''));

    var tbody = $('#ledger-tbody');
    if (!tbody) return;
    if (!entries.length) {
      tbody.innerHTML = '<tr><td class="ledger-empty" colspan="8">暂无调用记录：点击 D4 面板「生成 D4 假设（AI 实时）」或 8D 面板「生成当前语言 8D（AI 实时）」开始第一次真实调用。</td></tr>';
      return;
    }
    var rows = entries.slice(-20).reverse().map(function (e) {
      var ok = e.status === 'success';
      var roleText = e.role === 'REASONING' ? 'REASON' : (e.role === 'FAST' ? 'FAST' : String(e.role || '-'));
      var roleClass = e.role === 'REASONING' ? 'role role-reason' : 'role';
      var stage = esc(e.stage || '-');
      if (!ok && e.error_code) stage += '<small class="cell-sub err">' + esc(e.error_code) + '</small>';
      var statusHtml = ok
        ? '<span class="state state-ok">成功</span>'
        : '<span class="state state-err" title="' + esc(e.error_message || e.error_code || '调用失败') + '">失败</span>';
      return '<tr>' +
        '<td class="mono">' + esc(String(e.seq != null ? e.seq : '')) + '</td>' +
        '<td>' + stage + '</td>' +
        '<td><span class="' + roleClass + '" title="模型：' + esc(e.model || '-') + '">' + esc(roleText) + '</span></td>' +
        '<td class="mono">' + esc(e.endpoint || '/v1/chat/completions') + '</td>' +
        '<td class="mono">' + esc(fmtTokens(e.total_tokens)) + '</td>' +
        '<td class="mono">' + esc(fmtSec(e.latency_ms)) + '</td>' +
        '<td class="mono">' + esc(fmtCny(e.cost_est)) + '</td>' +
        '<td>' + statusHtml + '</td>' +
        '</tr>';
    }).join('');
    tbody.innerHTML = rows;
  }

  function loadLedger(silent) {
    if (!isLive() || state.ledgerLoading) return;
    state.ledgerLoading = true;
    if (!state.ledgerLoaded) setText('#ledger-source-text', '正在读取实时账本…');
    syncButtons();
    callApi('api/ledger?limit=60').then(function (data) {
      renderLedger(data);
    }).catch(function (err) {
      setText('#ledger-source-text', '账本读取失败：' + ((err && err.message) || '未知错误') + '（保留上次结果）');
    }).then(function () {
      state.ledgerLoading = false;
      syncButtons();
    });
  }

  function renderLedgerOffline() {
    var badge = $('#ledger-badge');
    if (badge) { badge.textContent = '示例'; badge.classList.add('is-offline'); }
    setText('#ledger-tag', '示例账本 · 非实测');
    setText('#ledger-source-text', '示例账本（非实测）；在线 AI 版连接后显示实时调用记录。');
    setText('#ledger-note', '上表为界面示例值（非实测），用于展示账本形态；在线 AI 版的每行由网关响应实时写入，导出脱敏 CSV，不含 Prompt 原文、客户原文或密钥。');
    setText('#mini-ledger-label', '模型账本（示例）');
    setText('#mini-note', '全部 AI 环节经 OpenCSG 网关；模型角色由环境变量配置。在线后显示实时账本。');
    if (linkLedgerCsv) {
      linkLedgerCsv.removeAttribute('href');
      linkLedgerCsv.removeAttribute('download');
      linkLedgerCsv.classList.add('is-disabled');
      linkLedgerCsv.setAttribute('aria-disabled', 'true');
      linkLedgerCsv.title = '在线版可用';
      linkLedgerCsv.textContent = '导出 CSV（在线版）';
    }
  }

  if (btnLedgerRefresh) {
    btnLedgerRefresh.addEventListener('click', function () { loadLedger(false); });
  }

  /* ------------------------------------------------------------------
   * 8. 按钮状态与 API 调用
   * ------------------------------------------------------------------ */
  function syncButtons() {
    var live = isLive();
    if (btnAiD4) {
      btnAiD4.disabled = !live || state.busy;
      btnAiD4.textContent = !live
        ? '生成 D4 假设（在线版启用）'
        : (state.busyKind === 'd4' ? '正在生成 D4 假设…' : '生成 D4 假设（AI 实时）');
      btnAiD4.classList.toggle('is-loading', state.busyKind === 'd4');
    }
    if (btnAiReport) {
      btnAiReport.disabled = !live || state.busy;
      btnAiReport.classList.toggle('is-loading', state.busyKind === 'report');
      syncReportButtonLabel();
    }
    if (btnLedgerRefresh) {
      btnLedgerRefresh.disabled = !live || state.busy || state.ledgerLoading;
      btnLedgerRefresh.textContent = !live
        ? '刷新账本（在线版启用）'
        : (state.ledgerLoading ? '正在刷新账本…' : '刷新账本');
      btnLedgerRefresh.classList.toggle('is-loading', state.ledgerLoading);
    }
    if (g3Btn) g3Btn.disabled = state.busy || !state.picked || state.g3Signed || state.g3Gap;
    if (gapBtn) gapBtn.disabled = state.busy || state.g3Gap;
    $$('.hyp-pick').forEach(function (b) { b.disabled = state.busy; });
    $$('.lang').forEach(function (b) { b.disabled = state.busy; });
    syncExportButton();
  }

  function callApi(path, options) {
    options = options || {};
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timer = controller ? setTimeout(function () { controller.abort(); }, 185000) : null;
    var headers = { Accept: 'application/json' };
    var init = { method: options.method || 'GET', headers: headers, cache: 'no-store' };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    if (controller) init.signal = controller.signal;
    return fetch(path, init).then(function (resp) {
      if (timer) clearTimeout(timer);
      return resp.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        if (!resp.ok || !data || data.ok === false) {
          var info = (data && data.error) || {};
          var err = new Error(info.message || ('请求失败（HTTP ' + resp.status + '）'));
          err.code = info.code || ('http_' + resp.status);
          err.status = resp.status;
          throw err;
        }
        return data;
      });
    }, function (err) {
      if (timer) clearTimeout(timer);
      if (err && err.name === 'AbortError') {
        var timeoutErr = new Error('请求等待超过 185 秒；模型可能仍在处理，请稍后刷新账本或重试。');
        timeoutErr.code = 'client_timeout';
        throw timeoutErr;
      }
      throw new Error('无法连接在线 AI 服务，请检查网络后重试。');
    });
  }

  /* ------------------------------------------------------------------
   * 9. 实时 AI：D4 生成
   * ------------------------------------------------------------------ */
  function renderD4Notes(d4) {
    if (!d4Notes) return;
    var html = '';
    if (d4.summary) html += '<div class="ai-note-line"><b>AI 摘要</b><span>' + esc(d4.summary) + '</span></div>';
    html += '<div class="ai-note-line ok"><b>✓ 确定性校验</b><span>证据引用仅限 E-01–E-06；root_cause.status 强制为 proposed；无支持证据的假设已降为低置信；根因只能由工程师在 G3 签批。</span></div>';
    (d4.validation_notes || []).forEach(function (note) {
      html += '<div class="ai-note-line warn"><b>!</b><span>' + esc(note) + '</span></div>';
    });
    if (d4.confidence_note) html += '<div class="ai-note-line"><b>置信说明</b><span>' + esc(d4.confidence_note) + '</span></div>';
    d4Notes.innerHTML = html;
    d4Notes.hidden = false;
  }

  function applyD4Result(data) {
    var list = (data.d4 && data.d4.hypotheses) || [];
    state.hypotheses = list;
    state.d4Id = data.d4_id || null;
    state.picked = null;
    state.g3Signed = false;
    state.g3Gap = false;
    resetGateResult();
    if (hypsWrap) hypsWrap.innerHTML = list.map(renderHypHtml).join('');
    updateWhy(list.length ? list[0].id : null);
    renderD4Notes(data.d4 || {});
    if (d4AiMeta) {
      d4AiMeta.textContent = 'AI 调用：' + aiMetaText(data.ai) + ' · d4_id ' + (data.d4_id || '-') + ' · 生成于 ' + fmtTime(data.server_time);
      d4AiMeta.hidden = false;
    }
    setD4Status(
      '已生成 ' + list.length + ' 条带证据的根因假设（' + fmtTime(data.server_time) + '，模型 ' + ((data.ai && data.ai.model) || '-') +
      '）。AI 输出仅为假设：请选择候选后由工程师在 G3 签批，或选择「证据不足」。',
      'ok'
    );
    invalidateReports('D4 假设已更新：旧 8D 草稿已作废，请选择候选并（可选）签批后重新生成 8D。');
    syncGateUI();
    applyLedgerSummary(data.ledger);
  }

  function generateD4() {
    if (!isLive() || state.busy) return;
    state.busy = true;
    state.busyKind = 'd4';
    setD4Status('正在经 OpenCSG 网关生成 D4 根因假设与 5Why（约 20–40 秒）… 若 JSON 解析或校验失败，将自动修复重试 1 次；每次尝试都会写入账本。', 'warn');
    syncButtons();
    callApi('api/ai/d4', { method: 'POST', body: {} }).then(function (data) {
      state.busy = false;
      state.busyKind = '';
      applyD4Result(data);
      syncButtons();
      loadLedger(true);
    }).catch(function (err) {
      state.busy = false;
      state.busyKind = '';
      var msg = 'D4 生成失败：' + ((err && err.message) || '未知错误');
      setD4Status(msg + ' 当前仍显示之前的内容，未写入任何失败输出。', 'error');
      syncGateUI();
      loadLedger(true);
    });
  }

  if (btnAiD4) btnAiD4.addEventListener('click', generateD4);

  /* ------------------------------------------------------------------
   * 10. 实时 AI：8D 生成
   * ------------------------------------------------------------------ */
  function generateReport() {
    if (!isLive() || state.busy) return;
    var lang = state.reportLang;
    var payload = {
      lang: lang,
      g3_signed: !!state.g3Signed,
      picked: state.g3Signed ? state.picked : null,
      d4_id: state.d4Id || null
    };
    state.busy = true;
    state.busyKind = 'report';
    state.reportNotice = null;
    setReportStatus('正在经 OpenCSG 网关生成 ' + (LANG_NAMES[lang] || lang) + ' 8D 草稿（约 20–40 秒）… 若 JSON 解析或校验失败，将自动修复重试 1 次；每次尝试都会写入账本。', 'warn');
    syncButtons();
    callApi('api/ai/report', { method: 'POST', body: payload }).then(function (data) {
      state.busy = false;
      state.busyKind = '';
      state.reports[lang] = {
        report: data.report,
        ai: data.ai,
        gate: data.gate,
        reportId: data.report_id || null,
        exportUrl: (data.export && data.export.docx_url) || (data.report_id ? 'api/reports/' + data.report_id + '/docx' : null),
        generatedAt: data.server_time || new Date().toISOString()
      };
      state.reportNotice = null;
      // 服务端校验优先：若所选假设不在服务端快照中，G3 会按未签批处理
      if (data.gate && data.gate.requested_g3_signed && !data.gate.g3_signed && state.g3Signed) {
        state.g3Signed = false;
        state.g3Gap = false;
        state.picked = null;
        clearPickedUI();
        syncGateUI();
        state.reportNotice = {
          text: '服务端校验：请求签批的根因编号不在当前假设集合中，已按「未签批」处理，D4 保持「根因未确认」。请重新选择候选并签批后再生成。',
          tone: 'warn'
        };
      }
      renderCurrentReport();
      applyLedgerSummary(data.ledger);
      syncButtons();
      loadLedger(true);
    }).catch(function (err) {
      state.busy = false;
      state.busyKind = '';
      var msg = '8D 草稿生成失败：' + ((err && err.message) || '未知错误');
      if (err && err.code === 'd4_snapshot_expired') {
        msg += '（请回到 D4 面板重新点击「生成 D4 假设」，再重试 8D。）';
      }
      setReportStatus(msg + ' 当前仍显示之前的内容，未写入任何失败输出。', 'error');
      syncButtons();
      loadLedger(true);
    });
  }

  if (btnAiReport) btnAiReport.addEventListener('click', generateReport);

  /* ------------------------------------------------------------------
   * 11. 启动：读取 /api/meta 决定在线或静态模式
   * ------------------------------------------------------------------ */
  function applyMeta(meta) {
    var ai = (meta && meta.ai) || {};
    if (!(ai.mode === 'live' && ai.configured)) {
      applyOffline();
      return;
    }
    state.mode = 'live';
    state.meta = meta;
    var version = meta.version || '0.3';
    setBanner('live', '在线 AI 版 v' + version + ' · K-01 虚构数据',
      'D4 根因假设与 8D 中 / 韩 / 英草稿由 OpenCSG 网关实时生成，经服务端证据校验；经 G3 签批（演示）的草稿可导出 DRAFT DOCX；成本为估算，结果须工程师审核签批。');
    if (d4Badge) { d4Badge.textContent = 'AI 实时'; d4Badge.classList.remove('is-offline'); }
    if (reportBadge) { reportBadge.textContent = 'AI 实时'; reportBadge.classList.remove('is-offline'); }

    if (linkLedgerCsv) {
      linkLedgerCsv.href = 'api/ledger.csv';
      linkLedgerCsv.setAttribute('download', '');
      linkLedgerCsv.classList.remove('is-disabled');
      linkLedgerCsv.removeAttribute('aria-disabled');
      linkLedgerCsv.title = '下载脱敏 CSV（实时账本）';
      linkLedgerCsv.textContent = '导出脱敏 CSV';
    }
    setD4Status(defaultD4Status(), '');
    renderCurrentReport();
    syncGateUI();
    loadLedger(true);
  }

  function applyOffline() {
    state.mode = 'offline';
    state.meta = null;
    state.reports = {};
    state.reportNotice = null;
    state.hypotheses = null;
    state.d4Id = null;
    setBanner('offline', '静态演示 v0.3 · K-01 虚构数据',
      '未连接在线 AI 后端：当前仅展示静态示例（D4 / 8D 非实时生成、DOCX 不可导出）；在线 AI 版部署后自动启用。');
    if (d4Badge) { d4Badge.textContent = '离线示例'; d4Badge.classList.add('is-offline'); }
    if (reportBadge) { reportBadge.textContent = '离线示例'; reportBadge.classList.add('is-offline'); }
    if (d4AiMeta) d4AiMeta.hidden = true;
    if (reportAiMeta) reportAiMeta.hidden = true;
    if (d4Notes) { d4Notes.hidden = true; d4Notes.innerHTML = ''; }
    setD4Status(defaultD4Status(), '');
    renderCurrentReport();
    renderLedgerOffline();
    syncGateUI();
  }

  function init() {
    // 初始渲染：静态报告 + 面板状态（在线模式在 /api/meta 返回后切换）
    if (reportBody && !reportBody.innerHTML) renderStaticReport(state.reportLang);
    renderCurrentReport();
    syncButtons();
    fetch('api/meta', { headers: { Accept: 'application/json' }, cache: 'no-store' })
      .then(function (resp) {
        if (!resp.ok) throw new Error('meta HTTP ' + resp.status);
        return resp.json();
      })
      .then(function (meta) { applyMeta(meta); })
      .catch(function () { applyOffline(); });
  }

  init();
})();
