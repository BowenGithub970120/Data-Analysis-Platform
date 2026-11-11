"""V0.4 · 外部健康探针（M-03 月度可用率的唯一数据源）。

M-03 口径（docs/project/quant-metrics-baseline.md §二）：
    可用率 = (统计窗口内可用分钟数 / 统计窗口内总分钟数) × 100%
    判活口径：外部探针按分钟请求健康端点，返回 2xx 且响应体含 status=ok 记为「可用分钟」。

为什么必须由外部探针提供：
    进程内指标（http_requests_total 的 5xx 比例）只反映「进程自己看到的请求」，
    无法覆盖「进程已挂起 / 端口不可达 / 容器被杀」这类真实不可用。
    月度可用率必须由进程外的独立观察者按分钟判活。

数据纪律：
    1. 只读探针，不写生产库、不新增 DDL；
    2. 追加写 JSONL（health-probe-log.jsonl），每行一条分钟级判活记录；
    3. 进程重启 / 探针中断会被「分钟缺口」如实反映为不可用，不做补齐美化。

用法：
    # 单次判活（写一行）
    python backend/scripts/health_probe.py --target http://127.0.0.1:8002/health

    # 连续模式（每分钟一次，Ctrl+C 退出）
    python backend/scripts/health_probe.py --target http://127.0.0.1:8002/health --loop

    # 采集器读取（默认同目录）
    python backend/scripts/collect_quant_metrics.py --source http://127.0.0.1:8002/metrics \
        --probe-log <本脚本写入的 jsonl 路径>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

EVIDENCE = Path("C:/Users/Scarcity/Desktop/ART-backups-2026-11-11/v04-six-fixes/evidence")
DEFAULT_LOG = EVIDENCE / "health-probe-log.jsonl"
DEFAULT_TARGET = "http://127.0.0.1:8002/health"


def probe_once(target: str, timeout: float) -> dict[str, Any]:
    """对目标端点做一次判活，返回可直接写入 JSONL 的记录。"""
    timestamp = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    ok = False
    status_code: int | None = None
    error: str | None = None

    try:
        request = urllib.request.Request(target, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - 目标由运维显式指定
            status_code = int(response.status)
            body = response.read(2048).decode("utf-8", errors="replace")
            ok = 200 <= status_code < 300 and "ok" in body.lower()
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        error = f"HTTPError: {exc.code}"
    except (urllib.error.URLError, OSError, ValueError) as exc:
        error = f"{type(exc).__name__}: {exc}"

    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return {
        "timestamp": timestamp,
        "target": target,
        "ok": ok,
        "status_code": status_code,
        "latency_ms": latency_ms,
        "error": error,
    }


def append_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=DEFAULT_TARGET, help="健康检查端点 URL")
    ap.add_argument("--log", type=Path, default=DEFAULT_LOG, help="判活日志 JSONL 路径")
    ap.add_argument("--timeout", type=float, default=5.0)
    ap.add_argument("--loop", action="store_true", help="每分钟判活一次（Ctrl+C 退出）")
    args = ap.parse_args()

    if not args.loop:
        record = probe_once(args.target, args.timeout)
        append_record(args.log, record)
        print(json.dumps(record, ensure_ascii=False))
        return 0 if record["ok"] else 1

    print(f"[health-probe] 每分钟判活 {args.target} → {args.log}（Ctrl+C 退出）")
    try:
        while True:
            record = probe_once(args.target, args.timeout)
            append_record(args.log, record)
            flag = "OK " if record["ok"] else "FAIL"
            print(f"[health-probe] {flag} {record['timestamp']} {record['latency_ms']}ms")
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n[health-probe] 已停止")
    return 0


if __name__ == "__main__":
    sys.exit(main())
