"""
market_sktime/export.py - 导出服务
=========================================
提供CSV、Excel等多种格式的导出功能。
"""

from __future__ import annotations

import csv
import io
import logging
from typing import Any

import pandas as pd

from backend.src.apps.market_data.infrastructure.market_sktime.result import SktimeResultService

logger = logging.getLogger(__name__)


class SktimeExportService:
    """导出服务"""

    def __init__(self, result_service: SktimeResultService) -> None:
        self._result = result_service

    def export_result_artifact(self, result_id: str, artifact_key: str) -> dict[str, Any]:
        """导出结果工件"""
        result = self._result.get_result(result_id)
        normalized_key = str(artifact_key or "").strip().lower()
        dataset_name = self._slugify(result.get("dataset_name") or "dataset")
        series_name = self._slugify(result.get("series_name") or "series")
        prefix = f"{dataset_name}_{series_name}_{result_id[:8]}"

        if normalized_key == "package":
            return self._build_excel_export(f"{prefix}_analysis_package.xlsx", result)

        if normalized_key == "leaderboard":
            leaderboard = result.get("leaderboard") or []
            if not leaderboard:
                raise ValueError("当前结果暂无排行榜可导出")
            rows = [
                {
                    "rank": row.get("rank"),
                    "model_key": row.get("model_key"),
                    "model_label": row.get("model_label"),
                    "category": row.get("category"),
                    "mae": (row.get("metrics") or {}).get("mae"),
                    "rmse": (row.get("metrics") or {}).get("rmse"),
                    "mape": (row.get("metrics") or {}).get("mape"),
                    "notes": " / ".join(row.get("notes") or []),
                }
                for row in leaderboard
            ]
            return self._build_csv_export(f"{prefix}_leaderboard.csv", rows)

        if normalized_key == "predictions":
            prediction = result.get("prediction") or result
            prediction_points = prediction.get("prediction_points") or []
            if not prediction_points:
                raise ValueError("当前结果暂无预测点位可导出")
            interval_map = {
                str(item.get("timestamp")): item
                for item in prediction.get("confidence_interval") or []
                if item.get("timestamp")
            }
            rows = [
                {
                    "timestamp": point.get("timestamp"),
                    "forecast": point.get("value"),
                    "lower": (interval_map.get(str(point.get("timestamp"))) or {}).get("lower"),
                    "upper": (interval_map.get(str(point.get("timestamp"))) or {}).get("upper"),
                }
                for point in prediction_points
            ]
            return self._build_csv_export(f"{prefix}_predictions.csv", rows)

        if normalized_key == "diagnostics":
            diagnostics = result.get("diagnostics")
            if not diagnostics:
                raise ValueError("当前结果暂无诊断摘要可导出")
            sections = [
                (
                    "summary",
                    [
                        {"metric": "status", "value": diagnostics.get("status")},
                        {"metric": "summary", "value": diagnostics.get("summary")},
                        {"metric": "ljung_box_pvalue", "value": diagnostics.get("ljung_box_pvalue")},
                        {"metric": "residual_mean", "value": diagnostics.get("residual_mean")},
                        {"metric": "residual_std", "value": diagnostics.get("residual_std")},
                    ],
                ),
                ("warnings", [{"warning": item} for item in diagnostics.get("warnings") or []]),
                ("residual_points", diagnostics.get("residual_points") or []),
                ("acf", diagnostics.get("acf") or []),
                ("pacf", diagnostics.get("pacf") or []),
            ]
            return self._build_multisection_csv_export(f"{prefix}_diagnostics.csv", sections)

        if normalized_key == "decision":
            decision_cards = result.get("decision_cards")
            if not decision_cards:
                raise ValueError("当前结果暂无自动结论可导出")
            sections = [
                (
                    "decision_summary",
                    [
                        {"field": "headline", "value": decision_cards.get("headline")},
                        {"field": "recommended_model_label", "value": result.get("recommended_model_label")},
                        {"field": "recommendation_reason", "value": result.get("recommendation_reason")},
                    ],
                ),
                ("conclusion_points", [{"item": item} for item in decision_cards.get("conclusion_points") or []]),
                ("risks", [{"item": item} for item in decision_cards.get("risks") or []]),
                ("next_actions", [{"item": item} for item in decision_cards.get("next_actions") or []]),
            ]
            return self._build_multisection_csv_export(f"{prefix}_decision.csv", sections)

        raise ValueError("不支持的导出类型")

    def _build_csv_export(self, filename: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        """构建CSV导出"""
        buffer = io.StringIO()
        if rows:
            fieldnames: list[str] = []
            for row in rows:
                for key in row:
                    if key not in fieldnames:
                        fieldnames.append(key)
            writer = csv.DictWriter(buffer, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        content = buffer.getvalue()
        return {
            "filename": filename,
            "content": content.encode("utf-8-sig"),
            "content_type": "text/csv; charset=utf-8",
        }

    def _build_excel_export(self, filename: str, result: dict[str, Any]) -> dict[str, Any]:
        """构建Excel导出"""
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            # Summary sheet
            summary_rows = [
                {"field": "task_id", "value": result.get("task_id")},
                {"field": "dataset_name", "value": result.get("dataset_name")},
                {"field": "series_name", "value": result.get("series_name")},
                {"field": "recommended_model_label", "value": result.get("recommended_model_label")},
                {"field": "recommendation_reason", "value": result.get("recommendation_reason")},
            ]
            self._normalize_sheet_rows(summary_rows).to_excel(writer, sheet_name="summary", index=False)

            # Leaderboard sheet
            leaderboard_rows = [
                {
                    "rank": row.get("rank"),
                    "model_key": row.get("model_key"),
                    "model_label": row.get("model_label"),
                    "category": row.get("category"),
                    "mae": (row.get("metrics") or {}).get("mae"),
                    "rmse": (row.get("metrics") or {}).get("rmse"),
                    "mape": (row.get("metrics") or {}).get("mape"),
                    "notes": " / ".join(row.get("notes") or []),
                }
                for row in result.get("leaderboard") or []
            ]
            self._normalize_sheet_rows(leaderboard_rows).to_excel(writer, sheet_name="leaderboard", index=False)

            # Predictions sheet
            prediction = result.get("prediction") or {}
            prediction_points = prediction.get("prediction_points") or []
            interval_map = {
                str(item.get("timestamp")): item
                for item in prediction.get("confidence_interval") or []
                if item.get("timestamp")
            }
            prediction_rows = [
                {
                    "timestamp": point.get("timestamp"),
                    "forecast": point.get("value"),
                    "lower": (interval_map.get(str(point.get("timestamp"))) or {}).get("lower"),
                    "upper": (interval_map.get(str(point.get("timestamp"))) or {}).get("upper"),
                }
                for point in prediction_points
            ]
            self._normalize_sheet_rows(prediction_rows).to_excel(writer, sheet_name="predictions", index=False)

        return {
            "filename": filename,
            "content": output.getvalue(),
            "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }

    def _build_multisection_csv_export(
        self, filename: str, sections: list[tuple[str, list[dict[str, Any]]]]
    ) -> dict[str, Any]:
        """构建多section CSV导出"""
        buffer = io.StringIO()
        for index, (title, rows) in enumerate(sections):
            if index > 0:
                buffer.write("\n")
            buffer.write(f"# {title}\n")
            if not rows:
                buffer.write("empty\n")
                continue
            fieldnames: list[str] = []
            for row in rows:
                for key in row:
                    if key not in fieldnames:
                        fieldnames.append(key)
            writer = csv.DictWriter(buffer, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        return {
            "filename": filename,
            "content": buffer.getvalue().encode("utf-8-sig"),
            "content_type": "text/csv; charset=utf-8",
        }

    def _sanitize_sheet_name(self, title: str) -> str:
        """清理sheet名称"""
        invalid_chars = {"\\", "/", "?", "*", "[", "]", ":"}
        cleaned = "".join("_" if char in invalid_chars else char for char in str(title or "Sheet"))
        cleaned = cleaned.strip() or "Sheet"
        return cleaned[:31]

    def _normalize_sheet_rows(self, rows: list[dict[str, Any]]) -> pd.DataFrame:
        """标准化sheet行"""
        if not rows:
            return pd.DataFrame([{"empty": "empty"}])
        normalized_rows: list[dict[str, Any]] = []
        for row in rows:
            normalized: dict[str, Any] = {}
            for key, value in (row or {}).items():
                if isinstance(value, list | dict):
                    normalized[key] = str(value)
                else:
                    normalized[key] = value
            normalized_rows.append(normalized)
        return pd.DataFrame(normalized_rows)

    def _slugify(self, value: Any) -> str:
        """转换为安全文件名"""
        raw = str(value or "").strip().lower()
        cleaned = "".join(char if char.isalnum() else "_" for char in raw)
        while "__" in cleaned:
            cleaned = cleaned.replace("__", "_")
        return cleaned.strip("_") or "export"
