# 第三方依赖与素材许可清单（THIRD_PARTY_LICENSES）

> 核对日期：2026-12-26 ｜ 对应版本：v0.3.0（`faf9508` 之后）｜ 原则：运行时只使用 MIT / BSD / Apache-2.0 / PSF 等宽松许可；**不随仓库分发任何字体文件或第三方模型权重**。
> 复核命令：`python -m pip install -r studio/requirements.txt && python -m pip list --format=freeze`；许可字段以各包 METADATA / Classifier 为准。

## 1. 运行时依赖（`studio/requirements.txt` 及其传递依赖）

| 包 | 实测版本 | 许可 | 用途 |
|---|---|---|---|
| `fastapi` | 0.115.6 | MIT | Web API 与静态页服务 |
| `uvicorn` | 0.34.0 | BSD-3-Clause | ASGI 服务器（`0.0.0.0:7860`） |
| `starlette` | 0.41.3 | BSD-3-Clause | FastAPI 底层（响应/静态文件） |
| `pydantic` | 2.14.4 | MIT | 数据模型（间接依赖） |
| `pydantic-core` | 2.50.5 | MIT | pydantic 核心（间接依赖） |
| `click` | 8.5.1 | BSD-3-Clause | uvicorn CLI（间接依赖） |
| `h11` | 0.16.0 | MIT | HTTP/1.1 协议实现（间接依赖） |
| `anyio` | 4.16.0 | MIT | 异步兼容层（间接依赖） |
| `idna` | 3.22 | BSD-3-Clause | IDNA 编码（间接依赖） |
| `typing-extensions` | 4.16.0 | PSF-2.0 | 类型注解兼容（间接依赖） |
| `typing-inspection` | 0.4.5 | MIT | 类型检查工具（间接依赖） |
| `annotated-types` | 0.8.0 | MIT | 类型约束（间接依赖） |

> 传递依赖随安装环境可能增减（如 `sniffio`、`exceptiongroup` 等），许可均为 MIT / Apache-2.0 / BSD 类宽松许可；仓库**不复制第三方源码**，仅通过 `requirements.txt` 声明安装。

## 2. 自研模块（仓库内，无第三方代码复制）

- `studio/app/{config,case_data,ledger,gateway,validators,ai,docx_export,main}.py`：纯标准库 + FastAPI/Uvicorn；DOCX 导出为自研 `zipfile + WordprocessingML`（不依赖 `python-docx`），XLSX 演示样本为自研 OOXML 生成。
- `studio/app/static/{index.html,app.js,styles.css,favicon.svg}`：自研无依赖前端（无 CDN、无外部字体/图标库）。
- `studio/tests/`、`docs/evals/`、`submission/`：自研测试、黄金集、文档与演示素材。

## 3. 离线生成工具（仅用于制作仓库内演示资产，非运行时依赖、不随镜像分发）

| 工具 | 许可 | 用途与分发说明 |
|---|---|---|
| `openpyxl` 3.1.5 | MIT | 离线生成 `k01_inspection.xlsx` 并写入缓存值；库本身未分发 |
| `PyMuPDF` 2.3 | GNU AGPL-3.0 或 Artifex 商业双许可 | 离线生成 3 页 `k01_8d_history_2025.pdf` 与 10 页 `submission/IronProof_PPT_v1.pdf`；**仅使用其生成我们自有的虚构内容与截图，不分发该库或其修改版，输出文档不含库代码** |
| `python-pptx` 1.0.2 | MIT | 离线生成 `submission/IronProof_PPT_v1.pptx`；库本身未分发 |
| `Pillow` 13.0.0 | MIT-CMU | 上述 PPTX/PDF 生成中的图片尺寸读取；库本身未分发 |
| .NET `System.Drawing` | Microsoft .NET 运行时组件 | 离线绘制 `k01_photos/photo_2.jpg`、`photo_3.jpg` 虚构示意图；无第三方素材 |
| Microsoft Word 16.0 COM | 系统已安装软件 | 仅用于离线实开验证导出 DOCX（无修复提示、转 PDF 视觉核对），未随仓库分发 |

## 4. 字体与素材

- **字体**：DOCX 与 PPT/PDF 按语言指定 `Microsoft YaHei`（中文）、`Malgun Gothic`（韩文）、`Calibri`（英文），并在系统缺失时由 Word/WPS 自动回退；**仓库不包含、不分发任何字体文件**（Windows 系统字体权利归 Microsoft，PDF 中仅嵌入子集用于阅读，不单独分发字体）。
- **演示图片**：`k01_photos/photo_2.jpg`、`photo_3.jpg` 为本团队自绘虚构示意图，标注「虚构示意 / 非真实照片」，以自有作品提供；UI 截图均为本项目真实线上界面截图（虚构 K-01 数据）。
- **演示文档**：`k01_complaint.eml`、`k01_inspection.xlsx`、`k01_8d_history_2025.pdf` 与 `case_data.py` 中 E-01–E-06 均为本团队编写的虚构内容；虚构邮箱统一使用 `example` 保留域。
- **外部事实引用**：盐城经开区「4 家整车 + 800 多家零部件企业」引自新华日报 2026-12-05 公开报道，已在 PPT P2/P3 与 Q&A 标注来源；赛事规则数字来自官方页面快照（见 `01_专家团深度分析报告.md`）。

## 5. 模型与数据许可

- 模型由开放盐城 OPC 社区平台 OpenCSG 网关提供，线上配置 `deepseek-v4.1-flash-1214`；**仓库不含模型权重、不直连其他模型服务**，模型使用遵循平台服务条款。
- 演示与评测仅使用虚构 K-01 数据；未使用任何未授权真实客户文件、个人信息或商业秘密。

## 6. 合规声明

本项目未复制任何第三方专有源码、字体文件或商业素材；运行时依赖与离线工具许可如上表。若后续引入新依赖或素材，须先更新本清单并通过密钥/许可扫描。生成式 AI 用于编码辅助、虚构演示数据合成与文案润色，均经人工审核（详见 `docs/COMPLIANCE_PACK.md`）。
