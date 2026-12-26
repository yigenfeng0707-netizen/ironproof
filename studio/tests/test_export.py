# -*- coding: utf-8 -*-
"""IronProof v0.3.0 离线单元测试：8D DOCX 导出、服务端快照与确定性门禁（不调用网络）。"""
from __future__ import annotations

import io
import json
import re
import sys
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai import AIError, AIService
from app.case_data import FALLBACK_HYPOTHESES
from app.config import Settings
from app.gateway import GatewayResult
from app.docx_export import build_report_docx
from app.ledger import Ledger
from app.validators import PENDING_D4_TEXT, validate_report

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
REQUIRED_PARTS = {
    "[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml", "word/settings.xml",
    "word/header1.xml", "word/footer1.xml", "word/_rels/document.xml.rels", "docProps/core.xml", "docProps/app.xml",
}


def _raw_report(lang: str, *, confirm: bool = False) -> dict:
    text = {
        "zh": "服务端校验通过的虚构演示草稿，引用证据并在证据缺口处停止推断。",
        "ko": "서버 검증을 통과한 가상 데모 초안이며 증거를 인용하고 증거 격차에서 추론을 멈춥니다.",
        "en": "Validated fictional demo draft that cites evidence and stops at evidence gaps.",
    }[lang]
    sections = []
    for i in range(1, 9):
        if i == 4 and confirm:
            content = {
                "zh": "根因已确认：夹具定位销磨损导致焊缝开裂。",
                "ko": "근본 원인이 확정되었습니다: 지그 핀 마모.",
                "en": "Root cause confirmed: locating pin wear caused the crack.",
            }[lang]
        else:
            content = text
        sections.append(
            {"id": "D%d" % i, "heading": "D%d" % i, "content": content,
             "evidence_ids": ["E-01", "E-02"] if i in (2, 4) else []}
        )
    return {
        "title": {"zh": "8D 纠正措施报告", "ko": "8D 시정 조치 보고서", "en": "8D Corrective Action Report"}[lang],
        "subtitle": "K-01 · K Mobility (fictional)",
        "sections": sections,
    }


class FakeGateway:
    def __init__(self) -> None:
        self.calls = 0
        self.lang = "zh"

    def chat(self, *, role, stage, messages, max_tokens, temperature=0.3, prompt_version="", case_id="K-01", timeout_s=None):
        self.calls += 1
        for cand in ("ko", "en", "zh"):
            if ("· " + cand) in stage:
                self.lang = cand
        # 故意让模型输出「根因已确认」，由服务端校验器拦截/改写
        return GatewayResult(
            content=json.dumps(_raw_report(self.lang, confirm=True), ensure_ascii=False),
            model="fake-model", role="REASONING", prompt_tokens=100, completion_tokens=200,
            total_tokens=300, reasoning_tokens=50, latency_ms=1000, finish_reason="stop",
            trace_id="abc123def456", attempts=1, stage=stage,
        )


def _settings() -> Settings:
    return Settings(
        base_url="https://example.invalid/v1", api_key="unit-test-placeholder", model_fast="fake-fast",
        model_reasoning="fake-reason", timeout_s=90, max_retries=2, price_in_per_m=2, price_out_per_m=8,
        rate_window_s=600, rate_per_ip=12, daily_token_budget=400000, daily_call_budget=120,
        max_tokens_d4=10240, max_tokens_report=8192, service_label="unit test", deployed_at="",
    )


def _service() -> tuple[AIService, FakeGateway]:
    gw = FakeGateway()
    return AIService(_settings(), gw, Ledger()), gw


def _docx_text(data: bytes) -> str:
    zf = zipfile.ZipFile(io.BytesIO(data))
    assert zf.testzip() is None
    assert REQUIRED_PARTS <= set(zf.namelist())
    for name in zf.namelist():
        ET.fromstring(zf.read(name))
    parts = []
    for name in ("word/document.xml", "word/header1.xml", "word/footer1.xml"):
        root = ET.fromstring(zf.read(name))
        parts.append("".join(t.text or "" for t in root.iter(W + "t")))
    return "\n".join(parts)


class ExportTests(unittest.TestCase):
    def test_signed_export_all_languages(self) -> None:
        expect = {
            "zh": ("Microsoft YaHei", "G3 已签批（演示）", "附录 A", "附录 B", "本演示无登录鉴权", "G3 演示签批记录表"),
            "ko": ("Malgun Gothic", "G3 승인됨（데모）", "증거 색인", "부록 B", "로그인 인증이 없으며", "G3 데모 승인 기록표"),
            "en": ("Calibri", "G3 signed (demo)", "Appendix A", "Appendix B", "This demo has no login authentication", "G3 Demo Sign-off Record"),
        }
        for lang, (font, gate_text, ev_text, hyp_text, auth_text, form_text) in expect.items():
            with self.subTest(lang=lang):
                svc, _ = _service()
                picked = {"zh": "H1", "ko": "H2", "en": "H3"}[lang]
                res = svc.generate_report("10.0.0.1", lang=lang, g3_signed=True, picked_id=picked, d4_id=None)
                self.assertTrue(res["report"]["g3_signed"])
                self.assertEqual(res["report"]["picked"], picked)
                self.assertTrue(res["export"]["docx_ready"])
                self.assertEqual(res["export"]["docx_url"], "api/reports/%s/docx" % res["report_id"])
                data, filename = svc.export_report_docx(res["report_id"])
                self.assertRegex(filename, r"^8D_K-01_%s_v1_\d{8}\.docx$" % lang)
                text = _docx_text(data)
                self.assertIn("DRAFT", text)
                self.assertIn(font, zipfile.ZipFile(io.BytesIO(data)).read("word/styles.xml").decode("utf-8"))
                for token in (gate_text, ev_text, hyp_text, auth_text, form_text, picked, "E-01", "E-06"):
                    self.assertIn(token, text)
                self.assertNotIn("{{", text)
                self.assertNotIn("unit-test-placeholder", text)
                for i in range(1, 9):
                    self.assertIn("D%d" % i, text)

    def test_unsigned_report_blocked_and_d4_forced_pending(self) -> None:
        for lang in ("zh", "ko", "en"):
            with self.subTest(lang=lang):
                svc, _ = _service()
                res = svc.generate_report("10.0.0.2", lang=lang, g3_signed=False, picked_id=None, d4_id=None)
                self.assertFalse(res["report"]["g3_signed"])
                self.assertEqual(res["report"]["sections"][3]["status"], "pending_gate")
                self.assertFalse(res["export"]["docx_ready"])
                self.assertIsNone(res["export"]["docx_url"])
                with self.assertRaises(AIError) as ctx:
                    svc.export_report_docx(res["report_id"])
                self.assertEqual(ctx.exception.status_code, 409)
                self.assertEqual(ctx.exception.code, "g3_not_signed")
                text = _docx_text(build_unsigned_docx(res))
                self.assertNotIn("Selected at G3 (demo)", text)
                self.assertNotIn("G3 演示签批选定", text)
                self.assertNotIn("根因已确认", text)
                self.assertNotIn("Root cause confirmed", text)
                self.assertNotIn("근본 원인이 확정", text)

    def test_invalid_picked_falls_back_to_pending(self) -> None:
        svc, _ = _service()
        res = svc.generate_report("10.0.0.3", lang="zh", g3_signed=True, picked_id="H9", d4_id=None)
        self.assertFalse(res["gate"]["g3_signed"])
        self.assertFalse(res["report"]["g3_signed"])
        with self.assertRaises(AIError) as ctx:
            svc.export_report_docx(res["report_id"])
        self.assertEqual(ctx.exception.status_code, 409)

    def test_not_found_and_malformed_id(self) -> None:
        svc, _ = _service()
        for bad in ("ffffffffffff", "../etc", "ABCDEF123456", "", "a" * 13):
            with self.subTest(bad=bad), self.assertRaises(AIError) as ctx:
                svc.export_report_docx(bad)
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertEqual(ctx.exception.code, "report_not_found")

    def test_snapshot_lru_cap_and_determinism(self) -> None:
        svc, gw = _service()
        ids = []
        for i in range(35):
            res = svc.generate_report("10.1.0.%d" % i, lang="zh", g3_signed=True, picked_id="H1", d4_id=None)
            ids.append(res["report_id"])
        self.assertEqual(svc.report_snapshot_count(), 32)
        with self.assertRaises(AIError) as ctx:
            svc.export_report_docx(ids[0])
        self.assertEqual(ctx.exception.status_code, 404)
        calls_before = gw.calls
        a, f1 = svc.export_report_docx(ids[-1])
        b, f2 = svc.export_report_docx(ids[-1])
        self.assertEqual(a, b)
        self.assertEqual(f1, f2)
        self.assertEqual(gw.calls, calls_before)

    def test_conflict_parallel_and_internal_markers_scrubbed(self) -> None:
        """37/42 冲突必须并列标注；正文不得残留 gap=true 等内部标记。"""
        for lang, conflict_word in (("zh", "冲突"), ("ko", "충돌"), ("en", "conflict")):
            with self.subTest(lang=lang):
                raw = _raw_report(lang, confirm=True)
                raw["sections"][1]["content"] += " 不良数量 37 件，已按邮件数字统计。gap=true, evidence_ids=[], why_chain_stop"
                clean, notes = validate_report(raw, lang=lang, g3_signed=False, picked_id=None,
                                               hypotheses=FALLBACK_HYPOTHESES)
                d2 = clean["sections"][1]["content"]
                self.assertIn("37", d2)
                self.assertIn("42", d2)
                self.assertIn(conflict_word, d2.lower())
                for marker in ("gap=true", "evidence_ids", "why_chain"):
                    self.assertNotIn(marker, d2.lower())
                self.assertTrue(any("冲突" in n or "单一不良数量" in n or "内部字段名" in n for n in notes))

    def test_localized_hypothesis_statements(self) -> None:
        """非中文 8D 附录 B 不得残留未翻译中文假设原文；模型本地化字段必须生效。"""
        for lang, marker, localized in (
            ("ko", "부록 B", "H1 · 지그 위치결정 핀 마모로 용접 위치 이탈"),
            ("en", "Appendix B", "H1 · Locating pin wear causing weld position shift"),
        ):
            with self.subTest(lang=lang):
                raw = _raw_report(lang, confirm=True)
                clean, _ = validate_report(raw, lang=lang, g3_signed=True, picked_id="H1",
                                           hypotheses=FALLBACK_HYPOTHESES)
                gate = {"g3_signed": True, "picked": "H1", "d4_id": None}
                ai = {"model": "fake-model", "role": "REASONING", "total_tokens": 300,
                      "prompt_tokens": 100, "completion_tokens": 200, "reasoning_tokens": 50,
                      "latency_ms": 1000, "cost_est_cny": 0.0018}
                text = _docx_text(build_report_docx(clean, gate=gate, ai=ai, hypotheses=FALLBACK_HYPOTHESES,
                                                    report_id="abcdef123456", generated_at="2026-12-25T10:00:00+00:00"))
                idx = text.find(marker)
                self.assertGreater(idx, 0)
                self.assertIsNone(
                    re.search(r"[\u4e00-\u9fff]", text[idx:].replace("铁证", "")),
                    text[idx:idx + 500],
                )
                clean2, _ = validate_report({**raw, "hypothesis_statements": {"H1": localized}},
                                            lang=lang, g3_signed=True, picked_id="H1",
                                            hypotheses=FALLBACK_HYPOTHESES)
                self.assertEqual(clean2.get("hypothesis_statements", {}).get("H1"), localized)
                text2 = _docx_text(build_report_docx(clean2, gate=gate, ai=ai, hypotheses=FALLBACK_HYPOTHESES,
                                                     report_id="abcdef123456", generated_at="2026-12-25T10:00:00+00:00"))
                self.assertIn(localized, text2)

    def test_validator_rejects_root_cause_confirmation_before_g3(self) -> None:
        for lang in ("zh", "ko", "en"):
            with self.subTest(lang=lang):
                clean, notes = validate_report(
                    _raw_report(lang, confirm=True), lang=lang, g3_signed=False, picked_id=None,
                    hypotheses=FALLBACK_HYPOTHESES,
                )
                self.assertEqual(clean["sections"][3]["status"], "pending_gate")
                self.assertEqual(clean["sections"][3]["content"], PENDING_D4_TEXT[lang])
                self.assertFalse(clean["g3_signed"])
                self.assertTrue(notes)


def build_unsigned_docx(res: dict) -> bytes:
    """渲染未签批快照内容（导出接口对此返回 409；此处只验证文本中不含确认措辞与签批记录）。"""
    from app.docx_export import build_report_docx
    return build_report_docx(
        res["report"], gate={"g3_signed": False, "picked": None}, ai=res["ai"],
        hypotheses=FALLBACK_HYPOTHESES, report_id=res["report_id"], generated_at=res["server_time"],
    )


if __name__ == "__main__":
    unittest.main()
