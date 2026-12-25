"""IronProof 铁证 · 在线 AI 预览版 Web 服务（魔搭创空间 Docker 部署入口）。

- 监听 0.0.0.0:7860（平台约定；8080 被平台占用）
- `/`               预览站（静态单页 + K-01 虚构演示工作台）
- `/healthz`         健康检查（平台 / Docker HEALTHCHECK / GitHub Actions 部署探活）
- `/api/meta`        版本、AI 模式与合规元信息（不返回任何密钥）
- `/api/ai/d4`       实时生成 D4 根因假设 + 5Why（OpenCSG 网关，REASONING 角色）
- `/api/ai/report`   实时起草 8D 报告草稿（zh / ko / en，D1–D8），保存服务端快照并返回 report_id
- `/api/reports/{report_id}/docx` 导出经 G3 签批的 8D DRAFT DOCX（未签批 409）
- `/api/ledger`      实时调用账本（脱敏元数据）
- `/api/ledger.csv`  脱敏 CSV 导出

所有模型调用只通过 `OpenCSGGateway`（{OPENCSG_BASE_URL}/chat/completions），
API Key 仅来自环境变量，不写日志、不写账本、不回传前端。
"""
from __future__ import annotations

import logging
import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .ai import AIService, AIError, SUPPORTED_LANGS
from .config import Settings, describe, load_settings
from .gateway import OpenCSGGateway
from .ledger import Ledger, utc_today

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

APP_NAME = "ironproof-preview"
APP_VERSION = "0.3.0"

logger = logging.getLogger("ironproof")

NO_STORE = {"Cache-Control": "no-store"}
D4_ID_RE = re.compile(r"^[a-f0-9]{8,24}$")
PICK_RE = re.compile(r"^H[1-9]$")

settings: Settings = load_settings()
ledger = Ledger()
gateway = OpenCSGGateway(settings, ledger)
ai_service = AIService(settings, gateway, ledger)


def _self_check_bg() -> None:
    """启动后异步 GET /models 自检（不阻塞端口就绪，不产生账本记录，不打印密钥）。"""
    try:
        status = gateway.self_check()
        logger.info(
            "gateway self-check: state=%s available=%s",
            status.get("state"),
            status.get("available_count"),
        )
    except Exception as exc:  # noqa: BLE001 - 自检失败只记录异常类型
        logger.warning("gateway self-check error: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("ironproof %s starting: %s", APP_VERSION, describe(settings))
    if settings.chat_ready:
        threading.Thread(target=_self_check_bg, name="ironproof-selfcheck", daemon=True).start()
    yield


app = FastAPI(
    title="IronProof 铁证 · Online AI Preview",
    version=APP_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _client_ip(request: Request) -> str:
    """取限流用来源标识：优先反代首跳 X-Forwarded-For，否则连接地址。"""
    forwarded = request.headers.get("x-forwarded-for") or ""
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first[:64]
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return "unknown"


def _error_response(exc: AIError) -> JSONResponse:
    headers = dict(NO_STORE)
    if exc.retry_after:
        headers["Retry-After"] = str(int(exc.retry_after))
    return JSONResponse(status_code=exc.status_code, content=exc.payload(), headers=headers)


def _bad_request(message: str, code: str = "bad_request") -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"ok": False, "error": {"code": code, "message": message}},
        headers=NO_STORE,
    )


# ---------------------------------------------------------------------------- 基础
@app.get("/healthz", include_in_schema=False)
def healthz() -> dict:
    return {"status": "ok", "service": APP_NAME, "version": APP_VERSION}


@app.get("/api/meta", include_in_schema=False)
def meta() -> JSONResponse:
    """公开的非敏感元信息，供前端、部署探针与评审读取（绝不含 API Key）。"""
    ai_public: Dict[str, Any] = settings.public_meta()
    check = gateway.model_status()
    ai_public["prompt_versions"] = ai_service.prompt_versions()
    ai_public["d4_snapshots"] = ai_service.snapshot_count()
    ai_public["report_snapshots"] = ai_service.report_snapshot_count()
    ai_public["model_check"] = {
        "state": check.get("state"),
        "available_count": check.get("available_count"),
        "checked_at": check.get("checked_at"),
        "note": check.get("note"),
    }
    content: Dict[str, Any] = {
        "name": APP_NAME,
        "version": APP_VERSION,
        "stage": "preview",
        "mode": ai_public.get("mode"),
        "data_notice": "演示数据均为虚构（K Mobility 等），仅用于产品预览；AI 输出为草稿，须由具备资质的工程师审核签批。",
        "service": settings.service_label
        or ("OpenCSG 网关实时调用" if settings.chat_ready else "静态示例模式（未配置在线 AI）"),
        "deployed_at": settings.deployed_at,
        "server_time": _utc_iso(),
        "ai": ai_public,
    }
    return JSONResponse(content, headers=NO_STORE)


# ---------------------------------------------------------------------------- AI
@app.post("/api/ai/d4", include_in_schema=False)
async def api_ai_d4(request: Request) -> JSONResponse:
    """实时生成 D4 根因假设与 5Why（限流 + 每日预算护栏 + 服务端确定性校验）。"""
    try:
        payload = await run_in_threadpool(ai_service.generate_d4, _client_ip(request))
    except AIError as exc:
        return _error_response(exc)
    return JSONResponse(payload, headers=NO_STORE)


@app.post("/api/ai/report", include_in_schema=False)
async def api_ai_report(request: Request) -> JSONResponse:
    """实时起草 8D 报告。请求体：{"lang":"zh|ko|en","g3_signed":bool,"picked":"H1"|null,"d4_id":"..."|null}。

    不接收任何自由文本；模型只看到服务端保存的案件数据与已校验的 D4 假设快照。
    """
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001 - 非法 JSON
        return _bad_request('请求体必须是 JSON 对象，例如 {"lang":"zh","g3_signed":false}。', "invalid_json")
    if not isinstance(body, dict):
        return _bad_request("请求体必须是 JSON 对象。", "invalid_body")

    lang = body.get("lang", "zh")
    if not isinstance(lang, str) or lang not in SUPPORTED_LANGS:
        return _bad_request("lang 只支持 zh / ko / en。", "invalid_lang")

    g3_signed = body.get("g3_signed", False)
    if not isinstance(g3_signed, bool):
        return _bad_request("g3_signed 必须是布尔值。", "invalid_g3_signed")

    picked = body.get("picked")
    if picked is not None:
        if not isinstance(picked, str) or not PICK_RE.fullmatch(picked.strip()):
            return _bad_request("picked 必须是 H1–H9 形式的假设编号或 null。", "invalid_picked")
        picked = picked.strip()
    if not g3_signed:
        picked = None

    d4_id = body.get("d4_id")
    if d4_id in ("", None):
        d4_id = None
    elif not isinstance(d4_id, str) or not D4_ID_RE.fullmatch(d4_id.strip()):
        return _bad_request("d4_id 格式无效。", "invalid_d4_id")
    else:
        d4_id = d4_id.strip()

    try:
        payload = await run_in_threadpool(
            ai_service.generate_report,
            _client_ip(request),
            lang=lang,
            g3_signed=g3_signed,
            picked_id=picked,
            d4_id=d4_id,
        )
    except AIError as exc:
        return _error_response(exc)
    return JSONResponse(payload, headers=NO_STORE)


@app.get("/api/reports/{report_id}/docx", include_in_schema=False)
def api_report_docx(report_id: str) -> Response:
    """导出经 G3 有效签批的 8D DRAFT DOCX（纯服务端快照渲染，不调用模型、不产生账本记录）。

    - 未找到 / 已过期快照：404 report_not_found
    - 未经 G3 签批：409 g3_not_signed
    - 成功：application/vnd.openxmlformats-officedocument.wordprocessingml.document 附件
    """
    try:
        data, filename = ai_service.export_report_docx(report_id)
    except AIError as exc:
        return _error_response(exc)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="%s"' % filename,
            "X-Content-Type-Options": "nosniff",
        },
    )


# ---------------------------------------------------------------------------- 账本
@app.get("/api/ledger", include_in_schema=False)
def api_ledger(limit: int = 60) -> JSONResponse:
    """实时调用账本（脱敏元数据，最新在后）。"""
    try:
        n = int(limit)
    except (TypeError, ValueError):
        n = 60
    limit_n = max(1, min(n, 200))
    content: Dict[str, Any] = {
        "ok": True,
        "mode": "live" if settings.chat_ready else "offline",
        "entries": ledger.entries(limit_n),
        "summary": ledger.summary(),
        "limits": {
            "per_ip": settings.rate_per_ip,
            "window_s": settings.rate_window_s,
            "daily_token_budget": settings.daily_token_budget,
            "daily_call_budget": settings.daily_call_budget,
        },
        "generated_at": _utc_iso(),
        "notice": "账本仅保存脱敏元数据（不含 Prompt 全文、证据原文、客户原文或任何密钥）；成本为按配置价目估算，非平台账单。",
    }
    return JSONResponse(content, headers=NO_STORE)


@app.get("/api/ledger.csv", include_in_schema=False)
def api_ledger_csv() -> Response:
    """导出脱敏 CSV（带 BOM 便于 Excel 打开中文阶段名；不含 Prompt / 客户原文 / 密钥）。"""
    csv_text = "\ufeff" + ledger.to_csv()
    filename = "ironproof-ledger-%s.csv" % utc_today().replace("-", "")
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="%s"' % filename,
        },
    )


# ---------------------------------------------------------------------------- 页面
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.exception_handler(404)
async def not_found(_request, _exc):  # type: ignore[no-untyped-def]
    return JSONResponse(status_code=404, content={"detail": "Not Found"}, headers=NO_STORE)


@app.exception_handler(Exception)
async def unhandled_error(_request, exc):  # type: ignore[no-untyped-def]
    # 只记录异常类型，不打印可能包含敏感信息的异常文本
    logger.error("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": {"code": "internal_error", "message": "服务内部错误，请稍后再试。"}},
        headers=NO_STORE,
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
