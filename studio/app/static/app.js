/* 铁证 IronProof · Preview v0.1 — 前端交互（无依赖，仅演示） */
(function () {
  'use strict';

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* ------------------------------------------------------------------
   * 1. 示例倒计时：从 13:42:08 开始每秒递减（纯前端演示，非真实案件）
   * ------------------------------------------------------------------ */
  var TOTAL_SECONDS = 24 * 3600;
  var remaining = 13 * 3600 + 42 * 60 + 8;
  var heroTime = $('#hero-countdown');
  var wbTime = $('#wb-countdown');
  var heroRing = $('#hero-ring');
  var RING_CIRCUMFERENCE = 2 * Math.PI * 92; // r=92

  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function fmt(sec) {
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = sec % 60;
    return pad(h) + ':' + pad(m) + ':' + pad(s);
  }
  function tick() {
    remaining = remaining > 0 ? remaining - 1 : 0;
    var text = fmt(remaining);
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
    t.addEventListener('click', function () { setPanel(t.getAttribute('data-panel')); });
  });
  wfButtons.forEach(function (b) {
    b.addEventListener('click', function () {
      setPanel(b.getAttribute('data-panel'), b.getAttribute('data-stage'));
    });
  });

  /* ------------------------------------------------------------------
   * 3. 证据台账 + 源文件定位查看器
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
        '<div class="src-meta">定位键：page=3, paragraph=2 · 由知识库混合检索（向量 + 关键词 + rerank）召回，相似度 0.82 / 0.64（示例值）</div>'
    }
  };

  var srcViewer = $('#src-viewer');
  var evRows = $$('.ev-row');

  function renderEvidence(id) {
    var d = EVIDENCE[id];
    if (!d || !srcViewer) return;
    srcViewer.innerHTML =
      '<div class="src-head"><span class="mono">' + d.file + '</span><span class="src-kind">' + d.kind + '</span></div>' +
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
      // 仅在移动端/窄屏需要滚动到面板，避免桌面端跳动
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
   * 4. D4 根因选择 / G3 签批 / 证据不足
   * ------------------------------------------------------------------ */
  var state = { picked: null, decided: false };
  var hyps = $$('.hyp');
  var pickButtons = $$('.hyp-pick');
  var g3Btn = $('#btn-g3');
  var gapBtn = $('#btn-insufficient');
  var g3Hint = $('#g3-hint');
  var g3Result = $('#g3-result');
  var statusBadge = $('#wb-status');

  var HYP_NAMES = {
    H1: 'H1 · 夹具定位销磨损',
    H2: 'H2 · 焊接电流波动',
    H3: 'H3 · 来料厚度 / 表面偏差'
  };

  function resetDecision() {
    state.decided = false;
    g3Result.hidden = true;
    g3Result.className = 'g3-result';
    g3Result.innerHTML = '';
  }

  function pickHyp(id) {
    state.picked = id;
    resetDecision();
    hyps.forEach(function (h) { h.classList.toggle('is-picked', h.getAttribute('data-hyp') === id); });
    pickButtons.forEach(function (b) {
      var on = b.getAttribute('data-pick') === id;
      b.textContent = on ? '已选为根因候选' : '选为根因候选';
    });
    g3Btn.disabled = false;
    g3Hint.textContent = '已选：' + HYP_NAMES[id] + '。请确认证据缺口已核实，或在 G3 选择「证据不足」。';
    updateWhy(id);
  }

  function updateWhy(id) {
    var list = $('#why-list');
    if (!list) return;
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

  pickButtons.forEach(function (b) {
    b.addEventListener('click', function () { pickHyp(b.getAttribute('data-pick')); });
  });

  function setWfDone(stage, label) {
    var btn = wfButtons.filter(function (b) { return b.getAttribute('data-stage') === stage; })[0];
    if (!btn) return;
    var dot = btn.querySelector('.wf-dot');
    var em = btn.querySelector('em');
    if (dot) { dot.classList.remove('current'); dot.classList.add('done'); }
    if (em) em.textContent = label || '已签批';
  }

  if (g3Btn) {
    g3Btn.addEventListener('click', function () {
      if (!state.picked) return;
      state.decided = true;
      g3Btn.disabled = true;
      g3Result.hidden = false;
      g3Result.className = 'g3-result ok';
      g3Result.innerHTML =
        '<b>G3 根因已确认（示例签批）</b>' +
        '选定根因：' + HYP_NAMES[state.picked] + '。系统将 D5–D7 措施逐条映射到该根因；任何未附带证据的事实将在定稿前被拦截。' +
        '<span class="gate-stamp-live">G3 根因 · 工程师（演示）· ' + stampTime() + '</span>';
      g3Hint.textContent = 'G3 已签批（示例）。可重新选择其他候选进行对比。';
      statusBadge.textContent = 'D4 已确认（示例）';
      var stamp = $('#stamp-g3');
      if (stamp) { stamp.textContent = 'G3 根因 · 已签批'; stamp.classList.add('done'); }
      var checkRoot = $('#check-root');
      if (checkRoot) {
        checkRoot.className = 'ok';
        checkRoot.innerHTML = '<span>✓</span> 根因已由工程师确认（示例）';
      }
      var cardStatus = $('#card-status');
      if (cardStatus) cardStatus.textContent = 'D4 已确认（示例）· 待 G4 报告签批';
      setWfDone('D4', '已签批');
    });
  }

  if (gapBtn) {
    gapBtn.addEventListener('click', function () {
      state.decided = true;
      g3Btn.disabled = true;
      g3Result.hidden = false;
      g3Result.className = 'g3-result gap';
      g3Result.innerHTML =
        '<b>AI 不猜。已转为「证据不足，补充数据」。</b>' +
        '当前不写入任何根因结论，仅保留假设与证据缺口。请补充：<b>① 夹具定位销实测间隙　② 夹具保养记录　③ 焊机电流日志（含机台编号）</b>。' +
        '补齐后可重新运行 D4；此前 8D 草稿中的根因栏保持「待确认」。';
      g3Hint.textContent = '已选择「证据不足」——这是合法结论，不是失败。';
      statusBadge.textContent = 'D4 证据不足 · 待补证';
      var checkRoot = $('#check-root');
      if (checkRoot) {
        checkRoot.className = 'warn';
        checkRoot.innerHTML = '<span>!</span> 根因待补证：定位销间隙 / 电流日志';
      }
      var cardStatus = $('#card-status');
      if (cardStatus) cardStatus.textContent = 'D4 证据不足 · 待补证';
    });
  }

  function stampTime() {
    var d = new Date();
    var mm = pad(d.getMonth() + 1), dd = pad(d.getDate()), hh = pad(d.getHours()), mi = pad(d.getMinutes());
    return d.getFullYear() + '-' + mm + '-' + dd + ' ' + hh + ':' + mi;
  }

  /* ------------------------------------------------------------------
   * 5. 8D 报告多语言预览
   * ------------------------------------------------------------------ */
  var REPORTS = {
    zh: {
      title: '8D 纠正措施报告（示例草稿）',
      sub: '案件 K-01 · K Mobility（虚构）· 座椅骨架焊缝开裂 · 版本 v3',
      sections: [
        ['D1 · 团队', '8D 负责人：质量工程师（演示）；成员：工艺、生产、设备、采购。首次会议已完成，职责与时限已确认。', ['E-01']],
        ['D2 · 问题描述', '客户 K Mobility（虚构）反馈：后排左侧座椅骨架焊缝开裂 37 件（邮件）／检验表汇总 42 件（存在冲突，待核实）；要求 24 小时内围堵、48 小时内提交初版 8D。', ['E-01', 'E-02', 'E-03']],
        ['D3 · 围堵措施', '已隔离并全检在制品与出货待检品（LOT-2612-A）；通知客户协助库存筛选；对同工位夹具与焊接参数进行点检。', ['E-04']],
        ['D4 · 根因', '假设 H1（待 G3 签批）：夹具定位销磨损导致焊接位置偏移、局部虚焊；支持证据为历史 8D 与巡检电流异常；需补充定位销实测间隙与保养记录验证。', ['E-06', 'E-05'], 'warn'],
        ['D5 · 纠正措施', '① 更换夹具定位销并复检定位精度；② 缩短定位销磨损点检周期；③ 焊接电流参数纳入班前点检与 SPC 监控。', []],
        ['D6 · 验证', '措施实施后连续追踪 3 个批次，对焊缝外观与焊点剥离强度进行验证，并记录结果。', []],
        ['D7 · 预防措施', '更新 PFMEA：焊点强度探测度由 4 调整为 3；在控制计划中新增定位销磨损点检项目与频次。', []],
        ['D8 · 结案', '客户确认措施有效后关闭案件；脱敏后纳入工厂知识库并横向展开至同平台车型。', []]
      ]
    },
    ko: {
      title: '8D 시정 조치 보고서 (데모 초안)',
      sub: '케이스 K-01 · K Mobility(가상) · 시트 프레임 용접부 균열 · 버전 v3',
      sections: [
        ['D1 · 팀 구성', '8D 리더: 품질 엔지니어(데모); 팀원: 공정, 생산, 설비, 구매. 1차 회의 완료, 역할과 기한 확인.', ['E-01']],
        ['D2 · 문제 설명', '고객사 K Mobility(가상)는 후열 좌측 시트 프레임 용접부 균열 37건(이메일) / 검사 집계표 42건(불일치, 확인 필요)을 통보했습니다. 24시간 내 봉쇄, 48시간 내 초기 8D 제출을 요청했습니다.', ['E-01', 'E-02', 'E-03']],
        ['D3 · 봉쇄 조치', '재공품 및 출하 대기품(LOT-2612-A) 전수 선별, 고객사 재고 선별 지원, 동일 공정 지그 및 용접 파라미터 점검을 실시했습니다.', ['E-04']],
        ['D4 · 근본 원인', '가설 H1(G3 승인 대기): 지그 위치결정 핀 마모로 용접 위치 편차 및 부분 미용착이 발생했습니다. 과거 8D와 공정 파라미터 이상을 근거로 하며, 핀 간격 실측 및 보전 기록으로 검증이 필요합니다.', ['E-06', 'E-05'], 'warn'],
        ['D5 · 시정 조치', '① 지그 위치결정 핀 교체 및 정밀도 재확인; ② 핀 마모 점검 주기 단축; ③ 용접 전류 파라미터를 작업 전 점검 및 SPC로 관리.', []],
        ['D6 · 시행 및 검증', '대책 시행 후 3개 로트를 연속 추적하여 용접 외관 및 용접부 박리 강도를 검증하고 결과를 기록합니다.', []],
        ['D7 · 예방 조치', 'PFMEA 업데이트: 용접 강도 검출도 4 → 3; 관리계획서에 위치결정 핀 마모 점검 항목과 주기를 추가.', []],
        ['D8 · 팀 인정 및 종결', '고객 승인 후 종결하고, 비식별화 후 사내 지식베이스에 등록하여 유사 차종에 수평 전개합니다.', []]
      ]
    },
    en: {
      title: '8D Corrective Action Report (Demo Draft)',
      sub: 'Case K-01 · K Mobility (fictional) · Seat frame weld cracks · Version v3',
      sections: [
        ['D1 · Team', '8D owner: quality engineer (demo); team: process, production, equipment, purchasing. Kickoff completed; roles and deadlines confirmed.', ['E-01']],
        ['D2 · Problem Description', 'Customer K Mobility (fictional) reported weld cracks on rear-left seat frames: 37 pcs (email) / 42 pcs (inspection summary) — conflict to be verified. 24h containment and initial 8D within 48h requested.', ['E-01', 'E-02', 'E-03']],
        ['D3 · Containment', '100% screening of WIP and shipment-hold lot LOT-2612-A; supporting customer inventory screening; checking the same welding station fixture and parameters.', ['E-04']],
        ['D4 · Root Cause', 'Hypothesis H1 (pending G3): a worn fixture locating pin caused weld position offset and partial lack of fusion. Supported by the historical 8D and abnormal current readings; to be verified with measured pin clearance and maintenance records.', ['E-06', 'E-05'], 'warn'],
        ['D5 · Corrective Actions', '(1) Replace the locating pin and re-verify positioning accuracy; (2) shorten the pin wear inspection interval; (3) add welding current checks to the start-up checklist and SPC.', []],
        ['D6 · Validation', 'Track 3 consecutive lots after implementation; verify weld appearance and peel strength; record the results.', []],
        ['D7 · Prevention', 'Update PFMEA: weld strength detection 4 → 3; add locating pin wear checks (item and frequency) to the Control Plan.', []],
        ['D8 · Closure', 'Close the case after customer confirmation; anonymize and add to the plant knowledge base; horizontally deploy to same-platform models.', []]
      ]
    }
  };

  var reportBody = $('#report-body');
  function renderReport(lang) {
    var r = REPORTS[lang] || REPORTS.zh;
    var html = '<div class="rp-head"><h4>' + r.title + '</h4><p>' + r.sub + '</p></div>';
    r.sections.forEach(function (sec) {
      var refs = sec[2] ? sec[2].map(function (e) { return '<span class="ref' + (sec[3] === 'warn' ? ' warn-ref' : '') + '">[' + e + ']</span>'; }).join(' ') : '';
      html += '<div class="rp-sec' + (lang === 'ko' ? ' ko' : '') + '"><h5>' + sec[0] + '</h5><p>' + sec[1] + ' ' + refs + '</p></div>';
    });
    reportBody.innerHTML = html;
  }
  $$('.lang').forEach(function (b) {
    b.addEventListener('click', function () {
      $$('.lang').forEach(function (x) { x.classList.toggle('is-active', x === b); });
      renderReport(b.getAttribute('data-lang'));
    });
  });
  renderReport('zh');

  /* 导出按钮：预览版不提供真实导出 */
  var exportBtn = $('#btn-export');
  if (exportBtn) {
    exportBtn.addEventListener('click', function () {});
    exportBtn.title = '预览版不提供导出；正式版在完成 G4 签批后启用 DOCX 导出';
  }
})();
