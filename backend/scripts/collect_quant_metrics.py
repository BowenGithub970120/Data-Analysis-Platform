"""V0.4 · 量化模块生产指标采集器（只读抓取 / 可复跑 / 无样本输出 N/A）。

补齐 R2 / R3：把「口径已定义但只能本地探测」推进到「生产采集通道可用」。
口径冻结见 docs/project/quant-metrics-baseline.md；本脚本不改写目标值。

数据纪律：
1. 只读取 Prometheus 文本（HTTP GET /metrics 或本地 generate_latest），不写生产库、不新增 DDL；
2. 进程内 Counter 重启清零，因此按抓取历史做「首末增量」而非直接读累计值；
3. 无样本 / 窗口不足 / 无外部探针日志时输出 N/A + reason + unlock_condition，
   不填 0、不填 100%、不把本地值伪装成生产值；
4. 每条读数带 scope / method，区分生产流量、进程累计、合成自测。

用法：
    # 生产侧（部署后按日由 cron / systemd timer 调用）
    python backend/scripts/collect_quant_metrics.py --source http://127.0.0.1:8002/metrics --append
    # 从抓取历史聚合窗口
    python backend/scripts/collect_quant_metrics.py --window-days 30
    # 解析与计算自测（合成样本，不产生任何真实读数）
    python backend/scripts/collect_quant_metrics.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

EVIDENCE = Path("C:/Users/Scarcity/Desktop/ART-backups-2026-11-11/v04-six-fixes/evidence")
DEFAULT_OUT = EVIDENCE / "quant-metrics-collected.json"
DEFAULT_SNAPSHOT = EVIDENCE / "quant-metrics-collected.md"
DEFAULT_HISTORY = EVIDENCE / "quant-metrics-history.jsonl"
DEFAULT_PROBE_LOG = EVIDENCE / "health-probe-log.jsonl"

# 与口径文档 §二「查询类接口」一致；计算类 /run 走单独口径，不并入 M-02
QUERY_ENDPOINTS = frozenset(
    {
        "/api/performance/summary",
        "/api/performance/compare",
        "/api/backtrader/history",
    }
)
MIN_P95_SAMPLES = 20  # 口径文档：N < 20 输出 N/A
TARGET_M01 = ">=95%"
TARGET_M02 = "<=500ms（查询类）"
TARGET_M03 = ">=99.5%（月度）"

SAMPLE_LINE = re.compile(r"^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)(?P<labels>\{[^}]*\})?\s+(?P<value>\S+)")
LABEL_PAIR = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*"((?:[^"\\]|\\.)*)"')


def parse_labels(raw: str | None) -> dict[str, str]:
    """解析 Prometheus 样本的 label 串。"""
    if not raw:
        return {}
    return {m.group(1): m.group(2) for m in LABEL_PAIR.finditer(raw)}


def parse_prometheus(text: str) -> dict[str, list[tuple[dict[str, str], float]]]:
    """把 exposition 文本解析成 name -> [(labels, value)]。

    忽略 HELP / TYPE 注释与 NaN / Inf 值（+Inf 桶单独作为 float('inf') 保留）。
    """
    out: dict[str, list[tuple[dict[str, str], float]]] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        matched = SAMPLE_LINE.match(line)
        if not matched:
            continue
        raw_value = matched.group("value")
        try:
            value = float(raw_value)
        except ValueError:
            if raw_value in ("+Inf", "Inf"):
                value = math.inf
            else:
                continue
        name = matched.group("name")
        out.setdefault(name, []).append((parse_labels(matched.group("labels")), value))
    return out


def histogram_quantile(buckets: dict[float, float], q: float) -> float | None:
    """PromQL histogram_quantile 的桶内线性插值实现（与 metrics_router.py 的 Grafana 示例一致）。

    keys 为 le（含 +Inf），values 为累积计数。桶内分布未知，故为近似值。
    """
    finite = {le: v for le, v in buckets.items() if not math.isinf(le)}
    total = buckets.get(math.inf)
    if total is None:
        total = max(finite.values(), default=0.0)
    if not finite or total <= 0:
        return None

    ordered = sorted(finite.items())
    rank = q * total
    prev_le = 0.0
    prev_count = 0.0
    for le, count in ordered:
        if count >= rank:
            bucket_count = count - prev_count
            if bucket_count <= 0:
                return prev_le
            return prev_le + (le - prev_le) * ((rank - prev_count) / bucket_count)
        prev_le, prev_count = le, count
    return prev_le  # rank 落在 +Inf 桶：返回最高有限上界（保守）


def _na(metric: str, name: str, target: str, reason: str, unlock: str, scope: str) -> dict[str, Any]:
    return {
        "metric": metric,
        "name": name,
        "target": target,
        "value": None,
        "status": "N/A",
        "reason": reason,
        "unlock_condition": unlock,
        "scope": scope,
    }


def _counter_total(samples: dict[str, list[tuple[dict[str, str], float]]], name: str) -> dict[str, float]:
    """按 labels 聚合某个 Counter 的当前值，key 为排序后的 label 串。"""
    out: dict[str, float] = {}
    for labels, value in samples.get(name, []):
        key = json.dumps(labels, sort_keys=True, ensure_ascii=False)
        out[key] = out.get(key, 0.0) + value
    return out


def _filter_counter_sum(samples: dict[str, list[tuple[dict[str, str], float]]], name: str, predicate: Any) -> float:
    return sum(value for labels, value in samples.get(name, []) if predicate(labels))


def measure_m01(samples: dict[str, list[tuple[dict[str, str], float]]], delta: dict[str, Any] | None) -> dict[str, Any]:
    """M-01 回测成功率：统计周期内 origin=user 的 success / (success + failure)。"""
    base = {
        "metric": "M-01",
        "name": "回测成功率",
        "target": TARGET_M01,
        "method": "quant_backtest_run_total 首末增量（自然日窗口）",
    }
    if delta and delta.get("m01_success_delta") is not None:
        success = delta["m01_success_delta"]
        failure = delta.get("m01_failure_delta", 0.0)
        total = success + failure
        if total > 0:
            rate = success / total
            return {
                **base,
                "value": round(rate * 100, 4),
                "unit": "%",
                "samples": int(total),
                "status": "measured" if total >= 1 else "N/A",
                "scope": "production_traffic_window",
                "window": delta.get("window"),
            }
    current_success = _filter_counter_sum(
        samples,
        "quant_backtest_run_total",
        lambda lb: lb.get("origin") == "user" and lb.get("result") == "success",
    )
    current_failure = _filter_counter_sum(
        samples,
        "quant_backtest_run_total",
        lambda lb: lb.get("origin") == "user" and lb.get("result") == "failure",
    )
    total = current_success + current_failure
    if total > 0:
        return {
            **base,
            "value": round(current_success / total * 100, 4),
            "unit": "%",
            "samples": int(total),
            "status": "measured_process_cumulative",
            "scope": "process_since_start（非自然日窗口；Counter 重启清零）",
            "reason": "仅有单次抓取，无法构成完整统计周期；读数仅供调试，不用于判定达标",
        }
    return {
        **base,
        **_na(
            "M-01",
            "回测成功率",
            TARGET_M01,
            "无 origin=user 的用户发起回测样本（分母为 0 时输出 N/A 而非 100%）",
            "部署侧按日抓取 /metrics 并持久化 ≥1 个完整统计周期",
            "no_samples",
        ),
        "method": base["method"],
    }


def measure_m02(samples: dict[str, list[tuple[dict[str, str], float]]]) -> dict[str, Any]:
    """M-02 查询 P95：查询类端点的 histogram_quantile(0.95)。"""
    base = {
        "metric": "M-02",
        "name": "查询 P95",
        "target": TARGET_M02,
        "endpoints": sorted(QUERY_ENDPOINTS),
    }
    # 部分多进程导出器会直接给出 quantile 标签，优先使用
    quantiles = [
        (labels, value)
        for labels, value in samples.get("http_request_latency_summary_seconds", [])
        if labels.get("quantile") == "0.95" and labels.get("endpoint") in QUERY_ENDPOINTS
    ]
    if quantiles:
        p95_ms = max(value for _, value in quantiles) * 1000
        return {
            **base,
            "value": round(p95_ms, 3),
            "unit": "ms",
            "method": "summary_quantile_label",
            "status": "measured",
            "scope": "production_traffic",
        }

    # 标准路径：Histogram buckets + histogram_quantile
    grouped: dict[str, dict[float, float]] = {}
    for labels, value in samples.get("http_request_duration_seconds_bucket", []):
        endpoint = labels.get("endpoint")
        if endpoint not in QUERY_ENDPOINTS:
            continue
        le_raw = labels.get("le")
        if le_raw is None:
            continue
        le = math.inf if le_raw in ("+Inf", "Inf") else float(le_raw)
        key = json.dumps({k: v for k, v in labels.items() if k not in ("le",)}, sort_keys=True)
        grouped.setdefault(key, {})[le] = value

    estimates: list[float] = []
    total_samples = 0.0
    for buckets in grouped.values():
        total = buckets.get(math.inf)
        if total is None:
            total = max((v for le, v in buckets.items() if not math.isinf(le)), default=0.0)
        total_samples += total
        estimate = histogram_quantile(buckets, 0.95)
        if estimate is not None:
            estimates.append(estimate * 1000)

    if total_samples < MIN_P95_SAMPLES or not estimates:
        return {
            **base,
            **_na(
                "M-02",
                "查询 P95",
                TARGET_M02,
                f"查询类样本 {int(total_samples)} 条 < {MIN_P95_SAMPLES} 条门槛，或 histogram 桶未导出",
                "部署侧连续抓取 ≥1 天查询流量，且累计 ≥20 条查询类请求",
                "insufficient_samples",
            ),
            "samples": int(total_samples),
            "method": "histogram_quantile(0.95) bucket interpolation",
        }
    return {
        **base,
        "value": round(max(estimates), 3),
        "unit": "ms",
        "samples": int(total_samples),
        "method": "histogram_quantile(0.95) bucket interpolation（桶内线性插值，近似值）",
        "status": "measured",
        "scope": "production_traffic",
        "note": "取查询类端点分组估计的最大值；与本地原始样本精确分位不是同一口径，不可混用",
    }


def measure_m03(
    samples: dict[str, list[tuple[dict[str, str], float]]], probe_log: Path, window_days: int
) -> dict[str, Any]:
    """M-03 月度可用率：外部分钟级健康探针日志（探针失败或 5xx 记不可用分钟）。"""
    base = {
        "metric": "M-03",
        "name": "可用率",
        "target": TARGET_M03,
        "method": "外部健康探针分钟级判活：(总分钟 - 不可用分钟) / 总分钟",
    }
    if probe_log.exists():
        cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
        minutes: dict[str, bool] = {}
        for line in probe_log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                ts = datetime.fromisoformat(str(row["timestamp"]))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                if ts < cutoff:
                    continue
                key = ts.strftime("%Y-%m-%dT%H:%M")
                minutes[key] = minutes.get(key, True) and bool(row.get("ok"))
            except (ValueError, KeyError, TypeError):
                continue
        if len(minutes) >= window_days * 24 * 60:
            ok = sum(1 for v in minutes.values() if v)
            return {
                **base,
                "value": round(ok / len(minutes) * 100, 4),
                "unit": "%",
                "minutes": len(minutes),
                "status": "measured",
                "scope": f"external_probe_last_{window_days}d",
            }
        if minutes:
            return {
                **base,
                **_na(
                    "M-03",
                    "可用率",
                    TARGET_M03,
                    f"探针仅覆盖 {len(minutes)} 分钟，未满 {window_days * 24 * 60} 分钟的月度窗口",
                    "部署侧分钟级探针持续运行 ≥1 个自然月",
                    "insufficient_window",
                ),
                "minutes": len(minutes),
            }

    # 无探针日志时给出 5xx 比例作为可观测代理，但明确不等同月度可用率
    total = _filter_counter_sum(samples, "http_requests_total", lambda lb: True)
    errors = _filter_counter_sum(
        samples, "http_requests_total", lambda lb: str(lb.get("status_code", "")).startswith("5")
    )
    return {
        **base,
        **_na(
            "M-03",
            "可用率",
            TARGET_M03,
            "无外部分钟级健康探针日志；5xx 比例只是进程内代理，不等于按分钟判活的月度可用率",
            "部署常驻实例 + 外部健康探针按分钟写 health-probe-log.jsonl，持续 ≥1 个自然月",
            "no_probe_log",
        ),
        "proxy": {
            "http_requests_total": int(total),
            "http_5xx_total": int(errors),
            "note": "代理读数，不参与达标判定",
        },
    }


def _load_history(path: Path, window_days: int) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            ts = datetime.fromisoformat(str(row["timestamp"]))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if ts >= cutoff:
                rows.append(row)
        except (ValueError, KeyError, TypeError):
            continue
    return rows


def _window_delta(history: list[dict[str, Any]], window_days: int) -> dict[str, Any] | None:
    """从 ≥2 个抓取点算 Counter 增量（进程重启会导致末值小于首值，按整段重算处理）。"""
    if len(history) < 2:
        return None
    first, last = history[0], history[-1]
    f, l = first.get("counters", {}), last.get("counters", {})
    s0, s1 = f.get("m01_success", 0.0), l.get("m01_success", 0.0)
    e0, e1 = f.get("m01_failure", 0.0), l.get("m01_failure", 0.0)
    success_delta = s1 - s0 if s1 >= s0 else s1
    failure_delta = e1 - e0 if e1 >= e0 else e1
    return {
        "m01_success_delta": success_delta,
        "m01_failure_delta": failure_delta,
        "window": f"last_{window_days}d ({len(history)} scrape points)",
    }


def _counters(samples: dict[str, list[tuple[dict[str, str], float]]]) -> dict[str, float]:
    return {
        "m01_success": _filter_counter_sum(
            samples,
            "quant_backtest_run_total",
            lambda lb: lb.get("origin") == "user" and lb.get("result") == "success",
        ),
        "m01_failure": _filter_counter_sum(
            samples,
            "quant_backtest_run_total",
            lambda lb: lb.get("origin") == "user" and lb.get("result") == "failure",
        ),
    }


def self_test_payload() -> str:
    """用独立 registry 构造合成 exposition 文本，验证解析与计算链路。"""
    from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

    reg = CollectorRegistry()
    runs = Counter("quant_backtest_run_total", "synthetic", ["origin", "result"], registry=reg)
    runs.labels(origin="user", result="success").inc(19)
    runs.labels(origin="user", result="failure").inc(1)
    reqs = Counter("http_requests_total", "synthetic", ["method", "endpoint", "status_code"], registry=reg)
    reqs.labels(method="POST", endpoint="/api/performance/compare", status_code="200").inc(40)
    reqs.labels(method="GET", endpoint="/api/performance/summary", status_code="500").inc(1)
    hist = Histogram(
        "http_request_duration_seconds",
        "synthetic",
        ["method", "endpoint"],
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
        registry=reg,
    )
    for _ in range(25):
        hist.labels(method="POST", endpoint="/api/performance/compare").observe(0.02)
    for _ in range(5):
        hist.labels(method="GET", endpoint="/api/performance/summary").observe(0.3)
    return generate_latest(reg).decode("utf-8")


def fetch_text(source: str | None, self_test: bool) -> tuple[str, str]:
    if self_test:
        return self_test_payload(), "self_test_synthetic"
    if not source:
        return "", "no_source"
    request = urllib.request.Request(source, headers={"Accept": "text/plain"})
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 - 目标由运维显式指定
        return response.read().decode("utf-8"), f"http GET {source}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None, help="生产 /metrics URL；不给则输出通道就绪但无数据源")
    ap.add_argument("--self-test", action="store_true", help="合成样本验证解析与计算，不产生真实读数")
    ap.add_argument("--append", action="store_true", help="把本次抓取追加到历史 JSONL")
    ap.add_argument("--window-days", type=int, default=30)
    ap.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    ap.add_argument("--probe-log", type=Path, default=DEFAULT_PROBE_LOG)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    try:
        text, source_desc = fetch_text(args.source, args.self_test)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        text, source_desc = "", f"fetch_failed: {type(exc).__name__}"

    samples = parse_prometheus(text) if text else {}
    history = [] if args.self_test else _load_history(args.history, args.window_days)
    delta = _window_delta(history, args.window_days)

    metrics = [
        measure_m01(samples, None if args.self_test else delta),
        measure_m02(samples),
        measure_m03(samples, args.probe_log, args.window_days),
    ]
    scope = (
        "self_test_synthetic（合成样本，仅验证解析器与计算，不是真实读数）" if args.self_test else "production_scrape"
    )
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "spec": "docs/project/quant-metrics-baseline.md",
        "collector": "backend/scripts/collect_quant_metrics.py",
        "source": source_desc,
        "scope": scope,
        "scrape_points_in_window": len(history),
        "discipline": "无样本 / 窗口不足 / 无探针日志一律 N/A；不填 0 / 100%；不把本地值伪装成生产值",
        "metrics": metrics,
    }

    if args.append and not args.self_test and text:
        args.history.parent.mkdir(parents=True, exist_ok=True)
        with args.history.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {"timestamp": report["generated_at"], "counters": _counters(samples)},
                    ensure_ascii=False,
                )
                + "\n"
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 量化模块生产指标采集看板（机器生成）",
        "",
        f"- 生成时间：{report['generated_at']}",
        f"- 数据源：`{source_desc}`",
        f"- scope：{scope}",
        f"- 窗口内抓取点：{len(history)}",
        "",
        "| 指标 | 目标 | 读数 | 状态 | scope |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in metrics:
        value = item.get("value")
        shown = "N/A" if value is None else f"{value} {item.get('unit', '')}".strip()
        lines.append(
            f"| {item['metric']} {item['name']} | {item.get('target', '-')} | {shown} | "
            f"{item['status']} | {item.get('scope', '-')} |"
        )
    lines += ["", "## 未达标 / 未解锁原因", ""]
    for item in metrics:
        if item.get("reason") or item.get("unlock_condition"):
            lines.append(f"- **{item['metric']}**：{item.get('reason', '')} 解锁：{item.get('unlock_condition', '-')}")
    lines += ["", "> 全部数值来自 /metrics 文本解析与窗口增量；无样本项输出 N/A，不手写指标。", ""]
    DEFAULT_SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_name(args.out.stem + "-snapshot.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"COLLECTOR_WRITTEN {args.out}")
    print(f"SOURCE {source_desc}")
    for item in metrics:
        print(f"  {item['metric']} value={item.get('value')} status={item['status']} scope={item.get('scope')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
