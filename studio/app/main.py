"""IronProof 铁证 · 预览版 Web 服务（魔搭创空间 Docker 部署入口）。

- 监听 0.0.0.0:7860（平台约定；8080 被平台占用）
- `/`        预览站（静态单页 + 虚构 K-01 演示工作台）
- `/healthz` 健康检查（平台 / Docker HEALTHCHECK / GitHub Actions 部署探活）
- `/api/meta` 版本与合规元信息（不返回任何密钥或用户数据）
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

APP_NAME = "ironproof-preview"
APP_VERSION = "0.1.0"

app = FastAPI(
    title="IronProof 铁证 · Preview",
    version=APP_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict:
    return {"status": "ok", "service": APP_NAME, "version": APP_VERSION}


@app.get("/api/meta", include_in_schema=False)
def meta() -> dict:
    """公开的非敏感元信息，供前端与部署探针读取。"""
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "stage": "preview",
        "data_notice": "演示数据均为虚构（K Mobility 等），仅用于产品预览。",
        "service": os.environ.get("OPENCSG_SERVICE_LABEL", "OpenCSG 网关接入中"),
        "deployed_at": os.environ.get("DEPLOYED_AT", ""),
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.exception_handler(404)
async def not_found(_request, _exc):  # type: ignore[no-untyped-def]
    """单页应用回退：未知页面路径统一回到预览首页（静态资源缺失仍返回 404 文案）。"""
    return JSONResponse(status_code=404, content={"detail": "Not Found"})


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
