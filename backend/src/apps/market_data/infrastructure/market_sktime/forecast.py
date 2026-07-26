"""
market_sktime/forecast.py - 训练与预测服务
===========================================
提供模型训练、预测、预测区间构建等功能。
"""

from __future__ import annotations

import logging
import pickle
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.src.apps.backtest.infrastructure.finance_metrics import calculate_finance_metrics
from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

logger = logging.getLogger(__name__)

ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "database" / "data" / "market_sktime_models"
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)


class SktimeForecastService:
    """训练与预测服务"""

    def __init__(self, registry_service, utils_service) -> None:
        self._registry = registry_service
        self._utils = utils_service

    def train_model(
        self,
        dataset_name: str,
        series_name: str,
        timestamps: list[str],
        values: list[float],
        model_name: str,
        frequency: str,
        forecast_horizon: int,
        hyperparams: dict[str, Any] | None = None,
        exogenous: list[dict[str, Any]] | None = None,
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """训练模型"""
        from backend.src.apps.market_data.infrastructure.market_sktime.registry import ModelRecord, store
        from backend.src.apps.market_data.infrastructure.sktime_integration.parser import ParamSchemaParser

        series = self._utils.build_series(timestamps, values, frequency)
        fh = list(range(1, forecast_horizon + 1))
        schema = sktime_registry.get_schema(model_name)
        param_parser = ParamSchemaParser()
        normalized_params = param_parser.parse(schema, hyperparams)
        model = sktime_registry.build(model_name)
        exogenous_df = self._utils.build_exogenous(exogenous, series.index)
        artifacts = model.fit(series, fh, exogenous=exogenous_df, params=normalized_params)
        finance_metrics = calculate_finance_metrics(series, model.get_fitted_values(artifacts, series, exogenous_df))
        model_id = str(uuid.uuid4())
        artifact_path = str(ARTIFACT_DIR / f"{model_id}.pkl")
        self._save_artifacts(artifact_path, artifacts)
        record = ModelRecord(
            model_id=model_id,
            dataset_name=dataset_name,
            series_name=series_name,
            model_name=model_name,
            model_label=artifacts.label,
            frequency=frequency,
            forecast_horizon=forecast_horizon,
            timestamps=timestamps,
            values=[float(v) for v in values],
            best_params={**normalized_params, **artifacts.best_params},
            metrics=artifacts.metrics,
            finance_metrics=finance_metrics,
            fitted_at=datetime.utcnow().isoformat(),
            artifact_path=artifact_path,
            params={
                **normalized_params,
                "__exogenous_columns__": list(exogenous_df.columns) if exogenous_df is not None else [],
            },
        )
        store.put_model(record)
        return {
            "model_id": model_id,
            "model_name": model_name,
            "model_label": artifacts.label,
            "forecast_horizon": forecast_horizon,
            "metrics": record.metrics,
            "finance_metrics": finance_metrics,
            "best_params": record.best_params,
            "train_summary": {
                "sample_size": len(values),
                "start": timestamps[0],
                "end": timestamps[-1],
                "artifact_path": artifact_path,
            },
            "param_schema": schema,
            "normalized_params": normalized_params,
            "fitted_points": self._utils.series_to_points(model.get_fitted_values(artifacts, series, exogenous_df)),
        }

    def predict(
        self,
        model_id: str,
        horizon: int,
        future_exogenous: list[dict[str, Any]] | None = None,
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """预测"""
        from backend.src.apps.market_data.infrastructure.market_sktime.registry import MODEL_REGISTRY, store

        record = MODEL_REGISTRY.get(model_id)
        if not record:
            raise ValueError("模型不存在，请先完成训练")
        series = self._utils.build_series(record.timestamps, record.values, record.frequency)
        fh = list(range(1, horizon + 1))
        model = sktime_registry.build(record.model_name)
        artifacts = self._load_artifacts(record.artifact_path)
        exogenous_df = self._utils.build_future_exogenous(
            future_exogenous,
            horizon,
            record.frequency,
            prediction_index=None,
            expected_columns=[
                str(item) for item in record.params.get("__exogenous_columns__", []) if isinstance(record.params, dict)
            ]
            if isinstance(record.params, dict)
            else None,
        )
        prediction = model.predict(artifacts, fh, exogenous_df)
        interval = model.predict_interval(artifacts, fh, exogenous_df)
        prediction_id = str(uuid.uuid4())
        points = self._utils.series_to_points(prediction)
        interval_points = self._utils.interval_to_points(interval, prediction.index)
        summary = {
            "last_observation": float(series.iloc[-1]),
            "mean_forecast": float(prediction.mean()),
            "max_forecast": float(prediction.max()),
            "min_forecast": float(prediction.min()),
            "model_label": record.model_label,
        }
        row = {
            "id": prediction_id,
            "model_id": model_id,
            "dataset_name": record.dataset_name,
            "series_name": record.series_name,
            "horizon": horizon,
            "prediction_points": points,
            "confidence_interval": interval_points,
            "summary": summary,
            "created_at": datetime.utcnow().isoformat(),
        }
        store.put_prediction(
            prediction_id,
            {
                "row": row,
                "history": self._utils.series_to_points(series),
            },
        )
        return {
            "prediction_id": prediction_id,
            "model_id": model_id,
            "horizon": horizon,
            "prediction_points": points,
            "confidence_interval": interval_points,
            "summary": summary,
            "row": row,
        }

    def _save_artifacts(self, artifact_path: str, artifacts: Any) -> None:
        """保存模型工件"""
        with open(artifact_path, "wb") as file:
            pickle.dump(artifacts, file)

    def _load_artifacts(self, artifact_path: str) -> Any:
        """加载模型工件（安全校验）"""
        # 1. 路径白名单：只允许加载 ARTIFACT_DIR 下的文件
        resolved = Path(artifact_path).resolve()
        if not str(resolved).startswith(str(ARTIFACT_DIR.resolve())):
            raise ValueError(f"禁止加载 ARTIFACT_DIR 外的文件: {artifact_path}")
        if not resolved.exists():
            raise FileNotFoundError(f"模型工件文件不存在: {artifact_path}")

        _ALLOWED_PREFIXES = (
            # 科学计算 & 时序生态
            "sktime",
            "statsmodels",
            "pmdarima",
            "numpy",
            "pandas",
            "scipy",
            "sklearn",
            # 本项目模型工件
            "backend.src.apps.market_data.infrastructure.sktime_models",
            # 标准库（pickle 常用内置类型）
            "builtins",
            "types",
            "copyreg",
            "functools",
            "collections",
            "_abc",
            "joblib",  # sklearn/sktime 的并行化后端
            "dask",  # 并行计算
            "cloudpickle",  # sktime 内部序列化
        )

        class RestrictedUnpickler(pickle.Unpickler):
            def find_class(self, module: str, name: str) -> Any:
                if any(module.startswith(p) for p in _ALLOWED_PREFIXES):
                    return super().find_class(module, name)
                raise pickle.UnpicklingError(f"禁止反序列化类: {module}.{name}")

        with open(artifact_path, "rb") as f:
            return RestrictedUnpickler(f).load()

    def build_forecast_interval_payload(self, prediction_result: dict[str, Any]) -> dict[str, Any] | None:
        """构建预测区间载荷"""
        points = prediction_result.get("prediction_points") or []
        intervals = prediction_result.get("confidence_interval") or []
        if not points:
            return None
        first_point = points[0]
        interval_point = intervals[0] if intervals else None
        point_forecast = float(first_point.get("value") or 0.0)
        lower_bound = float(interval_point.get("lower") or point_forecast) if interval_point else point_forecast
        upper_bound = float(interval_point.get("upper") or point_forecast) if interval_point else point_forecast
        interval_width = max(0.0, upper_bound - lower_bound)
        uncertainty_level = (
            "low"
            if interval_width <= abs(point_forecast) * 0.05
            else "medium"
            if interval_width <= abs(point_forecast) * 0.15
            else "high"
        )
        return {
            "point_forecast": point_forecast,
            "lower_bound": lower_bound,
            "upper_bound": upper_bound,
            "confidence_level": 0.9,
            "interval_width": interval_width,
            "uncertainty_level": uncertainty_level,
            "explanation": "区间基于当前模型预测区间输出生成，用于表达未来结果的不确定性范围。",
        }

    def build_default_scenarios(self, prediction_result: dict[str, Any]) -> list[dict[str, Any]]:
        """构建默认场景"""
        points = prediction_result.get("prediction_points") or []
        baseline = float(points[0].get("value") or 0.0) if points else 0.0
        return [
            {
                "scenario_id": "baseline",
                "scenario_name": "基准情景",
                "scenario_type": "baseline",
                "parameter_changes": [],
                "result": {
                    "point_forecast": baseline,
                    "delta_vs_baseline": 0.0,
                },
                "summary": "基于当前训练结果的标准预测。",
            },
            {
                "scenario_id": "optimistic",
                "scenario_name": "乐观情景",
                "scenario_type": "optimistic",
                "parameter_changes": [{"field": "forecast", "change_type": "percent", "value": 0.03}],
                "result": {
                    "point_forecast": baseline * 1.03,
                    "delta_vs_baseline": baseline * 0.03,
                },
                "summary": "在基准预测上增加 3% 作为乐观偏移。",
            },
            {
                "scenario_id": "pessimistic",
                "scenario_name": "悲观情景",
                "scenario_type": "pessimistic",
                "parameter_changes": [{"field": "forecast", "change_type": "percent", "value": -0.03}],
                "result": {
                    "point_forecast": baseline * 0.97,
                    "delta_vs_baseline": baseline * -0.03,
                },
                "summary": "在基准预测上减少 3% 作为悲观偏移。",
            },
        ]
