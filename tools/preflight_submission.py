# -*- coding: utf-8 -*-
"""提交前红线扫描与材料完整性检查（纯标准库，不联网、不读任何凭据文件）。

用法：python tools/preflight_submission.py
输出：stdout 摘要 + submission/preflight_report_YYYYMMDD.md；有红线则退出码 1。
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
EXCLUDE_DIRS = {".git", "__pycache__", "node_modules"}
PLACEHOLDER_EXEMPT = {"05_路演PPT大纲与逐页讲稿.md", "preflight_submission.py"}
EXPLANATORY_RE = re.compile(r"不出现|不得|禁止|禁语|不声称|已替换|替换为|豁免|口径越界|占位符")
TEXT_EXTS = {".md", ".py", ".js", ".html", ".css", ".txt", ".json", ".jsonl", ".yml", ".yaml", ".eml", ".csv", ".svg", ".toml"}

SECRET_PATTERNS = [
    ("openai_sk", re.compile(r"sk-[A-Za-z0-9_\-]{16,}")),
    ("modelscope_ms", re.compile(r"ms-[A-Za-z0-9_\-]{24,}")),
    ("github_pat", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("github_pat_v2", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("aws_akia", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]
PLACEHOLDER_RE = re.compile(r"【[^】]+】")
FORBIDDEN_CLAIMS = [
    ("60 秒全语种", re.compile(r"60\s*秒(?:出)?(?:全|中/韩/英|三语)")),
    ("15 分钟定稿", re.compile(r"15\s*分钟定稿")),
    ("已接入 RAG", re.compile(r"已接入\s*RAG|已调用\s*/v1/(?:embeddings|rerank)")),
    ("质量盲评已达 98%", re.compile(r"术语一致性\s*[≥>]=?\s*98%\s*（?实测")),
]
REQUIRED_FILES = [
    "README.md", "THIRD_PARTY_LICENSES.md", "docs/COMPLIANCE_PACK.md",
    "docs/evals/eval_report_20261226.md", "docs/evals/eval_run_20261226.json",
    "docs/evals/test_records.md", "docs/evals/cost-note.md",
    "studio/tests/golden.jsonl", "studio/tests/eval_golden.py",
    "studio/app/static/demo/k01/README.md", "studio/app/static/demo/k01/k01_complaint.eml",
    "studio/app/static/demo/k01/k01_inspection.xlsx", "studio/app/static/demo/k01/k01_8d_history_2025.pdf",
    "submission/IronProof_PPT_v2.pdf", "submission/IronProof_PPT_v2.pptx",
    "submission/IronProof_PPT_v1_逐页内容与讲稿.md", "submission/IronProof_作品说明_v1.md",
    "submission/IronProof_3分钟实拍视频_分镜与口播.md", "submission/OpenCSG提交页_字段核对清单.md",
    "submission/assets/ui-evidence.png", "submission/assets/ui-rootcause.png",
    "submission/assets/ui-report.png", "submission/assets/ui-ledger.png",
    "07_专家团集体评估_v0.3.0.md",
]
OPTIONAL_FILES = ["submission/IronProof_Demo_3min_v1.mp4", "submission/OpenCSG_提交回执.png", "submission/IronProof_PPT_v1.pdf", "submission/IronProof_PPT_v1.pptx"]


def iter_files():
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        yield rel, p


def main() -> int:
    issues = []
    secrets = []
    placeholders = []
    claims = []
    for rel, path in iter_files():
        if path.suffix.lower() not in TEXT_EXTS or rel.name.startswith("preflight_report_"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            if EXPLANATORY_RE.search(line):
                continue
            for label, pat in SECRET_PATTERNS:
                for m in pat.finditer(line):
                    secrets.append(f"{rel}:{line_no}:{label}:{m.group()[:6]}***")
            if rel.name not in PLACEHOLDER_EXEMPT:
                for m in PLACEHOLDER_RE.finditer(line):
                    placeholders.append(f"{rel}:{line_no}:{m.group()}")
            if rel.parts[0] in ("submission", "studio", "docs") or rel.name in ("README.md", "06_评委问答库与冠军自检清单.md"):
                for label, pat in FORBIDDEN_CLAIMS:
                    if pat.search(line):
                        claims.append(f"{rel}:{line_no}:{label}")
    if secrets:
        issues.append(f"密钥命中 {len(secrets)} 处")
    if placeholders:
        issues.append(f"未替换占位符 {len(placeholders)} 处")
    if claims:
        issues.append(f"口径越界 {len(claims)} 处")

    missing = [rel for rel in REQUIRED_FILES if not (ROOT / rel).is_file()]
    if missing:
        issues.append(f"必需文件缺失 {len(missing)} 项")
    too_big = []
    for rel, path in iter_files():
        if rel.parts[0] == "submission" and path.stat().st_size > 20 * 1024 * 1024:
            too_big.append(f"{rel}: {path.stat().st_size / 1024 / 1024:.1f} MB")
    if too_big:
        issues.append(f"submission 单文件 >20MB：{', '.join(too_big)}")

    opt_missing = [rel for rel in OPTIONAL_FILES if not (ROOT / rel).is_file()]
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    lines = [
        f"# 提交前红线扫描报告（{today} UTC）", "",
        "- 扫描范围：仓库全部文本（排除 .git/__pycache__/node_modules），不读取任何凭据文件。",
        f"- **结论：{'PASS（0 红线）' if not issues else 'FAIL：' + '；'.join(issues)}**", "",
        "| 检查项 | 结果 | 说明 |", "|---|---|---|",
        f"| 密钥正则（sk-/ms-/ghp_/AKIA/私钥） | {'PASS' if not secrets else 'FAIL'} | {len(secrets)} 命中 |",
        f"| 未替换占位符 `【…】` | {'PASS' if not placeholders else 'FAIL'} | {len(placeholders)} 命中（历史大纲 05 豁免） |",
        f"| 目标态夸大口径 | {'PASS' if not claims else 'FAIL'} | {len(claims)} 命中 |",
        f"| 必需材料完整性 | {'PASS' if not missing else 'FAIL'} | {len(REQUIRED_FILES) - len(missing)}/{len(REQUIRED_FILES)} |",
        f"| submission 单文件 ≤20MB | {'PASS' if not too_big else 'FAIL'} | {'全部通过' if not too_big else ', '.join(too_big)} |",
        "", "## 尚待用户执行（不属静态扫描）", "",
        "- [ ] 轮换 OpenCSG API Key 与 GitHub PAT，更新魔搭 `/secrets` 与 Actions Secret 并重新部署。",
        "- [ ] 真实完成 ≥3 场访谈、1 位 QA 顾问评审、≥1 份 Design Partner 反馈并回填 Q&A / PPT P8。",
        f"- [ ] 录制并放入 3 分钟实拍视频：{OPTIONAL_FILES[0]}" + ("（已存在）" if (ROOT / OPTIONAL_FILES[0]).is_file() else "（缺失）"),
        "- [ ] 上传网盘包并填写链接+提取码；由用户确认后点击 OpenCSG「提交作品」并保存回执截图。",
    ]
    if secrets:
        lines += ["", "## 密钥命中明细（已脱敏）", ""] + [f"- `{s}`" for s in secrets[:30]]
    if placeholders:
        lines += ["", "## 占位符明细", ""] + [f"- `{s}`" for s in placeholders[:30]]
    if claims:
        lines += ["", "## 口径越界明细", ""] + [f"- `{s}`" for s in claims[:30]]
    if missing:
        lines += ["", "## 缺失文件", ""] + [f"- `{s}`" for s in missing]
    report = SUB / ("preflight_report_%s.md" % today)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("preflight:", "PASS" if not issues else "FAIL", "|", "；".join(issues) if issues else "0 红线")
    print("required:", len(REQUIRED_FILES) - len(missing), "/", len(REQUIRED_FILES),
          "| optional missing:", ", ".join(opt_missing) if opt_missing else "none")
    print("report:", report.relative_to(ROOT))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
