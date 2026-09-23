"""宏观分析 API 控制器"""

import io
import logging

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import StreamingResponse

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.commands import TrainAndForecastCommand, UploadSourceCommand
from ..application.dependencies import create_command_handler, create_query_handler, get_repository, get_service
from ..application.queries import GetAvailableColumnsQuery, GetRuntimeConfigQuery, GetSourceConfigQuery
from ..domain.entities import (
    CandidateRanking,
    CoefficientRow,
    ForecastPoint,
    MacroForecastConfig,
    SarimaxParams,
    SubItemForecastPoint,
    SubItemMetrics,
    YoYPoint,
)
from .schemas import (
    CandidateRankingSchema,
    CoefficientRowSchema,
    ForecastPointSchema,
    ForecastReportResponse,
    MacroRuntimeConfigRequest,
    ModelMetricsSchema,
    SubItemForecastPointSchema,
    SubItemMetricsSchema,
    YoYPointSchema,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/macro-analysis",
    tags=["macro-analysis"],
    dependencies=[Depends(get_current_user)],
)

# 依赖注入初始化 — api 层不直接依赖 infrastructure
# 注意：以下模块级变量是设计上的有意单例模式（FastAPI 模块在进程内仅导入一次，
# 且 CPICpiForecast 引擎为有状态实例，每个进程维护单一引擎实例可避免
# 多实例间的状态不一致）。后续若需要多租户或多配置实例，可重构为工厂模式。
_repository = get_repository()
_service = get_service()
_command_handler = create_command_handler(_service, _repository)
_query_handler = create_query_handler(_repository)


def _sarimax_from_schema(schema) -> SarimaxParams:
    return SarimaxParams(
        p=schema.p,
        d=schema.d,
        q=schema.q,
        P=schema.P,
        D=schema.D,
        Q=schema.Q,
        s=schema.s,
    )


def _config_from_request(req: MacroRuntimeConfigRequest) -> MacroForecastConfig:
    return MacroForecastConfig(
        mode=req.mode,
        forecast_type=req.forecast_type,
        data_source_mode=req.data_source_mode,
        database_table=req.database_table,
        long_food_order=_sarimax_from_schema(req.long_food_order),
        long_food_seasonal=_sarimax_from_schema(req.long_food_seasonal),
        long_nonfood_order=_sarimax_from_schema(req.long_nonfood_order),
        long_nonfood_seasonal=_sarimax_from_schema(req.long_nonfood_seasonal),
        short_food_order=_sarimax_from_schema(req.short_food_order),
        short_food_seasonal=_sarimax_from_schema(req.short_food_seasonal),
        short_nonfood_order=_sarimax_from_schema(req.short_nonfood_order),
        short_nonfood_seasonal=_sarimax_from_schema(req.short_nonfood_seasonal),
        long_food_exog=req.long_food_exog,
        long_nonfood_exog=req.long_nonfood_exog,
        short_food_exog=req.short_food_exog,
        short_nonfood_exog=req.short_nonfood_exog,
        forecast_steps=req.forecast_steps,
        adf_alpha=req.adf_alpha,
        granger_maxlag=req.granger_maxlag,
        granger_alpha=req.granger_alpha,
        food_weight=req.food_weight,
        train_window_months=req.train_window_months,
        food_sub_mode=req.food_sub_mode,
    )


def _compute_overall_da(forecast_points: list) -> float | None:
    """从 ForecastPoint 列表中汇总计算整体方向胜率"""
    valid = [p for p in forecast_points if p.direction_correct is not None]
    if not valid:
        return None
    return sum(1 for p in valid if p.direction_correct) / len(valid)


def _compute_valid_count(forecast_points: list) -> int:
    """计算有效方向判断的月份数"""
    return sum(1 for p in forecast_points if p.direction_correct is not None)


def _report_to_response(report) -> ForecastReportResponse:
    def _fp(p: ForecastPoint) -> ForecastPointSchema:
        return ForecastPointSchema(
            date=p.date,
            actual=p.actual,
            fitted=p.fitted,
            forecast=p.forecast,
            lower=p.lower,
            upper=p.upper,
            food_ring=p.food_ring,
            nonfood_ring=p.nonfood_ring,
            actual_direction=p.actual_direction,
            pred_direction=p.pred_direction,
            direction_correct=p.direction_correct,
        )

    def _yoy(p: YoYPoint) -> YoYPointSchema:
        return YoYPointSchema(date=p.date, yoy=p.yoy)

    def _cr(c: CandidateRanking) -> CandidateRankingSchema:
        return CandidateRankingSchema(
            rank=c.rank,
            food_exog=c.food_exog,
            nonfood_exog=c.nonfood_exog,
            rmse_mean=c.rmse_mean,
            rmse_std=c.rmse_std,
            direction_accuracy=c.direction_accuracy,
        )

    def _coef(c: CoefficientRow) -> CoefficientRowSchema:
        return CoefficientRowSchema(
            parameter=c.parameter, value=c.value, std_error=c.std_error, p_value=c.p_value, significance=c.significance
        )

    def _sfp(p: SubItemForecastPoint) -> SubItemForecastPointSchema:
        return SubItemForecastPointSchema(
            date=p.date, sub_item=p.sub_item, actual=p.actual, fitted=p.fitted, forecast=p.forecast
        )

    def _sm(m: SubItemMetrics) -> SubItemMetricsSchema:
        return SubItemMetricsSchema(
            sub_item=m.sub_item, rmse=m.rmse, direction_accuracy=m.direction_accuracy, valid_count=m.valid_count
        )

    metric_schema = None
    if report.metrics:
        metric_schema = ModelMetricsSchema(
            rmse=report.metrics.rmse,
            mae=report.metrics.mae,
            mape=report.metrics.mape,
            direction_accuracy=report.metrics.direction_accuracy,
        )

    return ForecastReportResponse(
        forecast=[_fp(p) for p in report.forecast],
        cpi_yoy=[_yoy(y) for y in report.cpi_yoy],
        metrics=metric_schema,
        candidate_rankings=[_cr(c) for c in (report.candidate_rankings or [])] if report.candidate_rankings else None,
        best_long_exog=report.best_long_exog,
        best_short_exog=report.best_short_exog,
        food_model_coefficients=[_coef(c) for c in report.food_model_coefficients],
        nonfood_model_coefficients=[_coef(c) for c in report.nonfood_model_coefficients],
        annual_growth=report.annual_growth,
        sub_item_forecasts=[_sfp(p) for p in (report.sub_item_forecasts or [])],
        sub_item_metrics=[_sm(m) for m in (report.sub_item_metrics or [])] if report.sub_item_metrics else None,
        direction_accuracy=_compute_overall_da(report.forecast),
        valid_count=_compute_valid_count(report.forecast),
    )


# ── 端点 ──────────────────────────────────────────────────────────────────────


@router.post("/upload-source")
@require_perm_async("macro_analysis:api:upload")
async def upload_source(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """上传 Excel 数据源，同时持久化到磁盘和数据库"""
    try:
        content = await file.read()
        # 持久化到磁盘（备份）
        _repository.save_to_disk(content)
        command = UploadSourceCommand(file_content=content, filename=file.filename or "upload.xlsx")
        _command_handler.handle_upload_source(command)
        # 持久化到数据库（主存储）
        _repository.save_to_db()
        return {"data": {"uploaded_filename": file.filename, "status": "ok"}, "error": None}
    except ValueError as e:
        # 格式/校验错误，直接返回友好消息
        logger.warning("上传数据源校验失败: %s", e)
        return {"data": None, "error": str(e)}
    except Exception as e:
        logger.exception("上传数据源失败")
        return {"data": None, "error": f"上传失败: {e}. 请确认Excel格式符合模板（第一行列名+数据，无额外注释行）"}


@router.get("/data-status")
async def check_data_status():
    """检查数据是否已加载（供前端刷新后恢复状态）。优先从数据库读取，其次磁盘。"""
    try:
        if _service.is_data_loaded:
            return {
                "data": {
                    "has_data": True,
                    "filename": _repository.filename,
                    "has_cached_result": _service.load_cached_result() is not None,
                },
                "error": None,
            }
        # 优先从数据库恢复
        if _repository.load_from_db():
            _service.load_data(_repository.dataframe)
            return {
                "data": {
                    "has_data": True,
                    "filename": _repository.filename,
                    "has_cached_result": _service.load_cached_result() is not None,
                },
                "error": None,
            }
        # 回退到磁盘恢复
        if _repository.has_disk_copy:
            if _repository.auto_load_from_disk():
                _service.load_data(_repository.dataframe)
                return {
                    "data": {
                        "has_data": True,
                        "filename": _repository.filename,
                        "has_cached_result": _service.load_cached_result() is not None,
                    },
                    "error": None,
                }
        return {"data": {"has_data": False, "filename": None, "has_cached_result": False}, "error": None}
    except Exception as e:
        return {"data": {"has_data": False, "filename": None, "has_cached_result": False}, "error": str(e)}


@router.get("/cached-result")
async def get_cached_result():
    """获取上一次缓存的预测结果（无需重新训练）"""
    try:
        if not _service.is_data_loaded:
            # 优先从数据库恢复，其次磁盘，再次 repository 中已有数据
            if not _repository.load_from_db() and not _repository.auto_load_from_disk():
                if _repository.dataframe is not None:
                    _service.load_data(_repository.dataframe)
                else:
                    return {"data": None, "error": "请先上传数据源"}
            else:
                _service.load_data(_repository.dataframe)

        report = _service.load_cached_result()
        if report is None:
            return {"data": None, "error": "暂无缓存结果，请先执行预测"}

        response = _report_to_response(report)
        return {"data": response, "error": None}
    except Exception as e:
        logger.exception("获取缓存结果失败")
        return {"data": None, "error": str(e)}


@router.get("/source-config")
async def get_source_config():
    """获取数据源配置"""
    try:
        result = _query_handler.handle_get_source_config(GetSourceConfigQuery())
        return {"data": result, "error": None}
    except Exception as e:
        return {"data": None, "error": str(e)}


@router.get("/available-columns")
async def get_available_columns():
    """获取可用数据列"""
    try:
        columns = _query_handler.handle_get_available_columns(GetAvailableColumnsQuery())
        return {"data": columns, "error": None}
    except Exception as e:
        return {"data": [], "error": str(e)}


@router.get("/runtime-config")
async def get_runtime_config():
    """获取运行时配置"""
    try:
        result = _query_handler.handle_get_runtime_config(GetRuntimeConfigQuery())
        return {"data": result, "error": None}
    except Exception as e:
        return {"data": None, "error": str(e)}


@router.post("/runtime-config")
@require_perm_async("macro_analysis:api:save")
async def save_runtime_config(config: MacroRuntimeConfigRequest, user: dict = Depends(get_current_user)):
    """保存并执行预测"""
    try:
        # 若 _service 中无数据，优先从数据库恢复，其次磁盘，再次 repository
        if not _service.is_data_loaded:
            if not _repository.load_from_db() and not _repository.auto_load_from_disk():
                if _repository.dataframe is not None:
                    logger.info("从 repository 恢复数据到 service")
                    _service.load_data(_repository.dataframe)
                else:
                    return {"data": None, "error": "请先上传数据源"}
            else:
                _service.load_data(_repository.dataframe)

        fc = _config_from_request(config)
        command = TrainAndForecastCommand(config=fc)
        report = _command_handler.handle_train_and_forecast(command)
        response = _report_to_response(report)
        return {"data": response, "error": None}
    except Exception as e:
        logger.exception("执行预测失败")
        return {"data": None, "error": str(e)}


@router.get("/report")
async def get_report():
    """获取预测报告（使用已保存的配置）"""
    try:
        if not _service.is_data_loaded:
            if not _repository.load_from_db() and not _repository.auto_load_from_disk():
                if _repository.dataframe is not None:
                    logger.info("从 repository 恢复数据到 service")
                    _service.load_data(_repository.dataframe)
                else:
                    return {"data": None, "error": "请先上传数据源并执行预测"}
            else:
                _service.load_data(_repository.dataframe)

        default_config = MacroForecastConfig()
        command = TrainAndForecastCommand(config=default_config)
        report = _command_handler.handle_train_and_forecast(command)
        response = _report_to_response(report)
        return {"data": response, "error": None}
    except Exception as e:
        logger.exception("获取报告失败")
        return {"data": None, "error": str(e)}


@router.get("/download-template")
async def download_template():
    """下载 Excel 数据模板（spring 三因子由后端自动生成，无需在模板中体现）"""
    try:
        import pandas as pd

        output = io.BytesIO()
        dates = pd.date_range("2015-01-31", periods=144, freq="M")

        template_data = {
            # === 必选列（CPI 三大核心指标） ===
            "cpi_ring": [pd.NA] * 144,
            "food_ring": [pd.NA] * 144,
            "non_food_ring": [pd.NA] * 144,
            # === 必选列（食品相关） ===
            "veg": [pd.NA] * 144,
            "pork": [pd.NA] * 144,
            "sow": [pd.NA] * 144,
            # === 必选列（宏观价格） ===
            "crb": [pd.NA] * 144,
            "crude": [pd.NA] * 144,
            "pmi": [pd.NA] * 144,
            # === 权重列（可选，可留空） ===
            "food_weight": [pd.NA] * 144,
            "pork_weight": [pd.NA] * 144,
            # === 新增可选外生变量（可留空，缺失不影响运行） ===
            "ppi_consumer": [pd.NA] * 144,
            "agri_input": [pd.NA] * 144,
            "m1": [pd.NA] * 144,
            "soi": [pd.NA] * 144,
            "coal": [pd.NA] * 144,
            "pig_grain": [pd.NA] * 144,
            "bond10y": [pd.NA] * 144,
        }
        df = pd.DataFrame(template_data, index=dates)
        df.index.name = "date"

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="CPI数据")
            ws = writer.sheets["CPI数据"]
            ws.column_dimensions["A"].width = 16
            for col in range(2, len(template_data) + 2):
                ws.column_dimensions[ws.cell(row=2, column=col).column_letter].width = 16
            ws.insert_rows(1)
            ws["A1"] = (
                "提示：春节因子(spring_pre/dur/post)和频率转换由系统自动处理。前9列为必选，后9列为可选（可留空）。food_weight为食品权重(%)。"
            )

        output.seek(0)
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=cpi_macro_template.xlsx"},
        )
    except Exception as e:
        logger.exception("下载模板失败")
        return {"data": None, "error": str(e)}
