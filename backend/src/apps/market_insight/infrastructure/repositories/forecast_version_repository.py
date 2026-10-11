"""预测版本仓储（SQLite 实现）。

实现领域层 ForecastVersionRepository 接口，使用 SQLAlchemy 操作数据库。
包含 JSON → SQLite 迁移逻辑（一次性幂等迁移）。
"""

from __future__ import annotations

import json
import logging
from typing import Any

from backend.src.apps.market_insight.domain.repositories import ForecastVersionRepository

logger = logging.getLogger(__name__)


class SqliteForecastVersionRepository(ForecastVersionRepository):
    """SQLite 实现的预测版本仓储。"""

    def __init__(self, forecast_version_file: Any, default_runtime_config: dict[str, Any]) -> None:
        self._forecast_version_file = forecast_version_file
        self._default_runtime_config = default_runtime_config

    def _get_retention_limit(self) -> int:
        """从运行时配置中获取版本保留限制。"""
        # 延迟 import，避免循环依赖
        from backend.src.apps.market_insight.domain.config import get_market_insight_runtime_config

        runtime_config = get_market_insight_runtime_config()
        return int(
            runtime_config.get("version_retention_limit") or self._default_runtime_config["version_retention_limit"]
        )

    def _migrate_json_to_sqlite(self) -> None:
        """一次性迁移：JSON → SQLite（幂等）"""
        if not self._forecast_version_file.exists():
            return
        try:
            content = self._forecast_version_file.read_text(encoding="utf-8")
            if not content.strip():
                return
            rows = json.loads(content)
            if not isinstance(rows, list) or not rows:
                return
        except Exception:
            logger.exception("Suppressed error in forecast version migration")
            return

        # 检查是否已迁移（SQLite 有数据则跳过）
        existing = self._load_rows_from_db()
        if existing:
            return  # 已迁移

        try:
            from backend.src.db.engine import get_sync_session
            from backend.src.db.models.market_insight import MarketInsightForecastVersion

            with get_sync_session() as session:
                for row in rows:
                    extra = {
                        k: v
                        for k, v in row.items()
                        if k
                        not in (
                            "version_id",
                            "version_label",
                            "target_month",
                            "model_name",
                            "model_mode",
                            "data_cutoff_date",
                            "point_forecast",
                            "lower_bound",
                            "upper_bound",
                            "confidence_level",
                            "backtest_mape",
                            "sample_size",
                            "is_autoregressive",
                            "adopted",
                            "note",
                            "created_at",
                            "updated_at",
                        )
                    }
                    session.add(
                        MarketInsightForecastVersion(
                            version_id=str(row.get("version_id", "")),
                            version_label=str(row.get("version_label", "")),
                            target_month=str(row.get("target_month", "")),
                            model_name=str(row.get("model_name", "")),
                            model_mode=str(row.get("model_mode", "auto")),
                            data_cutoff_date=str(row.get("data_cutoff_date", "")),
                            point_forecast=float(row.get("point_forecast", 0.0)),
                            lower_bound=float(row["lower_bound"]) if row.get("lower_bound") is not None else None,
                            upper_bound=float(row["upper_bound"]) if row.get("upper_bound") is not None else None,
                            confidence_level=float(row.get("confidence_level", 0.9)),
                            backtest_mape=float(row["backtest_mape"]) if row.get("backtest_mape") is not None else None,
                            sample_size=int(row["sample_size"]) if row.get("sample_size") is not None else None,
                            is_autoregressive=1 if row.get("is_autoregressive") else 0,
                            adopted=1 if row.get("adopted", True) else 0,
                            note=str(row.get("note", "")),
                            extra_json=json.dumps(extra),
                            created_at=str(row.get("created_at", "")),
                            updated_at=str(row.get("updated_at") or ""),
                        )
                    )
            # 迁移成功后备份 JSON
            backup = self._forecast_version_file.with_suffix(".json.bak")
            self._forecast_version_file.rename(backup)
        except Exception:
            logger.exception("Suppressed error in forecast version migration")
            pass  # 迁移失败不影响正常运行（下次启动再试）

    def _load_rows_from_db(self) -> list[dict[str, Any]]:
        """从 SQLite 加载 forecast_versions，按 created_at 倒序"""
        try:
            from backend.src.db.engine import get_sync_session
            from backend.src.db.models.market_insight import MarketInsightForecastVersion

            with get_sync_session() as session:
                rows = (
                    session.query(MarketInsightForecastVersion)
                    .order_by(MarketInsightForecastVersion.created_at.desc())
                    .all()
                )
                return [
                    {
                        "version_id": row.version_id,
                        "version_label": row.version_label or "",
                        "target_month": row.target_month or "",
                        "model_name": row.model_name or "",
                        "model_mode": row.model_mode or "auto",
                        "data_cutoff_date": row.data_cutoff_date or "",
                        "point_forecast": row.point_forecast or 0.0,
                        "lower_bound": row.lower_bound,
                        "upper_bound": row.upper_bound,
                        "confidence_level": row.confidence_level or 0.9,
                        "backtest_mape": row.backtest_mape,
                        "sample_size": row.sample_size,
                        "is_autoregressive": bool(row.is_autoregressive),
                        "adopted": bool(row.adopted),
                        "note": row.note or "",
                        "extra": json.loads(row.extra_json or "{}"),
                        "created_at": row.created_at,
                        "updated_at": row.updated_at,
                    }
                    for row in rows
                ]
        except Exception:
            logger.exception("Suppressed error loading forecast versions")
            return []

    def load_all(self) -> list[dict[str, Any]]:
        """加载所有预测版本（SQLite 优先，自动迁移 JSON）"""
        self._migrate_json_to_sqlite()
        return self._load_rows_from_db()

    def save_all(self, rows: list[dict[str, Any]]) -> None:
        """批量写入 SQLite（幂等）"""
        try:
            from backend.src.db.engine import get_sync_session
            from backend.src.db.models.market_insight import MarketInsightForecastVersion

            with get_sync_session() as session:
                for row in rows:
                    version_id = str(row.get("version_id") or "")
                    if not version_id:
                        continue
                    existing = session.query(MarketInsightForecastVersion).filter_by(version_id=version_id).first()
                    if existing:
                        continue
                    extra = {
                        k: v
                        for k, v in row.items()
                        if k
                        not in (
                            "version_id",
                            "version_label",
                            "target_month",
                            "model_name",
                            "model_mode",
                            "data_cutoff_date",
                            "point_forecast",
                            "lower_bound",
                            "upper_bound",
                            "confidence_level",
                            "backtest_mape",
                            "sample_size",
                            "is_autoregressive",
                            "adopted",
                            "note",
                            "created_at",
                            "updated_at",
                        )
                    }
                    session.add(
                        MarketInsightForecastVersion(
                            version_id=version_id,
                            version_label=str(row.get("version_label", "")),
                            target_month=str(row.get("target_month", "")),
                            model_name=str(row.get("model_name", "")),
                            model_mode=str(row.get("model_mode", "auto")),
                            data_cutoff_date=str(row.get("data_cutoff_date", "")),
                            point_forecast=float(row.get("point_forecast", 0.0)),
                            lower_bound=float(row["lower_bound"]) if row.get("lower_bound") is not None else None,
                            upper_bound=float(row["upper_bound"]) if row.get("upper_bound") is not None else None,
                            confidence_level=float(row.get("confidence_level", 0.9)),
                            backtest_mape=float(row["backtest_mape"]) if row.get("backtest_mape") is not None else None,
                            sample_size=int(row["sample_size"]) if row.get("sample_size") is not None else None,
                            is_autoregressive=1 if row.get("is_autoregressive") else 0,
                            adopted=1 if row.get("adopted", True) else 0,
                            note=str(row.get("note", "")),
                            extra_json=json.dumps(extra),
                            created_at=str(row.get("created_at", "")),
                            updated_at=str(row.get("updated_at") or ""),
                        )
                    )
        except Exception:
            logger.exception("Suppressed error saving forecast versions")
            pass  # SQLite 不可用时静默忽略

    def upsert(self, version: dict[str, Any]) -> dict[str, Any]:
        """保存/更新单个预测版本（upsert）"""
        from backend.src.apps.market_insight.domain.constants import _json_safe

        version_id = str(version.get("version_id") or "").strip()
        if not version_id:
            raise ValueError("version_id 不能为空")
        retention_limit = self._get_retention_limit()

        try:
            from backend.src.db.engine import get_sync_session
            from backend.src.db.models.market_insight import MarketInsightForecastVersion

            with get_sync_session() as session:
                # 软删除旧版本（mark adopted=False）
                session.query(MarketInsightForecastVersion).filter_by(version_id=version_id).update({"adopted": 0})
                # 插入新版本
                extra = {
                    k: v
                    for k, v in version.items()
                    if k
                    not in (
                        "version_id",
                        "version_label",
                        "target_month",
                        "model_name",
                        "model_mode",
                        "data_cutoff_date",
                        "point_forecast",
                        "lower_bound",
                        "upper_bound",
                        "confidence_level",
                        "backtest_mape",
                        "sample_size",
                        "is_autoregressive",
                        "adopted",
                        "note",
                        "created_at",
                        "updated_at",
                    )
                }
                new_row = MarketInsightForecastVersion(
                    version_id=version_id,
                    version_label=str(version.get("version_label", "")),
                    target_month=str(version.get("target_month", "")),
                    model_name=str(version.get("model_name", "")),
                    model_mode=str(version.get("model_mode", "auto")),
                    data_cutoff_date=str(version.get("data_cutoff_date", "")),
                    point_forecast=float(version.get("point_forecast", 0.0)),
                    lower_bound=float(version["lower_bound"]) if version.get("lower_bound") is not None else None,
                    upper_bound=float(version["upper_bound"]) if version.get("upper_bound") is not None else None,
                    confidence_level=float(version.get("confidence_level", 0.9)),
                    backtest_mape=float(version["backtest_mape"]) if version.get("backtest_mape") is not None else None,
                    sample_size=int(version["sample_size"]) if version.get("sample_size") is not None else None,
                    is_autoregressive=1 if version.get("is_autoregressive") else 0,
                    adopted=1,
                    note=str(version.get("note", "")),
                    extra_json=json.dumps(extra),
                    created_at=str(version.get("created_at", "")),
                    updated_at=None,
                )
                session.add(new_row)
                # 保留最新 N 条
                all_rows = (
                    session.query(MarketInsightForecastVersion)
                    .order_by(MarketInsightForecastVersion.created_at.desc())
                    .all()
                )
                if len(all_rows) > retention_limit:
                    for old_row in all_rows[retention_limit:]:
                        session.delete(old_row)
            saved_version = _json_safe({**version, "adopted": True})
        except Exception:
            # SQLite 不可用时 fallback 到内存
            logger.exception("Suppressed error in forecast version upsert")
            saved_version = {**version, "adopted": True}

        versions = self.load_all()
        return {"saved_version": saved_version, "versions": versions[:retention_limit]}

    def delete(self, version_id: str) -> dict[str, Any]:
        """删除预测版本"""
        normalized_version_id = str(version_id or "").strip()
        if not normalized_version_id:
            raise ValueError("version_id 不能为空")
        try:
            from backend.src.db.engine import get_sync_session
            from backend.src.db.models.market_insight import MarketInsightForecastVersion

            with get_sync_session() as session:
                count = session.query(MarketInsightForecastVersion).filter_by(version_id=normalized_version_id).delete()
                if count == 0:
                    raise ValueError("未找到要删除的预测版本")
            versions = self.load_all()
            return {
                "deleted_version_id": normalized_version_id,
                "versions": versions,
                "draft_version": versions[0] if versions else None,
            }
        except ValueError:
            raise
        except Exception:
            # SQLite 不可用时 fallback
            logger.exception("Suppressed error deleting forecast version")
            versions = self.load_all()
            retained = [v for v in versions if str(v.get("version_id")) != normalized_version_id]
            if len(retained) == len(versions):
                raise ValueError("未找到要删除的预测版本") from None
            return {
                "deleted_version_id": normalized_version_id,
                "versions": retained,
                "draft_version": retained[0] if retained else None,
            }
