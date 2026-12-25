"""K-01 虚构演示案件（唯一事实源；与前端展示及 SPEC 一致；不含任何真实客户数据）。"""
from __future__ import annotations

from typing import Any, Optional

CASE_ID = "K-01"

CASE = {
    "id": CASE_ID,
    "customer": "K Mobility（虚构）",
    "part": "座椅骨架 · 后排左侧",
    "defect": "焊缝开裂（疑似虚焊，外观可见裂纹）",
    "batch": "LOT-2612-A",
    "lot_size": 1200,
    "defect_qty_conflict": {"email": 37, "inspection_summary": 42, "note": "邮件正文与检验表汇总不一致，需人工核实，不得自行二选一"},
    "complaint_received_at": "2026-12-24 08:15",
    "containment_due": "24 小时内（2026-12-25 08:15 前）",
    "initial_8d_due": "48 小时内（2026-12-26 08:15 前）",
    "risk_level": "HIGH",
    "risk_reason": "批量性缺陷（约 3.1% 不良）+ 客户书面客诉；未命中安全红线词",
    "safety_flags": [],
    "shift": "2026-12-21 夜班（批次标签）",
    "missing_fields": [
        "焊机编号与当班点检记录",
        "夹具定位销实测间隙与保养记录",
        "近 30 天焊点剥离试验数据",
        "来料 COA / 厚度抽检 / 供应商变更记录",
    ],
    "notice": "演示数据均为虚构（K Mobility 等），仅用于产品预览；AI 输出为草稿，须由具备资质的工程师审核签批。",
}

# 6 条证据（id、定位键、类型、证据文本）。模型只能引用这些 ID；校验中间件会过滤未知 ID。
EVIDENCE: list[dict[str, str]] = [
    {
        "id": "E-01",
        "file": "k01_complaint.eml",
        "locator": "正文第 2 段",
        "kind": "邮件（韩文原文 + 中文翻译）",
        "text": (
            "K Mobility 采购质量团队（quality@k-mobility.example，虚构）标题：[紧急] 座椅骨架焊接部裂纹索赔。"
            "正文第 2 段：近期来料（批次 LOT-2612-A）座椅骨架焊接部发现裂纹 37 件（入货 1,200 件中）。"
            "要求 24 小时内完成围堵措施，48 小时内提交初版 8D。附件照片 3 张。"
        ),
    },
    {
        "id": "E-02",
        "file": "k01_inspection.xlsx",
        "locator": "Sheet1!D14",
        "kind": "检验汇总表",
        "text": (
            "检验批次 LOT-2612-A；投入数 1200（B12）；缺陷现象：焊缝开裂（B13）；"
            "不良数汇总 42（D14 = SUM 巡检明细）；与邮件正文的 37 件相差 +5。表中未说明冲突原因。"
        ),
    },
    {
        "id": "E-03",
        "file": "k01_photos/photo_2.jpg",
        "locator": "裂纹区 bbox (x=0.62, y=0.58, w=0.18, h=0.16)",
        "kind": "缺陷照片（示意图）",
        "text": "焊点边缘可见裂纹（外观现象）。只能证明裂纹存在，不能单独证明根因，也不能给出数量。",
    },
    {
        "id": "E-04",
        "file": "k01_photos/photo_3.jpg",
        "locator": "批次标签区域",
        "kind": "照片（批次标签）",
        "text": "物料标签：LOT-2612-A；座椅骨架 后排左侧；2026-12-21；夜班；数量 300。用于批次追溯与围堵范围界定。",
    },
    {
        "id": "E-05",
        "file": "k01_inspection.xlsx",
        "locator": "Sheet2!B7 / B9",
        "kind": "巡检记录（焊接电流）",
        "text": (
            "焊接电流（kA，下限 8.2）：00:12=8.6 正常；02:14=7.8 低于下限；03:05=8.5 正常；04:36=8.0 低于下限。"
            "缺少焊机编号、参数窗口定义与完整日志，仅能支持「电流波动」假设，不能单独作为根因结论。"
        ),
    },
    {
        "id": "E-06",
        "file": "k01_8d_history_2025.pdf",
        "locator": "p.3 第 2 段 / p.2",
        "kind": "历史 8D（已关闭案例）",
        "text": (
            "2025-08 某车型后排座椅骨架焊缝虚焊：根因 = 点焊夹具定位偏（定位销磨损），焊接位置偏移导致局部虚焊；"
            "对策 = 更换定位销、点检频次加倍、PFMEA 探测度调整。"
            "2025-11 靠背骨架焊点强度不足：根因 = 电极帽磨损；对策 = 修磨周期缩短、电极帽寿命管理。"
            "相似度 0.82 / 0.64（检索分，演示值）。"
        ),
    },
]

EVIDENCE_IDS: tuple[str, ...] = tuple(item["id"] for item in EVIDENCE)
EVIDENCE_BY_ID = {item["id"]: item for item in EVIDENCE}

CATEGORIES = ("机", "法", "料", "环", "测", "人")

# 当用户尚未触发实时 D4 就先生成 8D 时，作为上下文的后备假设（与前端初始展示一致）。
FALLBACK_HYPOTHESES: list[dict[str, Any]] = [
    {
        "id": "H1",
        "category": "机",
        "statement": "点焊夹具定位销磨损，导致焊接位置偏移、局部虚焊",
        "support_evidence_ids": ["E-06", "E-05"],
        "contradicting_evidence_ids": [],
        "confidence": "medium",
        "verification": "测量定位销间隙并核对夹具保养记录；更换定位销后连续 3 批做焊点剥离试验",
        "required_data": ["夹具定位销实测间隙", "夹具保养记录", "近 30 天焊点剥离试验数据"],
        "why_chain": [
            {"question": "为什么焊缝开裂？", "answer": "焊接位置偏移、熔核不足（待验证）", "evidence_ids": ["E-03"], "gap": False},
            {"question": "为什么位置偏移？", "answer": "夹具定位销磨损（历史 8D 同类根因 + 巡检电流异常）", "evidence_ids": ["E-06", "E-05"], "gap": False},
            {"question": "为什么定位销会磨损？", "answer": "证据缺口：缺保养记录与定位销实测间隙，AI 不继续推断。", "evidence_ids": [], "gap": True},
        ],
    },
    {
        "id": "H2",
        "category": "法",
        "statement": "焊接电流瞬时低于下限导致熔核不足、焊缝开裂",
        "support_evidence_ids": ["E-05"],
        "contradicting_evidence_ids": [],
        "confidence": "low",
        "verification": "调取带焊机编号的完整电流日志与参数窗口定义，核对 2 条低电流记录对应的焊点",
        "required_data": ["焊机编号与电流日志", "参数窗口定义"],
        "why_chain": [
            {"question": "为什么焊缝开裂？", "answer": "焊接位置偏移、熔核不足（待验证）", "evidence_ids": ["E-03"], "gap": False},
            {"question": "为什么熔核不足？", "answer": "焊接电流瞬时低于下限（巡检记录 2 条异常）", "evidence_ids": ["E-05"], "gap": False},
            {"question": "为什么电流会波动？", "answer": "证据缺口：缺焊机编号、电流日志与参数窗口，AI 不继续推断。", "evidence_ids": [], "gap": True},
        ],
    },
    {
        "id": "H3",
        "category": "料",
        "statement": "来料厚度或表面状态偏差，导致焊接不牢",
        "support_evidence_ids": [],
        "contradicting_evidence_ids": [],
        "confidence": "low",
        "verification": "调取来料 COA、厚度抽检与供应商变更记录后再评估",
        "required_data": ["来料 COA", "厚度抽检记录", "供应商变更记录"],
        "why_chain": [
            {"question": "为什么焊缝开裂？", "answer": "焊接不牢（待验证）", "evidence_ids": ["E-03"], "gap": False},
            {"question": "为什么来料异常？", "answer": "证据缺口：暂无直接证据，缺来料 COA、厚度抽检与供应商变更记录，AI 不继续推断。", "evidence_ids": [], "gap": True},
        ],
    },
]


def evidence_bundle_text() -> str:
    lines = []
    for item in EVIDENCE:
        lines.append(f"[{item['id']}] {item['file']} · {item['locator']}（{item['kind']}）\n{item['text']}")
    return "\n\n".join(lines)


def case_facts_text() -> str:
    c = CASE
    facts = [
        f"案件编号：{c['id']}（虚构演示案件，客户名 K Mobility 为虚构）",
        f"客户：{c['customer']}",
        f"零件：{c['part']}",
        f"缺陷现象：{c['defect']}",
        f"批次：{c['batch']}；投入数：{c['lot_size']}",
        f"不良数量：邮件正文 {c['defect_qty_conflict']['email']} 件 vs 检验表汇总 {c['defect_qty_conflict']['inspection_summary']} 件（冲突，待人工核实，不得自行选定）",
        f"客诉时间：{c['complaint_received_at']}；客户时限：{c['containment_due']}；{c['initial_8d_due']}",
        f"风险等级：{c['risk_level']}（{c['risk_reason']}）",
        f"批次标签信息：{c['shift']}",
        "已知缺失资料：" + "；".join(c["missing_fields"]),
    ]
    return "\n".join(facts)


__all__ = [
    "CASE_ID",
    "CASE",
    "EVIDENCE",
    "EVIDENCE_IDS",
    "EVIDENCE_BY_ID",
    "CATEGORIES",
    "FALLBACK_HYPOTHESES",
    "evidence_bundle_text",
    "case_facts_text",
]
