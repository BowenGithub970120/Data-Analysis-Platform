"""
market_sktime/recommend.py - 概览与推荐服务
===========================================
提供系统概览、场景推荐、模型评分等功能。
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd

from backend.src.apps.market_data.infrastructure.market_sktime.registry import (
    LATEST_PREPROCESS,
    MODEL_REGISTRY,
    PREDICTION_REGISTRY,
)
from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

logger = logging.getLogger(__name__)


class SktimeRecommendService:
    """概览与推荐服务"""

    def __init__(self, utils_service) -> None:
        self._utils = utils_service

    def get_overview(self) -> dict[str, Any]:
        """获取系统概览"""
        catalog = []
        for item in sktime_registry.list_models():
            catalog.append(
                {
                    "key": item.key,
                    "label": item.label,
                    "description": item.description,
                    "category": item.category,
                    "supports_auto_tune": item.supports_auto_tune,
                    "supports_exogenous": item.supports_exogenous,
                    "recommended_for": item.recommended_for,
                    "quick_start_params": item.quick_start_params,
                    "scenario_tags": getattr(item.model_cls, "scenario_tags", []),
                    "preferred_sample_range": getattr(item.model_cls, "preferred_sample_range", {}),
                }
            )
        latest_train = next(reversed(MODEL_REGISTRY.values()), None) if MODEL_REGISTRY else None
        latest_prediction = next(reversed(PREDICTION_REGISTRY.values()), None) if PREDICTION_REGISTRY else None
        categories: dict[str, int] = {}
        for item in catalog:
            category = str(item.get("category") or "general")
            categories[category] = categories.get(category, 0) + 1
        top_models = [{"key": item["key"], "label": item["label"]} for item in catalog[: min(len(catalog), 5)]]
        return {
            "total_models": len(catalog),
            "categories": [
                {"key": key, "label": key, "count": count}
                for key, count in sorted(categories.items(), key=lambda pair: pair[0])
            ],
            "top_models": top_models,
            "models": catalog,
            "latest_preprocess": LATEST_PREPROCESS,
            "latest_train": None
            if latest_train is None
            else {
                "model_id": latest_train.model_id,
                "model_name": latest_train.model_name,
                "metrics": latest_train.metrics,
                "finance_metrics": latest_train.finance_metrics,
                "train_summary": {"artifact_path": latest_train.artifact_path},
            },
            "latest_prediction": None if latest_prediction is None else latest_prediction["row"],
        }

    def recommend_models_by_scenario(
        self,
        *,
        timestamps: list[str],
        values: list[float],
        frequency: str,
        seasonality_detected: bool | None = None,
        exogenous: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """根据场景推荐模型"""
        sample_size = len(values)
        inferred_seasonality = (
            self._detect_seasonality(values, frequency) if seasonality_detected is None else bool(seasonality_detected)
        )
        frequency_key = str(frequency or "M").upper()
        intermittent_detected = self._detect_intermittent_demand(values)
        exogenous_detected = self._has_usable_exogenous(exogenous)
        scenario_tags = self._build_scenario_tags(
            sample_size=sample_size,
            frequency=frequency_key,
            seasonality_detected=inferred_seasonality,
            intermittent_detected=intermittent_detected,
            exogenous_detected=exogenous_detected,
        )
        ranked = []
        for item in sktime_registry.list_models():
            model_tags = set(getattr(item.model_cls, "scenario_tags", []))
            score = self._score_model_for_scenario(
                model_tags,
                getattr(item.model_cls, "preferred_sample_range", {}),
                scenario_tags,
                sample_size,
                exogenous_supported=bool(item.supports_exogenous),
            )
            reasons = self._build_recommendation_reasons(
                model_tags,
                scenario_tags,
                sample_size,
                inferred_seasonality,
                intermittent_detected=intermittent_detected,
                exogenous_detected=exogenous_detected,
                exogenous_supported=bool(item.supports_exogenous),
            )
            ranked.append(
                {
                    "model_key": item.key,
                    "model_label": item.label,
                    "score": score,
                    "reasons": reasons,
                }
            )
        ranked.sort(key=lambda row: (-row["score"], row["model_label"]))
        recommended = ranked[:3]
        return {
            "sample_size": sample_size,
            "frequency": frequency_key,
            "seasonality_detected": inferred_seasonality,
            "intermittent_detected": intermittent_detected,
            "exogenous_detected": exogenous_detected,
            "scenario_tags": sorted(scenario_tags),
            "recommended_model_keys": [item["model_key"] for item in recommended],
            "recommended_models": recommended,
        }

    def _detect_seasonality(self, values: list[float], frequency: str) -> bool:
        """检测季节性"""
        if len(values) < 8:
            return False
        freq = str(frequency or "M").upper()
        season_lag = 12 if freq.startswith("M") else 4 if freq.startswith("Q") else 7 if freq.startswith("D") else 1
        if season_lag <= 1 or len(values) <= season_lag:
            return False
        series = pd.Series(values)
        corr = series.autocorr(lag=season_lag)
        return bool(corr is not None and not math.isnan(corr) and abs(corr) >= 0.35)

    def _detect_intermittent_demand(self, values: list[float]) -> bool:
        """检测间歇性需求"""
        if len(values) < 8:
            return False
        numeric = pd.Series([float(value) for value in values])
        zero_ratio = float((numeric.abs() <= 1e-9).mean())
        non_zero_points = numeric[numeric.abs() > 1e-9]
        if zero_ratio >= 0.3:
            return True
        if non_zero_points.empty:
            return False
        return bool(non_zero_points.shape[0] <= max(3, len(values) * 0.55))

    def _has_usable_exogenous(self, exogenous: list[dict[str, Any]] | None) -> bool:
        """检查是否有可用的外生变量"""
        if not exogenous:
            return False
        for row in exogenous:
            if not isinstance(row, dict):
                continue
            for key, value in row.items():
                if key == "timestamp":
                    continue
                if isinstance(value, int | float) and math.isfinite(float(value)):
                    return True
        return False

    def _build_scenario_tags(
        self,
        sample_size: int,
        frequency: str,
        seasonality_detected: bool,
        intermittent_detected: bool = False,
        exogenous_detected: bool = False,
    ) -> set[str]:
        """构建场景标签"""
        tags: set[str] = set()
        if sample_size <= 18:
            tags.add("short_series")
        elif sample_size >= 60:
            tags.add("long_series")
        else:
            tags.add("mid_series")
        if frequency.startswith("D"):
            tags.add("daily")
        elif frequency.startswith("W"):
            tags.add("weekly")
        elif frequency.startswith("Q"):
            tags.add("quarterly")
        else:
            tags.add("monthly")
        tags.add("seasonal" if seasonality_detected else "non_seasonal")
        if intermittent_detected:
            tags.add("intermittent")
        if exogenous_detected:
            tags.add("exogenous")
        return tags

    def _score_model_for_scenario(
        self,
        model_tags: set[str],
        preferred_sample_range: dict[str, int],
        scenario_tags: set[str],
        sample_size: int,
        exogenous_supported: bool = False,
    ) -> int:
        """为模型评分"""
        score = len(model_tags.intersection(scenario_tags)) * 3
        min_sample = preferred_sample_range.get("min")
        max_sample = preferred_sample_range.get("max")
        if isinstance(min_sample, int) and sample_size >= min_sample:
            score += 2
        if isinstance(max_sample, int) and sample_size <= max_sample:
            score += 2
        if "seasonal" in scenario_tags and "seasonal" in model_tags:
            score += 3
        if "non_seasonal" in scenario_tags and "baseline" in model_tags:
            score += 1
        if "intermittent" in scenario_tags and "intermittent" in model_tags:
            score += 8
        if "intermittent" in scenario_tags and "baseline" in model_tags:
            score += 2
        if "exogenous" in scenario_tags and exogenous_supported:
            score += 6
        elif "exogenous" in scenario_tags and not exogenous_supported:
            score -= 2
        return score

    def _build_recommendation_reasons(
        self,
        model_tags: set[str],
        scenario_tags: set[str],
        sample_size: int,
        seasonality_detected: bool,
        intermittent_detected: bool = False,
        exogenous_detected: bool = False,
        exogenous_supported: bool = False,
    ) -> list[str]:
        """构建推荐原因"""
        reasons: list[str] = []
        if intermittent_detected and "intermittent" in model_tags:
            reasons.append("适合间歇性需求与零值较多序列")
        if exogenous_detected and exogenous_supported:
            reasons.append("支持外生变量，可利用促销/天气/政策等特征")
        if "short_series" in scenario_tags and "short_series" in model_tags:
            reasons.append("适合较短样本序列")
        if "long_series" in scenario_tags and "long_series" in model_tags:
            reasons.append("适合较长时间窗口")
        if seasonality_detected and "seasonal" in model_tags:
            reasons.append("适合当前季节性结构")
        if not seasonality_detected and "baseline" in model_tags:
            reasons.append("适合作为非季节基线")
        if "monthly" in scenario_tags and "monthly" in model_tags:
            reasons.append("匹配当前频率")
        if not reasons:
            reasons.append(f"适合当前 {sample_size} 条样本的建模起点")
        return reasons[:3]
