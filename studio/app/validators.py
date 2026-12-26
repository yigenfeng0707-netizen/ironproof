"""结构化输出解析与确定性校验中间件（`validate_claims`）。

规则（与 SPEC 7.2 一致）：
- 模型输出必须为 JSON 对象；解析失败交给上层触发一次修复重试。
- 证据引用只允许指向库内存在的 E-01..E-06；未知 ID 一律剔除并记录。
- 无支持证据的假设强制降为低置信；根因状态一律强制 `proposed`，只能由工程师经 G3 设置。
- 5Why 遇到证据缺口（gap=true）立即截断，不允许继续推断。
- 8D：缺 D1–D8 任一节视为无效；未经 G3 签批时 D4 强制为「根因未确认」的待签批文本。
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .case_data import CATEGORIES, EVIDENCE_IDS

VALID_IDS = set(EVIDENCE_IDS)

REPORT_HEADINGS: Dict[str, Dict[str, str]] = {
    "zh": {
        "D1": "D1 · 团队",
        "D2": "D2 · 问题描述",
        "D3": "D3 · 围堵措施",
        "D4": "D4 · 根因分析",
        "D5": "D5 · 纠正措施",
        "D6": "D6 · 验证",
        "D7": "D7 · 预防措施",
        "D8": "D8 · 结案与团队认可",
    },
    "ko": {
        "D1": "D1 · 팀 구성",
        "D2": "D2 · 문제 설명",
        "D3": "D3 · 봉쇄 조치",
        "D4": "D4 · 근본 원인 분석",
        "D5": "D5 · 시정 조치",
        "D6": "D6 · 시행 및 검증",
        "D7": "D7 · 예방 조치",
        "D8": "D8 · 종결 및 팀 인정",
    },
    "en": {
        "D1": "D1 · Team",
        "D2": "D2 · Problem Description",
        "D3": "D3 · Containment Actions",
        "D4": "D4 · Root Cause Analysis",
        "D5": "D5 · Corrective Actions",
        "D6": "D6 · Validation",
        "D7": "D7 · Preventive Actions",
        "D8": "D8 · Closure & Team Recognition",
    },
}

REPORT_TITLES: Dict[str, Tuple[str, str]] = {
    "zh": ("8D 纠正措施报告（AI 实时草稿）", "案件 K-01 · K Mobility（虚构）· 座椅骨架焊缝开裂 · 演示数据"),
    "ko": ("8D 시정 조치 보고서 (AI 실시간 초안)", "케이스 K-01 · K Mobility(가상) · 시트 프레임 용접부 균열 · 데모 데이터"),
    "en": ("8D Corrective Action Report (AI live draft)", "Case K-01 · K Mobility (fictional) · Seat frame weld cracks · Demo data"),
}

PENDING_D4_TEXT: Dict[str, str] = {
    "zh": (
        "根因尚未确认：当前仅列 H1/H2/H3 根因假设，证据缺口包括夹具定位销实测间隙、夹具保养记录、焊机编号与电流日志。"
        "根因须由工程师在 G3 选定并签批后，才写入 D4 结论。"
    ),
    "ko": (
        "근본 원인 미확정: 현재 H1/H2/H3 가설만 제시하며, 지그 위치결정 핀 실측 간격·보전 기록·용접기 번호 및 전류 로그 등 증거 공백이 있습니다. "
        "근본 원인은 엔지니어가 G3에서 선정·승인한 후에만 D4 결론으로 기재됩니다."
    ),
    "en": (
        "Root cause not confirmed: only hypotheses H1/H2/H3 are listed. Evidence gaps include measured locating-pin clearance, "
        "fixture maintenance records, and welder ID/current logs. The root cause is recorded in D4 only after an engineer selects and signs off at G3."
    ),
}

SIGNED_D4_SUFFIX: Dict[str, str] = {
    "zh": "（已由工程师在 G3 签批所选根因：{hid}；量产前仍需按验证计划补齐证据。）",
    "ko": " (엔지니어가 G3에서 선정·승인한 근본 원인: {hid}; 양산 전 검증 계획에 따라 증거를 보완해야 합니다.)",
    "en": " (Root cause selected and signed off by the engineer at G3: {hid}; evidence still to be completed per the verification plan before production.)",
}

FORBIDDEN_CONFIRM_PATTERNS = {
    "zh": ["根因已确认", "根因确认", "确认根因"],
    "ko": ["근본 원인 확정", "근본원인 확정", "근본 원인 확인됨"],
    "en": ["root cause confirmed", "root cause is confirmed", "confirmed root cause"],
}


def clean_text(value: Any, max_len: int) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\u0000", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.strip()
    if len(text) > max_len:
        text = text[:max_len].rstrip() + "…"
    return text


def _clean_list(values: Any, max_items: int, max_len: int) -> List[str]:
    if not isinstance(values, list):
        return []
    out: List[str] = []
    for item in values:
        if isinstance(item, (str, int, float)):
            text = clean_text(item, max_len)
            if text and text not in out:
                out.append(text)
        if len(out) >= max_items:
            break
    return out


def _filter_ids(values: Any) -> Tuple[List[str], int]:
    """返回 (有效证据 ID 列表, 被过滤的非法引用次数)。"""
    if not isinstance(values, list):
        return [], 0
    valid: List[str] = []
    dropped = 0
    for item in values:
        if not isinstance(item, str):
            dropped += 1
            continue
        ev = item.strip().upper()
        if ev in VALID_IDS:
            if ev not in valid:
                valid.append(ev)
        else:
            dropped += 1
    return valid, dropped


def parse_json_object(text: str) -> Dict[str, Any]:
    """从模型输出中提取首个/完整 JSON 对象（容忍 ```json 围栏与前后说明文字）。"""
    if not text or not text.strip():
        raise ValueError("empty_output")
    raw = text.strip().lstrip("\ufeff")
    candidates: List[str] = [raw]
    fenced = re.search(r"```(?:json)?\s*(.*?)```", raw, flags=re.S | re.I)
    if fenced:
        candidates.append(fenced.group(1).strip())
    first = raw.find("{")
    last = raw.rfind("}")
    if first != -1 and last > first:
        candidates.append(raw[first : last + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("json_parse_failed")


def _normalize_hypotheses(raw: Dict[str, Any], notes: List[str]) -> List[Dict[str, Any]]:
    items = raw.get("hypotheses")
    if not isinstance(items, list) or not items:
        raise ValueError("hypotheses_missing")
    cleaned: List[Dict[str, Any]] = []
    dropped_refs = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        statement = clean_text(item.get("statement"), 240)
        if not statement:
            continue
        support, dropped_s = _filter_ids(item.get("support_evidence_ids"))
        contra, dropped_c = _filter_ids(item.get("contradicting_evidence_ids"))
        dropped_refs += dropped_s + dropped_c
        contra = [ev for ev in contra if ev not in support]
        category = clean_text(item.get("category"), 8)
        if category not in CATEGORIES:
            category = "其他"
        confidence = clean_text(item.get("confidence"), 12).lower()
        if confidence not in ("high", "medium", "low"):
            confidence = "medium"
        if not support and confidence != "low":
            confidence = "low"
            notes.append("某假设无有效支持证据，已强制降为低置信")
        verification = clean_text(item.get("verification"), 320)
        required_data = _clean_list(item.get("required_data"), 6, 80)
        why_chain: List[Dict[str, Any]] = []
        raw_chain = item.get("why_chain")
        if isinstance(raw_chain, list):
            for step in raw_chain:
                if not isinstance(step, dict):
                    continue
                question = clean_text(step.get("question"), 120)
                answer = clean_text(step.get("answer"), 260)
                if not question and not answer:
                    continue
                q_ids, dropped_q = _filter_ids(step.get("evidence_ids"))
                dropped_refs += dropped_q
                # 规则：每一层必须有有效证据支持；无证据（或模型自标 gap）即视为缺口并立即停止
                gap = bool(step.get("gap")) or not q_ids
                why_chain.append(
                    {"question": question or "为什么？", "answer": answer, "evidence_ids": q_ids, "gap": gap}
                )
                if gap:
                    break
                if len(why_chain) >= 6:
                    break
        cleaned.append(
            {
                "id": "H%d" % (len(cleaned) + 1),
                "category": category,
                "statement": statement,
                "support_evidence_ids": support,
                "contradicting_evidence_ids": contra,
                "confidence": confidence,
                "verification": verification,
                "required_data": required_data,
                "why_chain": why_chain,
            }
        )
        if len(cleaned) >= 4:
            break
    if not cleaned:
        raise ValueError("hypotheses_empty_after_validation")
    if dropped_refs:
        notes.append("已剔除无效证据引用 %d 处" % dropped_refs)
    return cleaned


def validate_d4(raw: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """校验并收敛 D4 输出；返回 (clean, notes)。失败抛 ValueError。"""
    if not isinstance(raw, dict):
        raise ValueError("not_object")
    notes: List[str] = []
    hypotheses = _normalize_hypotheses(raw, notes)
    raw_root = raw.get("root_cause") if isinstance(raw.get("root_cause"), dict) else {}
    if str(raw_root.get("status", "")).lower() not in ("", "proposed"):
        notes.append("模型试图预设根因状态，已强制改回 proposed（根因只能由工程师签批）")
    elif raw_root.get("selected_hypothesis_id"):
        notes.append("模型试图代选根因，已清空 selected_hypothesis_id")
    root_cause = {
        "status": "proposed",
        "selected_hypothesis_id": None,
        "note": "根因只能由工程师在 G3 选定并签批；AI 输出仅为假设。",
    }
    evidence_gaps = _clean_list(raw.get("evidence_gaps"), 8, 160)
    if not evidence_gaps:
        merged: List[str] = []
        for hyp in hypotheses:
            for req in hyp.get("required_data", []):
                if req not in merged:
                    merged.append(req)
            for step in hyp.get("why_chain", []):
                if step.get("gap") and step.get("answer") and step["answer"] not in merged:
                    merged.append(step["answer"])
        evidence_gaps = _clean_list(merged, 8, 160)
    clean = {
        "summary": clean_text(raw.get("summary"), 320),
        "hypotheses": hypotheses,
        "root_cause": root_cause,
        "evidence_gaps": evidence_gaps,
        "confidence_note": clean_text(raw.get("confidence_note"), 320),
        "validation_notes": notes,
        "stage": "D4",
        "status": "awaiting_engineer_confirmation",
    }
    return clean, notes


_INTERNAL_MARKER_RE = re.compile(
    r"(?:gap\s*=\s*(?:true|false)|evidence_ids|why_chain|support_evidence_ids|"
    r"contradicting_evidence_ids|root_cause\.status)",
    re.I,
)
_GAP_PHRASE = {
    "zh": "证据缺口",
    "ko": "증거 격차",
    "en": "evidence gap",
}
_CONFLICT_KEYWORDS = {
    "zh": ("冲突", "待核实", "不一致", "二选一"),
    "ko": ("충돌", "상충", "확인 필요", "인적 확인", "불일치"),
    "en": ("conflict", "pending", "verification", "discrepancy", "either"),
}
_CONFLICT_REMINDER = {
    "zh": "不良数量冲突说明：邮件正文 37 件 vs 检验表汇总 42 件，二者冲突，待人工核实；本节未自行二选一。",
    "ko": "불량 수량 충돌: 고객 이메일 37건 vs 검사표 요약 42건으로 상충하며 인적 확인이 필요합니다. 어느 쪽도 단정하지 않습니다.",
    "en": "Defect quantity conflict: 37 pcs in the customer email vs 42 pcs in the inspection summary; conflict pending manual verification. Neither figure is adopted.",
}


def _add_note(notes: List[str], message: str) -> None:
    if message not in notes:
        notes.append(message)


def _scrub_report_content(content: str, lang: str, notes: List[str]) -> str:
    """确定性正文净化：去内部字段名/技术标记；凡涉及 37/42 必须并列并标注冲突。"""
    if _INTERNAL_MARKER_RE.search(content):
        _add_note(notes, "已剔除模型正文中的内部字段名/技术标记（如 gap=true / evidence_ids / why_chain）")
        content = re.sub(r"\bgap\s*=\s*(?:true|false)\b", _GAP_PHRASE.get(lang, "evidence gap"), content, flags=re.I)
        content = _INTERNAL_MARKER_RE.sub("", content)
        content = re.sub(r"\s{2,}", " ", content)
        content = re.sub(r"([，,])\s*\1+", r"\1", content).strip()

    has37 = bool(re.search(r"(?<!\d)37(?!\d)", content))
    has42 = bool(re.search(r"(?<!\d)42(?!\d)", content))
    if has37 or has42:
        if not (has37 and has42 and any(k in content.lower() for k in _CONFLICT_KEYWORDS.get(lang, ()))):
            _add_note(notes, "模型仅采用单一不良数量或未标注冲突，已追加确定性 37/42 冲突并列说明")
            reminder = _CONFLICT_REMINDER.get(lang, _CONFLICT_REMINDER["en"])
            base = content[: max(0, 1080 - len(reminder) - 1)].rstrip()
            content = (base + " " if base else "") + reminder
    return content


def validate_report(
    raw: Dict[str, Any],
    *,
    lang: str,
    g3_signed: bool,
    picked_id: Optional[str],
    hypotheses: Iterable[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[str]]:
    """校验并收敛 8D 输出；返回 (clean, notes)。缺节/空内容抛 ValueError。"""
    if lang not in REPORT_TITLES:
        raise ValueError("bad_lang")
    if not isinstance(raw, dict):
        raise ValueError("not_object")
    notes: List[str] = []
    sections_by_id: Dict[str, Dict[str, Any]] = {}
    raw_sections = raw.get("sections")
    if not isinstance(raw_sections, list):
        raise ValueError("sections_missing")
    dropped_refs = 0
    for sec in raw_sections:
        if not isinstance(sec, dict):
            continue
        sid = clean_text(sec.get("id"), 4).upper()
        if not re.fullmatch(r"D[1-8]", sid):
            heading = clean_text(sec.get("heading"), 60)
            match = re.match(r"D([1-8])", heading)
            if match:
                sid = "D" + match.group(1)
            else:
                continue
        content = clean_text(sec.get("content"), 1100)
        ev_ids, dropped = _filter_ids(sec.get("evidence_ids"))
        dropped_refs += dropped
        if sid in sections_by_id:
            # 重复节：保留内容更长/非空的一节
            if len(content) <= len(sections_by_id[sid].get("content", "")):
                continue
        if not content:
            continue
        sections_by_id[sid] = {
            "id": sid,
            "heading": clean_text(sec.get("heading"), 60),
            "content": content,
            "evidence_ids": ev_ids,
        }

    headings = REPORT_HEADINGS[lang]
    missing = [sid for sid in headings if sid not in sections_by_id]
    if "D4" in missing:
        # D4 有确定性兜底（未签批文本），不视为缺节
        missing.remove("D4")
    if missing:
        raise ValueError("missing_sections:" + ",".join(missing))

    selected_hyp: Optional[Dict[str, Any]] = None
    if g3_signed and picked_id:
        for hyp in hypotheses:
            if hyp.get("id") == picked_id:
                selected_hyp = hyp
                break
    effective_signed = bool(g3_signed and picked_id and selected_hyp is not None)
    if g3_signed and picked_id and selected_hyp is None:
        notes.append("G3 所选假设不在当前假设列表中，D4 按未签批处理")

    sections: List[Dict[str, Any]] = []
    for sid in [f"D{i}" for i in range(1, 9)]:
        item = sections_by_id.get(sid, {})
        heading = item.get("heading") or headings[sid]
        if not re.search(r"D%d" % int(sid[1]), heading):
            heading = headings[sid]
        content = item.get("content", "")
        ev_ids = item.get("evidence_ids", [])
        status = "draft"
        if sid == "D4":
            if not effective_signed:
                # 抗「模型擅自下根因结论」：未签批时 D4 强制为确定性待签批文本
                if content and any(p.lower() in content.lower() for p in FORBIDDEN_CONFIRM_PATTERNS[lang]):
                    notes.append("模型在未签批时声称根因已确认，已拦截并改写 D4")
                else:
                    notes.append("未经 G3 签批：D4 根因栏已强制为待签批文本")
                content = PENDING_D4_TEXT[lang]
                status = "pending_gate"
                ev_ids = ev_ids or ["E-01", "E-02", "E-03", "E-05", "E-06"]
            else:
                status = "signed"
                assert selected_hyp is not None
                suffix = SIGNED_D4_SUFFIX[lang].format(hid=selected_hyp["id"])
                if selected_hyp["id"] not in content:
                    statement = selected_hyp.get("statement", "")
                    content = (content + " " if content else "") + "假设 %s：%s。" % (
                        selected_hyp["id"],
                        statement,
                    )
                if not content.endswith(suffix):
                    content = content + suffix
                if selected_hyp.get("support_evidence_ids"):
                    for ev in selected_hyp["support_evidence_ids"]:
                        if ev not in ev_ids:
                            ev_ids.append(ev)
        content = _scrub_report_content(content, lang, notes)
        sections.append(
            {
                "id": sid,
                "heading": heading,
                "content": clean_text(content, 1200),
                "evidence_ids": ev_ids,
                "status": status,
            }
        )
    if dropped_refs:
        notes.append("已剔除无效证据引用 %d 处" % dropped_refs)
    fallback_title, fallback_subtitle = REPORT_TITLES[lang]
    hypothesis_statements: Dict[str, str] = {}
    raw_hs = raw.get("hypothesis_statements")
    if isinstance(raw_hs, dict):
        for hid, val in raw_hs.items():
            key = clean_text(hid, 4).upper()
            if not re.fullmatch(r"H[1-9]", key) or key in hypothesis_statements:
                continue
            localized = clean_text(val, 240)
            if localized:
                hypothesis_statements[key] = localized
    clean = {
        "lang": lang,
        "title": clean_text(raw.get("title"), 120) or fallback_title,
        "subtitle": clean_text(raw.get("subtitle"), 160) or fallback_subtitle,
        "sections": sections,
        "g3_signed": effective_signed,
        "picked": picked_id if effective_signed else None,
        "validation_notes": notes,
        "stage": "8D",
    }
    if hypothesis_statements:
        clean["hypothesis_statements"] = hypothesis_statements
    return clean, notes


__all__ = [
    "VALID_IDS",
    "REPORT_HEADINGS",
    "PENDING_D4_TEXT",
    "parse_json_object",
    "validate_d4",
    "validate_report",
    "clean_text",
]
