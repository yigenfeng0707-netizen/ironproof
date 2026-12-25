"""调用账本（线程安全、仅存脱敏元数据）与轻量限流。

账本不保存 Prompt 全文、证据原文或任何密钥：只保留时间、阶段、角色、模型、端点、
Token、延迟、HTTP 状态、finish_reason、Prompt 版本、请求/响应哈希与估算成本。
"""
from __future__ import annotations

import csv
import io
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

MAX_ENTRIES = 500

CSV_COLUMNS = [
    "time",
    "seq",
    "trace_id",
    "case_id",
    "stage",
    "role",
    "model",
    "endpoint",
    "http_status",
    "status",
    "prompt_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "total_tokens",
    "latency_ms",
    "finish_reason",
    "cost_est_cny",
    "attempt",
    "attempt_in_model",
    "fallback_index",
    "error_code",
    "prompt_version",
    "request_hash",
    "response_hash",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Ledger:
    def __init__(self, max_entries: int = MAX_ENTRIES) -> None:
        self._lock = threading.Lock()
        self._entries: List[Dict[str, Any]] = []
        self._seq = 0
        self._max_entries = max_entries

    def add(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._seq += 1
            record = dict(entry)
            record["seq"] = self._seq
            record["time"] = record.get("time") or utc_now_iso()
            self._entries.append(record)
            if len(self._entries) > self._max_entries:
                del self._entries[: len(self._entries) - self._max_entries]
            return record

    def entries(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._lock:
            items = [dict(e) for e in self._entries]
        if limit is not None and limit > 0:
            items = items[-limit:]
        return items

    def summary(self) -> Dict[str, Any]:
        with self._lock:
            items = [dict(e) for e in self._entries]
        today = utc_today()
        successes = [e for e in items if e.get("status") == "success"]
        errors = [e for e in items if e.get("status") != "success"]
        total_tokens = sum(int(e.get("total_tokens") or 0) for e in items)
        total_latency = sum(int(e.get("latency_ms") or 0) for e in items)
        avg_latency = int(sum(int(e.get("latency_ms") or 0) for e in successes) / len(successes)) if successes else 0
        today_items = [e for e in items if str(e.get("time", "")).startswith(today)]
        return {
            "calls": len(items),
            "success": len(successes),
            "errors": len(errors),
            "prompt_tokens": sum(int(e.get("prompt_tokens") or 0) for e in items),
            "completion_tokens": sum(int(e.get("completion_tokens") or 0) for e in items),
            "reasoning_tokens": sum(int(e.get("reasoning_tokens") or 0) for e in items),
            "total_tokens": total_tokens,
            "cost_est_cny": round(sum(float(e.get("cost_est") or 0.0) for e in items), 6),
            "total_latency_ms": total_latency,
            "avg_latency_ms": avg_latency,
            "today_calls": len(today_items),
            "today_tokens": sum(int(e.get("total_tokens") or 0) for e in today_items),
            "today": today,
        }

    def to_csv(self) -> str:
        items = self.entries()
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for e in items:
            row = {key: e.get(key, "") for key in CSV_COLUMNS}
            row["cost_est_cny"] = e.get("cost_est", e.get("cost_est_cny", ""))
            writer.writerow(row)
        return buf.getvalue()


class RateLimiter:
    """按来源 IP 的滑动窗口限流（单进程内存；演示版足够，生产由网关/Redis 承担）。"""

    def __init__(self, window_s: int, per_ip: int) -> None:
        self._window_s = max(1, window_s)
        self._per_ip = max(1, per_ip)
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: Optional[float] = None) -> tuple[bool, int]:
        now = time.time() if now is None else now
        cutoff = now - self._window_s
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self._per_ip:
                retry = int(max(1, q[0] + self._window_s - now))
                return False, retry
            q.append(now)
            # 清理长期不活跃的 key（防止内存增长）
            if len(self._hits) > 2000:
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= cutoff][:1000]:
                    self._hits.pop(k, None)
            return True, 0


__all__ = ["Ledger", "RateLimiter", "CSV_COLUMNS", "utc_now_iso", "utc_today"]
