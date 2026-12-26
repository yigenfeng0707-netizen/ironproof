# -*- coding: utf-8 -*-
"""K-01 虚构演示源文件包完整性测试（纯标准库，不依赖 openpyxl/PyMuPDF）。"""
from __future__ import annotations

import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
BUNDLE = STATIC / "demo" / "k01"

EXPECTED_FILES = [
    "README.md",
    "k01_complaint.eml",
    "k01_inspection.xlsx",
    "k01_photos/photo_2.jpg",
    "k01_photos/photo_3.jpg",
    "k01_8d_history_2025.pdf",
]


class DemoBundleTests(unittest.TestCase):
    def test_bundle_files_exist_and_nonempty(self) -> None:
        for rel in EXPECTED_FILES:
            p = BUNDLE / rel
            self.assertTrue(p.is_file(), "missing " + rel)
            self.assertGreater(p.stat().st_size, 100, "empty " + rel)
        self.assertTrue((BUNDLE / "k01_photos" / "photo_2.jpg").read_bytes().startswith(b"\xff\xd8\xff"))
        self.assertTrue((BUNDLE / "k01_8d_history_2025.pdf").read_bytes().startswith(b"%PDF-"))

    def test_eml_and_xlsx_locators(self) -> None:
        eml = (BUNDLE / "k01_complaint.eml").read_text(encoding="utf-8")
        self.assertIn("正文第 2 段", eml)
        self.assertIn("37 件", eml)
        self.assertIn("24 小时", eml)
        self.assertIn("虚构", eml)

        with zipfile.ZipFile(BUNDLE / "k01_inspection.xlsx") as zf:
            self.assertIsNone(zf.testzip())
            s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            s2 = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
        self.assertIn('r="B12"', s1)
        self.assertIn("<v>1200</v>", s1)
        self.assertIn('r="B13"', s1)
        self.assertIn("焊缝开裂", s1)
        self.assertIn('r="D14"', s1)
        self.assertIn("SUM(D6:D13)", s1)
        self.assertIn("<v>42</v>", s1)
        self.assertIn('r="B7"', s2)
        self.assertIn("<v>7.8</v>", s2)
        self.assertIn('r="B9"', s2)
        self.assertIn("<v>8.0</v>", s2)

    def test_ui_exposes_download_links_and_honest_scope(self) -> None:
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn("下载源文件", js)
        for rel in EXPECTED_FILES[1:]:
            self.assertIn("static/demo/k01/" + rel, js)
        self.assertNotIn("向量 + 关键词 + rerank）召回", js)
        self.assertIn("虚构源文件", html)


if __name__ == "__main__":
    unittest.main()
