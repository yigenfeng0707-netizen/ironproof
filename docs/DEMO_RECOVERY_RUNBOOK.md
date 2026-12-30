# 公开 Demo 恢复与巡检手册（2026-12-30）

> **适用对象**：铁证 IronProof 项目空间所有者 / 提交负责人。
> **当前状态（2026-12-30 13:55 巡检）**：魔搭创空间页面 11:28 曾显示 `Status:"Expired"`、`ms.show` 的 `/healthz` 与 `/api/meta` 404；13:55 打开创空间页面后实例自动唤醒为运行中，巡检 **PASS**：`/healthz` 200、`/api/meta` 200（`version=0.3.0`、`ai.mode=live`、`model_check.state=ok`），GitHub Pages 备用离线页 200。免费实例休眠后会再次表现为 `Expired`/404，演示或提交前请先运行 `tools/check_public_demo.ps1`；若再次失败，按本手册第 2 节处理，恢复前不得对外声称在线 Demo 为 `Running` 或 `live`。

> **自动保活**：已新增 `.github/workflows/keepalive-modelscope.yml`（每 15 分钟公开访问创空间页面并校验 `/healthz` 与 `/api/meta`）。推送到 GitHub `main` 后生效；它只做公开巡检/唤醒，不登录、不携带密钥、不绕过平台资源限制。详见 `docs/KEEPALIVE_AUTOMATION.md`。

## 1. 可能原因（仅列出，未登录后台核实）

- 魔搭创空间免费实例到期、被平台停止或休眠；
- 最近一次部署未处于运行状态，或构建/运行失败；
- 平台侧空间状态变更导致 `ms.show` 访问地址暂时不可用。

不要把推测当成结论；以空间后台显示的状态与构建/运行日志为准。

## 2. 立即恢复步骤（需空间所有者真人操作）

1. 使用空间所有者账号登录魔搭创空间，打开：
   `https://www.modelscope.cn/studios/gsym236998/ironproof`
2. 查看空间状态、最近一次部署记录、构建日志和运行日志，确认 `Expired` 的具体原因。
3. 若实例已停止/到期：按平台页面提示重启实例或重新部署（免费实例可能需重新激活/重启）。
4. 若需要从代码重新部署：
   - 打开 GitHub 仓库 `https://github.com/yigenfeng0707-netizen/ironproof` 的 **Actions**；
   - 选择工作流 **Deploy to ModelScope Studio (Docker)**（文件 `.github/workflows/deploy-modelscope.yml`）；
   - 点击 **Run workflow**，分支选 `main`；
   - 工作流依次执行：密钥扫描 → `compileall` → 单元测试 → 黄金集 → 本地 uvicorn 冒烟（`0.3.0` / `offline` / 503 安全拒绝）→ 同步 `studio/` 到创空间 Git 仓库 → OpenAPI 触发部署 → 轮询直至 `Running`。
   - 依赖的仓库配置：Variable `MODELSCOPE_STUDIO`、Secret `MODELSCOPE_TOKEN`（值不在本文档记录）。
5. 确认魔搭平台的 `/secrets` 与 `/variables` 仍有效（`OPENCSG_API_KEY` 仅放 `/secrets`；网关地址、模型角色、预算等放 `/variables`）；修改后按平台要求重新部署。
6. 恢复后执行下方第 3 节验证，再执行 1 次真实 D4 + 8D 调用并检查账本，确认在线 AI 可用。

## 3. 恢复后验证命令与成功标准

在项目根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\check_public_demo.ps1 -TimeoutSec 30 -JsonOut digital_team\reports\public_demo_check.json
```

> 说明：GitHub Pages 首次访问可能较慢（2026-12-30 实测约 24 秒），建议 `-TimeoutSec 30` 或更大；脚本默认 20 秒。

成功标准（脚本退出码 0，全部 PASS）：

| 检查项 | 成功标准 |
|---|---|
| `https://gsym236998-ironproof.ms.show/healthz` | HTTP 200，JSON `status=ok`、`version=0.3.0` |
| `https://gsym236998-ironproof.ms.show/api/meta` | HTTP 200，`version=0.3.0`、`ai.mode=live`、`model_check.state=ok` |
| `https://www.modelscope.cn/studios/gsym236998/ironproof` | HTTP 200，且页面内嵌状态不含 `Expired`（后台显示 `Running`） |
| `https://yigenfeng0707-netizen.github.io/ironproof/` | HTTP 200，页面含 `IronProof` 标记（离线降级页） |

补充人工验证：浏览器无痕窗口 + 手机蜂窝网络打开创空间页面，确认 iframe 中显示「在线 AI 版 v0.3.0」；点击生成 D4、G3 签批后生成一份 8D 并导出 DOCX；刷新账本/CSV。若任一步失败，保留截图与错误码，不要宣称通过。

## 4. 每日巡检与提交前检查

- **每日 10:00（北京时间）**：执行一次 `tools/check_public_demo.ps1 -TimeoutSec 30`，记录退出码与关键字段；把 JSON 存档到 `digital_team/reports/`。
- **任何配置/部署变更后**：立即重跑巡检 + 1 次真实调用验证。
- **提交前 24 小时内 / 正式提交前**：从无痕窗口 + 手机网络复验创空间与 Pages；确认主演示恢复 `Running` 后，才可把主链接按在线 AI 版填写。
- **若账本预算接近上限**：提前停止公开导流或准备独立演示实例；不要等到现场耗尽额度。

## 5. 失败降级方案

1. **主演示不可用期间**：只使用 GitHub Pages 离线静态演示（`https://yigenfeng0707-netizen.github.io/ironproof/`）和已录制的 3 分钟实拍视频作为兜底；对外明确说明“主演示临时恢复中，以下为离线演示/实拍”。
2. **提交材料中的链接**：主链接恢复前不要写“Running/live”；在提交前再次核验，必要时在提交说明中如实标注状态。
3. **现场演示**：准备 2 台设备 + 热点 + 离线视频 + 本地静态页；若主演示故障，30 秒内切换到离线演示或视频并如实说明，不伪造实时调用。
4. **本地 Docker 回放（开发机）**：可按 `studio/Dockerfile` 构建镜像并在本地 `:7860` 运行，用于离线界面回放；没有环境变量时自动进入 `offline` 静态模式，AI 接口返回 `503 not_configured`。不要把本地离线模式说成在线模型调用。

## 6. 关联文件

- 巡检脚本：`tools/check_public_demo.ps1`
- 最近巡检：`digital_team/reports/20261230_public_demo_check.json`、`digital_team/reports/20261230_ops_inspection.md`
- 部署工作流：`.github/workflows/deploy-modelscope.yml`、`.github/workflows/deploy-pages.yml`
- 提交前清单：`submission/OpenCSG提交页_字段核对清单.md`
- 进度与冲刺：`08_项目进度与剩余冲刺清单_20261230.md`
