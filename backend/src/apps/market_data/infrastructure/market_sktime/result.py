"""
market_sktime/result.py - 结果管理服务
=========================================
提供预测结果获取、版本管理、偏差审查等功能。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime.registry import (
    TASK_REGISTRY,
    store,
)

logger = logging.getLogger(__name__)


class SktimeResultService:
    """结果管理服务"""

    def __init__(self, forecast_service, task_service) -> None:
        self._forecast = forecast_service
        self._task = task_service

    def get_result(self, result_id: str) -> dict[str, Any]:
        """获取分析结果"""
        task = TASK_REGISTRY.get(result_id)
        if task and task.get("result"):
            result_payload = dict(task["result"])
            result_payload.setdefault("task_id", result_id)
            return result_payload
        prediction = store.PREDICTION_REGISTRY.get(result_id)
        if prediction:
            row = dict(prediction["row"])
            row.setdefault("prediction_id", result_id)
            return row
        raise ValueError("结果不存在")

    def build_chart_payload(self, prediction_id: str) -> dict[str, Any]:
        """构建图表载荷"""
        prediction = store.PREDICTION_REGISTRY.get(prediction_id)
        if not prediction:
            raise ValueError("预测结果不存在，请先完成预测")
        row = prediction["row"]
        return {
            "prediction_id": prediction_id,
            "chart": {
                "legend": ["历史值", "预测值", "置信下界", "置信上界"],
                "history": prediction["history"],
                "forecast": row["prediction_points"],
                "interval": row["confidence_interval"],
                "hqchart": {
                    "symbol": row["series_name"],
                    "period": "month",
                    "overlay": row["prediction_points"],
                },
            },
        }

    def build_version_payloads(
        self,
        *,
        task_id: str,
        dataset_name: str,
        train_result: dict[str, Any],
        prediction_result: dict[str, Any],
        scenarios: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """构建版本载荷"""
        points = prediction_result.get("prediction_points") or []
        intervals = prediction_result.get("confidence_interval") or []
        first_point = points[0] if points else {}
        first_interval = intervals[0] if intervals else {}
        created_at = datetime.utcnow().isoformat()
        version_payload = {
            "version_id": task_id,
            "version_label": f"{dataset_name}-v1",
            "target_month": str(first_point.get("timestamp") or ""),
            "created_at": created_at,
            "data_cutoff_date": str(train_result.get("train_summary", {}).get("end") or ""),
            "model_summary": {
                "model_name": str(train_result.get("model_label") or train_result.get("model_name") or ""),
                "horizon": int(prediction_result.get("horizon") or 0),
                "parameter_digest": ", ".join(sorted((train_result.get("normalized_params") or {}).keys())[:6])
                or "default",
            },
            "forecast_snapshot": {
                "point_forecast": float(first_point.get("value") or 0.0),
                "lower_bound": float(first_interval.get("lower") or 0.0) if first_interval else None,
                "upper_bound": float(first_interval.get("upper") or 0.0) if first_interval else None,
            },
            "scenario_snapshot": [
                {
                    "scenario_id": str(item.get("scenario_id") or ""),
                    "point_forecast": float((item.get("result") or {}).get("point_forecast") or 0.0),
                }
                for item in scenarios
            ],
            "adopted": True,
            "note": "系统自动生成的分析版本快照。",
        }
        store.add_version(task_id, version_payload)
        return store.get_versions(task_id)

    def list_versions(self, result_id: str) -> list[dict[str, Any]]:
        """列出版本"""
        return store.get_versions(result_id)

    def update_version(
        self,
        result_id: str,
        version_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """更新版本"""
        versions = store.get_versions(result_id)
        target = next((item for item in versions if item.get("version_id") == version_id), None)
        if not target:
            raise ValueError("版本不存在")
        updates: dict[str, Any] = {}
        if "version_label" in payload and payload.get("version_label"):
            updates["version_label"] = str(payload["version_label"])
            target["version_label"] = str(payload["version_label"])
        if "adopted" in payload and payload.get("adopted") is not None:
            adopted = bool(payload["adopted"])
            for item in versions:
                item["adopted"] = False
                store.update_version(result_id, item["version_id"], {"adopted": False})
            target["adopted"] = adopted
            updates["adopted"] = adopted
        if "note" in payload:
            updates["note"] = payload.get("note")
            target["note"] = payload.get("note")
        updates["updated_at"] = datetime.utcnow().isoformat()
        target["updated_at"] = updates["updated_at"]
        store.update_version(result_id, version_id, updates)
        return target

    def build_bias_reviews(
        self, *, task_id: str, prediction_result: dict[str, Any], train_result: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """构建偏差审查"""
        points = prediction_result.get("prediction_points") or []
        if not points:
            return []
        first_point = points[0]
        predicted_value = float(first_point.get("value") or 0.0)
        review_id = f"{task_id}-baseline-review"
        bias_payload = {
            "review_id": review_id,
            "target_month": str(first_point.get("timestamp") or ""),
            "version_id": task_id,
            "model_name": str(train_result.get("model_label") or train_result.get("model_name") or ""),
            "predicted_value": predicted_value,
            "actual_value": predicted_value,
            "error_value": 0.0,
            "abs_error_value": 0.0,
            "ape": 0.0,
            "direction": "flat",
            "root_causes": ["待实际值回填后补充偏差归因"],
            "notes": "当前为预测生成时的占位复盘记录，用于后续挂接实际值。",
            "improvement_actions": ["实际值到达后更新误差与归因"],
            "reviewed_at": None,
        }
        store.put_bias_review(review_id, bias_payload)
        return [bias_payload]

    def list_bias_reviews(self, result_id: str) -> list[dict[str, Any]]:
        """列出偏差审查"""
        versions = store.get_versions(result_id)
        version_ids = {str(item.get("version_id")) for item in versions}
        if not version_ids:
            return []
        return store.list_bias_reviews_by_version_ids(version_ids)

    def update_bias_review(
        self,
        review_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """更新偏差审查"""
        review = store.get_bias_review(review_id)
        if not review:
            raise ValueError("复盘记录不存在")
        actual_value = payload.get("actual_value")
        updates: dict[str, Any] = {}
        if actual_value is not None:
            predicted_value = float(review.get("predicted_value") or 0.0)
            actual_value_num = float(actual_value)
            error_value = predicted_value - actual_value_num
            abs_error_value = abs(error_value)
            ape = abs_error_value / abs(actual_value_num) * 100 if actual_value_num else None
            direction = "flat" if abs_error_value <= 1e-9 else "over" if error_value > 0 else "under"
            review.update(
                {
                    "actual_value": actual_value_num,
                    "error_value": error_value,
                    "abs_error_value": abs_error_value,
                    "ape": ape,
                    "direction": direction,
                }
            )
            updates.update(
                {
                    "actual_value": actual_value_num,
                    "error_value": error_value,
                    "abs_error_value": abs_error_value,
                    "ape": ape,
                    "direction": direction,
                }
            )
        if "root_causes" in payload:
            review["root_causes"] = payload.get("root_causes") or []
            updates["root_causes"] = payload.get("root_causes") or []
        if "notes" in payload:
            review["notes"] = payload.get("notes")
            updates["notes"] = payload.get("notes")
        if "improvement_actions" in payload:
            review["improvement_actions"] = payload.get("improvement_actions") or []
            updates["improvement_actions"] = payload.get("improvement_actions") or []
        review["reviewed_at"] = datetime.utcnow().isoformat()
        updates["reviewed_at"] = review["reviewed_at"]
        store.update_bias_review(review_id, updates)
        return review
