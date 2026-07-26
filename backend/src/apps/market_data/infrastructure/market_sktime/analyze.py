"""
market_sktime_analyze.py - 分析任务服务
========================================
提供分析任务提交、预处理、任务状态管理等功能。
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime.registry import TASK_EXECUTOR, TASK_REGISTRY

logger = logging.getLogger(__name__)


class SktimeAnalyzeService:
    """分析任务服务"""

    def __init__(self, forecast_service=None, audit_service=None, utils_service=None) -> None:
        self._forecast_service = forecast_service
        self._audit_service = audit_service
        self._utils = utils_service

    def _set_forecast_service(self, service) -> None:
        self._forecast_service = service

    def _set_audit_service(self, service) -> None:
        self._audit_service = service

    def submit_analyze_task(
        self,
        *,
        dataset_name: str,
        series_name: str,
        timestamps: list[str],
        values: list[float],
        model_key: str,
        frequency: str,
        forecast_horizon: int,
        params: dict[str, Any] | None,
        exogenous: list[dict[str, Any]] | None,
        backtest_config: dict[str, Any] | None,
        benchmark_model_keys: list[str] | None,
        model_keys: list[str] | None,
        seasonality_detected: bool | None,
        request_context: dict[str, Any],
    ) -> dict[str, Any]:
        """提交分析任务（异步执行）"""
        task_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        task_payload = {
            "task_id": task_id,
            "status": "pending",
            "task_type": "analyze",
            "progress": 0,
            "created_at": now,
            "updated_at": now,
            "user_id": request_context["user_id"],
            "tenant_id": request_context.get("tenant_id"),
            "result": None,
            "error": None,
        }
        TASK_REGISTRY[task_id] = task_payload

        self._audit_service.audit(
            action="task_submit",
            status="accepted",
            target_type="analyze",
            target_id=task_id,
            params_summary={
                "dataset_name": dataset_name,
                "series_name": series_name,
                "model_key": model_key,
                "forecast_horizon": forecast_horizon,
                "has_exogenous": bool(exogenous),
            },
            request_context=request_context,
        ) if self._audit_service else None

        def runner() -> None:
            self._set_task_state(task_id, status="running", progress=12)
            try:
                result = self.analyze(
                    dataset_name=dataset_name,
                    series_name=series_name,
                    timestamps=timestamps,
                    values=values,
                    model_key=model_key,
                    frequency=frequency,
                    forecast_horizon=forecast_horizon,
                    params=params,
                    exogenous=exogenous,
                    backtest_config=backtest_config,
                    benchmark_model_keys=benchmark_model_keys,
                    model_keys=model_keys,
                    seasonality_detected=seasonality_detected,
                    request_context=request_context,
                    external_task_id=task_id,
                )
                self._set_task_state(task_id, status="success", progress=100, result=result)
            except Exception as exc:
                self._set_task_state(
                    task_id,
                    status="failed",
                    progress=100,
                    error={"code": "SKTIME_ANALYZE_FAILED", "message": str(exc), "detail": None},
                )
                if self._audit_service:
                    self._audit_service.audit(
                        action="analyze",
                        status="failed",
                        target_type="task",
                        target_id=task_id,
                        params_summary={"model_key": model_key, "dataset_name": dataset_name},
                        result_summary={"error": str(exc)},
                        request_context=request_context,
                    )

        TASK_EXECUTOR.submit(runner)
        return {"task_id": task_id, "status": "pending", "ws_channel": f"market-sktime:{task_id}"}

    def _set_task_state(
        self,
        task_id: str,
        status: str,
        progress: int,
        result: Any = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        """更新任务状态"""
        if task_id in TASK_REGISTRY:
            TASK_REGISTRY[task_id].update(
                {
                    "status": status,
                    "progress": progress,
                    "updated_at": datetime.utcnow().isoformat(),
                    "result": result,
                    "error": error,
                }
            )

    def preprocess_series(
        self,
        dataset_name: str,
        series_name: str,
        timestamps: list[str],
        values: list[float],
        frequency: str,
        fill_method: str,
        difference_order: int,
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """预处理时间序列"""
        if not self._utils:
            raise RuntimeError("SktimeAnalyzeService: utils_service 未注入，无法执行预处理")
        series = self._utils.build_series(timestamps, values, frequency)
        cleaned = self._utils.fill_missing(series, fill_method)
        differenced = cleaned.copy()
        for _ in range(difference_order):
            differenced = differenced.diff().dropna()

        adf_stat, adf_pvalue = self._utils.run_adf(cleaned if difference_order == 0 else differenced)
        preprocess_id = str(uuid.uuid4())
        stats = {
            "sample_size": int(cleaned.shape[0]),
            "start": str(cleaned.index[0]),
            "end": str(cleaned.index[-1]),
            "mean": float(cleaned.mean()),
            "std": float(cleaned.std(ddof=0)),
            "min": float(cleaned.min()),
            "max": float(cleaned.max()),
            "adf_statistic": adf_stat,
            "adf_pvalue": adf_pvalue,
            "is_stationary": bool(adf_pvalue is not None and adf_pvalue < 0.05),
        }
        recommendations = self._utils.build_recommendations(stats, difference_order)
        row = {
            "id": preprocess_id,
            "dataset_name": dataset_name,
            "series_name": series_name,
            "frequency": frequency,
            "fill_method": fill_method,
            "difference_order": difference_order,
            "user_id": request_context["user_id"] if request_context else None,
            "tenant_id": request_context.get("tenant_id") if request_context else None,
            "source_points": [
                {"timestamp": ts, "value": float(value)} for ts, value in zip(timestamps, values, strict=False)
            ],
            "cleaned_points": self._utils.series_to_points(cleaned),
            "differenced_points": self._utils.series_to_points(differenced),
            "adf_statistic": adf_stat,
            "adf_pvalue": adf_pvalue,
            "is_stationary": stats["is_stationary"],
            "stats": stats,
            "recommendations": recommendations,
        }
        return {
            "preprocess_id": preprocess_id,
            "stats": stats,
            "cleaned_series": row["cleaned_points"],
            "differenced_series": row["differenced_points"],
            "recommendations": recommendations,
            "supabase_row": row,
        }

    def analyze(
        self,
        dataset_name: str,
        series_name: str,
        timestamps: list[str],
        values: list[float],
        model_key: str,
        frequency: str,
        forecast_horizon: int,
        params: dict[str, Any] | None = None,
        exogenous: list[dict[str, Any]] | None = None,
        backtest_config: dict[str, Any] | None = None,
        benchmark_model_keys: list[str] | None = None,
        model_keys: list[str] | None = None,
        seasonality_detected: bool | None = None,
        request_context: dict[str, Any] | None = None,
        external_task_id: str | None = None,
    ) -> dict[str, Any]:
        """执行完整分析"""
        task_id = external_task_id or str(uuid.uuid4())
        if task_id not in TASK_REGISTRY:
            now = datetime.utcnow().isoformat()
            TASK_REGISTRY[task_id] = {
                "task_id": task_id,
                "status": "running",
                "task_type": "analyze",
                "progress": 5,
                "created_at": now,
                "updated_at": now,
                "user_id": request_context["user_id"] if request_context else None,
                "tenant_id": request_context.get("tenant_id") if request_context else None,
                "result": None,
                "error": None,
            }

        # 预处理
        preprocess = self.preprocess_series(
            dataset_name, series_name, timestamps, values, frequency, "interpolate", 0, request_context
        )

        # 推荐模型
        scenario_guidance = self._recommend_service.recommend_models_by_scenario(
            timestamps=timestamps,
            values=values,
            frequency=frequency,
            seasonality_detected=seasonality_detected,
            exogenous=exogenous,
        )

        self._set_task_state(task_id, status="running", progress=30)

        # 确定要运行的模型
        requested_model_key = model_key
        try:
            from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

            sktime_registry.get(requested_model_key)
        except (KeyError, ImportError):
            try:
                from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

                fallback_model = sktime_registry.list_models()[0] if sktime_registry.list_models() else None
                if fallback_model is None:
                    raise ValueError("当前运行环境未加载任何可用 sktime 模型，请先检查 Python 依赖环境")
                logger.warning("Requested sktime model unavailable, fallback to %s", fallback_model.key)
                requested_model_key = fallback_model.key
            except Exception as e:
                raise ValueError("当前运行环境未加载任何可用 sktime 模型，请先检查 Python 依赖环境") from e

        # 多模型分析
        selected_model_keys = self._normalize_model_selection(
            primary_model_key=requested_model_key,
            model_keys=model_keys,
            benchmark_model_keys=benchmark_model_keys,
            recommended_keys=scenario_guidance["recommended_model_keys"],
        )

        multi_model_results = self._run_multi_model_analysis(
            dataset_name=dataset_name,
            series_name=series_name,
            timestamps=timestamps,
            values=values,
            frequency=frequency,
            forecast_horizon=forecast_horizon,
            selected_model_keys=selected_model_keys,
            primary_model_key=requested_model_key,
            primary_params=params,
            exogenous=exogenous,
            request_context=request_context,
        )

        self._set_task_state(task_id, status="running", progress=76)

        primary_result = next(
            (item for item in multi_model_results if item["model_key"] == requested_model_key), multi_model_results[0]
        )
        train_result = primary_result["train"]
        prediction_result = primary_result["prediction"]

        # 构建结果
        visual_result = self._result_service.build_chart_payload(prediction_result["prediction_id"])
        leaderboard = self._build_leaderboard(multi_model_results)
        diagnostics = self._diagnostics_service.build_diagnostics_summary(train_result, timestamps, values)
        seasonal_decomposition = self._diagnostics_service.build_seasonal_decomposition_summary(
            timestamps, values, frequency
        )
        backtest = self._backtest_service.build_backtest_summary(
            timestamps=timestamps,
            values=values,
            frequency=frequency,
            forecast_horizon=forecast_horizon,
            multi_model_results=multi_model_results,
            backtest_config=backtest_config,
            request_context=request_context,
        )

        recommended_row = self._backtest_service.resolve_recommended_row(leaderboard, backtest)
        recommendation_reason = self._backtest_service.build_recommendation_reason(recommended_row, backtest)

        forecast_interval = self._forecast_service.build_forecast_interval_payload(prediction_result)
        scenarios = self._forecast_service.build_default_scenarios(prediction_result)
        versions = self._result_service.build_version_payloads(
            task_id=task_id,
            dataset_name=dataset_name,
            train_result=train_result,
            prediction_result=prediction_result,
            scenarios=scenarios,
        )
        bias_reviews = self._result_service.build_bias_reviews(
            task_id=task_id,
            prediction_result=prediction_result,
            train_result=train_result,
        )

        result_id = prediction_result["prediction_id"]
        result = {
            "task_id": task_id,
            "dataset_name": dataset_name,
            "series_name": series_name,
            "result_id": result_id,
            "preprocess": preprocess,
            "train": train_result,
            "prediction": prediction_result,
            "visual": visual_result,
            "forecast_interval": forecast_interval,
            "scenarios": scenarios,
            "versions": versions,
            "bias_reviews": bias_reviews,
            "seasonal_decomposition": seasonal_decomposition,
            "leaderboard": leaderboard,
            "multi_model_results": multi_model_results,
            "scenario_guidance": scenario_guidance,
            "diagnostics": diagnostics,
            "backtest": backtest,
            "recommended_model_key": recommended_row.get("model_key") if recommended_row else None,
            "recommended_model_label": recommended_row.get("model_label") if recommended_row else None,
            "recommendation_reason": recommendation_reason,
            "decision_cards": {},  # 将由 Facade 补充
        }

        task = TASK_REGISTRY.get(task_id)
        if task is not None:
            task.update(
                {
                    "result": result,
                    "updated_at": datetime.utcnow().isoformat(),
                }
            )

        return result

    def _run_multi_model_analysis(
        self,
        *,
        dataset_name: str,
        series_name: str,
        timestamps: list[str],
        values: list[float],
        frequency: str,
        forecast_horizon: int,
        selected_model_keys: list[str],
        primary_model_key: str,
        primary_params: dict[str, Any] | None,
        exogenous: list[dict[str, Any]] | None,
        request_context: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        """运行多模型分析"""
        from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

        rows: list[dict[str, Any]] = []
        for model_key in selected_model_keys:
            try:
                model_entry = sktime_registry.get(model_key)
            except KeyError:
                logger.warning("Skip unavailable sktime model during analysis: %s", model_key)
                continue

            hyperparams = primary_params if model_key == primary_model_key else model_entry.quick_start_params
            try:
                train_result = self._forecast_service.train_model(
                    dataset_name=dataset_name,
                    series_name=series_name,
                    timestamps=timestamps,
                    values=values,
                    model_name=model_key,
                    frequency=frequency,
                    forecast_horizon=forecast_horizon,
                    hyperparams=hyperparams,
                    exogenous=exogenous if model_entry.supports_exogenous else None,
                    request_context=request_context,
                )
                prediction_result = self._forecast_service.predict(
                    train_result["model_id"],
                    forecast_horizon,
                    future_exogenous=exogenous if model_entry.supports_exogenous else None,
                    request_context=request_context,
                )
                rows.append(
                    {
                        "model_key": model_key,
                        "model_label": train_result["model_label"],
                        "is_primary": model_key == primary_model_key,
                        "train": train_result,
                        "prediction": prediction_result,
                        "metrics": train_result["metrics"],
                    }
                )
            except (ModuleNotFoundError, ImportError) as e:
                logger.warning("Skip model %s due to missing dependency: %s", model_key, str(e))
                continue
            except Exception as e:
                # UnpicklingError 是安全校验失败，不应静默跳过，应上抛
                import pickle

                if isinstance(e, pickle.UnpicklingError):
                    raise
                logger.warning("Skip model %s due to runtime error: %s", model_key, str(e))
                continue

        if not rows:
            raise ValueError("当前运行环境未加载任何可用 sktime 模型，请先检查 Python 依赖环境")
        return rows

    def _normalize_model_selection(
        self,
        *,
        primary_model_key: str,
        model_keys: list[str] | None,
        benchmark_model_keys: list[str] | None,
        recommended_keys: list[str],
    ) -> list[str]:
        """标准化模型选择"""
        ordered: list[str] = []
        for key in [primary_model_key, *(model_keys or []), *(benchmark_model_keys or []), *recommended_keys]:
            if key and key not in ordered:
                ordered.append(key)
        return ordered[:6]

    def _build_leaderboard(self, multi_model_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """构建排行榜"""
        return sorted(
            [
                {
                    "rank": index + 1,
                    "model_key": item["model_key"],
                    "model_label": item["model_label"],
                    "is_primary": item["is_primary"],
                    "metrics": item["metrics"],
                    "prediction_id": item["prediction"]["prediction_id"],
                    "model_id": item["train"]["model_id"],
                }
                for index, item in enumerate(
                    sorted(multi_model_results, key=lambda row: float(row["metrics"].get("mape") or float("inf")))
                )
            ],
            key=lambda row: row["rank"],
        )
