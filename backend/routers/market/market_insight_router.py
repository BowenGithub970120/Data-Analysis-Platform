"""
行情洞察 API 路由（薄路由版 · 依赖注入模式）

所有业务逻辑委托给 MarketInsightService，本文件只做：
  参数解析 + 调用 Service + 返回 {"data": ..., "error": None}

重构说明
────────────
原文件直接 import 并调用 backend.src.apps.market_data.infrastructure.market_insight_service / market_insight_factor_service 中的独立函数。
现统一通过 FastAPI Depends(get_market_insight_service) 注入 Service 实例。
"""

from __future__ import annotations

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]
import json
import logging
import os
import threading
import time as _time
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

logger = logging.getLogger(__name__)

from backend.core.auth import get_current_user
from backend.core.auth import (
    get_current_user as _get_current_user,  # noqa: E402,F401  # 用于 /report 等需要"原样 dict"传递的端点
)
from backend.core.middleware.rate_limit import rate_limit_dependency
from backend.src.apps.market_data.infrastructure.market_insight_service import (
    MarketInsightService,
    get_market_insight_service,
)

# ── 限流 & 上传限制常量 ─────────────────────────────────────────────────────
_INSIGHT_UPLOAD_LIMIT_BYTES = 10 * 1024 * 1024  # 10MB
_INSIGHT_UPLOAD_RATE_LIMIT = rate_limit_dependency(rate=5, burst=10, ttl=300)  # 5次/秒

router = APIRouter(
    prefix="/api/v1/market-insight",
    tags=["market-insight"],
    dependencies=[Depends(get_current_user)],
)


# ── 请求/响应模型 ─────────────────────────────────────────────────────


class SaveForecastVersionPayload(BaseModel):
    version: dict


class SaveRuntimeConfigPayload(BaseModel):
    runtime_config: dict


class UpdateTargetConfigPayload(BaseModel):
    target_col: str
    target_label: str


# ── 模型发现 API ─────────────────────────────────────────────────────


@router.get("/models", summary="获取 Insight 模型目录")
async def get_market_insight_models(user=Depends(get_current_user)):
    """返回所有可用的 Insight 模型及其元数据。"""
    from backend.src.apps.market_insight.domain.registry import insight_registry

    insight_registry.autodiscover()
    models = insight_registry.list_models()
    return {
        "data": [
            {
                "key": m.key,
                "label": m.label,
                "category": m.category,
                "description": m.description,
                "uses_autoregression": m.uses_autoregression,
                "requires_exogenous": m.requires_exogenous,
                "scenario_tags": m.scenario_tags,
                "preferred_sample_range": m.preferred_sample_range,
                "recommended_for": m.recommended_for,
                "quick_start_params": m.quick_start_params,
                "lifecycle": m.lifecycle,
                "deprecated_since": m.deprecated_since,
                "successor": m.successor,
            }
            for m in models
        ],
        "error": None,
    }


@router.get("/models/{model_key}/schema", summary="获取 Insight 模型参数 Schema")
async def get_market_insight_model_schema(model_key: str, user=Depends(get_current_user)):
    """返回指定 Insight 模型的参数定义。"""
    from backend.src.apps.market_insight.domain.registry import insight_registry

    insight_registry.autodiscover()
    try:
        schema = insight_registry.get_schema(model_key)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Model '{model_key}' not found") from None
    return {"data": {"model_key": model_key, "schema": schema}, "error": None}


# ── 内部辅助 ──────────────────────────────────────────────────────────


def _transform_sheet_analysis(
    analysis: dict,
    service: MarketInsightService,
    excel_path: str | None = None,
) -> dict:
    """为分析结果附加数据行数与日期范围信息。"""
    transformed = dict(analysis)
    total_rows = transformed.get("row_count")
    header_row_index = transformed.get("header_row_index")

    if isinstance(total_rows, int) and isinstance(header_row_index, int):
        transformed["data_row_count"] = max(total_rows - header_row_index - 1, 0)
    else:
        transformed["data_row_count"] = 0

    transformed["date_range"] = ""
    segments = transformed.get("segments")
    if transformed.get("error") or not transformed.get("sheet_name"):
        return transformed

    try:
        source_path = str(excel_path or "").strip()
        raw_sheet_name = transformed.get("raw_sheet_name") or transformed.get("sheet_name")
        if not source_path:
            config = service.get_source_config()
            source_path = str(config.get("excel_path") or "").strip()
        if not source_path or not Path(source_path).exists():
            return transformed

        df = pd.read_excel(source_path, sheet_name=raw_sheet_name, header=None)
        if df.empty or not isinstance(header_row_index, int) or df.shape[1] == 0:
            return transformed

        date_series = pd.to_datetime(df.iloc[header_row_index + 1 :, 0], errors="coerce").dropna()
        if not date_series.empty:
            transformed["date_range"] = (
                f"{date_series.iloc[0].strftime('%Y-%m')} ~ {date_series.iloc[-1].strftime('%Y-%m')}"
            )
    except Exception as _exc:
        logger.exception("Suppressed error in market_insight_router")
        pass

    if segments is None:
        transformed["segments"] = []
    return transformed


# ── 上传 / 分析端点 ─────────────────────────────────────────────────


@router.post("/upload-source", dependencies=[Depends(_INSIGHT_UPLOAD_RATE_LIMIT)])
async def upload_market_insight_source(
    file: UploadFile = File(...),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """上传 Excel 数据源。自定义模式仅保存文件，预置模式同步到 SQLite。"""
    from backend.src.apps.market_insight.domain.config import get_market_insight_config

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="仅支持上传 Excel 文件")
    content = await file.read()
    if len(content) > _INSIGHT_UPLOAD_LIMIT_BYTES:
        raise HTTPException(
            status_code=400, detail=f"文件大小不能超过 {_INSIGHT_UPLOAD_LIMIT_BYTES // (1024 * 1024)}MB"
        )
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name
        # 自定义模式：仅保存文件，不同步 SQLite
        config = get_market_insight_config()
        data_source_mode = config.get("data_source_mode", "preset")
        if data_source_mode == "custom":
            # 保存文件到 data 目录，更新配置
            # 安全修复：使用 UUID 生成安全文件名，防止路径穿越
            from uuid import uuid4

            safe_filename = f"custom_upload_{uuid4().hex}{suffix}"
            data_dir = Path("backend/src/apps/market_insight/data")
            data_dir.mkdir(parents=True, exist_ok=True)
            save_path = data_dir / safe_filename
            with open(save_path, "wb") as f:
                f.write(content)
            from backend.src.apps.market_insight.domain.config import set_market_insight_source_config

            set_market_insight_source_config(
                excel_path=str(save_path),
                target_col=config.get("target_col", "total_import"),
                target_label=config.get("target_label", "总计"),
                data_source_mode="custom",
            )
            result = {"status": "success", "mode": "custom", "excel_path": str(save_path)}
        else:
            result = service.sync_excel_to_sqlite(temp_path)
        result["uploaded_filename"] = file.filename
        return {"data": result}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="数据源文件未找到") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="上传并同步数据源失败，请检查文件格式")  # noqa: B904


@router.post("/analyze", dependencies=[Depends(_INSIGHT_UPLOAD_RATE_LIMIT)])
async def analyze_market_insight_excel(
    file: UploadFile = File(...),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """通用 Excel 结构分析接口（上传模式）。"""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="仅支持上传 Excel 文件")
    content = await file.read()
    if len(content) > _INSIGHT_UPLOAD_LIMIT_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"文件大小不能超过 {_INSIGHT_UPLOAD_LIMIT_BYTES // (1024 * 1024)}MB",
        )
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name
        wb = pd.ExcelFile(temp_path)
        results = []
        for sheet in wb.sheet_names:
            try:
                analysis = service.analyze_excel_structure(temp_path, sheet)
                results.append(_transform_sheet_analysis(analysis, service, temp_path))
            except Exception as e:
                results.append(
                    {
                        "sheet_name": "海关总署" if sheet == "海关" else sheet,
                        "raw_sheet_name": sheet,
                        "error": str(e),
                        "segments": [],
                        "data_row_count": 0,
                        "date_range": "",
                    }
                )
        return {"data": {"filename": file.filename, "sheets": results}}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="分析 Excel 结构失败，请检查文件格式")  # noqa: B904


@router.get("/analyze")
def analyze_market_insight_configured(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """通用 Excel 结构分析接口（配置模式）。"""
    try:
        config = service.get_source_config()
        excel_path = str(config.get("excel_path") or "").strip()
        if not excel_path or not Path(excel_path).exists():
            raise HTTPException(status_code=404, detail="尚未配置数据源，请先上传 Excel 文件")
        results = []
        wb = pd.ExcelFile(excel_path)
        for sheet in wb.sheet_names:
            try:
                analysis = service.analyze_excel_structure(excel_path, sheet)
                results.append(_transform_sheet_analysis(analysis, service, excel_path))
            except Exception as e:
                results.append(
                    {
                        "sheet_name": "海关总署" if sheet == "海关" else sheet,
                        "raw_sheet_name": sheet,
                        "error": str(e),
                        "segments": [],
                        "data_row_count": 0,
                        "date_range": "",
                    }
                )
        return {"data": {"filename": Path(excel_path).name, "sheets": results}}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取数据源结构失败")  # noqa: B904


@router.get("/source-config")
def get_market_insight_source(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取数据源配置。"""
    try:
        _full = service.get_source_config()
        public = service.get_source_config_public()
        return {
            "data": {
                "data_source_mode": public.get("data_source_mode", "preset"),
                "last_synced_at": public.get("last_synced_at"),
                "uploaded_filename": public.get("uploaded_filename"),
                "tables": public.get("tables"),
            }
        }
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取数据源配置失败")  # noqa: B904


@router.post("/source-config")
def update_market_insight_target_config_api(
    payload: UpdateTargetConfigPayload,
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """仅更新目标列配置（target_col / target_label），不影响已上传的 Excel 路径。"""
    try:
        result = service.update_target_config(
            target_col=payload.target_col,
            target_label=payload.target_label,
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="保存目标列配置失败")  # noqa: B904


@router.get("/available-columns")
def get_available_columns_api(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取当前 Excel 中可选作为预测目标的列列表。"""
    try:
        columns = service.get_available_columns()
        return {"data": columns}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取可用列失败")  # noqa: B904


@router.get("/feature-column-schema")
def get_feature_column_schema_api(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取统一特征列/筛选层级 schema。"""
    try:
        schema = service.get_feature_column_schema()
        return {"data": schema}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取特征列 schema 失败")  # noqa: B904


@router.get("/training-feature-plan")
def get_training_feature_plan_api(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取仅供训练使用的特征计划，不影响 data 菜单筛选项。"""
    try:
        plan = service.get_training_feature_plan()
        return {"data": plan}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取训练特征计划失败")  # noqa: B904


# ── 历史数据表 ──────────────────────────────────────────────────────


@router.get("/history-table")
def get_market_insight_history_table_api(
    sheet_name: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    keyword: str | None = Query(default=None),
    sort_by: str | None = Query(default=None),
    sort_order: str = Query(default="desc"),
    filters: str | None = Query(default=None, description="JSON 字符串，格式：{field: [value, ...]}"),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """分页查询历史进口数据表。"""
    try:
        parsed_filters = None
        # filters 参数支持 JSON 字符串
        if filters:
            try:
                parsed_filters = json.loads(filters)
            except Exception as _exc:
                logger.exception("Suppressed error in market_insight_router")
                parsed_filters = None
        result = service.get_history_table(
            sheet_name=sheet_name,
            page=page,
            page_size=page_size,
            keyword=keyword,
            filters=parsed_filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return {"data": result}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取历史进口数据失败")  # noqa: B904


# ── 运行配置 ──────────────────────────────────────────────────────


@router.get("/runtime-config")
def get_market_insight_runtime_config_api(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取运行配置。"""
    try:
        return {"data": service.get_runtime_config()}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="读取运行配置失败")  # noqa: B904


@router.post("/runtime-config")
def save_market_insight_runtime_config_api(
    payload: SaveRuntimeConfigPayload,
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """保存运行配置。"""
    try:
        return {"data": service.set_runtime_config(payload.runtime_config)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="保存运行配置失败")  # noqa: B904


# ── 预测版本管理 ──────────────────────────────────────────────────


@router.post("/forecast-versions")
def save_market_insight_forecast_version_api(
    payload: SaveForecastVersionPayload,
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """保存预测版本。"""
    try:
        return {"data": service.save_forecast_version(payload.version)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="保存预测版本失败")  # noqa: B904


@router.delete("/forecast-versions/{version_id}")
def delete_market_insight_forecast_version_api(
    version_id: str,
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """删除预测版本。"""
    try:
        return {"data": service.delete_forecast_version(version_id)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="删除预测版本失败")  # noqa: B904


# ── 行情报告计算 ──────────────────────────────────────────────────


@router.get("/report")
def get_market_insight_report(
    horizon: int = Query(default=1, ge=1, le=12),
    model_mode: str = Query(default="auto"),
    history_window: int = Query(default=18, ge=6, le=60),
    target_month: str | None = Query(default=None),
    seasonal_period: int = Query(default=12, ge=2, le=24),
    seasonal_model: str = Query(default="additive"),
    backcast_targets: str | None = Query(default=""),
    model_params: str | None = Query(default=None, description="JSON 字符串，模型级自定义参数"),
    enabled_models: str | None = Query(default=None, description="逗号分隔的启用模型列表，不传则运行所有模型"),
    country_models: str | None = Query(default=None, description="JSON 字符串，各国模型配置"),
    service: MarketInsightService = Depends(get_market_insight_service),
    current_user=Depends(_get_current_user),
):
    """生成行情洞察报告。

    关键修复（训练状态跨刷新保留）：
    1. 入口立刻写训练锁（含 params + started_at）到 `data/training_locks/{user_id}.json`
    2. 训练成功 → 把结果直接写进 `market_insight_user_states.json[user_id]`
    3. 训练完成（成功 / 失败）→ 清理训练锁
    这样即便用户 F5 刷新，前端 onMounted 通过 /training-status 仍能感知到"正在训练"，
    训练结果也已经持久化在 user-state，下次进入秒开。
    """
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    params_snapshot = {
        "horizon": horizon,
        "model_mode": model_mode,
        "history_window": history_window,
        "target_month": target_month,
        "seasonal_period": seasonal_period,
        "seasonal_model": seasonal_model,
        "backcast_targets": backcast_targets,
        "model_params": model_params,
        "enabled_models": enabled_models,
        "country_models": country_models,
    }
    if user_id:
        _write_training_lock(
            user_id,
            {
                "started_at": _time.time(),
                "params": params_snapshot,
                "phase": "starting",
            },
        )
    try:
        raw = "" if backcast_targets is None else str(backcast_targets)
        parsed_targets = None if raw == "" else [item.strip() for item in raw.split(",") if item.strip()]
        parsed_enabled_models = None
        if enabled_models and enabled_models.strip():
            parsed_enabled_models = [m.strip() for m in enabled_models.split(",") if m.strip()]
        parsed_model_params = None
        if model_params and model_params.strip():
            try:
                parsed_model_params = json.loads(model_params)
            except json.JSONDecodeError:
                logger.warning("model_params JSON 解析失败，已忽略: %s", model_params)

        parsed_country_models = None
        if country_models and country_models.strip():
            try:
                parsed_country_models = json.loads(country_models)
            except json.JSONDecodeError:
                logger.warning("country_models JSON 解析失败，已忽略: %s", country_models)

        # 更新 phase=running（让前端能区分"刚启动"vs"正在跑"）
        if user_id:
            current_lock = _read_training_lock(user_id) or {}
            current_lock["phase"] = "running"
            current_lock["started_at"] = current_lock.get("started_at", _time.time())
            current_lock["country_progress"] = {"finished": 0, "total": 0, "current": "", "countries": {}}
            _write_training_lock(user_id, current_lock)

        # 分国预测进度回调：写入 training_lock 的 country_progress 字段
        def _country_progress_cb(finished: int, total: int, current: str):
            if not user_id:
                return
            lock = _read_training_lock(user_id)
            if not lock:
                return
            cp = lock.get("country_progress", {})
            cp["finished"] = finished
            cp["total"] = total
            cp["current"] = current
            countries = cp.get("countries", {})
            # finished/total 可推断哪些已完成
            cp["countries"] = countries
            lock["country_progress"] = cp
            _write_training_lock(user_id, lock)

        result = service.calculate(
            horizon=horizon,
            model_mode=model_mode,
            history_window=history_window,
            target_month=target_month,
            backcast_targets=parsed_targets,
            seasonal_period=seasonal_period,
            seasonal_model=seasonal_model,
            model_params=parsed_model_params,
            enabled_models=parsed_enabled_models,
            country_models=parsed_country_models,
            progress_callback=_country_progress_cb if (user_id and parsed_country_models) else None,
        )

        # 关键：训练成功后直接写 user-state，前端刷新就能秒读。
        # 注意：result 里的字段名（modelRows/controls）和前端 store 字段名（modelResults/insightControls）
        #      不完全一致，需要在落盘前做一次键名适配。
        if user_id:
            # modelRows (list) → modelResults (dict: model_name → row)
            model_results_dict: dict = {}
            for row in result.get("modelRows", []) or []:
                name = row.get("model_name")
                if name:
                    model_results_dict[name] = row

            # ── Batch 6: 将训练结果直接写入 Redis 缓存 ──
            user_state = _state_cache.get(str(user_id)) or {}
            controls = result.get("controls", {}) or {}
            user_state["summary"] = result.get("summary")
            user_state["forecastInterval"] = result.get("forecastInterval")
            user_state["forecastVersion"] = result.get("forecastVersion")
            user_state["forecastVersionList"] = result.get("forecastVersionList", [])
            user_state["biasReviewPreview"] = result.get("biasReviewPreview", [])
            user_state["backcastRows"] = result.get("backcastRows", [])
            user_state["forecastTimelineRows"] = result.get("forecastTimelineRows", [])
            user_state["totalSeriesRows"] = result.get("totalSeriesRows", [])
            user_state["countryStructureRows"] = result.get("countryStructureRows", [])
            user_state["seasonalDecompositionMap"] = result.get("seasonalDecompositionMap", {})
            user_state["modelResults"] = model_results_dict
            user_state["modelDetailMap"] = result.get("modelDetailMap", {})
            user_state["countryModelDetailMap"] = result.get("countryModelDetailMap", {})
            user_state["bottomUpTotalForecast"] = result.get("bottomUpTotalForecast")
            user_state["bottomUpTotalTimeline"] = result.get("bottomUpTotalTimeline", [])
            user_state["topDownTotalForecast"] = result.get("topDownTotalForecast")
            user_state["topDownTotalTimeline"] = result.get("topDownTotalTimeline", [])
            user_state["topDownModelDetail"] = result.get("topDownModelDetail")
            user_state["reconciliationResults"] = result.get("reconciliationResults")
            user_state["countryDiagnosticsMap"] = result.get("countryDiagnosticsMap", {})
            user_state["insightControls"] = controls
            user_state["availableHistoryWindows"] = controls.get("available_history_windows", [])
            user_state["availableSeasonalPeriods"] = controls.get("available_seasonal_periods", [])
            user_state["availableSeasonalModels"] = controls.get("available_seasonal_models", [])
            # availableModels 在 controls 里没单独存，但前端会用上，
            # 这里把模型 detailMap 的 key 当作"可训练模型"列表回填
            user_state["availableModels"] = list((result.get("modelDetailMap") or {}).keys())
            user_state["last_trained_at"] = _time.time()
            # 同时保存训练时使用的参数，方便刷新后比对"参数是否变更"
            user_state["last_trained_params"] = params_snapshot

            _state_cache.set(str(user_id), user_state)
            _save_state_to_disk(str(user_id), user_state)
            _clear_training_lock(user_id)

        return {"data": result}
    except FileNotFoundError as exc:
        if user_id:
            _clear_training_lock(user_id)
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        if user_id:
            _clear_training_lock(user_id)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        if user_id:
            _clear_training_lock(user_id)
        raise
    except Exception as e:
        if user_id:
            _clear_training_lock(user_id)
        logger.error("行情洞察计算异常: %s", e, exc_info=True)
        # 提供更友好的错误信息，包含异常类型
        error_type = type(e).__name__
        friendly_msg = f"行情洞察计算失败（{error_type}）"
        if "no such table" in str(e).lower():
            friendly_msg = "行情洞察计算失败：历史数据表不存在，请先在「数据」菜单上传数据源"
        elif "cannot connect" in str(e).lower():
            friendly_msg = "行情洞察计算失败：数据库连接异常，请稍后重试"
        raise HTTPException(status_code=500, detail=friendly_msg) from e


# ── 因子分析端点 ──────────────────────────────────────────────────


@router.get("/factor-indicators")
def get_factor_indicators(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取可用的因子分析指标列表。"""
    try:
        return {"data": service.get_available_indicators()}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="获取指标列表失败")  # noqa: B904


@router.get("/factor-analysis")
def get_factor_analysis(
    method: str = Query(default="pca", pattern="^(pca|famd)$"),
    variables: str = Query(..., description="逗号分隔的变量名（原始列名）"),
    n_components: int | None = Query(default=None, ge=1, le=20),
    history_window: int = Query(default=36, ge=6, le=120),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """执行因子分析（PCA / FAMD）。"""
    try:
        var_list = [v.strip() for v in variables.split(",") if v.strip()]
        if not var_list:
            raise HTTPException(status_code=400, detail="variables 不能为空")
        return {
            "data": service.calculate_factor_analysis(
                method=method,
                variables=var_list,
                n_components=n_components,
                history_window=history_window,
            )
        }
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="因子分析失败")  # noqa: B904


@router.get("/factor-data-quality")
def get_factor_data_quality(
    variables: str = Query(..., description="逗号分隔的变量名"),
    history_window: int = Query(default=36, ge=6, le=120),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """诊断选定变量的数据质量（缺失率、有效行数）。"""
    try:
        var_list = [v.strip() for v in variables.split(",") if v.strip()]
        if not var_list:
            raise HTTPException(status_code=400, detail="variables 不能为空")
        return {
            "data": service.diagnose_factor_data(
                variables=var_list,
                history_window=history_window,
            )
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="数据质量诊断失败")  # noqa: B904


@router.get("/model-results")
def get_model_results(
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """获取每模型最新训练结果（来自 model_performance_log，前端迁移用）。"""
    try:
        return {"data": service.get_model_results()}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="获取模型结果失败")  # noqa: B904


@router.get("/training-progress")
def get_training_progress(
    since_id: int = Query(default=0, description="上次看到的 max_id"),
    service: MarketInsightService = Depends(get_market_insight_service),
):
    """查询模型训练进度（since_id 之后的新记录数）。"""
    try:
        return {"data": service.get_training_progress(since_id)}
    except Exception as e:
        logger.error("操作异常: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="查询训练进度失败")  # noqa: B904


# WebSocket 端点已拆分至 market_insight_ws_router.py
# 避免 FastAPI 将路由级 Depends(get_current_user) 注入 WebSocket 导致 HTTPBearer.__call__() 缺少 request 参数


# ── 用户状态持久化（迁移至 Redis 缓存）──────

from backend.core.cache import CacheManager

_TRAINING_LOCK_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "training_locks"
_TRAINING_LOCK_TTL_SEC = 600  # 10 分钟无心跳即视为僵尸锁，自动清理

# ── 训练锁：进程级 + 文件级双层互斥 ──
# 线程/协程锁（同一进程内互斥，避免 asyncio 协程交错导致 TOCTOU）
_training_lock_map: dict[str, threading.Lock] = {}
_training_lock_map_lock = threading.Lock()  # 保护 _training_lock_map 自身

# 初始化专门用于用户状态的 CacheManager 实例
# 默认 TTL 设为 7 天 (604800 秒)，可根据需要调整
_state_cache = CacheManager(config={"cache": {"enable_cache": True, "ttl": 604800, "key_prefix": "insight_state:"}})

# ── JSON 文件持久化（兜底内存缓存在后端重启后丢失）──────────────────────
_STATE_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "market_insight_user_states.json"
# 状态文件写锁（进程内互斥 read-modify-write）
_state_file_lock = threading.Lock()


def _load_state_from_disk(user_id: str) -> dict | None:
    """从 JSON 文件读取用户状态（内存缓存 miss 时的 fallback）。"""
    try:
        if not _STATE_FILE.exists():
            return None
        with _state_file_lock:
            all_states = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        return all_states.get(user_id)
    except Exception:
        logger.exception("Unexpected error in market_insight_router")

        return None


def _save_state_to_disk(user_id: str, state: dict) -> None:
    """将用户状态写入 JSON 文件（原子写：临时文件 + os.replace）。"""
    try:
        _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with _state_file_lock:
            all_states: dict = {}
            if _STATE_FILE.exists():
                all_states = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
            all_states[user_id] = state
            # 原子写入：先写临时文件，再 os.replace 原子重命名
            tmp_path = _STATE_FILE.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(all_states, ensure_ascii=False, default=str), encoding="utf-8")
            os.replace(tmp_path, _STATE_FILE)
    except Exception:
        logger.exception("Unexpected error in market_insight_router")

        pass  # 落盘失败不影响主流程


class UserStateRequest(BaseModel):
    """用户状态载荷"""

    state: dict = {}


def _read_all_states() -> dict:
    """兼容旧接口，但实际不再读取所有状态，仅在需要时按需获取"""
    return {}


def _write_all_states(states: dict) -> None:
    """兼容旧接口，不再使用"""
    pass


def _get_training_lock(user_id: str) -> threading.Lock:
    """获取或创建用户专属的进程内互斥锁。"""
    with _training_lock_map_lock:
        if user_id not in _training_lock_map:
            _training_lock_map[user_id] = threading.Lock()
        return _training_lock_map[user_id]


def _training_lock_path(user_id: str) -> Path:
    """每个用户一个锁文件，文件名 URL 化避免特殊字符问题。"""
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(user_id))
    return _TRAINING_LOCK_DIR / f"{safe}.json"


def _read_training_lock(user_id: str) -> dict | None:
    """原子读取训练锁（fcntl.flock 共享锁 + 进程内互斥锁）。"""
    path = _training_lock_path(user_id)
    if not path.exists():
        return None

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接读取（仅进程内互斥锁保护）
            try:
                raw = path.read_bytes()
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except (json.JSONDecodeError, OSError, FileNotFoundError):
                return None
        else:
            try:
                fd = os.open(path, os.O_RDONLY)
                fcntl.flock(fd, fcntl.LOCK_SH)  # 共享锁（允许并发读，阻止写）
                try:
                    raw = os.read(fd, 4096 * 16)  # 最多 64KB
                    payload = json.loads(raw.decode("utf-8")) if raw else None
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
            except (json.JSONDecodeError, OSError, FileNotFoundError):
                return None

    if payload is None:
        return None

    started_at = float(payload.get("started_at") or 0)
    if started_at and (_time.time() - started_at) > _TRAINING_LOCK_TTL_SEC:
        # 僵尸锁（用户关闭浏览器、训练被卡死等），自动清理
        _clear_training_lock(user_id)
        return None
    return payload


def _write_training_lock(user_id: str, payload: dict) -> None:
    """原子写入训练锁（fcntl.flock 排他锁 + 进程内互斥锁）。"""
    _TRAINING_LOCK_DIR.mkdir(parents=True, exist_ok=True)
    path = _training_lock_path(user_id)

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接写入（仅进程内互斥锁保护）
            raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            path.write_bytes(raw)
        else:
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
            fcntl.flock(fd, fcntl.LOCK_EX)  # 排他锁（阻止其他读/写）
            try:
                raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
                os.ftruncate(fd, 0)
                os.write(fd, raw)
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)


def _clear_training_lock(user_id: str) -> None:
    """原子清理训练锁（fcntl.flock 排他锁 + 进程内互斥锁）。"""
    path = _training_lock_path(user_id)

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接删除文件
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        else:
            try:
                fd = os.open(path, os.O_RDWR)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    os.ftruncate(fd, 0)
                    os.unlink(path)
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
            except (OSError, FileNotFoundError):
                pass


@router.get("/training-status")
def get_training_status(current_user=Depends(_get_current_user)):
    """查询当前用户是否有训练在进行中（用于页面刷新后恢复训练状态）。

    返回结构：
    {
      "data": {
        "active": true,        # 是否有锁
        "stale": false,        # 锁是否过期（>TTL）
        "started_at": 1234567, # 训练开始时间戳
        "params": {...},       # 训练参数（用于刷新后恢复显示）
        "elapsed_sec": 42      # 已等待秒数
      }
    }
    """
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if not user_id:
        return {
            "data": {
                "active": False,
                "stale": False,
                "started_at": 0,
                "params": {},
                "elapsed_sec": 0,
                "country_progress": None,
            }
        }
    lock = _read_training_lock(user_id)
    if not lock:
        return {
            "data": {
                "active": False,
                "stale": False,
                "started_at": 0,
                "params": {},
                "elapsed_sec": 0,
                "country_progress": None,
            }
        }
    started_at = float(lock.get("started_at") or 0)
    elapsed = max(0, int(_time.time() - started_at)) if started_at else 0
    return {
        "data": {
            "active": True,
            "stale": False,  # _read_training_lock 内部已自动清理过期锁
            "started_at": started_at,
            "params": lock.get("params", {}),
            "elapsed_sec": elapsed,
            "country_progress": lock.get("country_progress", None),
        }
    }


@router.post("/training-status/clear")
def clear_training_status(current_user=Depends(_get_current_user)):
    """手动清理训练锁（前端兜底：心跳超时或用户主动重置时调用）。"""
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if user_id:
        _clear_training_lock(user_id)
    return {"data": {"cleared": True}}


@router.get("/user-state")
def get_user_state(current_user=Depends(_get_current_user)):
    """获取当前用户的 Insight 页面持久化状态"""
    # 修复：current_user 是 dict（来自 get_current_user），不是 ORM 对象。
    #      之前用 current_user.id → AttributeError → 500。
    #      实际鉴权在 token payload 里用 "sub" 作为用户 id。
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if not user_id:
        return {"data": {}}

    # ── Batch 6: 从缓存读取用户状态（内存 → 文件 fallback）──
    user_state = _state_cache.get(str(user_id))
    if user_state is None:
        user_state = _load_state_from_disk(str(user_id))
        if user_state is not None:
            _state_cache.set(str(user_id), user_state)  # 回填内存缓存
    return {"data": user_state or {}}


@router.post("/user-state")
def save_user_state(
    payload: UserStateRequest,
    current_user=Depends(_get_current_user),
):
    """
    保存当前用户的 Insight 页面持久化状态。

    替代原有 localStorage persist，将训练结果/配置存储到服务端。
    """
    # 修复：同 get_user_state，current_user 是 dict，需要从 sub/user_id 拿 id
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if not user_id:
        return {"data": {"saved": False, "error": "无法识别用户身份"}}

    # ── Batch 6: 将用户状态写入缓存 + 同步落盘 ──
    _state_cache.set(str(user_id), payload.state)
    _save_state_to_disk(str(user_id), payload.state)
    return {"data": {"saved": True}}


@router.delete("/user-state")
def clear_user_state(current_user=Depends(_get_current_user)):
    """清除当前用户的 Insight 缓存（内存 + 磁盘文件）。"""
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if not user_id:
        return {"ok": False, "deleted": False, "error": "无法识别用户身份"}

    # 从内存缓存中删除
    _state_cache.delete(str(user_id))

    # 从磁盘文件中删除该用户条目（原子：临时文件 + os.replace）
    try:
        with _state_file_lock:
            if _STATE_FILE.exists():
                all_states: dict = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
                if str(user_id) in all_states:
                    del all_states[str(user_id)]
                    tmp_path = _STATE_FILE.with_suffix(".tmp")
                    tmp_path.write_text(
                        json.dumps(all_states, ensure_ascii=False, default=str),
                        encoding="utf-8",
                    )
                    os.replace(tmp_path, _STATE_FILE)
    except Exception:
        logger.exception("Unexpected error in market_insight_router")

    return {"ok": True, "deleted": True}


@router.get("/brazil-export-chart")
def get_brazil_export_chart(current_user=Depends(_get_current_user)):
    """返回巴西牛肉出口时间序列（出口数量 + 出口单价），供海外市场分析双轴折线图使用。"""
    from backend.src.apps.market_insight.infrastructure.data_sources.history_table import get_brazil_export_timeseries

    try:
        data = get_brazil_export_timeseries()
        return {"data": data, "error": None}
    except Exception as e:
        logger.exception("获取巴西出口图表数据失败")
        return {"data": None, "error": str(e)}


# ── 诊断 Bootstrap 端点 ─────────────────────────────────────────────


@router.get("/diagnostics-bootstrap")
def get_diagnostics_bootstrap(
    model_key: str = Query(...),
    horizon: int = Query(default=12, ge=1, le=36),
    n_iterations: int = Query(default=200, ge=50, le=1000),
    recursive: bool = Query(
        default=False, description="True=AR(1)递归Bootstrap（噪声跨步传播），False=i.i.d.一次性加噪"
    ),
    current_user=Depends(_get_current_user),
):
    """
    对当前用户缓存的模型诊断残差执行 Bootstrap 重采样，
    生成预测置信区间（95% 分位带）。

    前置条件：用户已完成至少一次模型训练且 /user-state 中含有
    modelDiagnostics（含 residuals + prediction_*）。
    """
    from backend.src.apps.market_insight.domain.constants import _json_safe
    from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import (
        bootstrap_residuals as _bootstrap,
    )

    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if not user_id:
        return {"data": None, "error": "无法识别用户身份"}

    # ── Batch 6: 从 Redis 缓存读取用户状态 ──
    user_state = _state_cache.get(str(user_id)) or {}
    if not user_state:
        return {"data": None, "error": "暂无诊断数据，请先完成模型训练"}

    diagnostics = user_state.get("modelDiagnostics")
    if not diagnostics:
        return {"data": None, "error": "暂无诊断数据，请先完成模型训练"}

    residuals_raw = diagnostics.get("residuals")
    if not residuals_raw or len(residuals_raw) < 2:
        return {"data": None, "error": "残差数据不足（需要至少2个观测值），请扩充训练数据后重试"}

    # ── 构造残差 Series ────────────────────────────────────────────
    residuals = pd.Series(
        [float(v) if not pd.isna(float(v)) else 0.0 for v in residuals_raw],
        dtype=float,
    )

    # ── 构造预测值 Series（优先用 prediction_* 字段）────────────────
    pred_dates = diagnostics.get("prediction_dates") or []
    pred_values = diagnostics.get("prediction_values") or []

    if pred_values and len(pred_values) >= 2:
        # 有显式预测值：取最近 horizon 个点
        pred_values_trimmed = pred_values[-horizon:] if len(pred_values) > horizon else pred_values
        if pred_dates and len(pred_dates) >= len(pred_values_trimmed):
            idx_vals = pred_dates[-len(pred_values_trimmed) :]
        else:
            idx_vals = list(range(len(pred_values_trimmed)))
        predictions = pd.Series(pred_values_trimmed, index=idx_vals, dtype=float)
    else:
        # 兜底：用 rolling_ae 反推预测值（预测值 ≈ 残差 + 实际值，此处以 rolling_ae 为 AE 近似）
        rolling_ae = diagnostics.get("rolling_ae_values") or []
        rolling_months = diagnostics.get("rolling_ae_months") or []
        if len(rolling_ae) < 2:
            return {"data": None, "error": "预测值数据不足，请先完成模型训练"}
        ae_trimmed = rolling_ae[-horizon:] if len(rolling_ae) > horizon else rolling_ae
        if rolling_months and len(rolling_months) >= len(ae_trimmed):
            idx_vals = rolling_months[-len(ae_trimmed) :]
        else:
            idx_vals = list(range(len(ae_trimmed)))
        predictions = pd.Series(ae_trimmed, index=idx_vals, dtype=float)

    # ── 调用 Bootstrap ──────────────────────────────────────────────
    try:
        if recursive:
            from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import (
                bootstrap_residuals_ar1 as _bootstrap_ar1,
            )

            result = _bootstrap_ar1(
                residuals=residuals,
                predictions=predictions,
                n_iterations=n_iterations,
            )
        else:
            result = _bootstrap(
                residuals=residuals,
                predictions=predictions,
                n_iterations=n_iterations,
            )
        return {"data": _json_safe(result), "error": None}
    except Exception as exc:
        logger.exception("Bootstrap 重采样失败 model_key=%s", model_key)
        return {"data": None, "error": f"Bootstrap 重采样失败: {exc}"}
