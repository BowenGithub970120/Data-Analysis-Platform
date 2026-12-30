"""
行情洞察 — 训练执行 / 状态管理 / 用户状态持久化子路由
======================================================
从 market_insight_router.py 拆分而来。包含所有涉及训练锁、
状态缓存、跨会话用户状态的端点。

端点清单：
  GET  /report                          生成行情洞察报告（主训练端点）
  GET  /model-results                   获取每模型最新训练结果
  GET  /training-progress               查询模型训练进度
  GET  /training-status                 查询当前用户训练状态
  POST /training-status/clear           手动清理训练锁
  GET  /user-state                      获取用户 Insight 页面持久化状态
  POST /user-state                      保存用户 Insight 页面持久化状态
  DELETE /user-state                    清除用户 Insight 缓存
  GET  /diagnostics-bootstrap           对诊断残差执行 Bootstrap 重采样
"""

from __future__ import annotations

import json
import logging
import time as _time

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.apps.market_insight.api.routers._insight_helpers import (
    UserStateRequest,
    _clear_training_lock,
    _load_state_from_disk,
    _read_training_lock,
    _save_state_to_disk,
    _state_cache,
    _write_training_lock,
)
from backend.src.apps.market_insight.application.service import (
    MarketInsightService,
    get_market_insight_service,
)
from backend.src.shared.core.auth import (
    get_current_user as _get_current_user,  # noqa: F401  # 用于 /report 等需要"原样 dict"传递的端点
)
from backend.src.shared.core.permissions import require_perm

logger = logging.getLogger(__name__)

router = APIRouter()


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


# ── 模型结果 & 训练进度查询 ─────────────────────────────────────────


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


# ── 训练锁 / 状态查询 ─────────────────────────────────────────────────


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
@require_perm("market_insight:training-status:clear")
def clear_training_status(current_user=Depends(_get_current_user)):
    """手动清理训练锁（前端兜底：心跳超时或用户主动重置时调用）。"""
    user_id = current_user.get("sub") or current_user.get("user_id") or current_user.get("id")
    if user_id:
        _clear_training_lock(user_id)
    return {"data": {"cleared": True}}


# ── 用户状态 CRUD ─────────────────────────────────────────────────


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
@require_perm("market_insight:user-state:save")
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
@require_perm("market_insight:user-state:clear")
def clear_user_state(current_user=Depends(_get_current_user)):
    """清除当前用户的 Insight 缓存（内存 + 磁盘文件）。"""
    import os

    from backend.src.apps.market_insight.api.routers._insight_helpers import (
        _STATE_FILE,
        _state_file_lock,
    )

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
        logger.exception("Unexpected error in execution_state_router")

    return {"ok": True, "deleted": True}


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
    from backend.src.apps.market_insight.domain.analysis_engine.diagnostics import (
        bootstrap_residuals as _bootstrap,
    )
    from backend.src.apps.market_insight.domain.constants import _json_safe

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
        pred_series = pd.Series(pred_values_trimmed, index=idx_vals)
    else:
        # 无显式预测值：用 residuals 的最后 horizon 个点作为"预测基准"的噪声源
        pred_series = pd.Series([0.0] * horizon, index=list(range(horizon)))

    # ── 调用 Bootstrap ────────────────────────────────────────────
    result = _bootstrap(
        residuals=residuals,
        pred_series=pred_series,
        model_key=model_key,
        horizon=horizon,
        n_iterations=n_iterations,
        recursive=recursive,
    )

    return {"data": _json_safe(result), "error": None}
