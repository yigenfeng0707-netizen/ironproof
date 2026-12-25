"""OpenCSG 网关适配器（全产品唯一模型出口）。

- 只访问 `{OPENCSG_BASE_URL}/chat/completions` 与 `/models`；Base URL 与 Key 均来自环境变量。
- Key 只出现在请求头中，不写日志、不写账本、不回传前端。
- 每次尝试（成功/失败/重试/降级）都写入调用账本；重试仅针对 429/5xx/超时/网络错误。
- 失败后按角色链路降级（REASONING ↔ FAST，仅使用已配置的模型）。
"""
from __future__ import annotations

import hashlib
import json
import socket
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .config import Settings
from .ledger import Ledger, utc_now_iso

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
RETRY_SLEEP_S = (1.0, 3.0)
MAX_ERROR_TEXT = 240
API_PATH_CHAT = "/chat/completions"
API_PATH_MODELS = "/models"
LEDGER_ENDPOINT = "/v1/chat/completions"


class GatewayError(RuntimeError):
    """网关调用失败（对前端安全的错误描述，不含密钥）。"""

    def __init__(self, code: str, message: str, trace_id: str, http_status: int = 0) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.trace_id = trace_id
        self.http_status = http_status


@dataclass
class GatewayResult:
    content: str
    model: str
    role: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    reasoning_tokens: int
    latency_ms: int
    finish_reason: str
    trace_id: str
    attempts: int
    stage: str

    def public_usage(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "role": self.role,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": self.latency_ms,
            "finish_reason": self.finish_reason,
            "attempts": self.attempts,
            "trace_id": self.trace_id,
        }


def _sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _to_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


class OpenCSGGateway:
    def __init__(self, settings: Settings, ledger: Ledger) -> None:
        self.settings = settings
        self.ledger = ledger
        self._status_lock = threading.Lock()
        self._model_status: Dict[str, Any] = {
            "state": "not_checked" if settings.chat_ready else "not_configured",
            "available_count": 0,
            "available": [],
            "checked_at": "",
            "note": "启动时自动调用 GET /models 自检（不产生账本记录）",
        }

    # ------------------------------------------------------------------ 自检
    def model_status(self) -> Dict[str, Any]:
        with self._status_lock:
            return dict(self._model_status)

    def self_check(self) -> Dict[str, Any]:
        if not self.settings.chat_ready:
            return self.model_status()
        url = self.settings.base_url + API_PATH_MODELS
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": "Bearer " + self.settings.api_key,
                "Accept": "application/json",
                "User-Agent": "ironproof-studio/0.3",
            },
            method="GET",
        )
        state = "error"
        available: List[str] = []
        note = ""
        try:
            with urllib.request.urlopen(request, timeout=min(15.0, self.settings.timeout_s)) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            data = payload.get("data") if isinstance(payload, dict) else payload
            if isinstance(data, list):
                available = sorted(
                    {str(item.get("id")) for item in data if isinstance(item, dict) and item.get("id")}
                )
            state = "ok"
        except urllib.error.HTTPError as exc:
            note = "HTTP %s" % exc.code
        except (urllib.error.URLError, socket.timeout, TimeoutError, ValueError, OSError):
            note = "network_or_parse_error"
        configured = [m for m in (self.settings.model_fast, self.settings.model_reasoning) if m]
        missing = [m for m in configured if available and m not in available]
        if state == "ok" and missing:
            state = "ok_with_warnings"
            note = "configured model not listed: " + ", ".join(missing)
        with self._status_lock:
            self._model_status = {
                "state": state,
                "available_count": len(available),
                "available": available[:80],
                "checked_at": utc_now_iso(),
                "note": note,
            }
        return self.model_status()

    # ------------------------------------------------------------------ 脱敏
    def _sanitize(self, text: Any) -> str:
        out = str(text or "")
        key = self.settings.api_key
        if key:
            out = out.replace(key, "***")
        out = " ".join(out.split())
        return out[:MAX_ERROR_TEXT]

    # ------------------------------------------------------------------ 聊天补全
    def chat(
        self,
        *,
        role: str,
        stage: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        temperature: float = 0.3,
        prompt_version: str = "",
        case_id: str = "K-01",
        timeout_s: Optional[float] = None,
    ) -> GatewayResult:
        if not self.settings.chat_ready:
            raise GatewayError(
                "not_configured",
                "OpenCSG 网关尚未配置（缺少 OPENCSG_BASE_URL / OPENCSG_API_KEY / 模型环境变量）。",
                trace_id="",
                http_status=503,
            )
        chain = self.settings.role_chain(role)
        if not chain:
            raise GatewayError("not_configured", "没有可用的模型角色。", trace_id="", http_status=503)

        trace_id = uuid.uuid4().hex[:12]
        timeout = float(timeout_s or self.settings.timeout_s)
        # 总时限：避免「超时 × 重试 × 降级」把一次请求拖到数分钟（前端 185s 超时、平台反代也会先断）
        deadline = time.monotonic() + timeout + 45.0
        last_code = "gateway_error"
        last_message = "OpenCSG 网关调用失败。"
        last_status = 0
        attempt_counter = 0
        for chain_index, (chain_role, model) in enumerate(chain):
            payload: Dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": int(max_tokens),
                "stream": False,
            }
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            request_hash = _sha16(body)
            for retry in range(self.settings.max_retries + 1):
                attempt_counter += 1
                remaining = deadline - time.monotonic()
                if remaining < 5.0:
                    last_code, last_status = "timeout", last_status or 0
                    last_message = "整体调用已超过等待时限，已停止重试。"
                    break
                started = time.perf_counter()
                http_status = 0
                finish_reason = ""
                error_code: Optional[str] = None
                error_message: Optional[str] = None
                content = ""
                usage: Dict[str, Any] = {}
                retryable = False
                try:
                    req = urllib.request.Request(
                        self.settings.base_url + API_PATH_CHAT,
                        data=body,
                        method="POST",
                        headers={
                            "Authorization": "Bearer " + self.settings.api_key,
                            "Content-Type": "application/json",
                            "Accept": "application/json",
                            "User-Agent": "ironproof-studio/0.3",
                        },
                    )
                    with urllib.request.urlopen(req, timeout=min(timeout, remaining)) as resp:
                        http_status = int(getattr(resp, "status", 200) or 200)
                        raw = resp.read().decode("utf-8", errors="replace")
                    parsed = json.loads(raw)
                    choices = parsed.get("choices") or []
                    if not choices:
                        raise ValueError("missing choices")
                    first = choices[0] or {}
                    message = first.get("message") or {}
                    content = message.get("content")
                    if content is None:
                        content = ""
                    content = str(content)
                    finish_reason = str(first.get("finish_reason") or "")
                    usage = parsed.get("usage") or {}
                    if finish_reason == "length":
                        # 截断的输出不视为成功（防止不完整 JSON 污染下游），但保留 usage 供账本/预算核算
                        error_code = "truncated"
                        error_message = "finish_reason=length（输出被截断）"
                        retryable = False
                    elif not content.strip():
                        raise ValueError("empty_content")
                    else:
                        error_code = None
                except urllib.error.HTTPError as exc:
                    http_status = int(exc.code or 0)
                    detail = ""
                    try:
                        detail = exc.read().decode("utf-8", errors="replace")
                    except Exception:  # noqa: BLE001 - 读取错误体失败不阻塞流程
                        detail = ""
                    error_code = "http_%s" % http_status
                    error_message = self._sanitize(detail or exc.reason)
                    retryable = http_status in RETRYABLE_STATUS
                except (socket.timeout, TimeoutError):
                    error_code = "timeout"
                    error_message = "请求超时"
                    retryable = True
                except urllib.error.URLError as exc:
                    error_code = "network_error"
                    error_message = self._sanitize(getattr(exc, "reason", exc))
                    retryable = True
                except (ValueError, json.JSONDecodeError) as exc:
                    error_code = "bad_response"
                    error_message = self._sanitize(str(exc))
                    retryable = False
                except Exception as exc:  # noqa: BLE001 - 兜底记录，避免泄露细节
                    error_code = "client_error"
                    error_message = self._sanitize(type(exc).__name__)
                    retryable = False
                latency_ms = int((time.perf_counter() - started) * 1000)

                prompt_tokens = _to_int(usage.get("prompt_tokens"))
                completion_tokens = _to_int(usage.get("completion_tokens"))
                total_tokens = _to_int(usage.get("total_tokens")) or (prompt_tokens + completion_tokens)
                reasoning_tokens = _to_int(
                    (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
                )
                cost_est = round(
                    prompt_tokens / 1_000_000 * self.settings.price_in_per_m
                    + completion_tokens / 1_000_000 * self.settings.price_out_per_m,
                    6,
                )
                ok = error_code is None
                entry = {
                    "time": utc_now_iso(),
                    "trace_id": trace_id,
                    "case_id": case_id,
                    "stage": stage,
                    "role": chain_role,
                    "model": model,
                    "endpoint": LEDGER_ENDPOINT,
                    "stream": False,
                    "http_status": http_status,
                    "status": "success" if ok else "error",
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "reasoning_tokens": reasoning_tokens,
                    "total_tokens": total_tokens,
                    "latency_ms": latency_ms,
                    "finish_reason": finish_reason,
                    "cost_est": cost_est,
                    "prompt_version": prompt_version,
                    "request_hash": request_hash,
                    "response_hash": _sha16(content.encode("utf-8")) if content else "",
                    "attempt": attempt_counter,
                    "attempt_in_model": retry + 1,
                    "fallback_index": chain_index,
                    "error_code": error_code or "",
                    "error_message": error_message or "",
                }
                self.ledger.add(entry)
                if ok:
                    return GatewayResult(
                        content=content,
                        model=model,
                        role=chain_role,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        reasoning_tokens=reasoning_tokens,
                        latency_ms=latency_ms,
                        finish_reason=finish_reason,
                        trace_id=trace_id,
                        attempts=attempt_counter,
                        stage=stage,
                    )
                last_code = error_code or "gateway_error"
                last_status = http_status
                last_message = self._safe_error_message(last_code, error_message or "")
                if http_status in (401, 403):
                    # 鉴权失败是网关级问题：重试或切换模型都无济于事，直接返回且只记一次账
                    raise GatewayError(last_code, last_message, trace_id=trace_id, http_status=http_status)
                if not retryable:
                    break
                if retry < self.settings.max_retries:
                    time.sleep(RETRY_SLEEP_S[min(retry, len(RETRY_SLEEP_S) - 1)])
            else:
                # 该模型重试耗尽，继续降级到下一个模型
                pass
        raise GatewayError(last_code, last_message, trace_id=trace_id, http_status=last_status or 502)

    def _safe_error_message(self, code: str, sanitized: str) -> str:
        if code == "http_401" or code == "http_403":
            return "OpenCSG 网关鉴权失败（请检查 OPENCSG_API_KEY 是否有效或额度状态）。"
        if code == "http_429":
            return "OpenCSG 网关限流（429），已自动重试仍失败，请稍后再试。"
        if code in ("timeout", "network_error"):
            return "OpenCSG 网关连接超时/网络异常，已自动重试仍失败，请稍后再试。"
        if code == "truncated":
            return "模型输出被截断（finish_reason=length），未写入结果。"
        return sanitized or "OpenCSG 网关调用失败。"


__all__ = ["OpenCSGGateway", "GatewayError", "GatewayResult"]
