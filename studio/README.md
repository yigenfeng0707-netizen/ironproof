# 铁证 IronProof · 证据驱动 8D 质量智能体（在线 AI 预览版 v0.2.0）

> 让一个质量工程师，就是一支质量部。
> 每一条根因，都有证据；每一份 8D，都站得住脚。

面向汽配产业的证据驱动 8D 质量智能体：上传客诉邮件、检验记录、缺陷照片与历史 8D/PFMEA，
自动抽取案件卡与 24h 围堵倒计时，逐条挂证据、暴露冲突，生成根因假设 / 5Why / 围堵措施 /
客户回复 / 8D 草稿；**根因必须由工程师确认，无证据只列假设**，并给出 PFMEA / 控制计划更新建议。

## 当前版本（v0.2.0 在线 AI 预览版）

- 演示案件为**虚构** K-01（K Mobility 虚构客户，座椅骨架焊缝开裂；37 件 vs 42 件数量冲突）。
- **在线 AI 实时生成**（全部经 OpenCSG 网关 `{OPENCSG_BASE_URL}/chat/completions`）：
  - D4 根因假设 + 5Why 预演（3–4 条 5M1E 假设、支持/相反证据、验证方式、证据缺口）；
  - 8D 报告草稿（中 / 韩 / 英，D1–D8 完整八节），按当前 G3 签批状态生成；
  - 调用账本（每次尝试含失败/重试/降级均入账）+ 脱敏 CSV 导出（UTF-8 BOM）。
- **服务端确定性校验（不信任模型输出）**：
  - 只接受合法 JSON 对象，解析/校验失败自动带错误原因修复重试 1 次，仍失败返回 `502 output_invalid`，不保存任何结果；
  - 证据引用只允许 `E-01`–`E-06`，未知编号剔除并记录；
  - 无有效支持证据的假设强制降为低置信；`root_cause.status` 强制 `proposed`，`selected_hypothesis_id` 强制 `null`；
  - 5Why 遇到 `gap=true` 或某一层无有效证据即截断停止；
  - 未经 G3 签批（或所选 `picked` 不在当前假设集合）时，D4 强制改写为「根因未确认」待签批文本；
  - 8D 请求只携带 `lang / g3_signed / picked / d4_id` 四个受控字段，**不接收任何前端自由文本**；携带 `d4_id` 时只使用服务端校验后的假设快照（最近 32 份），过期返回 `409 d4_snapshot_expired`。
- **护栏**：每 IP 滑动窗口限流（默认 12 次 / 600 秒）+ 每日全局预算（默认 400k tokens / 120 次调用，UTC 日）；超限 `429` 并带 `Retry-After`；未配置在线 AI 时返回 `503 not_configured`。
- **离线自动降级**：GitHub Pages 等无后端环境自动切换静态示例模式，禁用 AI 按钮与账本刷新，仅展示内置虚构示例；在线版横幅显示 `在线 AI 版 v0.2.0`。
- **尚未实现**：真实文件解析（PDF/Excel/图片 OCR）、DOCX 导出、数据库与多租户、登录鉴权（G3 签批为演示按钮状态）。正式版按 `../02_冠军产品SPEC_IronProof.md` FR-01~08 实现。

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
| GET | `/healthz` | `{"status":"ok","service":"ironproof-preview","version":"0.2.0"}` |
| GET | `/api/meta` | 版本、`ai.mode=live|offline`、角色模型名（不含 Key）、限流/预算、Prompt 版本、`model_check` |
| POST | `/api/ai/d4` | 实时生成 D4 假设；返回 `d4_id`、`d4`（已校验）、`ai` 调用块、`ledger` 汇总 |
| POST | `/api/ai/report` | 请求体 `{"lang":"zh|ko|en","g3_signed":bool,"picked":"H1"|null,"d4_id":"..."|null}`；返回 `report`、`gate`、`ai`、`ledger` |
| GET | `/api/ledger?limit=60` | 实时账本（脱敏元数据，最新在后）与汇总 |
| GET | `/api/ledger.csv` | 脱敏 CSV（BOM、`Content-Disposition: attachment`，含失败/重试尝试的 `attempt/error_code`） |

错误统一为 `{"ok":false,"error":{"code","message","trace_id?","retry_after_s?"}}`，全部 API 响应 `Cache-Control: no-store`。
错误码：`invalid_json` / `invalid_body` / `invalid_lang` / `invalid_g3_signed` / `invalid_picked` / `invalid_d4_id`（422）、`d4_snapshot_expired`（409）、`rate_limited` / `daily_budget_exhausted`（429）、`not_configured`（503）、`output_invalid` / `truncated` / `http_401` 等上游错误（502）。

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

## 实测记录（2026-12-25，模型 `deepseek-v4.1-flash-1214`，价目输入 ¥2 / 输出 ¥8 每百万 tokens）

| 场景 | HTTP | 耗时 | Tokens（输入 / 输出含推理） | 估算成本 | 结果 |
|---|---|---|---|---|---|
| D4 假设 + 5Why | 200 | 24.2s | 6,077（1,881 / 4,196，推理 1,789） | ¥0.0373 | 4 条假设，`root_cause=proposed` |
| 8D 草稿 · 中文（未签批） | 200 | 21.0s | 6,550（2,878 / 3,672，推理 2,401） | ¥0.0351 | D4 强制为「根因未确认」 |
| 8D 草稿 · 中文（G3 签批 H2） | 200 | 27.8s | 7,737（2,873 / 4,864，推理 3,397） | ¥0.0447 | D4 写入 H2 + 签批后缀 + 证据 |
| 8D 草稿 · 韩语（G3 签批 H2） | 200 | 42.2s | 9,125（2,882 / 6,243，推理 3,968） | ¥0.0557 | D1–D8 完整，韩语 |
| 8D 草稿 · 英语（G3 签批 H2） | 200 | 34.8s | 8,407（2,871 / 5,536，推理 3,612） | ¥0.0500 | D1–D8 完整，英语 |
| 本机浏览器 E2E（无头 Edge + CDP） | — | — | 3 次调用 23.4k tokens | ¥0.1423 | 在线横幅、D4 生成、选 H1 签批、中文/韩语 8D、账本与 CSV 链接全部正常，无 console error |

- 说明：以上为**本机（Windows + Python 3.11）直连 OpenCSG 网关**的实测；魔搭创空间线上实测见仓库根 `README.md` 第七节（部署后回填）。
- 服务端校验/门禁/限流/预算/网关重试与降级/离线模式的自动化单测全部通过（不消耗模型调用）。
- 演示数据全部为虚构；AI 输出为草稿，不替代具备资质人员的审核签批。

## 部署（魔搭创空间 Docker）

- 监听 `0.0.0.0:7860`（平台要求；Dockerfile 已含 `HEALTHCHECK` 调 `/healthz`）。
- 由 GitHub Actions 自动同步本目录到创空间仓库 `master` 并调用 OpenAPI 触发部署（`.github/workflows/deploy-modelscope.yml`）：push `main`（`studio/**`）→ 密钥扫描 → `compileall` → 本地冒烟（离线模式断言 v0.2.0、`ai.mode=offline`、`/api/ledger`）→ 同步 → 部署 → 轮询 `Running`。
- 首次/更新环境变量：在创空间页面「环境变量 / 密钥」或 OpenAPI `/secrets`（`OPENCSG_API_KEY`）与 `/variables`（其余）写入，然后**重新部署**生效。
- 公开创空间直连：`https://gsym236998-ironproof.ms.show`；公开页 `https://www.modelscope.cn/studios/gsym236998/ironproof`。
- GitHub Pages 备用站只发布 `studio/app/static/`，无后端时自动降级为静态示例。

## 合规

- 本目录不含任何密钥；模型 Key 一律由平台环境变量/密钥注入，不写日志、不写账本、不回传前端。
- 账本仅保存脱敏元数据（不含 Prompt 全文、证据原文、客户原文或密钥）；成本为按配置价目估算。
- 演示数据为虚构；引用行业数据处已标注来源；商业数字为待验证假设。
- 生成式 AI 用于编码辅助、演示数据合成与文案润色，均经人工审核。
