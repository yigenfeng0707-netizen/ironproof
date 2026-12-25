"""IronProof 铁证 · 运行时配置（全部来自环境变量；任何密钥不落库、不写日志、不回显）。

环境变量（与 `02_冠军产品SPEC_IronProof.md` 第 7 节一致）：
- OPENCSG_BASE_URL         OpenCSG 网关地址，以 `/v1` 结尾（必填，如 https://opencsg.com/aigateway/v1）
- OPENCSG_API_KEY          OpenCSG 网关 API Key（Secret，仅来自环境变量）
- OPENCSG_MODEL_FAST       FAST 角色模型 ID（分类/抽取/翻译等轻任务）
- OPENCSG_MODEL_REASONING  REASONING 角色模型 ID（D4 假设/8D 草稿）
- 可选项：OPENCSG_TIMEOUT_S、OPENCSG_MAX_RETRIES、OPENCSG_TEMPERATURE、
  OPENCSG_PRICE_INPUT_PER_M / OPENCSG_PRICE_OUTPUT_PER_M（成本估算价目，元/百万 tokens）、
  OPENCSG_RATE_WINDOW_S、OPENCSG_RATE_PER_IP、OPENCSG_DAILY_TOKEN_BUDGET、OPENCSG_DAILY_CALL_BUDGET、
  OPENCSG_SERVICE_LABEL、DEPLOYED_AT
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip()


def _float(name: str, default: float, minimum: float = 0.0) -> float:
    try:
        return max(minimum, float(_env(name, str(default))))
    except ValueError:
        return default


def _int(name: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(float(_env(name, str(default)))))
    except ValueError:
        return default


def normalize_base_url(raw: str) -> str:
    """规范化网关地址：去尾部斜杠；缺 `/v1` 时补齐（与 SPEC 约定一致）。"""
    url = (raw or "").strip().rstrip("/")
    if not url:
        return ""
    if not url.endswith("/v1"):
        url += "/v1"
    return url


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model_fast: str
    model_reasoning: str
    timeout_s: float
    max_retries: int
    price_in_per_m: float
    price_out_per_m: float
    rate_window_s: int
    rate_per_ip: int
    daily_token_budget: int
    daily_call_budget: int
    max_tokens_d4: int
    max_tokens_report: int
    service_label: str
    deployed_at: str

    @property
    def chat_ready(self) -> bool:
        return bool(self.base_url and self.api_key and (self.model_fast or self.model_reasoning))

    def role_chain(self, preferred: str) -> list[tuple[str, str]]:
        """返回 [(role, model), ...] 的尝试/降级顺序（仅已配置的模型）。"""
        primary = ""
        secondary = ""
        if preferred == "FAST":
            primary, secondary = self.model_fast, self.model_reasoning
        else:
            primary, secondary = self.model_reasoning, self.model_fast
        chain: list[tuple[str, str]] = []
        if primary:
            chain.append((preferred if preferred in ("FAST", "REASONING") else "REASONING", primary))
        if secondary and secondary != primary:
            other = "FAST" if preferred != "FAST" else "REASONING"
            chain.append((other, secondary))
        return chain

    def public_meta(self) -> dict:
        """可公开的非敏感信息（绝不含 api_key）。"""
        return {
            "configured": self.chat_ready,
            "mode": "live" if self.chat_ready else "offline",
            "gateway_base_url": self.base_url,
            "roles": {
                "FAST": {"model": self.model_fast or None, "configured": bool(self.model_fast)},
                "REASONING": {"model": self.model_reasoning or None, "configured": bool(self.model_reasoning)},
            },
            "pricing_note": (
                "成本为估算：输入 ¥%g / 百万 tokens，输出 ¥%g / 百万 tokens（价目表可经环境变量配置，非平台账单）"
                % (self.price_in_per_m, self.price_out_per_m)
            ),
            "limits": {
                "per_ip": self.rate_per_ip,
                "window_s": self.rate_window_s,
                "daily_token_budget": self.daily_token_budget,
                "daily_call_budget": self.daily_call_budget,
                "d4_max_tokens": self.max_tokens_d4,
                "report_max_tokens": self.max_tokens_report,
            },
            "features": ["D4 根因假设与 5Why", "8D 草稿（中/韩/英）", "经 G3 签批的 8D DRAFT DOCX 导出", "调用账本与脱敏 CSV"],
        }


def load_settings() -> Settings:
    return Settings(
        base_url=normalize_base_url(_env("OPENCSG_BASE_URL")),
        api_key=_env("OPENCSG_API_KEY"),
        model_fast=_env("OPENCSG_MODEL_FAST"),
        model_reasoning=_env("OPENCSG_MODEL_REASONING"),
        timeout_s=_float("OPENCSG_TIMEOUT_S", 90.0, minimum=5.0),
        max_retries=_int("OPENCSG_MAX_RETRIES", 2, minimum=0),
        price_in_per_m=_float("OPENCSG_PRICE_INPUT_PER_M", 2.0, minimum=0.0),
        price_out_per_m=_float("OPENCSG_PRICE_OUTPUT_PER_M", 8.0, minimum=0.0),
        rate_window_s=_int("OPENCSG_RATE_WINDOW_S", 600, minimum=30),
        rate_per_ip=_int("OPENCSG_RATE_PER_IP", 12, minimum=1),
        daily_token_budget=_int("OPENCSG_DAILY_TOKEN_BUDGET", 400_000, minimum=10_000),
        daily_call_budget=_int("OPENCSG_DAILY_CALL_BUDGET", 120, minimum=4),
        max_tokens_d4=_int("OPENCSG_D4_MAX_TOKENS", 10240, minimum=512),
        max_tokens_report=_int("OPENCSG_REPORT_MAX_TOKENS", 8192, minimum=1024),
        service_label=_env("OPENCSG_SERVICE_LABEL", ""),
        deployed_at=_env("DEPLOYED_AT", ""),
    )


def settings_signature(settings: Settings) -> str:
    """给缓存/调试用的非敏感指纹（不含密钥）。"""
    return "|".join(
        [
            settings.base_url,
            settings.model_fast,
            settings.model_reasoning,
            "%g/%g" % (settings.price_in_per_m, settings.price_out_per_m),
            str(settings.timeout_s),
        ]
    )


def describe(settings: Settings) -> str:
    return (
        "base_url=%s fast=%s reasoning=%s timeout=%ss retries=%d live=%s"
        % (
            settings.base_url or "-",
            settings.model_fast or "-",
            settings.model_reasoning or "-",
            settings.timeout_s,
            settings.max_retries,
            settings.chat_ready,
        )
    )


__all__ = ["Settings", "load_settings", "normalize_base_url", "settings_signature", "describe", "Optional"]
