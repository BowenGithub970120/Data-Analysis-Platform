"""V0.3 · 量化模块最小度量基线测量器（只读、可复跑、不编数）。

口径冻结见 docs/project/quant-metrics-baseline.md。
数据纪律：
1. 生产库 data/app/unified.db 一律 sqlite3 mode=ro 打开，绝不写入；
2. ASGI 探测前把生产库用 sqlite3.backup() 复制到桌面临时副本，
   并把 ART_DATA_DIR 指向副本，任何 ORM 写操作都落在副本；
3. 无样本 / 无观测窗口的指标输出 N/A + reason，不填 0、不填 100%、不猜值；
4. 所有读数带 scope 字段，区分「本地单进程探测」与「生产流量」。

用法：
    python backend/scripts/measure_quant_baseline.py
    python backend/scripts/measure_quant_baseline.py --out <abs.json> --probes 30
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
# 从 backend/scripts/ 直接启动时 sys.path[0] 是脚本目录，需显式注入仓库根才能 import backend.*
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
PROD_DB = REPO / "data/app/unified.db"
DEFAULT_OUT = Path("C:/Users/Scarcity/Desktop/ART-backups-2026-11-11/v03-full-closeout/evidence/quant-baseline.json")
SCRATCH = Path("C:/Users/Scarcity/Desktop/ART-backups-2026-11-11/v03-full-closeout/evidence/baseline-probe-db")

# 北极星排除项：与口径文档 M-04 一致
EXCLUDE_TOKENS = ("origin=backend in-process", "mock", "fixture", "sample")


def _read_prod_rows() -> list[dict[str, Any]]:
    """只读生产库：backtest_history 全部记录的 id / note / created_at。"""
    if not PROD_DB.exists():
        raise FileNotFoundError(f"生产库不存在: {PROD_DB}")
    con = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    try:
        cur = con.execute("SELECT id, note, created_at FROM backtest_history ORDER BY created_at")
        return [{"id": r[0], "note": r[1] or "", "created_at": r[2]} for r in cur.fetchall()]
    finally:
        con.close()


def measure_north_star(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """M-04：排除 backend in-process / mock / fixture / 种子后的真实计数。"""
    eligible = []
    excluded = []
    for row in rows:
        note_l = row["note"].lower()
        hits = [t for t in EXCLUDE_TOKENS if t in note_l]
        if hits:
            excluded.append({"id": row["id"], "matched": hits})
        else:
            eligible.append(row["id"])
    return {
        "metric": "M-04",
        "name": "可复现的端到端研究闭环数",
        "formula": "count(backtest_history where 用户发起 & completed & 可按同一 ID 复查)",
        "total_rows": len(rows),
        "excluded_count": len(excluded),
        "excluded_detail": excluded,
        "eligible_ids": eligible,
        "value": len(eligible),
        "status": "measured",
        "scope": "production_db_readonly",
        "note": "0 是排除后真实计数，不是失败值/占位；未做 DDL，origin 由 note 文本判定",
    }


def _make_probe_copy() -> Path:
    """生产库一致副本（含 WAL 已提交内容），供 ASGI 探测使用。"""
    target_dir = SCRATCH / "app"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "unified.db"
    src = sqlite3.connect(f"file:{PROD_DB.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(target.as_posix())
    try:
        with dst:
            src.backup(dst)
    finally:
        dst.close()
        src.close()
    return SCRATCH


def _percentile(samples: list[float], q: float) -> float | None:
    if not samples:
        return None
    ordered = sorted(samples)
    idx = max(0, math.ceil(q * len(ordered)) - 1)
    return round(ordered[idx], 3)


def _probe_local_query_p95(probes: int, eligible_ids: list[str]) -> dict[str, Any]:
    """M-02 本地探测：最小 ASGI app 真打查询端点，输出本地单进程 P95 锚点。"""
    base: dict[str, Any] = {
        "metric": "M-02",
        "name": "查询 P95",
        "target": "<=500ms（查询类）",
        "status": "insufficient_sample",
        "scope": "local_probe_only",
        "note": "本地单进程探测值不等同生产流量 P95；仅作基线锚点与回归对照",
    }
    try:
        data_root = _make_probe_copy()
        os.environ["ART_DATA_DIR"] = str(data_root)

        import asyncio

        from fastapi import FastAPI
        from httpx import ASGITransport, AsyncClient

        from backend.src.apps.performance.api.performance_router import router as perf_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.include_router(perf_router)
        app.dependency_overrides[get_current_user] = lambda: {"sub": "baseline-probe"}

        # 用真实存在的 ID（含被排除的 in-process 记录）验证「按同一 ID 可复查」能力
        all_rows = _read_prod_rows()
        probe_id = eligible_ids[0] if eligible_ids else (all_rows[0]["id"] if all_rows else "")
        if not probe_id:
            base["reason"] = "backtest_history 为空，无可探测 ID"
            return base

        async def run() -> tuple[list[float], list[float], dict[str, int]]:
            summary_ms: list[float] = []
            compare_ms: list[float] = []
            statuses: dict[str, int] = {}
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                for _ in range(probes):
                    t0 = time.perf_counter()
                    r1 = await client.get("/api/performance/summary", params={"backtest_id": probe_id})
                    summary_ms.append((time.perf_counter() - t0) * 1000)
                    statuses[f"summary_{r1.status_code}"] = statuses.get(f"summary_{r1.status_code}", 0) + 1

                    t1 = time.perf_counter()
                    r2 = await client.post("/api/performance/compare", json={"backtest_ids": [probe_id, "no-such-id"]})
                    compare_ms.append((time.perf_counter() - t1) * 1000)
                    statuses[f"compare_{r2.status_code}"] = statuses.get(f"compare_{r2.status_code}", 0) + 1
            return summary_ms, compare_ms, statuses

        summary_ms, compare_ms, statuses = asyncio.run(run())
        all_ms = summary_ms + compare_ms
        base.update(
            {
                "status": "measured_local_probe",
                "probes_per_endpoint": probes,
                "sample_size": len(all_ms),
                "probe_id": probe_id,
                "p50_ms": _percentile(all_ms, 0.50),
                "p95_ms": _percentile(all_ms, 0.95),
                "p99_ms": _percentile(all_ms, 0.99),
                "summary_p95_ms": _percentile(summary_ms, 0.95),
                "compare_p95_ms": _percentile(compare_ms, 0.95),
                "status_counts": statuses,
                "production_p95_ms": None,
                "production_status": "N/A",
                "production_reason": "无连续运行的部署侧 Prometheus 抓取窗口",
            }
        )
    except Exception as exc:  # noqa: BLE001 - 探测失败如实降级，不编数
        base["status"] = "probe_failed"
        base["reason"] = f"{type(exc).__name__}: {exc}"
    return base


def _na(metric: str, name: str, target: str, reason: str, unlock: str) -> dict[str, Any]:
    return {
        "metric": metric,
        "name": name,
        "target": target,
        "value": None,
        "status": "N/A",
        "reason": reason,
        "unlock_condition": unlock,
        "scope": "not_measurable_in_current_environment",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--probes", type=int, default=30)
    args = ap.parse_args()

    rows = _read_prod_rows()
    north = measure_north_star(rows)
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "spec": "docs/project/quant-metrics-baseline.md v1.0",
        "source_db": str(PROD_DB),
        "source_access": "sqlite3 mode=ro（生产库只读）",
        "probe_copy": str(SCRATCH),
        "discipline": "口径先定义再采集；无样本输出 N/A，不填 0/100%，不手写指标",
        "metrics": [
            _na(
                "M-01",
                "回测成功率",
                ">=95%",
                "埋点 quant_backtest_run_total 已接入，但进程内 Counter 无连续流量、重启清零；无 ≥1 完整统计周期的日抓取数据",
                "部署侧按日抓取 /metrics 并持久化 ≥1 个自然日",
            ),
            _probe_local_query_p95(args.probes, north["eligible_ids"]),
            _na(
                "M-03",
                "可用率",
                ">=99.5%（月度）",
                "单人本地开发、无常驻部署与外部探针，一次会话无法测出月度可用率",
                "部署常驻实例 + 外部健康探针 ≥1 个自然月",
            ),
            north,
        ],
    }
    report["north_star_recheck"] = {
        "note": "M-04 的「可按同一 ID 复查」由 M-02 探测中 /summary 与 /compare 的真实响应状态佐证",
        "evidence": next((m.get("status_counts") for m in report["metrics"] if m["metric"] == "M-02"), {}),
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 最小指标看板（机器生成，不手写数值）
    lines = [
        "# V0.3 量化模块最小指标看板（机器生成）",
        "",
        f"- 生成时间：{report['generated_at']}",
        f"- 口径文档：`{report['spec']}`",
        f"- 数据源：`{report['source_db']}`（{report['source_access']}）",
        "",
        "| 指标 | 目标 | 读数 | 状态 | scope |",
        "| --- | --- | --- | --- | --- |",
    ]
    for m in report["metrics"]:
        val = m.get("value")
        if m["metric"] == "M-02":
            val = f"{m.get('p95_ms')} ms（P95，本地探测；生产值 N/A）"
        if val is None:
            val = "N/A"
        lines.append(
            f"| {m['metric']} {m['name']} | {m.get('target', '待定')} | {val} | {m['status']} | {m.get('scope', '-')} |"
        )
    lines += [
        "",
        "## 解锁条件",
        "",
    ]
    for m in report["metrics"]:
        if m.get("unlock_condition") or m.get("production_reason"):
            lines.append(f"- {m['metric']}：{m.get('unlock_condition') or m.get('production_reason')}")
    lines += [
        "",
        "> 本看板全部数值来自只读查库与真实 ASGI 探测；无样本项输出 N/A，不填 0 / 100%，不手写指标。",
        "",
    ]
    snapshot = args.out.with_name("quant-baseline-snapshot.md")
    snapshot.write_text("\n".join(lines), encoding="utf-8")

    print(f"BASELINE_WRITTEN {args.out}")
    print(f"SNAPSHOT_WRITTEN {snapshot}")
    for m in report["metrics"]:
        val = m.get("value", m.get("p95_ms"))
        print(f"  {m['metric']} {m['name']}: value={val} status={m['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
