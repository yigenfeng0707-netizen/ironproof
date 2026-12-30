# 魔搭创空间自动保活说明（GitHub Actions）

## 1. 工作流

- 文件：`.github/workflows/keepalive-modelscope.yml`
- 触发：`schedule` 每 15 分钟一次 + 手动 `workflow_dispatch`
- 运行内容（全部为公开 GET，不登录、不带密钥、不调用模型生成）：
  1. 访问创空间公开页面 `https://www.modelscope.cn/studios/gsym236998/ironproof`，触发休眠实例唤醒；
  2. 最多 12 次轮询 `https://gsym236998-ironproof.ms.show/healthz`（每次间隔 10 秒），要求 HTTP 200 且 `status=ok`；
  3. 读取 `/api/meta`，校验 `ai.mode=live` 与 `model_check.state=ok`，版本异常仅告警；
  4. 在 Actions 的 Job Summary 写入本次结果。

## 2. 启用步骤（需提交到 GitHub）

工作流只有在推送到仓库默认分支 `main` 后才会被 GitHub 识别。当前工作区无法直接推送（本机无 git/无仓库写权限），需要用户在 GitHub 仓库提交该文件，或本地执行：

```bash
git add .github/workflows/keepalive-modelscope.yml docs/KEEPALIVE_AUTOMATION.md
git commit -m "ci: add ModelScope Studio keepalive workflow"
git push origin main
```

推送后：
1. 打开 GitHub 仓库 → Actions → **Keepalive ModelScope Studio**；
2. 点 **Run workflow** 手动跑一次，确认日志最后出现 `keepalive OK`；
3. 之后每 15 分钟自动执行；若仓库 60 天无提交，GitHub 会暂停 scheduled workflow，需要重新启用。

## 3. 线上验证记录（2026-12-30）

- 已推送到 `yigenfeng0707-netizen/ironproof` 的 `main` 分支：
  - 首次提交 `4ef1bfa`：新增工作流、说明、恢复手册与巡检脚本；
  - 修复提交 `1af4e80`：修正 `model_check` 从 `ai.model_check` 读取。
- 手动触发 `workflow_dispatch` 验证：
  - run `52693266496`：**success**（`Wake ModelScope Studio page`、`Poll /healthz`、`Verify /api/meta is live` 全部通过）；
  - 链接：`https://github.com/yigenfeng0707-netizen/ironproof/actions/runs/52693266496`。
- 说明：首轮 run `52692918590` 因脚本按顶层读取 `model_check` 而失败，已修正并复测通过。

## 4. 注意事项与边界

- 这是“定时访问公开页面 + 健康检查”，不能绕过平台账号限制、资源到期或封禁；若魔搭后台显示空间被停止/到期，仍需空间所有者登录处理。
- GitHub Actions 的 cron 在高负载时可能延迟数分钟；15 分钟间隔是保活巡检，不保证毫秒级实时在线。
- 只探测公开页面与公开健康接口，不读取、不传递任何 OpenCSG Key、魔搭令牌或 GitHub Secret。
- 若平台规则调整或明确不允许自动访问，应停用本工作流，改用人工打开创空间页面唤醒 + GitHub Pages 离线降级 + 3 分钟视频兜底。
- 提交/评审关键日请提前运行一次 `tools/check_public_demo.ps1` 或手动触发本工作流，不要完全依赖定时任务。
