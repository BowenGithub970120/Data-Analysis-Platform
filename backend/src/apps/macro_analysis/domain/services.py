"""宏观分析领域服务 — 封装 CPI 预测引擎（DIP 依赖倒置，通过端口注入基础设施）"""

# TODO: 消除 domain → infrastructure 延迟导入（已知技术债）
# L26: _get_sub_weight_cols() 延迟导入 SUB_WEIGHT_TO_ENDOG
# L106: _auto_spring() 延迟导入 generate_spring_factors
# 计划在 MacroAnalysisService 构造函数中通过 IMacroForecastEngine 端口注入

import ast
import logging
from pathlib import Path

import pandas as pd

from .entities import (
    CandidateRanking,
    CoefficientRow,
    ForecastPoint,
    ForecastReport,
    MacroForecastConfig,
    ModelMetrics,
    SubItemForecastPoint,
    SubItemMetrics,
    YoYPoint,
)
from .interfaces import IMacroForecastEngine, IResultCache

logger = logging.getLogger(__name__)


def _get_sub_weight_cols() -> list[str]:
    """获取子项权重列名列表（从 config 的 SUB_WEIGHT_TO_ENDOG 派生，避免硬编码重复）。"""
    from backend.src.apps.macro_analysis.infrastructure.cpi_engine.config import SUB_WEIGHT_TO_ENDOG

    return list(SUB_WEIGHT_TO_ENDOG.keys())


def _clear_exog_cache(cache_dir: str) -> None:
    """清除外生变量缓存文件，防止旧缓存（数据过期/步数不匹配）污染预测。

    当用户上传新 Excel 数据或调整 forecast_steps 后，旧的外生缓存
    可能行数不足（如旧缓存 5 行但需要 12 步），导致 forecast 全 NaN。
    """
    import glob as _glob

    pattern = str(Path(cache_dir) / "exog_*.pkl")
    removed = 0
    for f in _glob.glob(pattern):
        Path(f).unlink()
        removed += 1
    if removed > 0:
        logger.info("已清除 %d 个外生缓存文件 (%s)", removed, cache_dir)


class MacroAnalysisService:
    """CPI 预测领域服务（DIP：通过构造函数注入所有基础设施依赖）"""

    def __init__(self, engine: IMacroForecastEngine | None = None, result_cache: IResultCache | None = None):
        self._engine = engine  # 引擎由 composition root 注入
        self._data_loaded = False
        self._result_cache = result_cache

    # 子项权重列名列表（方案A sub_synthesis 模式用，从 config.SUB_WEIGHT_TO_ENDOG 派生）
    _SUB_WEIGHT_COLS = _get_sub_weight_cols()

    def load_data(self, df: pd.DataFrame, weight_df: pd.DataFrame | None = None):
        """加载数据到预测引擎（自动处理 spring 缺失和权重列提取）"""
        df = df.copy()

        # 1. 自动生成春节三因子（如果全为空或不存在）
        has_spring = all(
            c in df.columns and not df[c].isna().all() for c in ["spring_pre", "spring_dur", "spring_post"]
        )
        if not has_spring:
            spring_df = self._auto_spring(df)
            df["spring_pre"] = spring_df["spring_pre"]
            df["spring_dur"] = spring_df["spring_dur"]
            df["spring_post"] = spring_df["spring_post"]

        # 2. 自动提取 food_weight（如果有该列且含有效值）
        if "food_weight" in df.columns and not df["food_weight"].isna().all():
            weight_df = pd.DataFrame({"food_weight": df["food_weight"]}, index=df.index)
            df = df.drop(columns=["food_weight"])
            logger.info("已从数据中提取 food_weight 列")

        # 3. 自动提取 pork_weight（如果有该列且含有效值，暂存备用）
        if "pork_weight" in df.columns and not df["pork_weight"].isna().all():
            if weight_df is not None:
                weight_df["pork_weight"] = df["pork_weight"]
            else:
                weight_df = pd.DataFrame({"pork_weight": df["pork_weight"]}, index=df.index)
            df = df.drop(columns=["pork_weight"])
            logger.info("已从数据中提取 pork_weight 列")

        # 4. 自动提取食品子项权重（方案A sub_synthesis 模式用）
        for w_col in self._SUB_WEIGHT_COLS:
            if w_col in df.columns and not df[w_col].isna().all():
                if weight_df is not None:
                    weight_df[w_col] = df[w_col]
                else:
                    weight_df = pd.DataFrame({w_col: df[w_col]}, index=df.index)
                df = df.drop(columns=[w_col])
                logger.info("已从数据中提取子项权重列: %s", w_col)

        self._engine.load_data(df, weight_df)
        self._data_loaded = True

    def _auto_spring(self, df: pd.DataFrame) -> pd.DataFrame:
        """根据日期索引自动生成春节三因子（节前/节中/节后连续变量）。

        直接调用 spring_factors.generate_spring_factors，避免代码重复。
        """
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.spring_factors import (
            generate_spring_factors,
        )

        result = generate_spring_factors(df.index)
        logger.info("已自动生成 spring_pre/spring_dur/spring_post 三因子（连续变量）")
        return result

    @property
    def is_data_loaded(self) -> bool:
        return self._data_loaded

    def clear_model_cache(self):
        """清除旧模型缓存，避免磁盘堆积 — 通过 IResultCache 端口"""
        if self._result_cache:
            self._result_cache.clear_model_cache()

    def load_cached_result(self):
        """从缓存加载上一次的预测结果"""
        if self._result_cache:
            return self._result_cache.load()
        return None

    def _extract_coefficients(self, model) -> list[CoefficientRow]:
        """从训练的 SARIMAX 模型提取系数字典"""
        if model is None:
            return []
        coefs = []
        for param_name in model.params.index:
            sig = ""
            pv = model.pvalues.get(param_name, 1.0)
            if pv < 0.001:
                sig = "***"
            elif pv < 0.01:
                sig = "**"
            elif pv < 0.05:
                sig = "*"
            coefs.append(
                CoefficientRow(
                    parameter=str(param_name),
                    value=float(model.params[param_name]),
                    std_error=float(model.bse[param_name]) if param_name in model.bse else 0.0,
                    p_value=float(pv),
                    significance=sig,
                )
            )
        return coefs

    def run_forecast(self, config: MacroForecastConfig) -> ForecastReport:
        """执行预测流程"""
        if not self._data_loaded:
            raise ValueError("请先加载数据")

        engine = self._engine

        # 模型缓存目录（引擎自身需要，在 run_forecast 内按需计算）
        _cache_dir = str(Path(__file__).resolve().parents[4] / "data" / "cache")

        # 训练窗口：必须在 eval_all_candidate 之前设置，否则候选评估永远用全量数据
        engine.train_window_months = config.train_window_months
        engine.adf_alpha = config.adf_alpha
        engine.granger_alpha = config.granger_alpha
        engine.food_sub_mode = config.food_sub_mode
        if engine.train_window_months:
            logger.info("训练窗口: 最近 %d 个月", engine.train_window_months)
        else:
            logger.info("训练窗口: 全部历史数据")

        # 自动模式：先评估候选模型
        candidate_rankings = None
        best_long_exog = None
        best_short_exog = None
        is_long = config.forecast_type == "long"

        if config.mode == "auto":
            # 注入用户自定义参数
            engine.long_params = {
                "food": {
                    "order": config.long_food_order.to_order(),
                    "seasonal_order": config.long_food_seasonal.to_seasonal_order(),
                },
                "nonfood": {
                    "order": config.long_nonfood_order.to_order(),
                    "seasonal_order": config.long_nonfood_seasonal.to_seasonal_order(),
                },
            }
            engine.short_params = {
                "food": {
                    "order": config.short_food_order.to_order(),
                    "seasonal_order": config.short_food_seasonal.to_seasonal_order(),
                },
                "nonfood": {
                    "order": config.short_nonfood_order.to_order(),
                    "seasonal_order": config.short_nonfood_seasonal.to_seasonal_order(),
                },
            }

            ranking_df = engine.eval_all_candidate(is_long=is_long)
            candidate_rankings = []
            if not ranking_df.empty:
                for _, row in ranking_df.iterrows():
                    candidate_rankings.append(
                        CandidateRanking(
                            rank=int(row["综合排名"]),
                            food_exog=row["食品变量"],
                            nonfood_exog=row["非食品变量"],
                            rmse_mean=float(row["RMSE均值"]),
                            rmse_std=float(row["RMSE标准差"]),
                            direction_accuracy=float(row["方向胜率"]),
                        )
                    )
                best_row = ranking_df.iloc[0]
                best_selected = ast.literal_eval(best_row["食品变量"])
                engine.best_long_exog["food"] = best_selected
                engine.best_long_exog["nonfood"] = ast.literal_eval(best_row["非食品变量"])
                best_long_exog = best_selected
            else:
                # 候选评估失败，回退到默认外生变量
                logger.warning("候选模型评估无结果，使用默认外生变量")
        else:
            # 手动模式：直接用用户指定的外生变量
            if is_long:
                engine.best_long_exog["food"] = config.long_food_exog
                engine.best_long_exog["nonfood"] = config.long_nonfood_exog
            else:
                engine.best_short_exog["food"] = config.short_food_exog
                engine.best_short_exog["nonfood"] = config.short_nonfood_exog
            engine.best_short_exog["food"] = config.short_food_exog
            engine.best_short_exog["nonfood"] = config.short_nonfood_exog

        # ════════════════════════════════════════════════════════════
        # food_weight 处理：优先使用上传数据中的 food_weight，
        # 其次使用前端设置的值（默认 30）
        # ════════════════════════════════════════════════════════════
        if engine.food_weight is None or (
            isinstance(engine.food_weight, pd.Series) and (engine.food_weight == 30.0).all()
        ):
            engine.food_weight = pd.Series(float(config.food_weight), index=engine.data.index, name="food_weight")
            logger.info("使用前端配置的食品权重: %.1f%%", config.food_weight)

        # 注入 SARIMAX 参数（根据预测逻辑选择长期或短期参数集）
        if is_long:
            engine.long_params["food"]["order"] = config.long_food_order.to_order()
            engine.long_params["food"]["seasonal_order"] = config.long_food_seasonal.to_seasonal_order()
            engine.long_params["nonfood"]["order"] = config.long_nonfood_order.to_order()
            engine.long_params["nonfood"]["seasonal_order"] = config.long_nonfood_seasonal.to_seasonal_order()
        else:
            # 短期模型：将 short_params 注入 long_params（引擎只读 long_params 做训练/预测）
            engine.long_params["food"]["order"] = config.short_food_order.to_order()
            engine.long_params["food"]["seasonal_order"] = config.short_food_seasonal.to_seasonal_order()
            engine.long_params["nonfood"]["order"] = config.short_nonfood_order.to_order()
            engine.long_params["nonfood"]["seasonal_order"] = config.short_nonfood_seasonal.to_seasonal_order()

        logger.info("预测逻辑: %s", "长期" if is_long else "短期")

        # ════════════════════════════════════════════════════════════
        #  训练模型（优先命中缓存）
        # ════════════════════════════════════════════════════════════
        # 分阶段（staged）模式：_staged_models 不可序列化，跳过缓存直接训练
        if config.food_sub_mode in ("staged", "hw_synthesis", "hybrid"):
            logger.info("%s 模式：跳过模型缓存，直接训练", config.food_sub_mode)
            engine.train_long_model(end_date=None)
        else:
            cache_key = engine.compute_cache_key({})
            cache_hit = engine.load_model_cache(_cache_dir, cache_key)

            if cache_hit:
                logger.info("模型缓存命中，跳过训练 (key=%s...)", cache_key[:8])
                # 模型缓存命中但数据可能已更新（新Excel上传），
                # 清除旧外生缓存，确保 predict_exog_future 重新计算外生变量
                _clear_exog_cache(_cache_dir)
                # 方案A/B 缓存命中时仍需训练子项模型（缓存只存 food/nonfood SARIMAX）
                if config.food_sub_mode in ("sub_synthesis", "sub_exog"):
                    if not engine.sub_best_orders:
                        engine.grid_search_sub_orders()
                    if not engine.sub_models:
                        engine.train_sub_models()
                elif config.food_sub_mode == "hw_synthesis":
                    if not engine.hw_sub_params:
                        engine.grid_search_hw_params()
                    if not engine.hw_sub_models:
                        engine.train_sub_models_hw()
            else:
                logger.info("模型缓存未命中，开始训练 (key=%s...)", cache_key[:8])
                engine.train_long_model(end_date=None)
                engine.save_model_cache(_cache_dir, cache_key)

        # 预测外生变量
        exog_fut = engine.predict_exog_future(steps=config.forecast_steps)

        # 执行预测
        pred_df = engine.forecast_long_cpi(steps=config.forecast_steps, exog_fut=exog_fut)

        # 获取训练期拟合值（用于图表中的绿线）
        fitted_df = engine.get_prediction()

        # 构建 ForecastPoint 列表
        hist_data = engine.data
        # 列名归一化：引擎内部用 non_food_ring，API 层统一输出 nonfood_ring
        if "non_food_ring" in hist_data.columns and "nonfood_ring" not in hist_data.columns:
            hist_data = hist_data.rename(columns={"non_food_ring": "nonfood_ring"})
        if "non_food_ring" in pred_df.columns and "nonfood_ring" not in pred_df.columns:
            pred_df = pred_df.rename(columns={"non_food_ring": "nonfood_ring"})
        forecast_points = []

        # 历史部分（预测起点之前的日期）
        pred_start = pred_df.index.min()

        # 训练窗口截断：当设置了 train_window_months 时，
        # 历史数据只展示训练窗口内的日期（仅影响图表显示，不影响训练逻辑）
        window_cutoff = None
        if config.train_window_months:
            window_cutoff = pred_start - pd.DateOffset(months=config.train_window_months)

        for dt_idx in hist_data.index:
            if dt_idx >= pred_start:
                continue
            if window_cutoff is not None and dt_idx < window_cutoff:
                continue
            actual = None
            if "cpi_ring" in hist_data.columns:
                val = hist_data.loc[dt_idx, "cpi_ring"]
                if pd.notna(val):
                    actual = float(val)
            fitted = float(fitted_df.loc[dt_idx, "cpi_ring"]) if dt_idx in fitted_df.index else None
            # 历史期食品/非食品CPI
            food_val = (
                float(hist_data.loc[dt_idx, "food_ring"])
                if ("food_ring" in hist_data.columns and pd.notna(hist_data.loc[dt_idx, "food_ring"]))
                else None
            )
            nf_val = (
                float(hist_data.loc[dt_idx, "nonfood_ring"])
                if ("nonfood_ring" in hist_data.columns and pd.notna(hist_data.loc[dt_idx, "nonfood_ring"]))
                else None
            )
            # 跳过完全空白的日期（避免图表出现无意义的断点）
            if actual is None and fitted is None and food_val is None and nf_val is None:
                continue
            fp = ForecastPoint(
                date=dt_idx.strftime("%Y-%m-%d"),
                actual=actual,
                fitted=fitted,
                food_ring=food_val,
                nonfood_ring=nf_val,
            )
            forecast_points.append(fp)

        # 桥接：让最后拟合点也带上 forecast，绿线/橙线在边界处衔接
        for fp in reversed(forecast_points):
            if fp.fitted is not None:
                fp.forecast = fp.fitted
                break

        # 预测部分（含已公布实际值对比 + 食品/非食品分项 + 置信区间）
        for dt_idx in pred_df.index:
            actual = None
            if "cpi_ring" in hist_data.columns and dt_idx in hist_data.index:
                val = hist_data.loc[dt_idx, "cpi_ring"]
                if pd.notna(val):
                    actual = float(val)
            # 预测期内有实际值的月份：将 forecast 同时写入 fitted，
            # 让CPI拟合值（绿线）与实际值（蓝线）对齐到同一日期范围
            forecast_val_raw = pred_df.loc[dt_idx, "cpi_ring"]
            if pd.isna(forecast_val_raw):
                logger.warning("预测日期 %s 的 cpi_ring 为 NaN，跳过", dt_idx.strftime("%Y-%m-%d"))
                continue
            forecast_val = float(forecast_val_raw)
            fitted_val = None
            if dt_idx in fitted_df.index:
                fitted_raw = fitted_df.loc[dt_idx, "cpi_ring"]
                if pd.notna(fitted_raw):
                    fitted_val = float(fitted_raw)

            # NaN 安全：food_ring / nonfood_ring / lower / upper 缺失时用 None 兜底
            def _safe_float(key: str) -> float | None:
                if key in pred_df.columns:
                    v = pred_df.loc[dt_idx, key]
                    if pd.notna(v):
                        return float(v)
                return None

            fp = ForecastPoint(
                date=dt_idx.strftime("%Y-%m-%d"),
                actual=actual,
                fitted=fitted_val,
                forecast=forecast_val,
                food_ring=_safe_float("food_ring"),
                nonfood_ring=_safe_float("nonfood_ring"),
                lower=_safe_float("lower"),
                upper=_safe_float("upper"),
            )
            forecast_points.append(fp)

        # 同比数据
        cpi_yoy = []
        for dt_idx in pred_df.index:
            cpi_yoy.append(
                YoYPoint(
                    date=dt_idx.strftime("%Y-%m-%d"),
                    yoy=float(pred_df.loc[dt_idx, "cpi_yoy"]),
                )
            )

        # ════════════════════════════════════════════════════════════
        #  方向判断：逐月比较 actual vs forecast 的涨跌方向
        # ════════════════════════════════════════════════════════════
        forecast_points = _compute_direction(forecast_points)

        # 模型系数
        food_coefficients = self._extract_coefficients(engine.model_food_long)
        nonfood_coefficients = self._extract_coefficients(engine.model_nonfood_long)

        # ════════════════════════════════════════════════════════════
        #  子项预测与评估（方案B需要子项模型，方案A用于独立图表展示）
        # ════════════════════════════════════════════════════════════
        SUB_ENDOG_LABELS = {
            "food_oil_ring": "食用油",
            "food_meat_ring": "畜肉",
            "food_pork_ring": "猪肉",
            "food_egg_ring": "蛋类",
            "food_veg_ring": "鲜菜",
            "food_fruit_ring": "鲜果",
            "food_aquatic_ring": "水产品",
            "food_grain_ring": "粮食",
            "food_dairy_ring": "奶类",
            "food_tobacco_ring": "烟酒",
        }
        sub_item_forecasts = []
        sub_item_metrics_list = []

        try:
            if engine.food_sub_mode == "hw_synthesis":
                if not engine.hw_sub_params:
                    engine.grid_search_hw_params()
                if not engine.hw_sub_models:
                    engine.train_sub_models_hw()
            else:
                engine.grid_search_sub_orders()
                engine.train_sub_models()

            # 子项回溯评估
            eval_df = engine.eval_sub_items()
            if not eval_df.empty:
                for _, row in eval_df.iterrows():
                    sub_item_metrics_list.append(
                        SubItemMetrics(
                            sub_item=SUB_ENDOG_LABELS.get(row["子项"], row["子项"]),
                            rmse=row["RMSE"],
                            direction_accuracy=row["方向胜率"],
                            valid_count=row["有效预测数"],
                        )
                    )

            # 子项预测
            sub_pred_df = engine.forecast_with_sub_items(steps=config.forecast_steps, exog_fut=exog_fut)

            # 历史拟合值
            if engine.food_sub_mode == "hw_synthesis":
                # HW 模式：从 hw_sub_models 提取 fittedvalues
                for endog_col, label in SUB_ENDOG_LABELS.items():
                    model = engine.hw_sub_models.get(endog_col)
                    if model is None:
                        continue
                    fv = model.fittedvalues
                    for dt_idx in fv.index:
                        if dt_idx not in hist_data.index:
                            continue
                        actual_val = hist_data.loc[dt_idx, endog_col] if endog_col in hist_data.columns else None
                        if actual_val is not None and pd.isna(actual_val):
                            actual_val = None
                        sub_item_forecasts.append(
                            SubItemForecastPoint(
                                date=dt_idx.strftime("%Y-%m-%d"),
                                sub_item=label,
                                actual=float(actual_val) if actual_val is not None and pd.notna(actual_val) else None,
                                fitted=float(fv.loc[dt_idx]) if dt_idx in fv.index else None,
                            )
                        )
            elif engine.food_sub_mode == "hybrid":
                # hybrid 模式：从 hybrid_sub_models 提取 fittedvalues
                for endog_col, label in SUB_ENDOG_LABELS.items():
                    model = engine.hybrid_sub_models.get(endog_col)
                    if model is None:
                        continue
                    fv = model.fittedvalues
                    for dt_idx in fv.index:
                        if dt_idx not in hist_data.index:
                            continue
                        actual_val = hist_data.loc[dt_idx, endog_col] if endog_col in hist_data.columns else None
                        if actual_val is not None and pd.isna(actual_val):
                            actual_val = None
                        sub_item_forecasts.append(
                            SubItemForecastPoint(
                                date=dt_idx.strftime("%Y-%m-%d"),
                                sub_item=label,
                                actual=float(actual_val) if actual_val is not None and pd.notna(actual_val) else None,
                                fitted=float(fv.loc[dt_idx]) if dt_idx in fv.index else None,
                            )
                        )
            else:
                # SARIMAX 模式：从 sub_models 提取 fittedvalues
                for endog_col, label in SUB_ENDOG_LABELS.items():
                    model = engine.sub_models.get(endog_col)
                    if model is None:
                        continue
                    fv = model.fittedvalues
                    for dt_idx in fv.index:
                        if dt_idx not in hist_data.index:
                            continue
                        actual_val = hist_data.loc[dt_idx, endog_col] if endog_col in hist_data.columns else None
                        if actual_val is not None and pd.isna(actual_val):
                            actual_val = None
                        sub_item_forecasts.append(
                            SubItemForecastPoint(
                                date=dt_idx.strftime("%Y-%m-%d"),
                                sub_item=label,
                                actual=float(actual_val) if actual_val is not None and pd.notna(actual_val) else None,
                                fitted=float(fv.loc[dt_idx]) if dt_idx in fv.index else None,
                            )
                        )

            # 未来预测
            for dt_idx in sub_pred_df.index:
                for endog_col, label in SUB_ENDOG_LABELS.items():
                    if endog_col in sub_pred_df.columns:
                        val = sub_pred_df.loc[dt_idx, endog_col]
                        if pd.notna(val):
                            sub_item_forecasts.append(
                                SubItemForecastPoint(
                                    date=dt_idx.strftime("%Y-%m-%d"),
                                    sub_item=label,
                                    forecast=float(val),
                                )
                            )
        except Exception as e:
            logger.warning("子项预测失败: %s", e)

        # 计算评估指标
        metrics = ModelMetrics()

        # 从预测结果 DataFrame 的 attrs 中提取全年累计涨幅
        annual_growth = pred_df.attrs.get("total_growth", None) if hasattr(pred_df, "attrs") else None

        report = ForecastReport(
            forecast=forecast_points,
            cpi_yoy=cpi_yoy,
            metrics=metrics,
            candidate_rankings=candidate_rankings,
            best_long_exog=best_long_exog or config.long_food_exog,
            best_short_exog=best_short_exog or config.short_food_exog,
            food_model_coefficients=food_coefficients,
            nonfood_model_coefficients=nonfood_coefficients,
            annual_growth=annual_growth,
            sub_item_forecasts=sub_item_forecasts,
            sub_item_metrics=sub_item_metrics_list if sub_item_metrics_list else None,
        )

        # 预测结果持久化 — 通过 IResultCache 端口
        if self._result_cache:
            self._result_cache.save(report)
        return report


# ── 方向判断工具函数 ──────────────────────────────────────────────────────────


def _dir_tag(val: float | None) -> str | None:
    """将环比数值映射为方向标签"""
    if val is None:
        return None
    if val > 0:
        return "up"
    if val < 0:
        return "down"
    return "flat"


def _compute_direction(points: list[ForecastPoint]) -> list[ForecastPoint]:
    """为同时有 actual 和预测值（forecast优先，否则fitted）的 ForecastPoint 计算方向判断"""
    for fp in points:
        if fp.actual is None:
            continue
        pred = fp.forecast if fp.forecast is not None else fp.fitted
        if pred is None:
            continue
        fp.actual_direction = _dir_tag(fp.actual)
        fp.pred_direction = _dir_tag(pred)
        fp.direction_correct = fp.actual_direction == fp.pred_direction
    return points
