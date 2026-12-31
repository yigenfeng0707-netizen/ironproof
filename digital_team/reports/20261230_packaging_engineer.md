# 提交材料安全打包脚本报告（2026-12-30）

- **执行数字员工**：DT-03 交付打包工程师（脚本产出）；DT-00 项目总监（独立干跑复核）
- **脚本路径**：`tools/build_submission_package.ps1`
- **兼容性**：Windows PowerShell 5.1，无 Python / Git 依赖。

## 1. 脚本能力

- 显式白名单收集核心提交材料：PPT/PDF/讲稿/作品说明/分镜/截图/评测 4 份/K-01 源文件包/合规与进度文档。
- 真实用户证据仅纳入匿名 `.md` 摘要（`docs/interviews/insights_v1.md`、`docs/interviews/INT-*_匿名纪要.md`、`docs/advisor-feedback-v1.md`、`docs/partners/DP-*_匿名反馈.md`、`docs/partners/insights_v1.md`）。
- 默认缺材料即失败退出；`-AllowIncomplete` 可生成带 `INCOMPLETE DRAFT PACKAGE - NOT FOR SUBMISSION` 标记的草稿测试包；`-DryRun` 只输出清单不写文件。
- 排除敏感路径/文件，对文本文件执行密钥模式扫描（命中即拒绝打包且不输出命中值）。
- 生成 `00_SHA256SUMS.txt` 哈希清单，输出压缩包路径与大小。

## 2. 干跑复核结果

执行命令：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_submission_package.ps1 -DryRun
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_submission_package.ps1 -DryRun -AllowIncomplete
```

结果：

- 默认 DryRun：**FAIL（exit 1）**，正确拒绝，缺失项为：
  - `submission\IronProof_Demo_3min_v1.mp4`
  - 真实匿名用户证据（`docs/interviews/...` 或 `docs/advisor-feedback-v1.md` 或 `docs/partners/DP-*_匿名反馈.md`）
- `-AllowIncomplete` DryRun：**PASS（exit 0）**，列出 27 项必需清单，其中 25 项存在、2 项缺失；文本密钥扫描 0 命中。
- 脚本此前已生成一份 3.3MB 草稿测试包 `build/_test_package.zip`（带 INCOMPLETE 标记，不属于正式提交材料，已清理）。

## 3. 使用方式（材料齐备后）

```powershell
# 默认：缺少视频或真实用户证据时直接失败
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_submission_package.ps1

# 输出到指定路径
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_submission_package.ps1 -OutputPath build\IronProof_作品材料_v1.zip
```

生成后仍需人工检查压缩包内容并上传网盘；脚本不会上传、不会提交作品。

## 4. 已知限制

- 仅扫描文本扩展名中的密钥模式，二进制文件不扫描，不能替代 `preflight_submission.py` 与人工红线复核。
- 只纳入匿名摘要 `.md` 用户证据，不处理录音、截图、真实客户原件。
- 草稿包（`-AllowIncomplete`）禁止用于正式提交。
