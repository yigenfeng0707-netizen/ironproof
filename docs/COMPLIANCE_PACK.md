# 铁证 IronProof · 合规包（v1 · 2026-12-26）

> 对应版本：v0.3.0 在线 AI 预览版；配套 `THIRD_PARTY_LICENSES.md`、`submission/IronProof_作品说明_v1.md`、`06_评委问答库与冠军自检清单.md`。
> 原则：**虚构数据显著标注、密钥只走环境变量/平台 Secret、AI 输出仅为草稿、人工签批与责任边界清晰、调用与导出可审计脱敏**。

## 1. 虚构数据与隐私边界

- 演示与评测案件 **K-01**、客户 **K Mobility（虚构）**、批次 `LOT-2612-A`、37 vs 42 冲突、人员/日期/照片/历史 8D 全部为**本团队虚构**，不含真实客户名称、人名、电话、地址、图纸号或商业秘密。
- 虚构邮箱统一使用 `.example` 保留域（如 `quality@k-mobility.example`、`demo@ironproof.example`）。
- `studio/app/static/demo/k01/` 提供可下载虚构源文件包（`.eml / .xlsx / 示意照片 / 3 页历史 8D PDF`）与定位键对照表，每份文件首行标注「虚构演示数据」。
- 上线页面首屏横幅、页脚、证据台账、调用账本、导出 DOCX 页眉/页脚/附录 C 与 PPT 页脚均显著标注「虚构演示 K-01」「草稿须工程师审核签批」。
- **真实数据政策**：当前公开版不接受真实客户文件上传；试点阶段仅使用授权最小字段 + 脱敏样例，授权与试点记录见 `docs/P0-4_用户证据执行包.md`；数据不能出厂的客户走 CSGHub/OpenCSG 私有化路线（商业假设，待验证）。

## 2. 密钥与凭据治理

| 项 | 做法 |
|---|---|
| OpenCSG API Key | 仅来自 `OPENCSG_API_KEY`；魔搭创空间存 `/secrets`，本地仅临时 env；**绝不入库、不写日志、不写账本/CSV/DOCX、不回显前端** |
| 网关地址与模型名 | `/variables` 存 `OPENCSG_BASE_URL`、`OPENCSG_MODEL_FAST`、`OPENCSG_MODEL_REASONING` 等非敏感配置；代码不硬编码供应商或模型 ID |
| GitHub Actions | `MODELSCOPE_TOKEN` 存仓库 Secret；`deploy-modelscope.yml` 预检含密钥正则扫描（sk-/ms-/ghp_/AKIA/私钥） |
| API 可观测 | `/api/meta`、`/api/ledger`、`/api/ledger.csv` 均不含 `api_key`；账本每次尝试的 key 字段脱敏为 `***` |
| **待执行（一票否决）** | 此前 OpenCSG Key 曾在工具输出中出现，且 `C:\Users\C\Desktop\tokenAPI\GitHubAccess.txt` 含明文 PAT/密码；**须轮换 OpenCSG Key 与 GitHub PAT**，更新魔搭 `/secrets` 与 Actions Secret 后重新部署，清理桌面明文文件 |

复核命令（提交前）：
```bash
python tools/preflight_submission.py   # 输出 submission/preflight_report_YYYYMMDD.md，0 红线才提交
git grep -nE 'sk-[A-Za-z0-9_-]{16,}|ms-[A-Za-z0-9_-]{24,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}'
```
期望：红线扫描 PASS（0 命中；仅允许文档中出现占位示例 `sk-***`）。

## 3. 调用账本与导出脱敏

- `GET /api/ledger` 与 `GET /api/ledger.csv`（UTF-8 BOM、24 列）仅保存**脱敏元数据**：`time, seq, trace_id, case_id, stage, role, model, endpoint, http_status, status, prompt_tokens, completion_tokens, reasoning_tokens, total_tokens, latency_ms, finish_reason, cost_est_cny, attempt, attempt_in_model, fallback_index, error_code, prompt_version, request_hash, response_hash`。
- **不含** Prompt 全文、证据原文、客户原文或任何密钥；请求/响应仅保留 SHA 前 16 位哈希。
- 导出 DOCX 只使用服务端已校验快照与虚构 `case_data.py`，不含 API Key、内部绝对路径、Prompt 或模型配置。
- 成本为按配置价目（输入 ¥2 / 输出 ¥8 每百万 tokens）**估算**，非 OpenCSG 平台账单；账本为进程内存态，重新部署清零（已在页面与文档注明）。

## 4. 生成式 AI 使用说明

| 环节 | 使用方式 | 人工审核 |
|---|---|---|
| 核心产品 D4 根因假设 + 5Why、8D 中/韩/英草稿 | 经 OpenCSG 网关 `/v1/chat/completions` 实时调用 `deepseek-v4.1-flash-1214`；服务端确定性校验（证据白名单、无证据降置信、5Why 截断、37/42 冲突并列、内部标记净化、G3 门禁） | 输出仅为草稿；根因由工程师在 G3 选定签批，最终由具备资质人员审核定稿 |
| 编码辅助 | 使用 AI 辅助编写/重构部分 Python/前端代码与测试 | 全部代码经人工审阅、单测 11 项与黄金集 28 条验证后入库 |
| 演示数据与文案 | K-01 虚构证据、示意照片、PPT/讲稿与 Q&A 由 AI 辅助起草 | 经人工逐项核对，与 v0.3.0 实测口径冻结，不含真实客户信息 |

**未实现边界（如实声明，不声称已做）**：真实文件解析（PDF/Excel/图片 OCR）、客户回复邮件草稿导出、RAG（`/v1/embeddings` + `/v1/rerank`）、视觉模型、数据库/多租户、登录鉴权与真实签批审计、自动发邮件、ERP/QMS 回写、企微通知、PPTX 自动生成、移动端查看/签批。详见 `07_专家团集体评估_v0.3.0.md`。

## 5. 人工责任与平台护栏

- **G3 演示门禁**：签批为页面按钮状态（无登录鉴权），响应 `gate.note`、DOCX 附录 B 与《作品说明》均明确标注；正式版将记录签批人、角色、时间与不可抵赖审计日志。
- **未签批不可导出**：服务端同时校验 `report.g3_signed` 与 `gate.g3_signed`，否则返回 `409 g3_not_signed`；未知/过期 `report_id` 返回 `404`；DOCX 每页带红色 `DRAFT · 未完成 G4 签批` 与斜向 DRAFT 水印。
- **不替代专业判断**：AI 输出不构成第三方认证、法律或安全裁定；量产前须按验证计划补齐证据并由具备资质人员审核。
- **平台护栏**：每 IP 12 次 / 600s + 全局每日 400,000 tokens / 120 次（UTC 日）；单次 90s 超时 + 45s 总时限；429/5xx 重试 2 次与角色降级；401/403 不重试；全部 API `Cache-Control: no-store`。

## 6. 开源许可、字体与素材

- 完整清单见 `THIRD_PARTY_LICENSES.md`：运行时 FastAPI（MIT）、Uvicorn（BSD-3-Clause）及传递依赖均为宽松许可；离线生成工具与许可已逐一披露。
- 不随仓库分发字体文件或模型权重；DOCX/PPT 指定系统字体名（Microsoft YaHei / Malgun Gothic / Calibri），缺失时回退。
- 示意图与演示文件为自研虚构素材；外部产业数字（800+ 汽配企业）标注来源（新华日报 2026-12-05）。

## 7. 提交前/后合规自检

- [ ] 轮换 OpenCSG Key 与 GitHub PAT，更新魔搭 `/secrets` 与 GitHub Secret 并重新部署。
- [ ] `git grep` 密钥扫描 0 命中；仓库/PPT/PDF/视频/CSV/DOCX/网盘包均无真实密钥、PII、真实客户文件。
- [ ] 全部 `【】` 占位已替换；口径与 06 号 Q&A、PPT、《作品说明》一致，不夸大未实现能力。
- [ ] 访谈、顾问与试用引用均经同意并匿名化（同意记录私有留存于 `submission/`，公开材料仅用匿名结果）。
- [ ] `THIRD_PARTY_LICENSES.md` 与本文件随作品材料包提交；生成式 AI 使用说明在 PPT P10 与《作品说明》第 8 条可见。
- [ ] 提交后保存回执截图；1/9 12:00 前检查补正，1/10 18:00 前锁死最终版。
