# 公开 Demo 运维巡检报告（2026-12-30）

- **执行数字员工**：DT-07 运维巡检工程师
- **巡检方式**：公开 HTTP GET 只读探测；常规桌面浏览器 User-Agent；未登录任何账号、未提交表单、未携带任何凭据、未修改线上状态。
- **巡检时间**：2026-12-30 05:37 UTC（北京时间 13:37）
- **执行命令**：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\check_public_demo.ps1 -TimeoutSec 30 -JsonOut digital_team\reports\20261230_public_demo_check.json
```

## 1. 当前巡检结果

| 检查项 | URL | HTTP | 耗时 | 判定 | 关键细节 |
|---|---|---:|---:|---|---|
| 主演示 `/healthz` | `https://gsym236998-ironproof.ms.show/healthz` | 404 | 1,100 ms | **FAIL** | non-JSON or empty response |
| 主演示 `/api/meta` | `https://gsym236998-ironproof.ms.show/api/meta` | 404 | 203 ms | **FAIL** | non-JSON or empty response |
| 魔搭创空间页面 | `https://www.modelscope.cn/studios/gsym236998/ironproof` | 200 | 953 ms | **FAIL** | 页面可达，但内嵌 `Status:"Expired"` |
| GitHub Pages 备用页 | `https://yigenfeng0707-netizen.github.io/ironproof/` | 200 | 24,103 ms | **PASS** | 页面含 `IronProof` 标记 |

- **总体：FAIL（脚本退出码 1）**
- JSON 存档：`digital_team/reports/20261230_public_demo_check.json`
- 结论：主演示当前不可用/已过期；备用静态页可用。恢复前不得对外声称在线 Demo 为 `Running` 或 `live`。

## 2. 交付物

### 2.1 巡检脚本 `tools/check_public_demo.ps1`

- 兼容 Windows PowerShell 5.1；设置 TLS 1.2/1.1；使用 `-UseBasicParsing`。
- 参数：
  - `-TimeoutSec`：单请求超时，默认 20，允许 1–120；本次因 Pages 较慢使用 30。
  - `-JsonOut`：可选，写 JSON 报告（仅含状态、耗时、白名单字段与判定，不含响应全文/凭据）。
  - `-ExpectedVersion`：期望版本，默认 `0.3.0`。
- 判定逻辑：
  - `/healthz`：HTTP 200 且 JSON `status=ok`；
  - `/api/meta`：HTTP 200 且 `version=0.3.0`、`ai.mode=live`（兼容顶层 `mode`）、`model_check.state=ok`（兼容顶层 `model_check`）；
  - 创空间页面：HTTP 200 且页面内嵌状态不匹配 `Status: "Expired"`；
  - GitHub Pages：HTTP 200 且页面含 `IronProof` 标记。
- 任一检查失败时退出码为 1，全部通过为 0。

### 2.2 恢复手册 `docs/DEMO_RECOVERY_RUNBOOK.md`

包含：当前状态、可能原因（仅列不臆断）、空间所有者登录魔搭后台检查/重启/重部署步骤、GitHub Actions `workflow_dispatch` 触发方式与依赖配置、恢复后验证命令与成功标准、每日巡检/提交前检查、失败降级到 Pages/视频/本地 Docker 离线回放。

## 3. 验证记录

- 实际运行巡检脚本一次：输出 4 项检查（3 FAIL / 1 PASS），退出码 1，符合当前真实状态。
- JSON 报告已生成并检查：字段仅含 `checked_at_utc`、`timeout_sec`、`expected_version`、`overall`、`checks`（`name/url/status/elapsed_ms/ok/detail`），无敏感信息。
- 未登录魔搭后台，未尝试重启或修改线上状态；后台状态原因仍需空间所有者确认。

## 4. 待真人执行

1. 登录魔搭创空间后台检查 `gsym236998/ironproof` 的 `Expired` 原因并重启/重新部署至 `Running`。
2. 恢复后执行 `tools/check_public_demo.ps1 -TimeoutSec 30` 确认退出码 0 且关键字段达标；再跑 1 次真实 D4 + 8D 调用并检查账本。
3. 将每日 10:00 巡检纳入站会；提交前 24 小时内从无痕窗口 + 手机蜂窝网络复验。
