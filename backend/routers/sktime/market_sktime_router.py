# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.core.auth import get_current_user
from backend.core.dependencies import check_sktime_permission, extract_request_context
from backend.core.safe_api import safe_api_call
from backend.routers.sktime.sktime_schema import (
    SktimeAnalyzeRequest,
    SktimeBiasReviewUpdateRequest,
    SktimeChartRequest,
    SktimeImpulseRequest,
    SktimeImpulseScenarioSaveRequest,
    SktimeMarketDataRequest,
    SktimePredictRequest,
    SktimePreprocessRequest,
    SktimeProjectSeriesRequest,
    SktimeProjectSourceTestRequest,
    SktimeTemplateSaveRequest,
    SktimeTrainRequest,
    SktimeVersionUpdateRequest,
)
from backend.src.apps.market_data.infrastructure.market_sktime_service import market_sktime_service

router = APIRouter(prefix="/api/v1/market-sktime", tags=["market-sktime"], dependencies=[Depends(get_current_user)])


@router.get("/overview")
def get_market_sktime_overview(identity=Depends(check_sktime_permission("sktime:view"))):
    return {"data": market_sktime_service.get_overview()}


@router.get("/health")
def get_market_sktime_health(identity=Depends(check_sktime_permission("sktime:view"))):
    return {"data": market_sktime_service.get_health_status()}


@router.get("/models")
def get_market_sktime_models(identity=Depends(check_sktime_permission("sktime:view"))):
    return {"data": market_sktime_service.get_model_list()}


@router.get("/models/catalog")
def get_market_sktime_catalog(identity=Depends(check_sktime_permission("sktime:view"))):
    return {"data": market_sktime_service.get_model_catalog()}


@router.post("/project-series/preview")
def preview_project_series(
    payload: SktimeProjectSeriesRequest,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        return {
            "data": market_sktime_service.preview_project_series(
                source_key=payload.source_key,
                field=payload.field,
                exogenous_fields=payload.exogenous_fields,
                symbol=payload.symbol,
                start_date=payload.start_date,
                end_date=payload.end_date,
                frequency=payload.frequency,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        # 数据未初始化时返回友好提示，而非 400（前端收到 error 不为 null 则显示错误消息）
        return {"data": None, "error": str(exc), "data_not_ready": True}


@router.get("/models/{model_key}/schema")
def get_market_sktime_model_schema(model_key: str, identity=Depends(check_sktime_permission("sktime:view"))):
    try:
        return {"data": market_sktime_service.get_model_schema(model_key)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="模型不存在") from exc


@router.post("/project-series/test-source")
def test_project_series_source(
    payload: SktimeProjectSourceTestRequest,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        return {
            "data": market_sktime_service.test_project_source(
                source_key=payload.source_key,
                symbol=payload.symbol,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/project-series")
def fetch_project_series(
    payload: SktimeProjectSeriesRequest,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        return {
            "data": market_sktime_service.get_project_series(
                source_key=payload.source_key,
                field=payload.field,
                exogenous_fields=payload.exogenous_fields,
                symbol=payload.symbol,
                start_date=payload.start_date,
                end_date=payload.end_date,
                frequency=payload.frequency,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/market-data")
def fetch_market_series(
    payload: SktimeMarketDataRequest,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        return {
            "data": market_sktime_service.get_market_data(
                source=payload.source,
                symbol=payload.symbol,
                start_date=payload.start_date,
                end_date=payload.end_date,
                frequency=payload.frequency,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/preprocess")
def preprocess_market_sktime_series(
    payload: SktimePreprocessRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:train")),
):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.preprocess_series(
                dataset_name=payload.dataset_name,
                series_name=payload.series_name,
                timestamps=payload.timestamps,
                values=payload.values,
                frequency=payload.frequency,
                fill_method=payload.fill_method,
                difference_order=payload.difference_order,
                request_context=extract_request_context(request, identity),
            ),
            error_msg="sktime 预处理失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/train")
def train_market_sktime_model(
    payload: SktimeTrainRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:train")),
):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.train_model(
                dataset_name=payload.dataset_name,
                series_name=payload.series_name,
                timestamps=payload.timestamps,
                values=payload.values,
                model_name=payload.model_name,
                frequency=payload.frequency,
                forecast_horizon=payload.forecast_horizon,
                hyperparams=payload.hyperparams,
                exogenous=payload.exogenous,
                request_context=extract_request_context(request, identity),
            ),
            error_msg="sktime 模型训练失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/predict")
def predict_market_sktime(
    payload: SktimePredictRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:predict")),
):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.predict(
                model_id=payload.model_id,
                horizon=payload.horizon,
                future_exogenous=payload.future_exogenous,
                request_context=extract_request_context(request, identity),
            ),
            error_msg="sktime 预测失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/impulse")
def impulse_market_sktime(
    payload: SktimeImpulseRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:predict")),
):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.impulse_analysis(
                model_id=payload.model_id,
                horizon=payload.horizon,
                shock_name=payload.shock_name,
                shock_type=payload.shock_type,
                shock_value=payload.shock_value,
                shock_field=payload.shock_field,
                shock_strategy=payload.shock_strategy,
                shock_periods=payload.shock_periods,
                future_exogenous=payload.future_exogenous,
                request_context=extract_request_context(request, identity),
            ),
            error_msg="sktime 脉冲分析失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/visualize")
def visualize_market_sktime(payload: SktimeChartRequest, identity=Depends(check_sktime_permission("sktime:view"))):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.build_chart_payload(payload.prediction_id),
            error_msg="sktime 可视化数据生成失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze")
def analyze_market_sktime(
    payload: SktimeAnalyzeRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:train")),
):
    try:
        result = safe_api_call(
            lambda: market_sktime_service.submit_analyze_task(
                dataset_name=payload.dataset_name,
                series_name=payload.series_name,
                timestamps=payload.timestamps,
                values=payload.values,
                model_key=payload.model_key,
                frequency=payload.frequency,
                forecast_horizon=payload.forecast_horizon,
                params=payload.params,
                exogenous=payload.exogenous,
                backtest_config=payload.backtest_config,
                benchmark_model_keys=payload.benchmark_model_keys,
                model_keys=payload.model_keys,
                seasonality_detected=payload.seasonality_detected,
                request_context=extract_request_context(request, identity),
            ),
            error_msg="sktime 分析失败",
            reraise=(HTTPException, ValueError),
        )
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/impulse-scenarios")
def list_market_sktime_impulse_scenarios(
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    return {"data": market_sktime_service.list_impulse_scenarios(extract_request_context(request, identity))}


@router.post("/impulse-scenarios")
def save_market_sktime_impulse_scenario(
    payload: SktimeImpulseScenarioSaveRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:template:save")),
):
    try:
        return {
            "data": market_sktime_service.save_impulse_scenario(
                name=payload.name,
                model_key=payload.model_key,
                visibility=payload.visibility,
                params=payload.params,
                request_context=extract_request_context(request, identity),
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/templates")
def list_market_sktime_templates(
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    return {"data": market_sktime_service.list_templates(extract_request_context(request, identity))}


@router.post("/templates")
def save_market_sktime_template(
    payload: SktimeTemplateSaveRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:template:save")),
):
    try:
        return {
            "data": market_sktime_service.save_template(
                name=payload.name,
                model_key=payload.model_key,
                params=payload.params,
                visibility=payload.visibility,
                request_context=extract_request_context(request, identity),
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks/{task_id}")
def get_market_sktime_task(
    task_id: str,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        task = market_sktime_service.get_task(task_id)
        request_context = extract_request_context(request, identity)
        if request_context.get("user_id") and task.get("user_id") not in {None, request_context.get("user_id")}:
            raise HTTPException(status_code=403, detail="无权访问该任务")
        tenant_id = request_context.get("tenant_id")
        if tenant_id and task.get("tenant_id") not in {None, tenant_id}:
            raise HTTPException(status_code=403, detail="无权访问该任务")
        return {"data": task}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/results/{result_id}")
def get_market_sktime_result(
    result_id: str,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        result = market_sktime_service.get_result(result_id)
        request_context = extract_request_context(request, identity)
        owner_user_id = None
        owner_tenant_id = None
        if result.get("task_id"):
            try:
                task = market_sktime_service.get_task(str(result.get("task_id")))
                owner_user_id = task.get("user_id")
                owner_tenant_id = task.get("tenant_id")
            except ValueError:
                owner_user_id = None
                owner_tenant_id = None
        current_user_id = request_context.get("user_id")
        current_tenant_id = request_context.get("tenant_id")
        if current_user_id and owner_user_id not in {None, current_user_id}:
            raise HTTPException(status_code=403, detail="无权访问该结果")
        if current_tenant_id and owner_tenant_id not in {None, current_tenant_id}:
            raise HTTPException(status_code=403, detail="无权访问该结果")
        return {"data": result}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/results/{result_id}/export/{artifact_key}")
def export_market_sktime_result(
    result_id: str,
    artifact_key: str,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        result = market_sktime_service.get_result(result_id)
        request_context = extract_request_context(request, identity)
        owner_user_id = None
        owner_tenant_id = None
        if result.get("task_id"):
            try:
                task = market_sktime_service.get_task(str(result.get("task_id")))
                owner_user_id = task.get("user_id")
                owner_tenant_id = task.get("tenant_id")
            except ValueError:
                owner_user_id = None
                owner_tenant_id = None
        current_user_id = request_context.get("user_id")
        current_tenant_id = request_context.get("tenant_id")
        if current_user_id and owner_user_id not in {None, current_user_id}:
            raise HTTPException(status_code=403, detail="无权导出该结果")
        if current_tenant_id and owner_tenant_id not in {None, current_tenant_id}:
            raise HTTPException(status_code=403, detail="无权导出该结果")
        export_payload = market_sktime_service.export_result_artifact(result_id, artifact_key)
        headers = {"Content-Disposition": f"attachment; filename={export_payload['filename']}"}
        return Response(
            content=export_payload["content"],
            media_type=export_payload["content_type"],
            headers=headers,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/results/{result_id}/versions")
def list_market_sktime_versions(
    result_id: str,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        result = market_sktime_service.get_result(result_id)
        request_context = extract_request_context(request, identity)
        owner_user_id = None
        owner_tenant_id = None
        if result.get("task_id"):
            try:
                task = market_sktime_service.get_task(str(result.get("task_id")))
                owner_user_id = task.get("user_id")
                owner_tenant_id = task.get("tenant_id")
            except ValueError:
                owner_user_id = None
                owner_tenant_id = None
        current_user_id = request_context.get("user_id")
        current_tenant_id = request_context.get("tenant_id")
        if current_user_id and owner_user_id not in {None, current_user_id}:
            raise HTTPException(status_code=403, detail="无权访问该结果版本")
        if current_tenant_id and owner_tenant_id not in {None, current_tenant_id}:
            raise HTTPException(status_code=403, detail="无权访问该结果版本")
        return {"data": market_sktime_service.list_versions(result_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/results/{result_id}/versions/{version_id}")
def update_market_sktime_version(
    result_id: str,
    version_id: str,
    payload: SktimeVersionUpdateRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:template:save")),
):
    try:
        return {
            "data": market_sktime_service.update_version(
                result_id,
                version_id,
                payload.model_dump(exclude_none=True),
                extract_request_context(request, identity),
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/results/{result_id}/bias-reviews")
def list_market_sktime_bias_reviews(
    result_id: str,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:view")),
):
    try:
        result = market_sktime_service.get_result(result_id)
        request_context = extract_request_context(request, identity)
        owner_user_id = None
        owner_tenant_id = None
        if result.get("task_id"):
            try:
                task = market_sktime_service.get_task(str(result.get("task_id")))
                owner_user_id = task.get("user_id")
                owner_tenant_id = task.get("tenant_id")
            except ValueError:
                owner_user_id = None
                owner_tenant_id = None
        current_user_id = request_context.get("user_id")
        current_tenant_id = request_context.get("tenant_id")
        if current_user_id and owner_user_id not in {None, current_user_id}:
            raise HTTPException(status_code=403, detail="无权访问该复盘记录")
        if current_tenant_id and owner_tenant_id not in {None, current_tenant_id}:
            raise HTTPException(status_code=403, detail="无权访问该复盘记录")
        return {"data": market_sktime_service.list_bias_reviews(result_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/bias-reviews/{review_id}")
def update_market_sktime_bias_review(
    review_id: str,
    payload: SktimeBiasReviewUpdateRequest,
    request: Request,
    identity=Depends(check_sktime_permission("sktime:template:save")),
):
    try:
        return {
            "data": market_sktime_service.update_bias_review(
                review_id,
                payload.model_dump(exclude_none=True),
                extract_request_context(request, identity),
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
