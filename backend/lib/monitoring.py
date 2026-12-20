"""Lightweight health probe and Prometheus-format metrics middleware for FastAPI."""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from fastapi import APIRouter, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)

_lock = threading.Lock()
_start_time = time.time()
_requests: dict[tuple[str, str, int], int] = defaultdict(int)
_latency_sum: dict[tuple[str, str], float] = defaultdict(float)
_latency_count: dict[tuple[str, str], int] = defaultdict(int)
_latency_bucket: dict[tuple[str, str, float], int] = defaultdict(int)
_analyses_total = 0

router = APIRouter(tags=["monitoring"])


def record_analysis() -> None:
    global _analyses_total
    with _lock:
        _analyses_total += 1


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - started
            route = request.scope.get("route")
            path = getattr(route, "path", None)
            if path is None:
                path = request.url.path
            elif not path.startswith("/api"):
                path = "/api" + path  # sub-router paths are reported without the mount prefix
            if path != "/api/metrics":
                key = (request.method, path)
                with _lock:
                    _requests[(request.method, path, status)] += 1
                    _latency_sum[key] += elapsed
                    _latency_count[key] += 1
                    for bound in BUCKETS:
                        if elapsed <= bound:
                            _latency_bucket[(request.method, path, bound)] += 1


def _esc(val: str) -> str:
    return val.replace("\\", "\\\\").replace('"', '\\"')


def render_metrics() -> str:
    lines: list[str] = []
    with _lock:
        uptime = time.time() - _start_time
        lines.append("# HELP skillgap_http_requests_total Total HTTP requests.")
        lines.append("# TYPE skillgap_http_requests_total counter")
        for (method, path, status), count in sorted(_requests.items()):
            lines.append(
                f'skillgap_http_requests_total{{method="{_esc(method)}",path="{_esc(path)}",status="{status}"}} {count}'
            )

        lines.append(
            "# HELP skillgap_http_request_duration_seconds HTTP request latency in seconds."
        )
        lines.append("# TYPE skillgap_http_request_duration_seconds histogram")
        for (method, path), total_count in sorted(_latency_count.items()):
            m, p = _esc(method), _esc(path)
            for bound in BUCKETS:
                bcount = _latency_bucket.get((method, path, bound), 0)
                lines.append(
                    f'skillgap_http_request_duration_seconds_bucket{{method="{m}",path="{p}",le="{bound}"}} {bcount}'
                )
            lines.append(
                f'skillgap_http_request_duration_seconds_bucket{{method="{m}",path="{p}",le="+Inf"}} {total_count}'
            )
            lines.append(
                f'skillgap_http_request_duration_seconds_sum{{method="{m}",path="{p}"}} {_latency_sum[(method, path)]:.6f}'
            )
            lines.append(
                f'skillgap_http_request_duration_seconds_count{{method="{m}",path="{p}"}} {total_count}'
            )

        lines.append("# HELP skillgap_analyses_total Skill-gap analyses executed.")
        lines.append("# TYPE skillgap_analyses_total counter")
        lines.append(f"skillgap_analyses_total {_analyses_total}")

        lines.append("# HELP skillgap_uptime_seconds Seconds since the process started.")
        lines.append("# TYPE skillgap_uptime_seconds gauge")
        lines.append(f"skillgap_uptime_seconds {uptime:.3f}")

    return "\n".join(lines) + "\n"


@router.get("/health")
async def health():
    return {"status": "ok", "uptime_seconds": round(time.time() - _start_time, 3)}


@router.get("/metrics")
async def metrics():
    return Response(
        content=render_metrics(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
