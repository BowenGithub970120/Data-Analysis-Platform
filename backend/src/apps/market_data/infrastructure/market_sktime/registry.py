"""
market_sktime 状态注册表
========================
全局状态存储 + SQLite 持久化层。

策略：写穿透（write-through）— 每次写操作同时更新内存缓存和 SQLite。
读取优先从内存缓存，缓存未命中回源 SQLite。
TASK_REGISTRY 和 LATEST_PREPROCESS 仍为内存态（临时性数据）。
"""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 与 forecast.py 保持一致：模型产物目录位于 market_data 模块内
# （parents[2] = market_data/，而非 apps/；parents[3] 会错误地指向 apps/database/）
ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "database" / "data" / "market_sktime_models"
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class ModelRecord:
    """模型训练记录"""

    model_id: str
    dataset_name: str
    series_name: str
    model_name: str
    model_label: str
    frequency: str
    forecast_horizon: int
    timestamps: list[str]
    values: list[float]
    best_params: dict[str, Any]
    metrics: dict[str, float | str | None]
    finance_metrics: dict[str, float | None]
    fitted_at: str
    artifact_path: str
    params: dict[str, Any]


# ── 临时态（不持久化） ─────────────────────────────────────────────────────────
TASK_REGISTRY: dict[str, dict[str, Any]] = {}
LATEST_PREPROCESS: dict[str, Any] | None = None
TASK_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="market-sktime")


# ── 持久化存储层 ──────────────────────────────────────────────────────────────
class SktimeStore:
    """SQLite 持久化存储 + L1 内存缓存"""

    def __init__(self) -> None:
        # L1 内存缓存
        self._model_cache: dict[str, ModelRecord] = {}
        self._prediction_cache: dict[str, dict[str, Any]] = {}
        self._template_cache: dict[str, dict[str, Any]] = {}
        self._impulse_cache: dict[str, dict[str, Any]] = {}
        self._bias_cache: dict[str, dict[str, Any]] = {}
        self._version_cache: dict[str, list[dict[str, Any]]] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        """首次访问时从 SQLite 加载全部数据到缓存"""
        if self._loaded:
            return
        self._loaded = True
        try:
            self._load_all_from_db()
        except Exception as exc:
            logger.warning("SktimeStore: 从 SQLite 加载缓存失败，将使用空缓存: %s", exc)

    def _load_all_from_db(self) -> None:
        """从 SQLite 加载所有记录到内存缓存"""
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import (
            SktimeBiasReview,
            SktimeImpulseScenario,
            SktimePredictionRecord,
            SktimeTemplate,
            SktimeVersion,
        )
        from backend.src.db.models.market_sktime import (
            SktimeModelRecord as ModelORM,
        )

        with get_sync_session() as session:
            # 模型记录
            for row in session.query(ModelORM).all():
                self._model_cache[row.model_id] = ModelRecord(
                    model_id=row.model_id,
                    dataset_name=row.dataset_name,
                    series_name=row.series_name,
                    model_name=row.model_name,
                    model_label=row.model_label or "",
                    frequency=row.frequency or "M",
                    forecast_horizon=row.forecast_horizon or 6,
                    timestamps=json.loads(row.timestamps_json or "[]"),
                    values=json.loads(row.values_json or "[]"),
                    best_params=json.loads(row.best_params_json or "{}"),
                    metrics=json.loads(row.metrics_json or "{}"),
                    finance_metrics=json.loads(row.finance_metrics_json or "{}"),
                    fitted_at=row.fitted_at,
                    artifact_path=row.artifact_path or "",
                    params=json.loads(row.params_json or "{}"),
                )

            # 预测记录
            for row in session.query(SktimePredictionRecord).all():
                self._prediction_cache[row.prediction_id] = {
                    "row": {
                        "id": row.prediction_id,
                        "model_id": row.model_id,
                        "dataset_name": row.dataset_name or "",
                        "series_name": row.series_name or "",
                        "horizon": row.horizon or 6,
                        "prediction_points": json.loads(row.prediction_points_json or "[]"),
                        "confidence_interval": json.loads(row.confidence_interval_json or "[]"),
                        "summary": json.loads(row.summary_json or "{}"),
                        "created_at": row.created_at,
                    },
                    "history": json.loads(row.history_json or "[]"),
                }

            # 版本
            for row in session.query(SktimeVersion).all():
                entry = {
                    "version_id": row.version_id,
                    "version_label": row.version_label or "",
                    "target_month": row.target_month or "",
                    "data_cutoff_date": row.data_cutoff_date or "",
                    "model_summary": json.loads(row.model_summary_json or "{}"),
                    "forecast_snapshot": json.loads(row.forecast_snapshot_json or "{}"),
                    "scenario_snapshot": json.loads(row.scenario_snapshot_json or "[]"),
                    "adopted": bool(row.adopted),
                    "note": row.note or "",
                    "created_at": row.created_at,
                    "updated_at": row.updated_at,
                }
                self._version_cache.setdefault(row.result_id, []).append(entry)

            # 偏差审查
            for row in session.query(SktimeBiasReview).all():
                self._bias_cache[row.review_id] = {
                    "review_id": row.review_id,
                    "version_id": row.version_id or "",
                    "target_month": row.target_month or "",
                    "model_name": row.model_name or "",
                    "predicted_value": row.predicted_value or 0.0,
                    "actual_value": row.actual_value,
                    "error_value": row.error_value,
                    "abs_error_value": row.abs_error_value,
                    "ape": row.ape,
                    "direction": row.direction or "flat",
                    "root_causes": json.loads(row.root_causes_json or "[]"),
                    "notes": row.notes or "",
                    "improvement_actions": json.loads(row.improvement_actions_json or "[]"),
                    "reviewed_at": row.reviewed_at,
                }

            # 模板
            for row in session.query(SktimeTemplate).all():
                self._template_cache[row.id] = {
                    "id": row.id,
                    "name": row.name,
                    "model_key": row.model_key,
                    "params": json.loads(row.params_json or "{}"),
                    "visibility": row.visibility or "private",
                    "user_id": row.user_id,
                    "tenant_id": row.tenant_id,
                    "created_at": row.created_at,
                }

            # 脉冲场景
            for row in session.query(SktimeImpulseScenario).all():
                self._impulse_cache[row.id] = {
                    "id": row.id,
                    "name": row.name,
                    "model_key": row.model_key,
                    "visibility": row.visibility or "private",
                    "params": json.loads(row.params_json or "{}"),
                    "user_id": row.user_id,
                    "tenant_id": row.tenant_id,
                    "created_at": row.created_at,
                }

        logger.info(
            "SktimeStore: 从 SQLite 加载完成 — models=%d, predictions=%d, versions=%d, "
            "bias=%d, templates=%d, impulse=%d",
            len(self._model_cache),
            len(self._prediction_cache),
            sum(len(v) for v in self._version_cache.values()),
            len(self._bias_cache),
            len(self._template_cache),
            len(self._impulse_cache),
        )

    # ── 模型记录 ───────────────────────────────────────────────────────────────

    def get_model(self, model_id: str) -> ModelRecord | None:
        self._ensure_loaded()
        return self._model_cache.get(model_id)

    def put_model(self, record: ModelRecord) -> None:
        self._ensure_loaded()
        self._model_cache[record.model_id] = record
        self._persist_model(record)

    def _persist_model(self, record: ModelRecord) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeModelRecord as ModelORM

        with get_sync_session() as session:
            existing = session.query(ModelORM).filter_by(model_id=record.model_id).first()
            if existing:
                return  # 已存在，幂等
            row = ModelORM(
                model_id=record.model_id,
                dataset_name=record.dataset_name,
                series_name=record.series_name,
                model_name=record.model_name,
                model_label=record.model_label,
                frequency=record.frequency,
                forecast_horizon=record.forecast_horizon,
                timestamps_json=json.dumps(record.timestamps),
                values_json=json.dumps(record.values),
                best_params_json=json.dumps(record.best_params, default=str),
                metrics_json=json.dumps(record.metrics, default=str),
                finance_metrics_json=json.dumps(record.finance_metrics, default=str),
                params_json=json.dumps(record.params, default=str),
                artifact_path=record.artifact_path,
                fitted_at=record.fitted_at,
            )
            session.add(row)

    # ── 预测记录 ───────────────────────────────────────────────────────────────

    def get_prediction(self, prediction_id: str) -> dict[str, Any] | None:
        self._ensure_loaded()
        return self._prediction_cache.get(prediction_id)

    def put_prediction(self, prediction_id: str, data: dict[str, Any]) -> None:
        self._ensure_loaded()
        self._prediction_cache[prediction_id] = data
        self._persist_prediction(prediction_id, data)

    def _persist_prediction(self, prediction_id: str, data: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimePredictionRecord

        row_data = data.get("row", {})
        with get_sync_session() as session:
            existing = session.query(SktimePredictionRecord).filter_by(prediction_id=prediction_id).first()
            if existing:
                return
            row = SktimePredictionRecord(
                prediction_id=prediction_id,
                model_id=row_data.get("model_id", ""),
                dataset_name=row_data.get("dataset_name", ""),
                series_name=row_data.get("series_name", ""),
                horizon=row_data.get("horizon", 6),
                prediction_points_json=json.dumps(row_data.get("prediction_points", [])),
                confidence_interval_json=json.dumps(row_data.get("confidence_interval", [])),
                summary_json=json.dumps(row_data.get("summary", {})),
                history_json=json.dumps(data.get("history", [])),
                created_at=row_data.get("created_at", ""),
            )
            session.add(row)

    # ── 版本 ───────────────────────────────────────────────────────────────────

    def get_versions(self, result_id: str) -> list[dict[str, Any]]:
        self._ensure_loaded()
        return list(self._version_cache.get(result_id, []))

    def add_version(self, result_id: str, version: dict[str, Any]) -> None:
        self._ensure_loaded()
        self._version_cache.setdefault(result_id, []).append(version)
        self._persist_version(result_id, version)

    def update_version(self, result_id: str, version_id: str, updates: dict[str, Any]) -> None:
        self._ensure_loaded()
        versions = self._version_cache.get(result_id, [])
        target = next((item for item in versions if item.get("version_id") == version_id), None)
        if target:
            target.update(updates)
            self._persist_version_update(result_id, version_id, updates)

    def _persist_version(self, result_id: str, version: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeVersion

        with get_sync_session() as session:
            existing = (
                session.query(SktimeVersion)
                .filter_by(result_id=result_id, version_id=version.get("version_id"))
                .first()
            )
            if existing:
                return
            row = SktimeVersion(
                result_id=result_id,
                version_id=version.get("version_id", ""),
                version_label=version.get("version_label", ""),
                target_month=version.get("target_month", ""),
                data_cutoff_date=version.get("data_cutoff_date", ""),
                model_summary_json=json.dumps(version.get("model_summary", {}), default=str),
                forecast_snapshot_json=json.dumps(version.get("forecast_snapshot", {}), default=str),
                scenario_snapshot_json=json.dumps(version.get("scenario_snapshot", []), default=str),
                adopted=1 if version.get("adopted") else 0,
                note=version.get("note", ""),
                created_at=version.get("created_at", ""),
            )
            session.add(row)

    def _persist_version_update(self, result_id: str, version_id: str, updates: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeVersion

        with get_sync_session() as session:
            row = session.query(SktimeVersion).filter_by(result_id=result_id, version_id=version_id).first()
            if not row:
                return
            if "adopted" in updates:
                row.adopted = 1 if updates["adopted"] else 0
            if "version_label" in updates:
                row.version_label = updates["version_label"]
            if "note" in updates:
                row.note = updates["note"]
            if "updated_at" in updates:
                row.updated_at = updates["updated_at"]

    # ── 偏差审查 ───────────────────────────────────────────────────────────────

    def get_bias_review(self, review_id: str) -> dict[str, Any] | None:
        self._ensure_loaded()
        return self._bias_cache.get(review_id)

    def list_bias_reviews_by_version_ids(self, version_ids: set[str]) -> list[dict[str, Any]]:
        self._ensure_loaded()
        return [item for item in self._bias_cache.values() if str(item.get("version_id")) in version_ids]

    def put_bias_review(self, review_id: str, data: dict[str, Any]) -> None:
        self._ensure_loaded()
        self._bias_cache[review_id] = data
        self._persist_bias_review(review_id, data)

    def update_bias_review(self, review_id: str, updates: dict[str, Any]) -> None:
        self._ensure_loaded()
        review = self._bias_cache.get(review_id)
        if review:
            review.update(updates)
            self._persist_bias_review_update(review_id, updates)

    def _persist_bias_review(self, review_id: str, data: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeBiasReview

        with get_sync_session() as session:
            existing = session.query(SktimeBiasReview).filter_by(review_id=review_id).first()
            if existing:
                return
            row = SktimeBiasReview(
                review_id=review_id,
                version_id=data.get("version_id", ""),
                target_month=data.get("target_month", ""),
                model_name=data.get("model_name", ""),
                predicted_value=data.get("predicted_value", 0.0),
                actual_value=data.get("actual_value"),
                error_value=data.get("error_value"),
                abs_error_value=data.get("abs_error_value"),
                ape=data.get("ape"),
                direction=data.get("direction", "flat"),
                root_causes_json=json.dumps(data.get("root_causes", [])),
                notes=data.get("notes", ""),
                improvement_actions_json=json.dumps(data.get("improvement_actions", [])),
                reviewed_at=data.get("reviewed_at"),
            )
            session.add(row)

    def _persist_bias_review_update(self, review_id: str, updates: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeBiasReview

        with get_sync_session() as session:
            row = session.query(SktimeBiasReview).filter_by(review_id=review_id).first()
            if not row:
                return
            for field in [
                "actual_value",
                "error_value",
                "abs_error_value",
                "ape",
                "direction",
                "reviewed_at",
            ]:
                if field in updates:
                    setattr(row, field, updates[field])
            if "root_causes" in updates:
                row.root_causes_json = json.dumps(updates["root_causes"])
            if "notes" in updates:
                row.notes = updates["notes"]
            if "improvement_actions" in updates:
                row.improvement_actions_json = json.dumps(updates["improvement_actions"])

    # ── 模板 ───────────────────────────────────────────────────────────────────

    def list_templates(self) -> list[dict[str, Any]]:
        self._ensure_loaded()
        return list(self._template_cache.values())

    def put_template(self, template_id: str, data: dict[str, Any]) -> None:
        self._ensure_loaded()
        self._template_cache[template_id] = data
        self._persist_template(template_id, data)

    def _persist_template(self, template_id: str, data: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeTemplate

        with get_sync_session() as session:
            existing = session.query(SktimeTemplate).filter_by(id=template_id).first()
            if existing:
                return
            row = SktimeTemplate(
                id=template_id,
                name=data.get("name", ""),
                model_key=data.get("model_key", ""),
                params_json=json.dumps(data.get("params", {}), default=str),
                visibility=data.get("visibility", "private"),
                user_id=data.get("user_id"),
                tenant_id=data.get("tenant_id"),
                created_at=data.get("created_at", ""),
            )
            session.add(row)

    # ── 脉冲场景 ───────────────────────────────────────────────────────────────

    def list_impulse_scenarios(self) -> list[dict[str, Any]]:
        self._ensure_loaded()
        return list(self._impulse_cache.values())

    def put_impulse_scenario(self, scenario_id: str, data: dict[str, Any]) -> None:
        self._ensure_loaded()
        self._impulse_cache[scenario_id] = data
        self._persist_impulse_scenario(scenario_id, data)

    def _persist_impulse_scenario(self, scenario_id: str, data: dict[str, Any]) -> None:
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.market_sktime import SktimeImpulseScenario

        with get_sync_session() as session:
            existing = session.query(SktimeImpulseScenario).filter_by(id=scenario_id).first()
            if existing:
                return
            row = SktimeImpulseScenario(
                id=scenario_id,
                name=data.get("name", ""),
                model_key=data.get("model_key", ""),
                visibility=data.get("visibility", "private"),
                params_json=json.dumps(data.get("params", {}), default=str),
                user_id=data.get("user_id"),
                tenant_id=data.get("tenant_id"),
                created_at=data.get("created_at", ""),
            )
            session.add(row)

    # ── 兼容旧代码的属性接口 ───────────────────────────────────────────────────

    @property
    def MODEL_REGISTRY(self) -> dict[str, ModelRecord]:
        self._ensure_loaded()
        return self._model_cache

    @property
    def PREDICTION_REGISTRY(self) -> dict[str, dict[str, Any]]:
        self._ensure_loaded()
        return self._prediction_cache

    @property
    def VERSION_REGISTRY(self) -> dict[str, list[dict[str, Any]]]:
        self._ensure_loaded()
        return self._version_cache

    @property
    def BIAS_REVIEW_REGISTRY(self) -> dict[str, dict[str, Any]]:
        self._ensure_loaded()
        return self._bias_cache

    @property
    def TEMPLATE_REGISTRY(self) -> dict[str, dict[str, Any]]:
        self._ensure_loaded()
        return self._template_cache

    @property
    def IMPULSE_SCENARIO_REGISTRY(self) -> dict[str, dict[str, Any]]:
        self._ensure_loaded()
        return self._impulse_cache


# ── 全局单例 ──────────────────────────────────────────────────────────────────
store = SktimeStore()

# 向后兼容：旧代码 `from registry import MODEL_REGISTRY` 仍然工作
# 但写入必须通过 store.put_*() 方法才能持久化
MODEL_REGISTRY = store.MODEL_REGISTRY
PREDICTION_REGISTRY = store.PREDICTION_REGISTRY
TEMPLATE_REGISTRY = store.TEMPLATE_REGISTRY
IMPULSE_SCENARIO_REGISTRY = store.IMPULSE_SCENARIO_REGISTRY
BIAS_REVIEW_REGISTRY = store.BIAS_REVIEW_REGISTRY
VERSION_REGISTRY = store.VERSION_REGISTRY
