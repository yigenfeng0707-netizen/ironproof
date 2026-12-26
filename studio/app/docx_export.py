"""8D 草稿 DOCX 导出（纯标准库：zipfile + WordprocessingML，不依赖第三方包）。

契约：
- 仅导出服务端已校验且经 G3 有效签批的 8D 快照；未签批由上层返回 409。
- 文档结构：标题与元信息表 → D1–D8 正文（含证据角标）→ 附录 A 证据索引
  → 附录 B 根因假设与 G3 演示签批记录 → 附录 C 声明与合规。
- 每页页眉含红色 DRAFT 标识与 VML 斜向 DRAFT 水印；页脚含页码与虚构演示声明。
- 中 / 韩 / 英分别设置 eastAsia / cs 字体（Microsoft YaHei / Malgun Gothic / Calibri），
  确保 Word 打开韩文、中文不乱码。
- 不包含 API Key、内部 Prompt 文本或任何非演示数据。
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as _xml_escape

from .case_data import CASE, CASE_ID, EVIDENCE
from .validators import SIGNED_D4_SUFFIX

_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

FONTS = {
    "zh": {"ascii": "Calibri", "east": "Microsoft YaHei", "cs": "Microsoft YaHei", "lang": "zh-CN"},
    "ko": {"ascii": "Calibri", "east": "Malgun Gothic", "cs": "Malgun Gothic", "lang": "ko-KR"},
    "en": {"ascii": "Calibri", "east": "Microsoft YaHei", "cs": "Microsoft YaHei", "lang": "en-US"},
}

LANG_NATIVE = {"zh": "简体中文（zh）", "ko": "한국어（ko）", "en": "English（en）"}
CONF_LABEL = {
    "zh": {"high": "高", "medium": "中", "low": "低"},
    "ko": {"high": "높음", "medium": "보통", "low": "낮음"},
    "en": {"high": "High", "medium": "Medium", "low": "Low"},
}

L = {
    "zh": {
        "draft": "DRAFT · 草稿（待质量工程师审核）· 未完成 G4 最终签批",
        "meta_title": "文件信息",
        "rows": {
            "case": "案件",
            "lang": "语言",
            "gate": "G3 门禁",
            "picked": "选定根因（演示签批）",
            "gen": "生成记录",
            "notice": "数据声明",
        },
        "case_value": "K-01（虚构演示案件）· K Mobility（虚构）· 座椅骨架 · 后排左侧 · 批次 LOT-2612-A",
        "gate_signed": "已签批（演示）",
        "gate_unsigned": "未签批",
        "picked_value": "%s · %s（支持证据：%s）",
        "gen_value": "模型 %s · 角色 %s · %s tokens（输入 %s / 输出 %s，其中推理 %s）· 耗时 %.1fs · 估算 %s · 生成于 %s · report_id %s",
        "notice_value": "演示案件 K-01 及客户 K Mobility 均为虚构；本文为 AI 起草的 8D DRAFT，须由具备资质的质量工程师审核修改后定稿。",
        "body": "8D 报告正文",
        "status_signed": "G3 已签批（演示）",
        "status_pending": "根因未确认（待 G3 签批）",
        "ev_prefix": "证据",
        "appendix_a": "附录 A · 证据索引",
        "appendix_b": "附录 B · 根因假设与 G3 演示签批记录",
        "appendix_c": "附录 C · 声明与合规",
        "ev_cols": ["编号", "类型", "来源与定位", "证据摘要（演示数据节选）"],
        "hyp_cols": ["编号", "类别", "根因假设（证据驱动）", "置信", "支持证据", "验证方式"],
        "picked_mark": "✔ G3 演示签批选定",
        "signoff": "G3 签批记录（演示环境）：工程师在页面选定 %s 并点击签批；本演示无登录鉴权，签批为页面按钮状态，正式版将记录签批人、角色、时间与不可抵赖的审计日志。所选根因仍须按验证计划补齐证据后方可量产。",
        "signoff_form": {
            "title": "G3 演示签批记录表",
            "cols": ["签批项", "演示记录"],
            "rows": [
                ("签批人", "演示工程师（无登录鉴权）"),
                ("角色", "质量工程师（演示）"),
                ("签批时间", "{time}"),
                ("G3 结论", "选定 {picked}（页面演示签批，非正式电子签名）"),
                ("后续要求", "量产前须按验证计划补齐证据，并由具备资质人员审核签批"),
            ],
        },
        "disclaimers": [
            "本文由「铁证 IronProof」在线 AI 预览版（v0.3.0）经 OpenCSG 网关实时生成，为 DRAFT 草稿，未完成 G4 最终签批，不得作为最终 8D 提交客户。",
            "演示案件 K-01、客户 K Mobility 及全部证据、人员、日期均为虚构，仅用于产品预览。",
            "AI 只提供带证据的假设与草稿；根因由工程师在 G3 选定并签批。服务端确定性校验保证：证据编号仅限 E-01–E-06、未知引用被剔除、无支持证据的假设降为低置信、根因状态不可由模型预设为已确认。",
            "8D 证据编号 [E-xx] 与附录 A 一一对应；D4 的 5Why 在证据缺口处停止，不继续推断。",
            "成本为按配置价目估算（非 OpenCSG 平台账单）；脱敏调用明细见页面「调用账本」与 CSV 导出。",
        ],
        "page": ("第 ", " 页"),
        "footer_left": "IronProof 铁证 · 虚构演示 K-01 · 草稿须经质量工程师审核",
    },
    "ko": {
        "draft": "DRAFT · 초안（품질 엔지니어 검토 필요）· G4 최종 승인 미완료",
        "meta_title": "문서 정보",
        "rows": {
            "case": "사건",
            "lang": "언어",
            "gate": "G3 게이트",
            "picked": "선정 근본 원인（데모 승인）",
            "gen": "생성 기록",
            "notice": "데이터 고지",
        },
        "case_value": "K-01（가상 데모 사건）· K Mobility（가상）· 시트 프레임 · 후열 좌측 · 로트 LOT-2612-A",
        "gate_signed": "승인됨（데모）",
        "gate_unsigned": "미승인",
        "picked_value": "%s · %s（지지 증거: %s）",
        "gen_value": "모델 %s · 역할 %s · %s tokens（입력 %s / 출력 %s, 추론 %s）· %.1fs · 추정 %s · 생성 %s · report_id %s",
        "notice_value": "데모 사건 K-01과 고객 K Mobility는 모두 가상입니다. 본 문서는 AI가 작성한 8D DRAFT이며 자격을 갖춘 품질 엔지니어의 검토·서명이 필요합니다.",
        "body": "8D 보고서 본문",
        "status_signed": "G3 승인됨（데모）",
        "status_pending": "근본 원인 미확정（G3 승인 대기）",
        "ev_prefix": "증거",
        "appendix_a": "부록 A · 증거 색인",
        "appendix_b": "부록 B · 근본 원인 가설 및 G3 데모 승인 기록",
        "appendix_c": "부록 C · 고지 및 컴플라이언스",
        "ev_cols": ["번호", "유형", "출처 및 위치", "증거 요약（데모 발췌）"],
        "hyp_cols": ["번호", "분류", "근본 원인 가설（증거 기반）", "신뢰도", "지지 증거", "검증 방법"],
        "picked_mark": "✔ G3 데모 승인 선정",
        "signoff": "G3 승인 기록（데모 환경）: 엔지니어가 페이지에서 %s을(를) 선정하고 승인 버튼을 클릭했습니다. 본 데모에는 로그인 인증이 없으며 승인은 화면 버튼 상태입니다. 정식 버전에서는 승인자·역할·시간·감사 로그를 기록합니다. 선정된 근본 원인은 검증 계획에 따라 증거를 보완한 후 양산에 적용해야 합니다.",
        "signoff_form": {
            "title": "G3 데모 승인 기록표",
            "cols": ["항목", "데모 기록"],
            "rows": [
                ("승인자", "데모 엔지니어 (로그인 인증 없음)"),
                ("역할", "품질 엔지니어 (데모)"),
                ("승인 시각", "{time}"),
                ("G3 결론", "{picked} 선정 (화면 데모 승인, 공식 전자서명 아님)"),
                ("후속 조치", "양산 전 검증 계획에 따라 증거를 보완하고 자격을 갖춘 엔지니어의 검토·승인 필요"),
            ],
        },
        "disclaimers": [
            "본 문서는 「IronProof 铁证」 온라인 AI 프리뷰(v0.3.0)가 OpenCSG 게이트웨이를 통해 실시간 생성한 DRAFT 초안이며 G4 최종 승인이 완료되지 않아 고객 제출용 최종 8D로 사용할 수 없습니다.",
            "데모 사건 K-01, 고객 K Mobility 및 모든 증거·인원·날짜는 가상이며 제품 미리보기 목적으로만 사용됩니다.",
            "AI는 증거가 연결된 가설과 초안만 제공하며, 근본 원인은 엔지니어가 G3에서 선정·승인합니다. 서버 측 결정론적 검증은 증거 번호를 E-01–E-06으로 제한하고, 알 수 없는 참조를 제거하며, 지지 증거가 없는 가설을 낮은 신뢰도로 강등하고, 모델이 근본 원인을 확정으로 사전 설정하지 못하게 합니다.",
            "8D 증거 번호 [E-xx]는 부록 A와 일대일로 대응합니다. D4의 5Why는 증거 격차에서 중단하며 추가 추론하지 않습니다.",
            "비용은 설정된 단가 기준 추정치이며 OpenCSG 플랫폼 청구서가 아닙니다. 비식별 호출 내역은 페이지의 호출 원장과 CSV 내보내기에서 확인할 수 있습니다.",
        ],
        "page": ("페이지 ", ""),
        "footer_left": "IronProof · 가상 데모 K-01 · 품질 엔지니어 검토용 초안",
    },
    "en": {
        "draft": "DRAFT · Draft for Quality Engineer review · Not yet G4-approved",
        "meta_title": "Document Information",
        "rows": {
            "case": "Case",
            "lang": "Language",
            "gate": "G3 gate",
            "picked": "Selected root cause (demo sign-off)",
            "gen": "Generation record",
            "notice": "Data notice",
        },
        "case_value": "K-01 (fictional demo case) · K Mobility (fictional) · Seat frame · Rear left · Batch LOT-2612-A",
        "gate_signed": "Signed (demo)",
        "gate_unsigned": "Unsigned",
        "picked_value": "%s · %s (supporting evidence: %s)",
        "gen_value": "Model %s · Role %s · %s tokens (input %s / output %s, reasoning %s) · %.1fs · est. %s · generated %s · report_id %s",
        "notice_value": "Demo case K-01 and customer K Mobility are fictional. This document is an AI-drafted 8D DRAFT and must be reviewed and approved by a qualified quality engineer before finalization.",
        "body": "8D Report Body",
        "status_signed": "G3 signed (demo)",
        "status_pending": "Root cause unconfirmed (awaiting G3)",
        "ev_prefix": "Evidence",
        "appendix_a": "Appendix A · Evidence Index",
        "appendix_b": "Appendix B · Root-cause Hypotheses & G3 Demo Sign-off Record",
        "appendix_c": "Appendix C · Disclaimers & Compliance",
        "ev_cols": ["ID", "Type", "Source & locator", "Evidence excerpt (demo data)"],
        "hyp_cols": ["ID", "Category", "Root-cause hypothesis (evidence-driven)", "Confidence", "Supporting evidence", "Verification"],
        "picked_mark": "✔ Selected at G3 (demo)",
        "signoff": "G3 sign-off record (demo environment): the engineer selected %s on the page and clicked sign-off. This demo has no login authentication and sign-off is a page button state; the production version will record signer, role, timestamp and a tamper-evident audit log. The selected root cause still requires verification-plan evidence before mass production.",
        "signoff_form": {
            "title": "G3 Demo Sign-off Record",
            "cols": ["Field", "Demo record"],
            "rows": [
                ("Signer", "Demo engineer (no login authentication)"),
                ("Role", "Quality Engineer (demo)"),
                ("Timestamp", "{time}"),
                ("G3 decision", "Selected {picked} (page demo sign-off, not a formal electronic signature)"),
                ("Follow-up", "Complete verification-plan evidence and obtain qualified engineer review before production"),
            ],
        },
        "disclaimers": [
            "Generated live via the OpenCSG gateway by IronProof online AI preview (v0.3.0). This is a DRAFT and has not received final G4 approval; it must not be submitted to the customer as the final 8D.",
            "Demo case K-01, customer K Mobility, and all evidence, people and dates are fictional and for product preview only.",
            "AI only provides evidence-linked hypotheses and drafts; the root cause is selected and signed off by an engineer at G3. Server-side deterministic validation restricts evidence IDs to E-01–E-06, removes unknown references, downgrades hypotheses without supporting evidence to low confidence, and prevents the model from pre-setting root_cause.status to confirmed.",
            "8D evidence markers [E-xx] map one-to-one to Appendix A. The D4 5Why chain stops at evidence gaps and does not speculate further.",
            "Costs are estimates based on configured rates (not an OpenCSG invoice); masked call records are available in the in-app call ledger and CSV export.",
        ],
        "page": ("Page ", ""),
        "footer_left": "IronProof · Fictional demo K-01 · Draft for quality engineer review",
    },
}

EVIDENCE_EXCERPT_LIMIT = 150

# 无 D4 在线快照（fallback 假设集）时的中/韩/英本地化陈述；模型生成的假设由 report.hypothesis_statements 本地化
FALLBACK_I18N = {
    "ko": {
        "H1": "지그 위치결정 핀 마모로 용접 위치가 어긋나 국부적 가용접이 발생",
        "H2": "용접 전류가 순간적으로 하한 미달로 너겟 부족·용접 균열이 발생",
        "H3": "입고 재료 두께 또는 표면 상태 편차로 용접 불량이 발생",
    },
    "en": {
        "H1": "Locating pin wear on the welding fixture shifts weld position and causes local cold weld",
        "H2": "Welding current momentarily drops below the lower limit, reducing nugget size and causing cracks",
        "H3": "Incoming material thickness or surface condition deviation weakens the weld",
    },
}
_LOCALIZATION_NOTE = {
    "ko": "(D4 본문 참조 · 가설 원문의 번역 검토 필요)",
    "en": "(see D4 body · hypothesis statement requires localization review)",
}
_VERIFICATION_NOTE = {
    "ko": "(D4 본문의 검증 계획 참조)",
    "en": "(see verification plan in D4 body)",
}
CATEGORY_I18N = {
    "zh": {"机": "机", "法": "法", "料": "料", "人": "人", "环": "环", "测": "测", "其他": "其他"},
    "ko": {"机": "기계", "法": "방법", "料": "자재", "人": "사람", "环": "환경", "测": "측정", "其他": "기타"},
    "en": {"机": "Machine", "法": "Method", "料": "Material", "人": "Man", "环": "Milieu", "测": "Measurement", "其他": "Other"},
}
FALLBACK_VERIFICATION_I18N = {
    "ko": {
        "H1": "위치결정핀 간극 측정 및 지그 보전 기록 확인; 교체 후 3연속 로트 박리 시험",
        "H2": "용접기 번호가 포함된 전류 로그 및 파라미터 윈도우 정의 확보 후 2건 저전류 기록 대조",
        "H3": "입고 COA, 두께 검사 및 공급업체 변경 이력 확보 후 재평가",
    },
    "en": {
        "H1": "Measure locating-pin clearance and review jig maintenance records; run peel tests on 3 consecutive lots after replacement",
        "H2": "Obtain machine-ID current logs and parameter-window definition, then review the two low-current records",
        "H3": "Retrieve incoming COA, thickness sampling and supplier change records before reassessment",
    },
}
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _hyp_statement(
    hyp: Dict[str, Any],
    lang: str,
    report: Dict[str, Any],
    gate: Dict[str, Any],
) -> str:
    """按目标语言选择假设陈述；避免中/韩/英报告附录出现未翻译的中文假设原文。"""
    hid = str(hyp.get("id") or "")
    raw = str(hyp.get("statement") or "")
    localized = (report.get("hypothesis_statements") or {}).get(hid)
    if isinstance(localized, str) and localized.strip():
        return localized.strip()
    if lang == "zh":
        return raw
    if gate.get("d4_id") is None and hid in FALLBACK_I18N.get(lang, {}):
        return FALLBACK_I18N[lang][hid]
    if _CJK_RE.search(raw):
        return _LOCALIZATION_NOTE.get(lang, "(see D4 body)")
    return raw


def _hyp_category(hyp: Dict[str, Any], lang: str) -> str:
    raw = str(hyp.get("category") or "")
    return CATEGORY_I18N.get(lang, CATEGORY_I18N["zh"]).get(
        raw, raw if not _CJK_RE.search(raw) else CATEGORY_I18N[lang]["其他"]
    )


def _hyp_verification(hyp: Dict[str, Any], lang: str, gate: Dict[str, Any]) -> str:
    raw = str(hyp.get("verification") or "—")
    if lang == "zh" or not _CJK_RE.search(raw):
        return raw
    hid = str(hyp.get("id") or "")
    if gate.get("d4_id") is None and hid in FALLBACK_VERIFICATION_I18N.get(lang, {}):
        return FALLBACK_VERIFICATION_I18N[lang][hid]
    return _VERIFICATION_NOTE.get(lang, "(see D4 body)")


# --------------------------------------------------------------------------- 基础工具
def _esc(value: Any) -> str:
    return _xml_escape(_ILLEGAL_XML.sub("", "" if value is None else str(value)), {'"': "&quot;", "'": "&apos;"})


def _run(
    text: Any,
    *,
    bold: bool = False,
    italic: bool = False,
    color: Optional[str] = None,
    size: Optional[int] = None,
    underline: bool = False,
) -> str:
    props: List[str] = []
    if bold:
        props.append("<w:b/>")
    if italic:
        props.append("<w:i/>")
    if underline:
        props.append('<w:u w:val="single"/>')
    if color:
        props.append('<w:color w:val="%s"/>' % color)
    if size:
        props.append('<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (size, size))
    rpr = "<w:rPr>%s</w:rPr>" % "".join(props) if props else ""
    pieces = _esc(text).split("\n")
    body = "<w:br/>".join('<w:t xml:space="preserve">%s</w:t>' % p for p in pieces) if pieces else "<w:t/>"
    return "<w:r>%s%s</w:r>" % (rpr, body)


def _p(
    runs: Sequence[str],
    *,
    align: Optional[str] = None,
    before: int = 0,
    after: int = 80,
    line: int = 300,
    keep_next: bool = False,
    border_bottom: Optional[str] = None,
    border_top: Optional[str] = None,
    shade: Optional[str] = None,
    indent_left: int = 0,
) -> str:
    props: List[str] = []
    if keep_next:
        props.append("<w:keepNext/>")
    borders = ""
    if border_top:
        borders += '<w:top w:val="single" w:sz="6" w:space="4" w:color="%s"/>' % border_top
    if border_bottom:
        borders += '<w:bottom w:val="single" w:sz="8" w:space="4" w:color="%s"/>' % border_bottom
    if borders:
        props.append("<w:pBdr>%s</w:pBdr>" % borders)
    if shade:
        props.append('<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % shade)
    props.append('<w:spacing w:before="%d" w:after="%d" w:line="%d" w:lineRule="auto"/>' % (before, after, line))
    if indent_left:
        props.append('<w:ind w:left="%d"/>' % indent_left)
    if align:
        props.append('<w:jc w:val="%s"/>' % align)
    return "<w:p><w:pPr>%s</w:pPr>%s</w:p>" % ("".join(props), "".join(runs))


def _cell(
    width: int,
    content: Any,
    *,
    fill: Optional[str] = None,
    bold: bool = False,
    color: Optional[str] = None,
    size: int = 18,
    align: Optional[str] = None,
    valign: str = "top",
) -> str:
    props = ['<w:tcW w:w="%d" w:type="dxa"/>' % width]
    if fill:
        props.append('<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % fill)
    props.append('<w:vAlign w:val="%s"/>' % valign)
    if isinstance(content, str):
        inner = _p([_run(content, bold=bold, color=color, size=size)], align=align, before=20, after=20, line=260)
    else:  # Sequence[str] of raw paragraph XML or text strings
        parts: List[str] = []
        for item in content or []:
            if isinstance(item, str) and item.startswith("<w:p"):
                parts.append(item)
            else:
                parts.append(_p([_run(item, bold=bold, color=color, size=size)], align=align, before=20, after=20, line=260))
        inner = "".join(parts)
    return "<w:tc><w:tcPr>%s</w:tcPr>%s</w:tc>" % ("".join(props), inner)


def _table(
    widths: Sequence[int],
    rows: Sequence[Sequence[Dict[str, Any]]],
    *,
    borders: str = "D5DAE1",
    header_rows: int = 0,
) -> str:
    tbl_w = sum(widths)
    edge = ('<w:%s w:val="single" w:sz="4" w:space="0" w:color="%s"/>' % ("{}", borders))
    tbl_pr = (
        '<w:tblPr><w:tblW w:w="%d" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
        "<w:tblBorders>%s%s%s%s%s%s</w:tblBorders>"
        '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
        '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
    ) % (
        tbl_w,
        edge.format("top"),
        edge.format("left"),
        edge.format("bottom"),
        edge.format("right"),
        edge.format("insideH"),
        edge.format("insideV"),
    )
    grid = "".join('<w:gridCol w:w="%d"/>' % w for w in widths)
    out: List[str] = ["<w:tbl>", tbl_pr, "<w:tblGrid>%s</w:tblGrid>" % grid]
    for idx, row in enumerate(rows):
        tr_pr = ""
        if idx < header_rows:
            tr_pr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>"
        cells = []
        for col, cell in enumerate(row):
            cells.append(
                _cell(
                    widths[col],
                    cell.get("text", ""),
                    fill=cell.get("fill"),
                    bold=bool(cell.get("bold")),
                    color=cell.get("color"),
                    size=int(cell.get("size", 18)),
                    align=cell.get("align"),
                )
            )
        out.append("<w:tr>%s%s</w:tr>" % (tr_pr, "".join(cells)))
    out.append("</w:tbl>")
    return "".join(out)


def _page_break() -> str:
    return '<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:br w:type="page"/></w:r></w:p>'


def _fmt_int(value: Any) -> str:
    try:
        return format(int(value or 0), ",")
    except (TypeError, ValueError):
        return "0"


def _fmt_cost(value: Any) -> str:
    try:
        return "¥%.6f" % float(value or 0)
    except (TypeError, ValueError):
        return "¥0"


def _display_time(iso: str) -> str:
    raw = (iso or "").strip()
    if not raw:
        return "-"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except ValueError:
        return raw[:40]


def _w3cdtf(iso: str) -> str:
    raw = (iso or "").strip()
    if not raw:
        return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- 各部件 XML
def _styles_xml(font: Dict[str, str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:docDefaults><w:rPrDefault><w:rPr>"
        '<w:rFonts w:ascii="%s" w:hAnsi="%s" w:eastAsia="%s" w:cs="%s"/>'
        '<w:sz w:val="21"/><w:szCs w:val="21"/>'
        '<w:lang w:val="en-US" w:eastAsia="%s" w:bidi="ar-SA"/>'
        "</w:rPr></w:rPrDefault>"
        '<w:pPrDefault><w:pPr><w:spacing w:after="80" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        "</w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
        '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/>'
        "<w:uiPriority w:val=\"99\"/><w:semiHidden/><w:unhideWhenUsed/></w:style>"
        "</w:styles>"
    ) % (font["ascii"], font["ascii"], font["east"], font["cs"], font["lang"])


def _settings_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:zoom w:percent="100"/><w:defaultTabStop w:val="420"/>'
        "<w:characterSpacingControl w:val=\"doNotCompress\"/>"
        "<w:compat>"
        '<w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/>'
        "</w:compat></w:settings>"
    )


def _watermark_pict() -> str:
    """Word 2003 兼容的 VML 斜向 DRAFT 水印（置于页眉，Word / WPS / LibreOffice 可识别）。"""
    return (
        "<w:pict>"
        '<v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800" '
        'path="m@7,l@8,m@5,21600l@6,21600e">'
        "<v:formulas>"
        '<v:f eqn="sum #0 0 10800"/><v:f eqn="prod #0 2 1"/><v:f eqn="sum 21600 0 @1"/>'
        '<v:f eqn="sum 0 0 @2"/><v:f eqn="sum 21600 0 @3"/><v:f eqn="if @0 @3 0"/>'
        '<v:f eqn="if @0 21600 @1"/><v:f eqn="if @0 0 @2"/><v:f eqn="if @0 @4 21600"/>'
        '<v:f eqn="mid @5 @6"/><v:f eqn="mid @8 @5"/><v:f eqn="mid @7 @8"/>'
        '<v:f eqn="mid @6 @7"/><v:f eqn="sum @6 0 @5"/>'
        "</v:formulas>"
        '<v:path textpathok="t" o:connecttype="custom" o:connectlocs="@9,0;@10,10800;@11,21600;@12,10800" '
        'o:connectangles="270,180,90,0"/>'
        '<v:textpath on="t" fitshape="t"/>'
        '<v:handles><v:h position="#0,bottomRight" xrange="6629,14971"/></v:handles>'
        "</v:shapetype>"
        '<v:shape id="IronProofDraftWatermark" o:spid="_x0000_s2049" type="#_x0000_t136" '
        'style="position:absolute;margin-left:0;margin-top:0;width:468pt;height:117pt;rotation:315;'
        "z-index:-251654144;mso-position-horizontal:center;mso-position-horizontal-relative:margin;"
        'mso-position-vertical:center;mso-position-vertical-relative:margin" fillcolor="#C9CDD3" stroked="f">'
        '<v:fill opacity=".45"/>'
        '<v:textpath style="font-family:&quot;Arial Black&quot;;font-size:1pt" string="DRAFT"/>'
        "</v:shape>"
        "</w:pict>"
    )


_HEADER_DRAFT = {
    "zh": "DRAFT · 草稿 · 未完成 G4 签批",
    "ko": "DRAFT · 초안 · G4 최종 승인 미완료",
    "en": "DRAFT · Draft · Not yet G4-approved",
}
_HEADER_LEFT = {
    "zh": "IronProof 铁证 · 8D DRAFT · K-01（虚构演示 / fictional demo）",
    "ko": "IronProof · 8D DRAFT · K-01 (가상 데모 / fictional demo)",
    "en": "IronProof · 8D DRAFT · K-01 (fictional demo)",
}


def _header_xml(font: Dict[str, str], lang: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">'
        '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        '<w:r><w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr>' + _watermark_pict() + "</w:r></w:p>"
        "<w:p><w:pPr>"
        '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="2" w:color="C9D6E3"/></w:pBdr>'
        '<w:tabs><w:tab w:val="right" w:pos="9026"/></w:tabs>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        "<w:r><w:rPr><w:color w:val=\"6B7280\"/><w:sz w:val=\"16\"/><w:szCs w:val=\"16\"/></w:rPr>"
        '<w:t xml:space="preserve">' + _esc(_HEADER_LEFT.get(lang, _HEADER_LEFT["zh"])) + "</w:t></w:r>"
        "<w:r><w:tab/></w:r>"
        "<w:r><w:rPr><w:b/><w:color w:val=\"B91C1C\"/><w:sz w:val=\"16\"/><w:szCs w:val=\"16\"/></w:rPr>"
        '<w:t xml:space="preserve">' + _esc(_HEADER_DRAFT.get(lang, _HEADER_DRAFT["zh"])) + "</w:t></w:r>"
        "</w:p></w:hdr>"
    )


def _footer_xml(font: Dict[str, str], lang: str) -> str:
    page_left, page_right = L[lang]["page"]
    left = L[lang]["footer_left"]
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:p><w:pPr>"
        '<w:pBdr><w:top w:val="single" w:sz="4" w:space="2" w:color="C9D6E3"/></w:pBdr>'
        '<w:tabs><w:tab w:val="right" w:pos="9026"/></w:tabs>'
        '<w:spacing w:before="60" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        '<w:r><w:rPr><w:color w:val="6B7280"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>'
        '<w:t xml:space="preserve">' + _esc(left) + "</w:t></w:r>"
        "<w:r><w:tab/></w:r>"
        '<w:r><w:rPr><w:color w:val="6B7280"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>'
        '<w:t xml:space="preserve">' + _esc(page_left) + "</w:t></w:r>"
        '<w:fldSimple w:instr=" PAGE "><w:r><w:rPr><w:color w:val="6B7280"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>'
        '<w:r><w:rPr><w:color w:val="6B7280"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>'
        '<w:t xml:space="preserve">' + _esc(page_right) + "</w:t></w:r>"
        "</w:p></w:ftr>"
    )


def _document_xml(
    report: Dict[str, Any],
    *,
    gate: Dict[str, Any],
    ai: Dict[str, Any],
    hypotheses: List[Dict[str, Any]],
    report_id: str,
    generated_at: str,
) -> str:
    lang = report.get("lang") if report.get("lang") in L else "zh"
    t = L[lang]
    picked = gate.get("picked") or report.get("picked")
    signed = bool(report.get("g3_signed") and gate.get("g3_signed"))
    selected: Optional[Dict[str, Any]] = None
    for hyp in hypotheses or []:
        if hyp.get("id") == picked:
            selected = hyp
            break

    body: List[str] = []

    # ---- 标题区
    body.append(
        _p(
            [_run(t["draft"], bold=True, color="B91C1C", size=20)],
            before=0,
            after=120,
            line=260,
            shade="FDECEC",
        )
    )
    body.append(_p([_run(report.get("title") or "8D Report Draft", bold=True, color="111827", size=36)], before=60, after=60, line=280))
    if report.get("subtitle"):
        body.append(_p([_run(report.get("subtitle"), color="4B5563", size=21)], after=140, line=280))

    # ---- 元信息表
    rows_meta: List[List[Dict[str, Any]]] = [
        [
            {"text": t["meta_title"], "fill": "E8EEF5", "bold": True, "color": "0B3D6E", "size": 20},
            {"text": "IronProof 铁证 · %s · %s" % (CASE_ID, _display_time(generated_at)), "fill": "E8EEF5", "bold": False, "color": "334155", "size": 18},
        ]
    ]
    meta_pairs: List[Tuple[str, str]] = [
        (t["rows"]["case"], t["case_value"]),
        (t["rows"]["lang"], LANG_NATIVE[lang]),
        (
            t["rows"]["gate"],
            "%s · %s" % (t["gate_signed"] if signed else t["gate_unsigned"], picked or "-"),
        ),
    ]
    if signed and picked:
        if selected is not None:
            support = "、".join(selected.get("support_evidence_ids") or []) or "无"
            meta_pairs.append((t["rows"]["picked"], t["picked_value"] % (picked, _hyp_statement(selected, lang, report, gate), support)))
        else:
            meta_pairs.append((t["rows"]["picked"], str(picked)))
    meta_pairs.append(
        (
            t["rows"]["gen"],
            t["gen_value"]
            % (
                ai.get("model") or "-",
                ai.get("role") or "-",
                _fmt_int(ai.get("total_tokens")),
                _fmt_int(ai.get("prompt_tokens")),
                _fmt_int(ai.get("completion_tokens")),
                _fmt_int(ai.get("reasoning_tokens")),
                float(ai.get("latency_ms") or 0) / 1000.0,
                _fmt_cost(ai.get("cost_est_cny")),
                _display_time(generated_at),
                report_id,
            ),
        )
    )
    meta_pairs.append((t["rows"]["notice"], t["notice_value"]))
    for label, value in meta_pairs:
        rows_meta.append(
            [
                {"text": label, "fill": "F3F6F9", "bold": True, "color": "334155", "size": 18},
                {"text": value, "fill": "FFFFFF", "size": 18},
            ]
        )
    body.append(_table([2100, 6926], rows_meta))

    # ---- 正文 D1–D8
    body.append(
        _p([_run(t["body"], bold=True, color="0B3D6E", size=26)], before=280, after=60, line=280, keep_next=True)
    )
    for sec in report.get("sections") or []:
        sid = str(sec.get("id") or "")
        heading = str(sec.get("heading") or sid)
        # 兜底：确保标题含 D 编号
        if sid and ("D" + sid.lstrip("D")) not in heading:
            heading = "%s · %s" % (sid, heading)
        heading_runs = [_run(heading, bold=True, color="0B3D6E", size=24)]
        status = sec.get("status") or "draft"
        if sid == "D4":
            if status == "signed":
                heading_runs.append(_run("  " + t["status_signed"], bold=True, color="1B7F4B", size=18))
            else:
                heading_runs.append(_run("  " + t["status_pending"], bold=True, color="B45309", size=18))
        body.append(
            _p(
                heading_runs,
                before=220,
                after=80,
                line=280,
                keep_next=True,
                border_bottom="C9D6E3",
            )
        )
        content = str(sec.get("content") or "")
        refs = [str(e) for e in (sec.get("evidence_ids") or []) if re.fullmatch(r"E-0[1-6]", str(e))]
        runs = [_run(content, color="1F2937", size=21)]
        if refs:
            runs.append(_run("  " + t["ev_prefix"] + " ", bold=True, color="6B7280", size=18))
            for ref in refs:
                runs.append(_run("[%s] " % ref, bold=True, color="0B5CAD", size=18))
        body.append(_p(runs, after=100, line=310))
        if sid == "D4" and status == "signed" and picked and not content.rstrip().endswith(str(picked)):
            # 理论上校验器已追加签批后缀；此处再兜底注明，避免导出稿缺少签批标识
            suffix = SIGNED_D4_SUFFIX.get(lang, SIGNED_D4_SUFFIX["zh"]).format(hid=picked)
            if suffix not in content:
                body.append(_p([_run(suffix, italic=True, color="374151", size=19)], after=80, line=280))

    # ---- 附录 A：证据索引
    body.append(_page_break())
    body.append(
        _p([_run(t["appendix_a"], bold=True, color="0B3D6E", size=28)], before=0, after=60, line=280, keep_next=True, border_bottom="0B3D6E")
    )
    body.append(
        _p(
            [_run("K-01 · K Mobility（虚构）· 6 条证据 · E-01–E-06" if lang == "zh" else ("K-01 · K Mobility (fictional) · 6 evidence items · E-01–E-06" if lang == "en" else "K-01 · K Mobility(가상) · 증거 6건 · E-01–E-06"), color="4B5563", size=18)],
            before=40,
            after=120,
            line=260,
        )
    )
    ev_rows: List[List[Dict[str, Any]]] = [[{"text": c, "fill": "E8EEF5", "bold": True, "color": "0B3D6E", "size": 18} for c in t["ev_cols"]]]
    for ev in EVIDENCE:
        excerpt = ev["text"]
        if len(excerpt) > EVIDENCE_EXCERPT_LIMIT:
            excerpt = excerpt[: EVIDENCE_EXCERPT_LIMIT - 1] + "…"
        ev_rows.append(
            [
                {"text": ev["id"], "bold": True, "color": "0B5CAD", "size": 18},
                {"text": ev["kind"], "size": 17},
                {"text": "%s\n%s" % (ev["file"], ev["locator"]), "size": 17},
                {"text": excerpt, "size": 17},
            ]
        )
    body.append(_table([950, 1900, 2350, 3826], ev_rows, header_rows=1))
    body.append(
        _p(
            [_run(
                "注：以上证据均为虚构演示数据；8D 正文中的 [E-xx] 角标与本表一一对应。"
                if lang == "zh"
                else ("Note: all evidence above is fictional demo data; [E-xx] markers in the 8D body map to this table." if lang == "en" else "주: 위 증거는 모두 가상 데모 데이터이며, 8D 본문의 [E-xx] 표기는 본 표와 일대일로 대응합니다."),
                color="6B7280", size=17,
            )],
            before=80, after=60, line=260,
        )
    )

    # ---- 附录 B：根因假设与 G3 演示签批记录
    body.append(
        _p([_run(t["appendix_b"], bold=True, color="0B3D6E", size=26)], before=300, after=80, line=280, keep_next=True, border_bottom="0B3D6E")
    )
    hyp_rows: List[List[Dict[str, Any]]] = [[{"text": c, "fill": "E8EEF5", "bold": True, "color": "0B3D6E", "size": 17} for c in t["hyp_cols"]]]
    for hyp in hypotheses or []:
        hid = str(hyp.get("id") or "")
        is_picked = signed and hid == picked
        fill = "EAF6EE" if is_picked else None
        statement = _hyp_statement(hyp, lang, report, gate)
        if is_picked:
            statement = statement + "\n" + t["picked_mark"]
        hyp_rows.append(
            [
                {"text": hid, "bold": True, "color": "0B5CAD", "size": 17, "fill": fill},
                {"text": _hyp_category(hyp, lang), "size": 17, "fill": fill},
                {"text": statement, "bold": is_picked, "size": 17, "fill": fill},
                {"text": CONF_LABEL[lang].get(str(hyp.get("confidence") or ""), str(hyp.get("confidence") or "-")), "size": 17, "fill": fill},
                {"text": "、".join(hyp.get("support_evidence_ids") or []) or "—", "size": 17, "fill": fill},
                {"text": _hyp_verification(hyp, lang, gate), "size": 17, "fill": fill},
            ]
        )
    body.append(_table([650, 700, 2600, 750, 1350, 2976], hyp_rows, header_rows=1))
    if signed and picked:
        form = t["signoff_form"]
        body.append(
            _p([_run(form["title"], bold=True, color="0B3D6E", size=21)], before=160, after=60, line=280, keep_next=True)
        )
        form_rows: List[List[Dict[str, Any]]] = [
            [{"text": c, "fill": "E8EEF5", "bold": True, "color": "0B3D6E", "size": 17} for c in form["cols"]]
        ]
        for label, value_tpl in form["rows"]:
            form_rows.append(
                [
                    {"text": label, "fill": "F3F6F9", "bold": True, "color": "334155", "size": 17},
                    {"text": value_tpl.format(picked=picked, time=_display_time(generated_at)), "size": 17},
                ]
            )
        body.append(_table([2100, 6926], form_rows, header_rows=1))
        body.append(
            _p(
                [_run(t["signoff"] % picked, color="1F2937", size=19)],
                before=120, after=80, line=290, shade="F3F8F4",
            )
        )

    # ---- 附录 C：声明与合规
    body.append(
        _p([_run(t["appendix_c"], bold=True, color="0B3D6E", size=26)], before=300, after=80, line=280, keep_next=True, border_bottom="0B3D6E")
    )
    for idx, line_text in enumerate(t["disclaimers"], start=1):
        body.append(
            _p(
                [_run("%d. " % idx, bold=True, color="0B3D6E", size=19), _run(line_text, color="374151", size=19)],
                after=70,
                line=290,
                indent_left=0,
            )
        )
    body.append(
        _p(
            [_run("IronProof 铁证 · OpenCSG Gateway · report_id %s · DRAFT" % report_id, color="6B7280", size=17)],
            before=160, after=0, line=260, border_top="C9D6E3",
        )
    )

    sect = (
        "<w:sectPr>"
        '<w:headerReference w:type="default" r:id="rId3"/>'
        '<w:footerReference w:type="default" r:id="rId4"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="620" w:footer="680" w:gutter="0"/>'
        '<w:cols w:space="720"/>'
        '<w:docGrid w:linePitch="312"/>'
        "</w:sectPr>"
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<w:body>" + "".join(body) + sect + "</w:body></w:document>"
    )


CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
    '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
    '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
    '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
    "</Types>"
)

ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    "</Relationships>"
)

DOCUMENT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
    '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
    "</Relationships>"
)

APP_PROPS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
    'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    "<Application>IronProof 铁证</Application><Company>IronProof (fictional demo data)</Company>"
    "<AppVersion>0.3.0</AppVersion></Properties>"
)


def _core_xml(title: str, report_id: str, generated_at: str, lang: str) -> str:
    stamp = _w3cdtf(generated_at)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        "<dc:title>%s</dc:title>"
        "<dc:subject>IronProof 8D Draft (DRAFT, fictional demo K-01, %s, report %s)</dc:subject>"
        "<dc:creator>IronProof 铁证</dc:creator><cp:lastModifiedBy>IronProof 铁证</cp:lastModifiedBy>"
        "<cp:keywords>8D; DRAFT; IronProof; fictional demo; OpenCSG</cp:keywords>"
        "<dc:description>DRAFT - not G4 approved. Fictional demo data K-01. Generated by IronProof online AI preview.</dc:description>"
        '<dcterms:created xsi:type="dcterms:W3CDTF">%s</dcterms:created>'
        '<dcterms:modified xsi:type="dcterms:W3CDTF">%s</dcterms:modified>'
        "</cp:coreProperties>"
    ) % (_esc(title), _esc(lang), _esc(report_id), stamp, stamp)


def build_report_docx(
    report: Dict[str, Any],
    *,
    gate: Dict[str, Any],
    ai: Dict[str, Any],
    hypotheses: List[Dict[str, Any]],
    report_id: str,
    generated_at: str,
) -> bytes:
    """生成 8D DOCX 字节流（.docx 为 ZIP 包）。"""
    lang = report.get("lang") if report.get("lang") in FONTS else "zh"
    font = FONTS[lang]
    parts: List[Tuple[str, str]] = [
        ("[Content_Types].xml", CONTENT_TYPES),
        ("_rels/.rels", ROOT_RELS),
        ("docProps/core.xml", _core_xml(report.get("title") or "8D Draft", report_id, generated_at, lang)),
        ("docProps/app.xml", APP_PROPS),
        ("word/document.xml", _document_xml(report, gate=gate, ai=ai, hypotheses=hypotheses, report_id=report_id, generated_at=generated_at)),
        ("word/styles.xml", _styles_xml(font)),
        ("word/settings.xml", _settings_xml()),
        ("word/header1.xml", _header_xml(font, lang)),
        ("word/footer1.xml", _footer_xml(font, lang)),
        ("word/_rels/document.xml.rels", DOCUMENT_RELS),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in parts:
            zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, data.encode("utf-8"))
    return buf.getvalue()


__all__ = ["build_report_docx", "LANG_NATIVE"]
