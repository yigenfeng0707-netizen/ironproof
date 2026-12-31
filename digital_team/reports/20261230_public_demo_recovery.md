# 公开 Demo 恢复记录（2026-12-30）

- **执行**：DT-00 项目总监通过真实浏览器打开魔搭创空间页面
- **核验时间**：2026-12-30 13:55（北京时间）/ 05:55 UTC
- **动作**：打开 `https://www.modelscope.cn/studios/gsym236998/ironproof`，页面显示“仅公开体验 运行中”，应用 iframe 正常加载；未登录、未修改任何设置、未调用模型生成内容。
- **恢复前状态（11:28 北京时间）**：页面内嵌 `Status:"Expired"`；`ms.show` 根路径、`/healthz`、`/api/meta` 均 404。
- **恢复后巡检**：执行 `tools/check_public_demo.ps1 -TimeoutSec 30 -JsonOut digital_team/reports/20261230_public_demo_check_after_open.json`，结果 **PASS（exit 0）**：
  - `/healthz`：HTTP 200，`status=ok`、`service=ironproof-preview`、`version=0.3.0`
  - `/api/meta`：HTTP 200，`version=0.3.0`、`ai.mode=live`、`model_check.state=ok`
  - 魔搭创空间页面：HTTP 200，无 `Expired` 标记
  - GitHub Pages：HTTP 200，页面含 IronProof 标记
- **说明**：免费创空间实例在休眠后可能表现为 `Expired`/404；打开创空间页面可触发唤醒。后续仍需每日巡检，避免提交/评审期间再次休眠。
