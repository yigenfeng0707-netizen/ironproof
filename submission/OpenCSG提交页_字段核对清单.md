# OpenCSG 作品提交页 · 字段核对清单（v1）

> **当前状态（2027-01-01 10:07 已正式提交）**：OpenCSG 提交页状态已由用户确认变为**「已提交 · 提交于 2027/1/1 10:07:07」**（主账号 fengyigen，提交后仍可编辑直到进入评审）。提交内容：标题 + 414 字简介 + 演示链接 + 代码仓库 + **演示视频 v2 实拍版直链**（用户提交前已自行更新为 `IronProof_Demo_3min_v2.mp4`，经快照回读确认）+ 百度网盘链接（dcfa）。**待办**：① 归档回执截图 `submission/OpenCSG_提交回执.png`（截图工具故障，待用户另存）；② 1/3–1/6 用户证据补齐后重传网盘包。
> **官方时间窗口**：报名截止 2027-01-08 18:00；作品提交 2027-01-04 → **01-10 18:00**；补正 01-09 12:00；初赛评审 01-11~15；复赛 01-16~17；决赛 01-23 盐城线下。**建议 1/7 打包上传网盘并替换材料链接+提取码，1/10 前完成最终提交并截图。**

## 1. 逐字段核对表

| # | 提交页字段 | 应填内容 | 证据 / 来源 | 核对方式 | 状态 |
|---|---|---|---|---|---|
| 1 | 项目名称 | 铁证 IronProof — 面向汽配产业的证据驱动 8D 质量智能体 | `README.md`、`04_报名项目简述_300-500字.md` | 与报名简述一致 | ☐ |
| 2 | 赛道 / 方向 | 灵感成真·AI 应用共创（单一赛道，制造业/汽配质量场景） | `01_专家团深度分析报告.md` | 与报名一致 | ☐ |
| 3 | 团队信息 | 队长与成员、账号绑定主账号一致（按实际名单填写，不夸大） | 报名凭证 `submission/` | 核对主账号绑定截图 | ☐ |
| 4 | **演示链接（主）** | ✅ 已填 `https://gsym236998-ironproof.ms.show/`（12/31 填入并保存草稿；GET `/healthz` 200 已复验） | 创空间公开页；展示名 v0.3.0 | 提交前再次巡检 `/healthz`、`/api/meta` 200；无痕窗口 + 手机蜂窝网打开，确认 iframe 中横幅「在线 AI 版 v0.3.0」 | ☑ 已填（提交前复验） |
| 5 | 备用链接（如页面支持） | `https://yigenfeng0707-netizen.github.io/ironproof/`（静态离线降级） | Pages Actions `#51889153002` 全绿 | 确认禁用 AI/DOCX/账本按钮、0 console error | ☐ |
| 6 | 代码仓库 | `https://github.com/yigenfeng0707-netizen/ironproof`（公开 main） | 公开 main；2026-12-31 已同步 12/31 成果（最新提交 `f1f42fe` + 口径补丁，以远程 main 为准） | 公开可访问、无 Key、Actions 全绿 | ☐ |
| 7 | **演示视频** | ✅ 已提交 **v2 实拍版直链** `https://github.com/yigenfeng0707-netizen/ironproof/blob/main/submission/IronProof_Demo_3min_v2.mp4`（真实调用录屏 9.90MB / 189.50s，用户提交前自行替换，2027-01-01 快照回读确认） | 分镜与口播脚本 `submission/IronProof_3分钟实拍视频_分镜与口播.md`（文首 v2 成品说明）；main @ acb7919 | 规格/解码/抽帧/音量校验通过（12/31）；三段等待不跳切；旁白与画面数字一致 | ☑ 已提交 v2 直链 |
| 8 | PPT / 作品材料 | **`submission/IronProof_PPT_v2.pdf`（10 页视觉增强版，已确认为提交版）** + `IronProof_作品说明_v1.md`；v1 PPT/PDF 保留作备份 | 逐页讲稿 `IronProof_PPT_v1_逐页内容与讲稿.md`（口径两版一致） | ≤10 页、中/韩文字体正常、无 `【】` 占位 | ☐ |
| 9 | **作品材料网盘链接 + 提取码** | ✅ 已填 `https://pan.baidu.com/s/1ZGAfqg3kqY0dnmF8jnHhSA?pwd=dcfa`（提取码 `dcfa`，永久有效；12/31 22:03 上传 `IronProof_作品材料_v1.zip` 18.43MB / 34 文件，分享链接 GET 200 验证通过） | `tools/build_submission_package.ps1`（密钥扫描 0 命中；包内含 `00_SHA256SUMS.txt` 清单） | 无痕窗口验证链接与提取码可下载 | ☑ 已填（提交前复验提取码） |
| 10 | 模型接入说明 | OpenCSG 网关 `https://opencsg.com/aigateway/v1/chat/completions`；模型 `deepseek-v4.1-flash-1214`（env `OPENCSG_MODEL_FAST/REASONING`）；Key 仅 `/secrets`；`/v1/models` 自检；账本为实时数据：12/30 快照 2 条/累计 15 次；**12/31 实拍录制新增 3 次真实调用（D4 + 中 8D + 韩 8D），快照 5 条/累计 18 次、0 错误**（当日账本 CSV 已归档，PPT 中的“2 条”为 12/31 上午快照） | `submission/IronProof_作品说明_v1.md` 第 4 条、根 README 第七节、`docs/evals/ledger_redacted_20261231.csv` | 与页面账本/CSV 可交叉验证 | ☐ |
| 11 | 测试计划/结果 | 28 条离线规则黄金集 28/28 PASS + 11 项单测 + T-01~T-18 结构化记录（含失败迭代与 12/30 补测）+ 30 条质量盲评计划（1/17） | `docs/evals/test_records.md`、`eval_report_20261226.md`、`cost-note.md` | 区分规则评测与模型准确率；不虚报达标 | ☐ |
| 12 | 运行成本说明 | 标准单案约 ¥0.07–0.10、三语全案约 ¥0.19–0.30（估算，非账单）；账本快照：12/30 为 2 条/累计 15 次/约 110.7k tokens/约 ¥0.65；**12/31 实拍录制后为 5 条/累计 18 次/约 132k tokens/约 ¥0.77**；预算 400k tokens/日 | `docs/evals/cost-note.md`、`docs/evals/ledger_redacted_20261231.csv` | 与账本口径一致（账本为实时数据，以线上为准） | ☐ |

## 2. 网盘打包清单（放同一个压缩包，命名 `IronProof_作品材料_v1.zip`）

- `submission/IronProof_PPT_v2.pdf`、`IronProof_PPT_v2.pptx`（提交版）、`IronProof_PPT_v1.pdf`、`.pptx`（备份）、`IronProof_PPT_v1_逐页内容与讲稿.md`、`IronProof_作品说明_v1.md`
- `submission/IronProof_Demo_3min_v2.mp4`（**实拍版·真实调用录屏，9.90MB / 189.50s，提交首选**）+ `IronProof_Demo_3min_v1.mp4`（合成演示片兑底，7.65MB / 180.87s）+ `IronProof_3分钟实拍视频_分镜与口播.md`
- `submission/assets/ui-*.png`（真实界面截图）
- `docs/evals/eval_report_20261226.md`、`eval_run_20261226.json`、`test_records.md`、`cost-note.md`
- `studio/tests/golden.jsonl`、`studio/app/static/demo/k01/`（K-01 虚构源文件包）
- `docs/P0-4_用户证据执行包.md` 及**已真实归档**的访谈纪要/顾问反馈/试用反馈（1/7 后补入；没有不编）
- `07_专家团集体评估_v0.3.0.md`、`README.md`、`studio/README.md`、`THIRD_PARTY_LICENSES.md`、`docs/COMPLIANCE_PACK.md`
- **禁止打包**：`C:\Users\C\Desktop\tokenAPI\` 任何文件、`.env`、OpenCSG Key、GitHub PAT、魔搭令牌、真实客户文件或 PII。

## 3. 提交红线扫描（点击提交前逐项打勾）

- [ ] **轮换 OpenCSG API Key 与 GitHub PAT**，更新魔搭 `/secrets` 与 GitHub Actions Secret 并重新部署；旧 Key 已失效。
- [ ] 运行 `python tools/preflight_submission.py` 输出 PASS（报告存 `submission/preflight_report_YYYYMMDD.md`）；仓库/PPT/PDF、视频字幕、CSV、DOCX、网盘包无 `sk-` / `ms-` / `ghp_` 真实密钥、无 `【】` 未替换占位、无 `gap=true` 内部标记残留。
- [ ] 全部演示与测试数据显著标注虚构（K Mobility（虚构）、K-01）；无真实客户名/人名/邮箱/电话/商标/商业秘密。
- [ ] 与 06 号 Q&A、PPT、作品说明口径一致：**不声称**上传解析、RAG/视觉、G1–G5、登录鉴权、真实签批审计、30 条质量盲评或任何已完成的访谈/客户（如未真实完成）。
- [ ] **提交前再次巡检魔搭主演示保持 `Running`**（2026-12-30 13:55 已恢复运行；休眠后会再次 404，需先打开创空间页面唤醒；GitHub Pages 离线页 200 可用但仅静态示例），再从陌生手机蜂窝网 + 无痕电脑打开公开 Demo；账本今日预算余量 ≥30% 或有离线回放/视频兜底。
- [ ] 报名与作品团队信息一致；主账号绑定确认；已保存提交草稿截图。

## 4. 提交后动作

1. **点「提交作品」后保存提交回执/截图**至 `submission/OpenCSG_提交回执_YYYYMMDD.png`。
2. 1/9 12:00 前检查补正意见；1/10 18:00 前完成最终版。
3. 将真实访谈/顾问/试用结果回填 `06_评委问答库` Q3/Q22、PPT P8 与《作品说明》，重新打包更新网盘链接（如平台允许覆盖）。
4. 同步在 `07_专家团集体评估_v0.3.0.md` 执行记录标记 P0-1 / P0-4 / P0-5 已关闭。

> **提醒**：本清单只准备字段与证据，**不会自动提交**；点「提交作品」前请用户确认。
