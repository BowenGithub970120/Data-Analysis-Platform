from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product
from multiprocessing import Manager
from typing import Any

from backend.src.apps.backtrader_engine.optimization_constraints import build_default_constraints, filter_combinations
from backend.src.apps.backtrader_engine.optimization_metrics import (
    extract_objective,
    normalize_summary_metrics,
    should_reverse_sort,
    sort_key,
)

logger = logging.getLogger(__name__)


def build_param_combinations(param_grid: dict[str, list[Any]]) -> list[dict[str, Any]]:
    keys = [key for key, values in param_grid.items() if isinstance(values, list) and len(values) > 0]
    if not keys:
        return []
    values_product = product(*(param_grid[key] for key in keys))
    return [dict(zip(keys, combo, strict=False)) for combo in values_product]


def _execute_combo(
    base_request: Any,
    params: dict[str, Any],
    execute_fn: Callable[[Any], dict[str, Any]],
    objective: str,
) -> dict[str, Any]:
    request_payload = base_request.model_copy(deep=True)
    merged_params = dict(request_payload.params or {})
    merged_params.update(params)
    request_payload.params = merged_params
    result = execute_fn(request_payload)
    summary = result.get("summary") or {}
    metrics = normalize_summary_metrics(summary)
    objective_value = extract_objective(metrics, objective)
    return {
        "params": params,
        "objective": objective_value,
        "summary": summary,
        "metrics": metrics,
        "result": result,
    }


def _run_combo_with_progress(
    base_request: Any,
    params: dict[str, Any],
    execute_fn: Callable[[Any], dict[str, Any]],
    objective: str,
    progress_queue: Any = None,
) -> dict[str, Any]:
    try:
        outcome = _execute_combo(base_request, params, execute_fn, objective)
        if progress_queue is not None:
            progress_queue.put({"kind": "success"})
        return outcome
    except Exception as exc:
        if progress_queue is not None:
            progress_queue.put({"kind": "failure", "error": str(exc), "params": params})
        raise


def run_optimization(
    body: Any,
    execute_fn: Callable[[Any], dict[str, Any]],
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    raw_combinations = build_param_combinations(body.param_grid)
    if not raw_combinations:
        raise ValueError("参数网格为空，无法执行优化")

    provided_constraints = list(getattr(body, "constraints", []) or [])
    constraints = provided_constraints + build_default_constraints(body.param_grid)
    filtered_combinations, filtered_out = filter_combinations(raw_combinations, constraints)
    if not filtered_combinations:
        raise ValueError("约束过滤后无可执行参数组合")

    execution = getattr(body, "execution", None)
    mode = getattr(execution, "mode", "auto") if execution else "auto"
    max_workers = getattr(execution, "max_workers", None) if execution else None
    max_workers = max(1, int(max_workers or 1))
    use_parallel = mode == "process_pool" or (mode == "auto" and len(filtered_combinations) >= 24 and max_workers > 1)

    runs: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    tested_count = 0

    def emit_progress() -> None:
        if progress_callback is not None:
            progress_callback(
                {
                    "tested": tested_count,
                    "total": len(filtered_combinations),
                    "failed": len(failures),
                }
            )

    emit_progress()

    if use_parallel:
        # Fallback note: execute_fn may not be picklable across all runtimes, so guarded fallback is retained.
        try:
            with Manager() as manager:
                progress_queue = manager.Queue()
                with ProcessPoolExecutor(max_workers=max_workers) as executor:
                    future_map = {
                        executor.submit(
                            _run_combo_with_progress,
                            body.base_request,
                            params,
                            execute_fn,
                            body.objective,
                            progress_queue,
                        ): params
                        for params in filtered_combinations
                    }
                    for future in as_completed(future_map):
                        params = future_map[future]
                        progress_event = progress_queue.get() if progress_queue is not None else None
                        if progress_event:
                            tested_count += 1
                            if progress_event.get("kind") == "failure":
                                failures.append(
                                    {
                                        "params": progress_event.get("params") or params,
                                        "error": str(progress_event.get("error") or "未知错误"),
                                    }
                                )
                                emit_progress()
                                continue
                        try:
                            runs.append(future.result())
                        except Exception as exc:
                            if not progress_event or progress_event.get("kind") != "failure":
                                tested_count += 1
                                failures.append({"params": params, "error": str(exc)})
                        emit_progress()
        except Exception as _exc:
            logger.exception("Suppressed error in optimization_runner")
            use_parallel = False
            runs = []
            failures = []
            tested_count = 0
            emit_progress()

    if not use_parallel:
        for params in filtered_combinations:
            try:
                runs.append(_execute_combo(body.base_request, params, execute_fn, body.objective))
            except Exception as exc:
                failures.append({"params": params, "error": str(exc)})
            finally:
                tested_count += 1
                emit_progress()

    runs.sort(key=lambda item: sort_key(item, body.objective), reverse=should_reverse_sort(body.objective))
    top_runs = runs[: body.top_k]
    return {
        "objective": body.objective,
        "tested": tested_count,
        "raw_combinations": len(raw_combinations),
        "filtered_combinations": len(filtered_combinations),
        "filtered_out": filtered_out,
        "failed": len(failures),
        "failures": failures[: min(20, len(failures))],
        "top_k": body.top_k,
        "best_params": top_runs[0]["params"] if top_runs else None,
        "best_objective": top_runs[0]["objective"] if top_runs else None,
        "items": top_runs,
        "execution": {
            "mode": "process_pool" if use_parallel else "serial",
            "max_workers": max_workers,
            "constraints": constraints,
        },
    }
