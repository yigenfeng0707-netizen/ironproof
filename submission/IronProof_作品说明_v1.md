# 铁证 IronProof — 面向汽配产业的证据驱动 8D 质量智能体｜作品说明 v1

> 版本口径：**v0.3.0 在线 AI 预览版（2026-12-26 线上实测）**。本说明只陈述已实现并实测的能力；未实现项明确列为正式版范围，不夸大、不编造用户或评测结果。

1. **目标用户**：盐城及长三角中小汽车零部件企业质量工程师/质量经理；服务多家工厂的独立质量顾问（OPC）。目标场景为 24h 围堵 / 48h 初版 8D 与韩系客户多语沟通。

2. **核心问题**：客诉邮件、检验表与缺陷照片分散；37 vs 42 数量冲突需人工核实；根因靠经验，写错导致纠正无效与二次投诉；韩/英 8D 草稿与证据索引手工拼接耗时。**单份 8D 行业常见 4–8 小时为待访谈校准基线**（截至 2026-12-31 已归档访谈 0 场；12/31–1/3 完成首批访谈与 QA 顾问评审，1/4–1/6 Design Partner 试用，1/7 前按真实结果回填）。

3. **核心功能（v0.3.0 已实测）**：
   - 虚构演示案件 K-01（K Mobility 为虚构）与 6 条结构化证据 E-01–E-06，附可下载的虚构源文件包（`.eml / .xlsx / 示意照片 / 3 页历史 8D PDF`）与定位键对照；点击 `[E-xx]` 可查看摘录并下载源文件核对。
   - **OpenCSG 网关实时 D4 根因假设 + 5Why**（3–4 条 5M1E 假设、支持/相反证据、验证方式与证据缺口），服务端快照 `d4_id`（32 LRU）。
   - **G3 演示签批门禁**：选候选后签批；未签批（或所选假设不在服务端快照中）时 D4 强制 `pending_gate`，DOCX 导出返回 `409 g3_not_signed`。
   - **中/韩/英 8D 草稿**（D1–D8 八节）与 `report_id` 快照；**DRAFT DOCX 导出**（`8D_K-01_{lang}_v1_{YYYYMMDD}.docx`，每页红色 DRAFT 页眉与斜向水印、证据索引附录 A、本地化假设与 G3 演示签批记录表附录 B、合规声明附录 C；中/韩/英字体、无未翻译中文假设）。
   - **调用账本与脱敏 CSV**（24 列、UTF-8 BOM）：每次网关尝试（含失败/重试/降级/修复重试）记录模型、角色、端点、tokens（含推理）、延迟、估算成本、trace、错误码；不含 Key、Prompt 或证据/客户原文。
   - **护栏与降级**：每 IP 12 次/600 秒 + 全局每日 400,000 tokens / 120 次调用；超时与总时限、429/5xx 重试 2 次 + 角色降级、401/403 不重试；无后端自动降级为静态示例（GitHub Pages）。

4. **模型接入方式**：全部 AI 调用只走开放盐城 OPC 社区平台 **OpenCSG AI 网关** `https://opencsg.com/aigateway/v1/chat/completions`（OpenAI 兼容）。线上实际模型 `deepseek-v4.1-flash-1214`，由魔搭创空间 `/variables` 的 `OPENCSG_MODEL_FAST` 与 `OPENCSG_MODEL_REASONING` 配置，代码不硬编码模型 ID；`OPENCSG_API_KEY` 仅存 `/secrets` 环境变量，不入库/不写日志/不回显；启动时异步 `GET /v1/models` 自检（线上 24 个可用模型）。核心功能（D4 假设与 8D 草稿）均为平台模型真实调用，无其他模型直连。模型为 OpenCSG API 市场在架 `Commercial API`（`https://opencsg.com/models/deepseek-ai/DeepSeek-V4.1-Flash-1214`，MIT，1M 上下文）；官方牌价（每百万 tokens）忙时 08:00–22:00 输入 ¥2.20 / 输出 ¥8.80、闲时 22:00–08:00 输入 ¥1.10 / 输出 ¥4.40（缓存命中 ¥0.04 / ¥0.02），产品内成本按配置价目估算、非平台账单。`/v1/embeddings`、`/v1/rerank` 与视觉模型尚未接入，属正式版知识库路线。

5. **测试计划与结果**：
   - **离线确定性规则评测**：`studio/tests/golden.jsonl` 28 条，**28/28 PASS**（`docs/evals/eval_report_20261226.md`），覆盖证据白名单、无证据降置信、5Why 截断、G3 门禁、37/42 冲突并列、内部标记净化、三语本地化、DOCX 导出、网关 401 不重试、限流、提示注入、快照 LRU。**声明：此为服务端规则评测，不等同模型生成准确率。**
   - 单元测试 **11 项 PASS**（`python -m unittest discover -s studio/tests -v`）；结构化测试记录 **T-01 ~ T-18**（`docs/evals/test_records.md`），含真实失败迭代 T-08（`502 truncated`，8,025 tokens / ¥0.052914）与 T-09 修复关闭（D4 预算 6144→10240、温度 0.4→0.3）。
   - 线上真实 OpenCSG 调用累计 **15 次**（v0.3.0，含 12/30 补测 2 次；约 110.7k tokens、估算约 ¥0.65、**0 错误**，12/30 批次已归档 `ledger_redacted_20261230.csv`）；12/25–26 历史批次线上浏览器 E2E 7 次（51,373 tokens、¥0.30302、平均 22.5s、0 console error）；Word 16.0 COM 实开中/韩/英导出稿 4–5 页无修复提示。
   - **待补（1/17 前）**：30 条专家标注质量盲评（D4 Top-3 命中率、韩语术语一致性目标 ≥98%、「少量修改后可发客户」比例）与 Design Partner 试用反馈；当前不虚报准确率与用户数。

6. **运行成本**：按配置价目估算（输入 ¥2 / 输出 ¥8 每百万 tokens，非平台账单）；单次报告 6.3k–9.7k tokens / ¥0.035–0.063；一次完整演示（D4 + 一份 8D）约 13k–16k tokens / **¥0.07–0.10**；三语对照 4 次 31,114 tokens / ¥0.187634；DOCX 导出不调用模型、¥0。详见 `docs/evals/cost-note.md`。

7. **赛期进展**：2026-12-24 全新选题与报名 → 12/25 网关贯通、v0.2.0 上线并实测 → 12/26 v0.3.0 DOCX 导出、K-01 虚构源文件包、28 条黄金集与口径冻结上线；公开 Demo `https://www.modelscope.cn/studios/gsym236998/ironproof`（2026-12-30 13:55 巡检恢复运行：`/healthz` 与 `/api/meta` 200、`ai.mode=live`；免费实例休眠后需先打开创空间唤醒，**以提交时复核为准**），备用静态页 `https://yigenfeng0707-netizen.github.io/ironproof/`（2026-12-30 核验 HTTP 200 可用），GitHub 仓库 `https://github.com/yigenfeng0707-netizen/ironproof`。均为赛期新增，无原有项目基础。

8. **合规与声明**：演示案件、客户（K Mobility）、证据与测试数据均为**虚构**，不含真实客户文件、个人数据或商业秘密；AI 输出为**草稿**，G3 签批为演示按钮状态（无登录鉴权），不替代具备资质人员的审核签批与第三方认证；未签批导出被程序拒绝（409），导出文件带 DRAFT 水印；API Key 仅存平台 Secret/环境变量并需轮换更新；调用账本与 CSV 脱敏；生成式 AI 用于编码辅助、演示数据合成与文案润色，均经人工审核；开源/字体/素材许可见 `THIRD_PARTY_LICENSES.md`，完整合规说明见 `docs/COMPLIANCE_PACK.md`。

---

**演示入口**：`https://www.modelscope.cn/studios/gsym236998/ironproof`｜**代码仓库**：`https://github.com/yigenfeng0707-netizen/ironproof`｜**评测与测试证据**：`docs/evals/`｜**专家集体评估**：`07_专家团集体评估_v0.3.0.md`
