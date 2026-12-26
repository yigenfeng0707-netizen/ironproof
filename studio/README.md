# 铁证 IronProof · 证据驱动 8D 质量智能体（在线 AI 预览版 v0.3.0）

> 让一个质量工程师，就是一支质量部。
> 每一条根因，都有证据；每一份 8D，都站得住脚。

面向汽配产业的证据驱动 8D 质量智能体：上传客诉邮件、检验记录、缺陷照片与历史 8D/PFMEA，
自动抽取案件卡与 24h 围堵倒计时，逐条挂证据、暴露冲突，生成根因假设 / 5Why / 围堵措施 /
客户回复 / 8D 草稿；**根因必须由工程师确认，无证据只列假设**，并给出 PFMEA / 控制计划更新建议。

## 当前版本（v0.3.0 在线 AI 预览版）

- 演示案件为**虚构** K-01（K Mobility 虚构客户，座椅骨架焊缝开裂；37 件 vs 42 件数量冲突）。
- **在线 AI 实时生成**（全部经 OpenCSG 网关 `{OPENCSG_BASE_URL}/chat/completions`）：
  - D4 根因假设 + 5Why 预演（3–4 条 5M1E 假设、支持/相反证据、验证方式、证据缺口）；
  - 8D 报告草稿（中 / 韩 / 英，D1–D8 完整八节），按当前 G3 签批状态生成；
  - 调用账本（每次尝试含失败/重试/降级均入账）+ 脱敏 CSV 导出（UTF-8 BOM）。
- **8D DRAFT DOCX 导出（v0.3.0 新增，纯标准库生成，不依赖第三方包、不产生模型调用）**：
  - `POST /api/ai/report` 将服务端已校验草稿保存为快照并返回 `report_id`；`GET /api/reports/{report_id}/docx` 从该快照渲染下载。
  - **门禁**：未经 G3 有效签批（或所选假设不在服务端快照中）返回 `409 g3_not_signed`；未知/过期 `report_id` 返回 `404 report_not_found`（进程内保留最近 32 份快照）。
  - **文档内容**：D1–D8 正文与 `[E-xx]` 证据角标 → 附录 A 证据索引（文件/定位/摘录）→ 附录 B 根因假设与 G3 演示签批记录表（签批人/角色/时间/结论/后续要求）→ 附录 C 声明与合规；元信息表含模型、tokens、耗时、估算成本与 `report_id`。非中文报告通过 `report.hypothesis_statements`（模型按目标语言重述）与内置 fallback 韩/英译文本地化假设陈述、类别与验证方式，页眉/页脚也按语言本地化，避免未翻译中文残留。
  - **防误用**：每页页眉红色 `DRAFT · 未完成 G4 签批` 与斜向 DRAFT 水印、页脚虚构演示声明与页码；按语言设置中/韩/英字体（Microsoft YaHei / Malgun Gothic / Calibri），不含 API Key、Prompt 或内部路径。
- **服务端确定性校验（不信任模型输出）**：
  - 只接受合法 JSON 对象，解析/校验失败自动带错误原因修复重试 1 次，仍失败返回 `502 output_invalid`，不保存任何结果；
  - 证据引用只允许 `E-01`–`E-06`，未知编号剔除并记录；
  - 无有效支持证据的假设强制降为低置信；`root_cause.status` 强制 `proposed`，`selected_hypothesis_id` 强制 `null`；
  - 5Why 遇到 `gap=true` 或某一层无有效证据即截断停止；
  - 正文确定性净化：剔除 `gap=true` / `evidence_ids` / `why_chain` 等内部标记并记 note；任一节出现 37 或 42 时强制并列写出「邮件 37 件 vs 检验表 42 件，冲突待人工核实」，不自行二选一；
  - 未经 G3 签批（或所选 `picked` 不在当前假设集合）时，D4 强制改写为「根因未确认」待签批文本；
  - 8D 请求只携带 `lang / g3_signed / picked / d4_id` 四个受控字段，**不接收任何前端自由文本**；携带 `d4_id` 时只使用服务端校验后的假设快照（最近 32 份），过期返回 `409 d4_snapshot_expired`。
- **护栏**：每 IP 滑动窗口限流（默认 12 次 / 600 秒）+ 每日全局预算（默认 400k tokens / 120 次调用，UTC 日）；超限 `429` 并带 `Retry-After`；未配置在线 AI 时返回 `503 not_configured`。
- **离线自动降级**：GitHub Pages 等无后端环境自动切换静态示例模式，禁用 AI 按钮、DOCX 导出与账本刷新，仅展示内置虚构示例；在线版横幅显示 `在线 AI 版 v0.3.0`。
- **尚未实现**：真实文件解析（PDF/Excel/图片 OCR）、客户回复邮件草稿导出、数据库与多租户、登录鉴权与真实签批审计（当前 G3 为演示按钮状态）。正式版按 `../02_冠军产品SPEC_IronProof.md` FR-01~08 实现。

## 环境变量（魔搭创空间：Secret 存 `/secrets`，其余存 `/variables`）

| 变量 | 必填 | 默认/示例 | 说明 |
|---|---|---|---|
| `OPENCSG_API_KEY` | 是 | （Secret） | OpenCSG 网关 API Key；仅从环境变量读取，不写日志/账本/前端 |
| `OPENCSG_BASE_URL` | 是 | `https://opencsg.com/aigateway/v1` | 以 `/v1` 结尾；缺 `/v1` 自动补齐 |
| `OPENCSG_MODEL_FAST` | 是 | `deepseek-v4.1-flash-1214`（示例） | FAST 角色模型 ID（仅环境变量配置，代码不硬编码模型名） |
| `OPENCSG_MODEL_REASONING` | 是 | `deepseek-v4-pro` 或 `deepseek-v4.1-flash-1214`（示例） | REASONING 角色模型 ID；D4 / 8D 使用；与 FAST 互为降级链路 |
| `OPENCSG_TIMEOUT_S` | 否 | `90` | 单次 HTTP 请求超时（秒）；另有 `+45s` 总时限防止重试拖长 |
| `OPENCSG_MAX_RETRIES` | 否 | `2` | 针对 429 / 5xx / 408 / 超时 / 网络错误的额外重试次数（1s、3s 退避） |
| `OPENCSG_D4_MAX_TOKENS` | 否 | `10240` | D4 最大输出 tokens（含推理 tokens；过小会被截断并返回 `truncated`。本机 6144 曾成功，但魔搭共享 CPU 线上实测一次输出 8025 tokens 被 6144 截断，故默认提高到 10240 留余量；只按实际 tokens 计费） |
| `OPENCSG_REPORT_MAX_TOKENS` | 否 | `8192` | 8D 草稿最大输出 tokens（英语/韩语较长，建议 ≥8192） |
| `OPENCSG_PRICE_INPUT_PER_M` / `OPENCSG_PRICE_OUTPUT_PER_M` | 否 | `2` / `8` | 成本估算价目（元 / 百万 tokens）；页面标注「估算」，非平台账单 |
| `OPENCSG_RATE_WINDOW_S` / `OPENCSG_RATE_PER_IP` | 否 | `600` / `12` | 每 IP 滑动窗口限流 |
| `OPENCSG_DAILY_TOKEN_BUDGET` / `OPENCSG_DAILY_CALL_BUDGET` | 否 | `400000` / `120` | 全局每日预算（UTC 日；按账本尝试次数与 tokens 计） |
| `OPENCSG_SERVICE_LABEL` | 否 | `OpenCSG 网关实时调用` | `/api/meta` 与页面显示的服务说明 |
| `DEPLOYED_AT` | 否 | `2026-12-25` | 部署时间标注（可选） |

> 模型名只存在于环境变量；更换模型只需改魔搭创空间的 `/variables` 并重新部署。
> 实测（2026-12-25，本机直连网关）：`deepseek-v4-pro` 做 D4 时推理输出极长（>8k completion tokens、耗时 >110s），不适合作为演示默认；演示环境 REASONING 与 FAST 均配置为 `deepseek-v4.1-flash-1214`（仍互为降级角色）。

## HTTP 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/`、`/static/*`、`/favicon.ico` | 单页应用（全部相对路径，兼容子路径托管） |
| GET | `/healthz` | `{"status":"ok","service":"ironproof-preview","version":"0.3.0"}` |
| GET | `/api/meta` | 版本、`ai.mode=live|offline`、角色模型名（不含 Key）、限流/预算、Prompt 版本（`d4_hypotheses.v1` / `report_8d.v2`）、`model_check`、`d4_snapshots` / `report_snapshots` |
| POST | `/api/ai/d4` | 实时生成 D4 假设；返回 `d4_id`、`d4`（已校验）、`ai` 调用块、`ledger` 汇总 |
| POST | `/api/ai/report` | 请求体 `{"lang":"zh|ko|en","g3_signed":bool,"picked":"H1"|null,"d4_id":"..."|null}`；返回 `report_id`、`report`、`gate`、`export`、`ai`、`ledger` |
| GET | `/api/reports/{report_id}/docx` | 导出经 G3 有效签批的 8D DRAFT DOCX（附件，`8D_K-01_{lang}_v1_{YYYYMMDD}.docx`；未签批 409、未知快照 404） |
| GET | `/api/ledger?limit=60` | 实时账本（脱敏元数据，最新在后）与汇总 |
| GET | `/api/ledger.csv` | 脱敏 CSV（BOM、`Content-Disposition: attachment`，含失败/重试尝试的 `attempt/error_code`） |

错误统一为 `{"ok":false,"error":{"code","message","trace_id?","retry_after_s?"}}`，全部 API 响应 `Cache-Control: no-store`。
错误码：`invalid_json` / `invalid_body` / `invalid_lang` / `invalid_g3_signed` / `invalid_picked` / `invalid_d4_id`（422）、`d4_snapshot_expired` / `g3_not_signed`（409）、`report_not_found`（404）、`rate_limited` / `daily_budget_exhausted`（429）、`not_configured`（503）、`output_invalid` / `truncated` / `http_401` 等上游错误（502）。

## 本地运行

```bash
pip install -r requirements.txt
export OPENCSG_BASE_URL="https://opencsg.com/aigateway/v1"
export OPENCSG_API_KEY="<your-key>"          # 不要写入仓库或日志
export OPENCSG_MODEL_FAST="deepseek-v4.1-flash-1214"
export OPENCSG_MODEL_REASONING="deepseek-v4.1-flash-1214"
uvicorn app.main:app --host 0.0.0.0 --port 7860
# 打开 http://127.0.0.1:7860
```

不设置任何模型环境变量时自动进入离线静态示例模式（`/api/meta` 返回 `ai.mode=offline`，AI 接口返回 `503 not_configured`），可用于本地验证降级。

## 实测记录（2026-12-25/26，模型 `deepseek-v4.1-flash-1214`，价目输入 ¥2 / 输出 ¥8 每百万 tokens）

> 下表的网关耗时/Tokens 为 **v0.2.0 本机直连 OpenCSG 网关**实测；v0.3.0 仅新增服务端 DOCX 快照导出，不增加任何模型调用，网关行为不变。魔搭创空间线上实测（含 v0.3.0）见仓库根 `README.md` 第七节。

| 场景 | HTTP | 耗时 | Tokens（输入 / 输出含推理） | 估算成本 | 结果 |
|---|---|---|---|---|---|
| D4 假设 + 5Why | 200 | 24.2s | 6,077（1,881 / 4,196，推理 1,789） | ¥0.0373 | 4 条假设，`root_cause=proposed` |
| 8D 草稿 · 中文（未签批） | 200 | 21.0s | 6,550（2,878 / 3,672，推理 2,401） | ¥0.0351 | D4 强制为「根因未确认」 |
| 8D 草稿 · 中文（G3 签批 H2） | 200 | 27.8s | 7,737（2,873 / 4,864，推理 3,397） | ¥0.0447 | D4 写入 H2 + 签批后缀 + 证据 |
| 8D 草稿 · 韩语（G3 签批 H2） | 200 | 42.2s | 9,125（2,882 / 6,243，推理 3,968） | ¥0.0557 | D1–D8 完整，韩语 |
| 8D 草稿 · 英语（G3 签批 H2） | 200 | 34.8s | 8,407（2,871 / 5,536，推理 3,612） | ¥0.0500 | D1–D8 完整，英语 |
| 本机浏览器 E2E（无头 Edge + CDP） | — | — | 3 次调用 23.4k tokens | ¥0.1423 | 在线横幅、D4 生成、选 H1 签批、中文/韩语 8D、账本与 CSV 链接全部正常，无 console error |

- 说明：以上为**本机（Windows + Python 3.11）直连 OpenCSG 网关**的实测；魔搭创空间线上实测见仓库根 `README.md` 第七节。
- **v0.3.0 DOCX 离线验证（不消耗模型调用）**：
  - `python -m unittest discover -s studio/tests -v`：8 项 PASS（中/韩/英签批导出包结构、字体与 DRAFT 水印、证据索引与签批记录表、37/42 冲突并列与内部标记净化、附录 B 非中文假设/类别/验证方式无未翻译中文残留及本地化字段生效、未签批/无效签批 409、未知快照 404、LRU 32 上限与导出确定性、D4 确认措辞门禁）。
  - 本地 HTTP 集成（伪造网关，无 Key）：`/api/meta` 0.3.0、未签批 409 `g3_not_signed`、中/韩/英签批 200 附件（`8D_K-01_{lang}_v1_YYYYMMDD.docx`）、错误 `picked` 409、非法 ID 404、输入 422、脱敏检查全部通过；导出不调用模型、不入账本。
  - **Microsoft Word 16.0 COM 实开验证**：中/韩/英签批稿与中文未签批渲染均 4 页正常打开（无修复提示），导出 PDF 后逐页视觉核对——页眉红色 `DRAFT · 未完成 G4 签批`、斜向 DRAFT 水印、D1–D8 与 `[E-xx]` 角标、附录 A 证据索引、附录 B 假设与签批记录、附录 C 声明、页码均正常；韩文 `Malgun Gothic` 与中文 `Microsoft YaHei` 无乱码、无 `{{placeholder}}`。
- **K-01 虚构源文件包**：`studio/app/static/demo/k01/`（`.eml / .xlsx / 示意照片 / 3 页历史 8D PDF` + README 定位键对照表），证据抽屉每条证据可「下载源文件」核对；仍为内置虚构证据，不是真实上传解析。
- **评测与测试记录（P0-3，2026-12-26）**：`studio/tests/golden.jsonl` 28 条黄金集 + `eval_golden.py` 离线确定性评测 **28/28 PASS**（`docs/evals/eval_report_20261226.md` / `eval_run_20261226.json`，不调用模型）；`docs/evals/test_records.md` 16 条结构化测试记录（含 T-08 6144 截断失败与 T-09 修复关闭）；`docs/evals/cost-note.md` 成本估算与预算护栏。面向质量结果的 30 条专家盲评仍待补齐。
- 服务端校验/门禁/限流/预算/网关重试与降级/离线模式的自动化单测全部通过（8 项，不消耗模型调用）。
- 演示数据全部为虚构；AI 输出为草稿，不替代具备资质人员的审核签批。

## 部署（魔搭创空间 Docker）

- 监听 `0.0.0.0:7860`（平台要求；Dockerfile 已含 `HEALTHCHECK` 调 `/healthz`）。
- 由 GitHub Actions 自动同步本目录到创空间仓库 `master` 并调用 OpenAPI 触发部署（`.github/workflows/deploy-modelscope.yml`）：push `main`（`studio/**`）→ 密钥扫描 → `compileall` + 单元测试 → 本地冒烟（离线模式断言 v0.3.0、`ai.mode=offline`、`/api/ledger`、DOCX 404）→ 同步 → 部署 → 轮询 `Running`。
- 首次/更新环境变量：在创空间页面「环境变量 / 密钥」或 OpenAPI `/secrets`（`OPENCSG_API_KEY`）与 `/variables`（其余）写入，然后**重新部署**生效。
- 公开创空间直连：`https://gsym236998-ironproof.ms.show`；公开页 `https://www.modelscope.cn/studios/gsym236998/ironproof`。
- GitHub Pages 备用站只发布 `studio/app/static/`，无后端时自动降级为静态示例。

## 合规

- 本目录不含任何密钥；模型 Key 一律由平台环境变量/密钥注入，不写日志、不写账本、不回传前端。
- 账本仅保存脱敏元数据（不含 Prompt 全文、证据原文、客户原文或密钥）；成本为按配置价目估算。
- 演示数据为虚构；引用行业数据处已标注来源；商业数字为待验证假设。
- 生成式 AI 用于编码辅助、演示数据合成与文案润色，均经人工审核。
