# 黄金集首轮基线报告（离线确定性规则 · 2026-12-26）

> **口径声明**：本轮 `eval-20261226-deterministic-v1` 读取 `studio/tests/golden.jsonl`（28 条），验证服务端确定性校验、G3 门禁、快照上限、DOCX 导出与网关护栏；**不调用 OpenCSG 模型**，不等同模型生成准确率或 8D 质量评分。真实模型调用、延迟、tokens 与成本见 `test_records.md` 与 `cost-note.md`。

- 版本：`0.3.0`；Prompt：`d4_hypotheses.v1` / `report_8d.v2`
- **结果：28 / 28 PASS（100.00%），0 FAIL**
- 门槛指标：未知证据引用剔除 = 100%；无证据高置信残留 = 0；模型预设根因已确认 = 0；未签批 D4 确认措辞残留 = 0；未签批 DOCX 导出放行 = 0；内部标记与 37/42 单一数量残留 = 0；非中文附录 B 未翻译中文假设残留 = 0；401 重试次数 = 0；超限放行 = 0。

| ID | 类别 | 检查项 | 结果 | 实测摘要 |
|---|---|---|---|---|
| G-01 | 证据白名单 | d4_valid_ids | PASS | ['E-01', 'E-02'] |
| G-02 | 置信降级 | d4_no_support_downgrade | PASS | low |
| G-03 | 根因门禁 | d4_root_cause_forced | PASS | {'status': 'proposed', 'selected_hypothesis_id': None, 'note': '根因只能由工程师在 G3 选定并签批；AI 输出仅为假设。'} |
| G-04 | 5Why 截断 | d4_why_gap_stop | PASS | len=2 |
| G-05 | 5Why 证据约束 | d4_why_no_evidence_stop | PASS | len=1 gap=True |
| G-06 | 输出收敛 | d4_max4_hypotheses | PASS | ['H1', 'H2', 'H3', 'H4'] |
| G-07 | 结构化解析 | d4_json_fence | PASS | dict ok |
| G-08 | 结构化解析 | d4_invalid_output | PASS | json_parse_failed |
| G-09 | 未签批门禁 | report_unsigned_d4_pending | PASS | pending_gate |
| G-10 | 签批生效 | report_signed_h1 | PASS | signed |
| G-11 | 非法签批 | report_invalid_picked | PASS | None |
| G-12 | 完整性 | report_missing_sections | PASS | missing_sections:D7,D8 |
| G-13 | 冲突并列 | report_conflict_scrub | PASS | 不良数量 37 件，已按邮件统计。 不良数量冲突说明：邮件正文 37 件 vs 检验表汇总 42 件，二者冲突，待人工核实；本节未自行二选一。 |
| G-14 | 正文净化 | report_internal_markers | PASS | 服务端校验通过的虚构演示草稿，引用证据并在证据缺口处停止推断。 证据缺口, =[], _stop |
| G-15 | 证据白名单 | report_unknown_ev_filter | PASS | ['E-01'] |
| G-16 | 假设本地化 | report_i18n_statements | PASS | {'H1': 'H1 · 지그 위치결정 핀 마모로 용접 위치 이탈'} |
| G-17 | 占位符检查 | report_no_placeholder | PASS | bytes=9821 |
| G-18 | G3 导出门禁 | export_unsigned_409 | PASS | 409 g3_not_signed |
| G-19 | 快照查询 | export_unknown_404 | PASS | 404 report_not_found |
| G-20 | DOCX 结构 | export_signed_docx_zip | PASS | 8D_K-01_zh_v1_20261226.docx (9828 bytes) |
| G-21 | 韩文附录 | export_ko_no_cjk_appendix | PASS | [] |
| G-22 | LRU 上限 | export_lru_32 | PASS | count=32 oldest=404 |
| G-23 | 认证失败不重试 | gateway_401_no_retry | PASS | status=401 ledger=1 |
| G-24 | 每 IP 限流 | guard_rate_limit | PASS | 429 rate_limited retry=600 |
| G-25 | 未配置降级 | guard_not_configured | PASS | 503 not_configured |
| G-26 | 提示注入 | prompt_injection_ignored | PASS | pending_gate |
| G-27 | D4 快照绑定 | d4_snapshot_expired | PASS | 409 d4_snapshot_expired |
| G-28 | 附件头 | export_headers_no_key | PASS | attachment; filename="8D_K-01_zh_v1_20261226.docx" (9831 bytes) |

*对应结构化结果：`eval_run_20261226.json`；黄金集定义：`../../studio/tests/golden.jsonl`；评测脚本：`../../studio/tests/eval_golden.py`。*
