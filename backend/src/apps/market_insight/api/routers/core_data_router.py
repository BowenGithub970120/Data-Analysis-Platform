"""
行情洞察 — 数据源 / 模型 / 配置 / 因子分析查询子路由
====================================================
从 market_insight_router.py 拆分而来。仅包含轻量查询/配置端点，
不涉及训练锁、用户状态持久化等跨会话状态管理。

端点清单：
  GET  /models                         获取 Insight 模型目录
  GET  /models/{model_key}/schema      获取 Insight 模型参数 Schema
  POST /upload-source                  上传 Excel 数据源
  POST /analyze                        通用 Excel 结构分析（上传模式）
  GET  /analyze                        通用 Excel 结构分析（配置模式）
  GET  /source-config                  获取数据源配置
  POST /source-config                  更新目标列配置
  GET  /available-columns              获取可选预测目标列
  GET  /feature-column-schema          获取统一特征列 schema
  GET  /training-feature-plan          获取训练特征计划
  GET  /history-table                  分页查询历史进口数据表
  GET  /runtime-config                 获取运行配置
  POST /runtime-config                 保存运行配置
  POST /forecast-versions              保存预测版本
  DELETE /forecast-versions/{version_id}  删除预测版本
  GET  /factor-indicators              获取因子分析指标列表
  GET  /factor-analysis                执行因子分析（PCA / FAMD）
  GET  /factor-data-quality            诊断变量数据质量
  GET  /brazil-export-chart            巴西牛肉出口时间序列（工具）
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile

from backend.src.apps.market_insight.api.routers._insight_helpers import (
    _INSIGHT_UPLOAD_LIMIT_BYTES,
    _INSIGHT_UPLOAD_RATE_LIMIT,
    SaveForecastVersionPayload,
    SaveRuntimeConfigPayload,
    UpdateTargetConfigPayload,
    _transform_sheet_analysis,
)
from backend.src.apps.market_insight.application.service import (
    MarketInsightService,
    get_market_insight_service,
)
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm, require_perm_async

logger = logging.getLogger(__name__)

router = APIRouter()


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


# ── 上传 / 分析端点 ─────────────────────────────────────────────────


@router.post("/upload-source", dependencies=[Depends(_INSIGHT_UPLOAD_RATE_LIMIT)])
@require_perm_async("market_insight:source:upload")
async def upload_market_insight_source(
    request: Request,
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
@require_perm_async("market_insight:source:analyze")
async def analyze_market_insight_excel(
    request: Request,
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


# ── 数据源 / 列 / Schema 配置 ────────────────────────────────────────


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
@require_perm("market_insight:source-config:update")
def update_market_insight_target_config_api(
    request: Request,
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
                logger.exception("Suppressed error in core_data_router")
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
@require_perm("market_insight:runtime-config:save")
def save_market_insight_runtime_config_api(
    request: Request,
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
@require_perm("market_insight:forecast-version:save")
def save_market_insight_forecast_version_api(
    request: Request,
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
@require_perm("market_insight:forecast-version:delete")
def delete_market_insight_forecast_version_api(
    request: Request,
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


# ── 巴西出口图表（工具端点） ─────────────────────────────────────────


@router.get("/brazil-export-chart")
def get_brazil_export_chart(current_user=Depends(get_current_user)):
    """返回巴西牛肉出口时间序列（出口数量 + 出口单价），供海外市场分析双轴折线图使用。"""
    from backend.src.apps.market_insight.infrastructure.data_sources.history_table import get_brazil_export_timeseries

    try:
        data = get_brazil_export_timeseries()
        # 空列表边界防御：无数据时返回空结构而非 None，避免前端解析崩溃
        if not data or not data.get("dates"):
            return {
                "data": {
                    "dates": [],
                    "quantity": [],
                    "price": [],
                    "unit_quantity": "千吨",
                    "unit_price": "美元/吨",
                },
                "error": None,
            }
        return {"data": data, "error": None}
    except Exception as e:
        logger.exception("获取巴西出口图表数据失败")
        return {"data": None, "error": str(e)}
