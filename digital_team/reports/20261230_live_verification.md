# 在线演示只读核验报告（2026-12-30）

- **核验时间**：2026-12-30 11:28（北京时间）/ 03:28 UTC
- **执行数字员工**：DT-02 在线演示验证员
- **方法**：PowerShell `Invoke-WebRequest`，常规桌面浏览器 User-Agent，未登录、未提交表单、未携带任何凭据、未修改项目文件。
- **红线**：未记录任何 Key / Token / 凭据；仅记录公开响应状态与非敏感字段。

## 1. 结果总览

| # | URL | HTTP 状态 | 耗时 | 结果摘要 |
|---|---|---|---:|---|
| 1 | `https://gsym236998-ironproof.ms.show/healthz` | **404** | 5,465 ms | 主演示后端健康检查不可用 |
| 2 | `https://gsym236998-ironproof.ms.show/api/meta` | **404** | 213 ms | 主演示 API 不可用，无法读取 version / ai.mode / features |
| 3 | `https://www.modelscope.cn/studios/gsym236998/ironproof` | **200** | 665 ms | 创空间页面可打开（10,220 bytes，标题 `ironproof - ModelScope 魔搭社区`），但页面内嵌数据 `Status:"Expired"` |
| 4 | `https://yigenfeng0707-netizen.github.io/ironproof/` | **200** | 9,077 ms | 备用静态页可访问（43,808 bytes），标题「铁证 IronProof · 汽配产业证据驱动 8D 质量智能体（在线 AI 预览版 v0.3）」 |
| 补 | `https://gsym236998-ironproof.ms.show/` | **404** | — | 直连根路径同样 404，进一步确认主演示当前未处于可服务状态 |

## 2. 关键观察

1. **主演示当前不可用**：`ms.show` 根路径、`/healthz`、`/api/meta` 均返回 404；创空间页面仍可打开，但页面内嵌 JSON 的 `Status` 字段为 `"Expired"`，`SupportEdit:false`。这与 2026-12-26 记录的 `Running` 状态相比发生了状态变化。
2. **未能验证 `/api/meta` 字段**：因接口 404，本次无法核对 `version`、`stage`、`mode`、`ai.mode`、`model_check.state`、`features`；不推测其当前值。
3. **备用静态页正常**：GitHub Pages 返回 200，且标题表明仍为 v0.3 离线演示版；按项目 README，静态页在无后端时自动降级为离线示例并禁用 AI / DOCX / 账本刷新。
4. **可能原因（仅推断，未验证）**：魔搭创空间免费实例到期/休眠/被停止，或空间部署状态失效。需要空间所有者登录魔搭后台确认并重启/重新部署；数字员工无账号权限，未执行任何变更。

## 3. 建议动作（需真人/账号所有者）

1. **立即登录魔搭创空间后台**检查 `gsym236998/ironproof` 状态页，确认 `Expired` 原因，并重启或重新部署到 `Running`。
2. 恢复后重新访问 `/healthz` 与 `/api/meta`，确认 `version=0.3.0`、`ai.mode=live`、`model_check.state=ok`；再跑 1 次 D4 + 8D 真实验证并检查账本。
3. 若免费实例会周期性过期，提交前需把“空闲保活/重新部署”纳入每日巡检，并准备本地 Docker 回放或视频兜底。
4. 在正式提交前从无痕窗口 + 手机蜂窝网络复验创空间页面与 iframe 内的在线 AI 横幅。
5. 在恢复前，对外提交/演示材料不得声称在线 Demo 当前为 `Running` 或 `live`；应如实标记为需恢复，或仅使用 GitHub Pages 离线演示。

## 4. 限制

- 仅执行了公开 HTTP GET 只读探测；未登录魔搭账号，无法查看后台日志或触发重启。
- `Status:"Expired"` 来自创空间页面 HTML 内嵌 JSON，未通过官方管理 API 二次确认。
- GitHub Pages 仅验证 HTML 可访问，未执行浏览器端交互与 console 检查。
