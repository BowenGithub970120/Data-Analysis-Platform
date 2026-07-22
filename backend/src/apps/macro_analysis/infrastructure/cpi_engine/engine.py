"""CPI预测引擎 — 聚合器（DDD 应用层入口）

CPICpiForecast 类作为状态持有者，所有计算委托给 infrastructure/cpi_engine/ 子模块。
保持与原始 domain/cpi_forecast_engine.py 100% API 兼容。
"""

import logging
import warnings
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

from .config import (
    BEST_LONG_EXOG,
    BEST_SHORT_EXOG,
    FOOD_CANDIDATE,
    LONG_PARAMS,
    NONFOOD_CANDIDATE,
    SHORT_PARAMS,
    SPRING_TABLE,
    STAGED_LONG_EXOG,
    STAGED_SHORT_EXOG,
    STAGED_WINDOW_CONFIG,
    SUB_ENDOG_MAP,
    SUB_EXOG_FALLBACK,
    SUB_ORDER_GRID,
)

warnings.filterwarnings("ignore")


class CPICpiForecast:
    """东吴证券2026.04 CPI量化预测模型 — 聚合器。

    修复版相较于原始代码的改进：
      1. [关键] 短期模型差分错误：SARIMAX 内部处理d/D参数
      2. [关键] 外生变量差分-滞后顺序：先差分再滞后
      3. [关键] 预测阶段外生变量差分连接历史序列
      4. [次要] 基准模型SARIMAX参数展开写法改为显式传参

    所有逻辑委托给 infrastructure/cpi_engine/ 下的子模块。
    """

    # 春节日期查询表（向后兼容旧代码引用）
    _SPRING_TABLE = SPRING_TABLE

    def __init__(self):
        # ========== 研报固定SARIMAX参数（不可修改，逐字复制） ==========
        self.long_params = LONG_PARAMS
        self.short_params = SHORT_PARAMS

        # ========== 候选外生变量组合（春节三连续因子） ==========
        self.food_candidate = [list(c) for c in FOOD_CANDIDATE]
        self.nonfood_candidate = [list(c) for c in NONFOOD_CANDIDATE]

        # ========== 最优外生变量组合默认值 ==========
        self.best_long_exog = {k: list(v) for k, v in BEST_LONG_EXOG.items()}
        self.best_short_exog = {k: list(v) for k, v in BEST_SHORT_EXOG.items()}

        # ========== 实例状态 ==========
        self.data = None
        self.data_raw = None
        self.food_weight = None
        self.stationarity = {}
        self.model_food_long = None
        self.model_nonfood_long = None
        self.train_end_date = None  # 训练数据最后日期，用于确定预测起点
        self.train_window_months = None  # None/0 表示用全部历史；否则仅最近 N 个月
        self.adf_alpha = 0.05  # ADF 单位根检验显著性水平
        self.granger_alpha = 0.15  # 格兰杰因果检验显著性水平（0.15 放宽筛选，增加候选组合）
        self.sub_best_orders = {}  # 子项 order 网格搜索结果
        self.sub_models = {}  # 子项 SARIMAX 模型缓存
        self.sub_weights = {}  # 子项权重（方案A合成用）
        self._sub_exog_cols = None  # 方案B：子项预测列名（用于 food_ring 外生变量）
        self.food_sub_mode = "hybrid"  # 食品子项建模模式（由 services 层注入）
        self._staged_models = None  # 分阶段训练结果
        self._staged_fusion_weights = None  # 分阶段融合权重
        self.hw_sub_models = {}  # {endog_col: HoltWintersResults | None}
        self.hw_sub_params = {}  # {endog_col: {trend, seasonal, ...}}
        self.sub_model_types = {}  # {endog_col: "sarimax" | "hw"} — hybrid 模式用
        self.hybrid_sub_models = {}  # {endog_col: SARIMAX | HoltWinters | None} — hybrid 模式用

    # ═══════════════════════════════════════════════════════════════
    #  数据加载与预处理
    # ═══════════════════════════════════════════════════════════════

    def load_data(self, df: pd.DataFrame, weight_df: pd.DataFrame = None, adf_alpha: float = 0.05):
        """加载原始数据并完成预处理全流程。

        Parameters
        ----------
        df : pd.DataFrame
            原始数据 DataFrame
        weight_df : pd.DataFrame, optional
            食品权重 DataFrame
        adf_alpha : float
            ADF 单位根检验显著性水平
        """
        from .data_preprocessor import load_data as dp_load_data

        self.data, self.data_raw, self.food_weight, self.stationarity, self.sub_weights = dp_load_data(
            df, weight_df, adf_alpha=self.adf_alpha
        )

    # ═══════════════════════════════════════════════════════════════
    #  格兰杰因果检验
    # ═══════════════════════════════════════════════════════════════

    def granger_test(self, maxlag: int = 12, alpha: float = 0.1):
        """公开的格兰杰因果检验（供外部调用 / 报告展示）。

        Parameters
        ----------
        maxlag : int
            最大滞后阶数，默认 12
        alpha : float
            显著性阈值，默认 0.1

        Returns
        -------
        tuple[pd.DataFrame, pd.DataFrame]
            (food_res, nonfood_res)
        """
        from .granger import granger_test_report

        return granger_test_report(self.data_raw, maxlag=maxlag, alpha=alpha)

    # ═══════════════════════════════════════════════════════════════
    #  候选外生变量组合评估
    # ═══════════════════════════════════════════════════════════════

    def eval_all_candidate(
        self, start: str = "2023-01-01", end: str = "2025-12-31", is_long: bool = True
    ) -> pd.DataFrame:
        """评估候选外生变量组合。

        长期模型：滑动窗口评估；
        短期模型：滚动 1 步前瞻。

        Parameters
        ----------
        start : str
            评估起始日期
        end : str
            评估结束日期
        is_long : bool
            True=长期评估，False=短期评估
        granger_alpha : float
            格兰杰因果检验的显著性阈值

        Returns
        -------
        pd.DataFrame
            综合排名结果
        """
        from .evaluator import evaluate_all_candidates

        return evaluate_all_candidates(
            data=self.data,
            data_raw=self.data_raw,
            food_weight=self.food_weight,
            food_candidate=self.food_candidate,
            nonfood_candidate=self.nonfood_candidate,
            long_params=self.long_params,
            short_params=self.short_params,
            train_window_months=self.train_window_months,
            is_long=is_long,
            start=start,
            end=end,
            granger_alpha=self.granger_alpha,
        )

    # ═══════════════════════════════════════════════════════════════
    #  子项 order 网格搜索
    # ═══════════════════════════════════════════════════════════════

    def grid_search_sub_orders(self) -> dict:
        """对 6 个食品子项执行 order 网格搜索，寻找各自最优的 SARIMAX 参数。

        以外生变量 + 春节三因子作为固定 exog，遍历 96 种 order 组合，
        以 BIC 最小化为准则选取最优参数。

        Returns
        -------
        dict
            {endog_col: {order, seasonal_order, bic, aic, ...}, ...}
        """
        from .sarimax import grid_search_order as gso

        data = self.data
        spring_cols = ["spring_pre", "spring_dur", "spring_post"]
        results = {}

        logger.info("=" * 60)
        logger.info("食品子项 SARIMAX order 网格搜索")
        logger.info("=" * 60)

        for endog_col, exog_col in SUB_ENDOG_MAP.items():
            if endog_col not in data.columns:
                logger.warning("  跳过 %s: 数据中不存在该列", endog_col)
                continue
            # 外生变量列名回退（如 veg28 → veg）
            resolved_exog = exog_col
            if exog_col not in data.columns:
                fallback = SUB_EXOG_FALLBACK.get(exog_col)
                if fallback and fallback in data.columns:
                    logger.info("  %s: 外生变量 %s 不存在，回退至 %s", endog_col, exog_col, fallback)
                    resolved_exog = fallback
                else:
                    logger.warning("  跳过 %s: 外生变量 %s 不存在", endog_col, exog_col)
                    continue

            exog_cols = [c for c in spring_cols + [resolved_exog] if c in data.columns]
            result = gso(
                data,
                endog_col=endog_col,
                exog_cols=exog_cols,
                p_range=SUB_ORDER_GRID["p_range"],
                d_range=SUB_ORDER_GRID["d_range"],
                q_range=SUB_ORDER_GRID["q_range"],
                P_range=SUB_ORDER_GRID["P_range"],
                D_range=SUB_ORDER_GRID["D_range"],
                Q_range=SUB_ORDER_GRID["Q_range"],
                s=SUB_ORDER_GRID["s"],
            )
            results[endog_col] = result

        self.sub_best_orders = results

        # 汇总报告
        logger.info("-" * 60)
        logger.info("网格搜索汇总：")
        logger.info("-" * 60)
        for col, r in results.items():
            if r["order"]:
                logger.info(
                    "  %-20s | order=%-12s | seasonal=%s | BIC=%.2f",
                    col,
                    str(r["order"]),
                    str(r["seasonal_order"]),
                    r["bic"],
                )
            else:
                logger.info("  %-20s | 无有效模型", col)
        logger.info("-" * 60)

        return results

    def train_sub_models(self) -> dict:
        """训练 6 个食品子项 SARIMAX 模型。

        使用 grid_search_sub_orders 选出的最优参数，
        以外生变量 + 春节三因子作为 exog 进行训练。

        Returns
        -------
        dict
            {endog_col: SARIMAXResultsWrapper or None}
        """
        from .sarimax import train_sub_models as tsm

        if not self.sub_best_orders:
            self.grid_search_sub_orders()

        self.sub_models = tsm(
            data=self.data,
            sub_orders=self.sub_best_orders,
            sub_endog_map=SUB_ENDOG_MAP,
        )
        return self.sub_models

    def eval_sub_items(self, start: str = "2023-01-01", end: str = "2025-12-31") -> pd.DataFrame:
        """对食品子项进行滚动 1 步前瞻回溯评估。

        Parameters
        ----------
        start, end : str
            评估区间

        Returns
        -------
        pd.DataFrame
        """
        if self.food_sub_mode == "hybrid" and self.sub_model_types:
            import pandas as _pd

            from .config import SUB_ENDOG_MAP
            from .evaluator import evaluate_sub_items
            from .hw_subitem import eval_sub_items_hw

            sarimax_endog = [k for k, v in self.sub_model_types.items() if v == "sarimax"]
            hw_endog = [k for k, v in self.sub_model_types.items() if v == "hw"]

            dfs = []
            if sarimax_endog:
                dfs.append(
                    evaluate_sub_items(
                        data=self.data,
                        sub_orders=self.sub_best_orders,
                        sub_endog_map={k: SUB_ENDOG_MAP.get(k) for k in sarimax_endog},
                        start=start,
                        end=end,
                    )
                )
            if hw_endog:
                dfs.append(
                    eval_sub_items_hw(
                        data=self.data,
                        hw_models={k: self.hybrid_sub_models.get(k) for k in hw_endog},
                        start=start,
                        end=end,
                        sub_endog_list=hw_endog,
                    )
                )

            if dfs:
                return _pd.concat(dfs, ignore_index=True)
            return _pd.DataFrame()

        if self.food_sub_mode == "hw_synthesis":
            from .config import SUB_ENDOG_MAP
            from .hw_subitem import eval_sub_items_hw

            return eval_sub_items_hw(
                data=self.data,
                hw_models=self.hw_sub_models,
                start=start,
                end=end,
                sub_endog_list=list(SUB_ENDOG_MAP.keys()),
            )

        from .evaluator import evaluate_sub_items

        return evaluate_sub_items(
            data=self.data,
            sub_orders=self.sub_best_orders,
            start=start,
            end=end,
        )

    # ═══════════════════════════════════════════════════════════════
    #  HW 子项参数网格搜索
    # ═══════════════════════════════════════════════════════════════

    def grid_search_hw_params(self) -> dict:
        """对食品子项执行 HW 参数网格搜索。

        Returns
        -------
        dict
            {endog_col: {trend, seasonal, damped_trend, use_boxcox, bic, aic}}
        """
        from .config import SUB_ENDOG_MAP, SUB_HW_PARAM_GRID
        from .hw_subitem import grid_search_hw_params as gshp

        logger.info("=" * 60)
        logger.info("食品子项 Holt-Winters 参数网格搜索")
        logger.info("=" * 60)

        results = {}
        for endog_col in SUB_ENDOG_MAP:
            result = gshp(self.data, endog_col, SUB_HW_PARAM_GRID)
            results[endog_col] = result

        self.hw_sub_params = results

        logger.info("-" * 60)
        logger.info("HW 网格搜索汇总：")
        logger.info("-" * 60)
        for col, r in results.items():
            logger.info(
                "  %-20s | BIC=%.2f | trend=%s | seasonal=%s | damped=%s",
                col,
                r.get("bic", float("nan")),
                r.get("trend"),
                r.get("seasonal"),
                r.get("damped_trend"),
            )
        logger.info("-" * 60)

        return results

    def train_sub_models_hw(self) -> dict:
        """训练食品子项 Holt-Winters 模型。

        Returns
        -------
        dict
            {endog_col: HoltWintersResults | None}
        """
        from .config import SUB_ENDOG_MAP
        from .hw_subitem import train_sub_models_hw as tsmh

        if not self.hw_sub_params:
            self.grid_search_hw_params()

        self.hw_sub_models = tsmh(
            data=self.data,
            sub_endog_list=list(SUB_ENDOG_MAP.keys()),
            hw_params=self.hw_sub_params,
        )
        return self.hw_sub_models

    # ═══════════════════════════════════════════════════════════════
    #  长期模型训练
    # ═══════════════════════════════════════════════════════════════

    def train_long_model(self, end_date=None):
        """训练长期CPI预测模型。

        支持三种模式（由 self.food_sub_mode 控制）：
          - "sub_synthesis": 方案A，子项SARIMAX加权合成food_ring（不训练food_ring SARIMAX）
          - "sub_exog":     方案B，子项预测值作为food_ring的外生变量训练
          - 其他:           标准模式，食品/非食品分别用标准外生变量训练

        Parameters
        ----------
        end_date : str or pd.Timestamp, optional
            训练截止日期，None 表示用数据最后日期
        """

        if self.food_sub_mode == "staged":
            # ══ 分阶段训练：长窗口+短窗口模型独立训练 ══
            from .sarimax import compute_staged_fusion_weights, train_staged_models

            self._staged_models = train_staged_models(
                data=self.data,
                long_exog=STAGED_LONG_EXOG,
                short_exog=STAGED_SHORT_EXOG,
                long_params=self.long_params,
                short_cut_date=STAGED_WINDOW_CONFIG["short_cut_date"],
                end_date=end_date,
            )
            self.train_end_date = self._staged_models["train_end_date"]

            # 计算融合权重
            self._staged_fusion_weights = compute_staged_fusion_weights(
                data=self.data,
                staged_models=self._staged_models,
                food_weight=self.food_weight,
                eval_months=STAGED_WINDOW_CONFIG["eval_window_months"],
            )

            # staged 模式下不需要 food_ring SARIMAX
            self.model_food_long = None
            self.model_nonfood_long = None
            self._sub_exog_cols = None

        elif self.food_sub_mode == "sub_exog":
            # ══ 方案B：子项作为外生变量 ══
            if not self.sub_best_orders:
                self.grid_search_sub_orders()
            if not self.sub_models:
                self.train_sub_models()

            from .sarimax import generate_sub_item_forecasts, train_long_model_food_sub_exog

            sub_rolling = generate_sub_item_forecasts(
                data=self.data,
                sub_orders=self.sub_best_orders,
                sub_endog_map=SUB_ENDOG_MAP,
            )

            self.model_food_long, self.model_nonfood_long, self.train_end_date, self._sub_exog_cols = (
                train_long_model_food_sub_exog(
                    data=self.data,
                    sub_rolling_forecasts=sub_rolling,
                    nonfood_exog=self.best_long_exog["nonfood"],
                    long_params=self.long_params,
                    train_window_months=self.train_window_months,
                    end_date=end_date,
                )
            )
        elif self.food_sub_mode == "hybrid":
            if not self.hw_sub_params:
                self.grid_search_hw_params()
            if not self.sub_best_orders:
                self.grid_search_sub_orders()
            from .sarimax import train_sub_models_hybrid

            self.hybrid_sub_models, self.sub_model_types = train_sub_models_hybrid(
                data=self.data,
                sub_endog_map=SUB_ENDOG_MAP,
                sub_best_orders=self.sub_best_orders,
                hw_params=self.hw_sub_params,
            )
            from .sarimax import train_long_models

            self.model_food_long = None
            self._sub_exog_cols = None
            _, self.model_nonfood_long, self.train_end_date = train_long_models(
                data=self.data,
                food_exog=self.best_long_exog["food"],
                nonfood_exog=self.best_long_exog["nonfood"],
                long_params=self.long_params,
                train_window_months=self.train_window_months,
                end_date=end_date,
            )

        elif self.food_sub_mode == "hw_synthesis":
            # ══ HW 合成：子项 Holt-Winters 加权合成 food_ring，不训练 food_ring SARIMAX ══
            logger.warning("hw_synthesis 模式已废弃，建议切换到 hybrid 模式")
            # 训练子项 HW 模型
            if not self.hw_sub_params:
                self.grid_search_hw_params()
            if not self.hw_sub_models:
                self.train_sub_models_hw()

            # 只训练非食品模型
            from .sarimax import train_long_models

            self.model_food_long = None  # HW 模式不需要 food_ring SARIMAX
            self._sub_exog_cols = None

            _, self.model_nonfood_long, self.train_end_date = train_long_models(
                data=self.data,
                food_exog=self.best_long_exog["food"],
                nonfood_exog=self.best_long_exog["nonfood"],
                long_params=self.long_params,
                train_window_months=self.train_window_months,
                end_date=end_date,
            )

        elif self.food_sub_mode == "sub_synthesis":
            # ══ 方案A：子项加权合成food_ring，不训练food_ring SARIMAX ══
            # 训练子项SARIMAX
            if not self.sub_best_orders:
                self.grid_search_sub_orders()
            if not self.sub_models:
                self.train_sub_models()

            # 只训练非食品模型
            from .sarimax import train_long_models

            self.model_food_long = None  # 方案A不需要food_ring SARIMAX
            self._sub_exog_cols = None

            _, self.model_nonfood_long, self.train_end_date = train_long_models(
                data=self.data,
                food_exog=self.best_long_exog["food"],
                nonfood_exog=self.best_long_exog["nonfood"],
                long_params=self.long_params,
                train_window_months=self.train_window_months,
                end_date=end_date,
            )
        else:
            # ══ 标准模式：不使用子项 ══
            self._sub_exog_cols = None

            from .sarimax import train_long_models

            self.model_food_long, self.model_nonfood_long, self.train_end_date = train_long_models(
                data=self.data,
                food_exog=self.best_long_exog["food"],
                nonfood_exog=self.best_long_exog["nonfood"],
                long_params=self.long_params,
                train_window_months=self.train_window_months,
                end_date=end_date,
            )

    def get_prediction(self) -> pd.DataFrame:
        """返回训练期拟合值（模型对历史数据的拟合），用于图表绿线。

        方案A: food_ring 拟合值由子项SARIMAX拟合值加权合成
        方案staged: 长窗口+短窗口模型拟合值加权融合
        其他: food_ring 拟合值由 model_food_long 生成

        Returns
        -------
        pd.DataFrame
            index 为日期，包含 cpi_ring 列
        """
        from .forecaster import get_predictions

        # ══ 分阶段模式：两个模型拟合值融合 ══
        if self.food_sub_mode == "staged" and self._staged_models is not None:
            import numpy as np

            sm = self._staged_models
            fw = self._staged_fusion_weights
            if fw is None:
                return pd.DataFrame()

            alpha_long = fw["alpha_long"]
            alpha_short = fw["alpha_short"]
            w = self.food_weight.iloc[-12:].mean() / 100

            # 长窗口拟合值
            lf_fv = sm["model_long_food"].fittedvalues if sm["model_long_food"] else pd.Series(dtype=float)
            lnf_fv = sm["model_long_nonfood"].fittedvalues if sm["model_long_nonfood"] else pd.Series(dtype=float)
            long_idx = lf_fv.index.union(lnf_fv.index)
            long_cpi = lf_fv.reindex(long_idx) * w + lnf_fv.reindex(long_idx) * (1 - w)

            # 短窗口拟合值
            sf_fv = sm["model_short_food"].fittedvalues if sm["model_short_food"] else pd.Series(dtype=float)
            snf_fv = sm["model_short_nonfood"].fittedvalues if sm["model_short_nonfood"] else pd.Series(dtype=float)
            short_idx = sf_fv.index.union(snf_fv.index)
            short_cpi = sf_fv.reindex(short_idx) * w + snf_fv.reindex(short_idx) * (1 - w)

            # 融合：用 union 对齐
            all_idx = long_idx.union(short_idx)
            cpi_fv = pd.Series(np.nan, index=all_idx, name="cpi_ring")
            for dt in all_idx:
                vals = []
                weights = []
                if dt in long_cpi.index and not np.isnan(long_cpi.get(dt, np.nan)):
                    vals.append(long_cpi[dt])
                    weights.append(alpha_long)
                if dt in short_cpi.index and not np.isnan(short_cpi.get(dt, np.nan)):
                    vals.append(short_cpi[dt])
                    weights.append(alpha_short)
                if weights:
                    w_sum = sum(weights)
                    cpi_fv[dt] = sum(v * wt for v, wt in zip(vals, weights, strict=False)) / w_sum

            # 融合后检查并记录跳过的 NaN 日期数
            nan_count_before = cpi_fv.isna().sum()
            if nan_count_before > 0:
                logger.warning(
                    "staged 拟合值融合: %d 个日期两个窗口均为 NaN，已跳过",
                    nan_count_before,
                )
                cpi_fv = cpi_fv.dropna()

            result = pd.DataFrame(cpi_fv)
            result.index.name = "date"
            return result

        if self.food_sub_mode == "hybrid" and self.model_food_long is None:
            if not self.hybrid_sub_models:
                return pd.DataFrame()
            sub_fv_dict = {}
            for endog_col, model in self.hybrid_sub_models.items():
                if model is None:
                    continue
                sub_fv_dict[endog_col] = model.fittedvalues
            if not sub_fv_dict:
                return pd.DataFrame()
            if self.model_nonfood_long is None:
                return pd.DataFrame()
            nf_fv = self.model_nonfood_long.fittedvalues
            import numpy as np

            all_idx = nf_fv.index
            for fv in sub_fv_dict.values():
                all_idx = all_idx.union(fv.index)
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()
            food_fv = pd.Series(0.0, index=all_idx)
            effective_w_sum = pd.Series(0.0, index=all_idx)
            for col, w in sub_w_vals.items():
                if col not in sub_fv_dict:
                    continue
                fv = sub_fv_dict[col].reindex(all_idx)
                mask = fv.notna()
                food_fv[mask] += fv[mask] * w
                effective_w_sum[mask] += w
            valid = effective_w_sum > 0
            food_fv[valid] /= effective_w_sum[valid]
            food_fv[~valid] = np.nan
            fw_reindexed = self.food_weight.reindex(all_idx).dropna()
            fw = fw_reindexed.iloc[-12:].mean() / 100 if len(fw_reindexed) > 0 else 0.30
            nf_reindexed = nf_fv.reindex(all_idx)
            cpi_fv = food_fv * fw + nf_reindexed * (1 - fw)
            cpi_fv.name = "cpi_ring"
            result = pd.DataFrame(cpi_fv)
            result.index.name = "date"
            logger.info("Hybrid 拟合值: %d 个月 | cpi_ring 均值=%.4f", len(result), result["cpi_ring"].mean())
            return result

        if self.food_sub_mode == "hw_synthesis" and self.model_food_long is None:
            # HW 合成模式: 子项 HW 拟合值加权合成 food_ring 拟合值
            if not self.hw_sub_models:
                return pd.DataFrame()

            # 收集各子项拟合值
            sub_fv_dict = {}
            for endog_col, model in self.hw_sub_models.items():
                if model is None:
                    continue
                sub_fv_dict[endog_col] = model.fittedvalues

            if not sub_fv_dict:
                return pd.DataFrame()

            # 非食品拟合值
            if self.model_nonfood_long is None:
                return pd.DataFrame()
            nf_fv = self.model_nonfood_long.fittedvalues

            # 对齐索引：用 union
            import numpy as np

            all_idx = nf_fv.index
            for fv in sub_fv_dict.values():
                all_idx = all_idx.union(fv.index)

            # 子项权重 → 数值
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            # 逐月加权合成
            food_fv = pd.Series(0.0, index=all_idx)
            effective_w_sum = pd.Series(0.0, index=all_idx)
            for col, w in sub_w_vals.items():
                if col not in sub_fv_dict:
                    continue
                fv = sub_fv_dict[col].reindex(all_idx)
                mask = fv.notna()
                food_fv[mask] += fv[mask] * w
                effective_w_sum[mask] += w

            # 归一化
            valid = effective_w_sum > 0
            food_fv[valid] /= effective_w_sum[valid]
            food_fv[~valid] = np.nan

            # 合成 cpi_ring 拟合值
            fw_reindexed = self.food_weight.reindex(all_idx).dropna()
            fw = fw_reindexed.iloc[-12:].mean() / 100 if len(fw_reindexed) > 0 else 0.30
            nf_reindexed = nf_fv.reindex(all_idx)
            cpi_fv = food_fv * fw + nf_reindexed * (1 - fw)
            cpi_fv.name = "cpi_ring"
            result = pd.DataFrame(cpi_fv)
            result.index.name = "date"
            logger.info(
                "HW 合成拟合值: %d 个月 | cpi_ring 均值=%.4f",
                len(result),
                result["cpi_ring"].mean(),
            )
            return result

        if self.food_sub_mode == "sub_synthesis" and self.model_food_long is None:
            # 方案A: 子项拟合值加权合成 food_ring 拟合值
            if not self.sub_models:
                return pd.DataFrame()

            # 收集各子项拟合值
            sub_fv_dict = {}
            for endog_col, model in self.sub_models.items():
                if model is None:
                    continue
                sub_fv_dict[endog_col] = model.fittedvalues

            if not sub_fv_dict:
                return pd.DataFrame()

            # 非食品拟合值
            if self.model_nonfood_long is None:
                return pd.DataFrame()
            nf_fv = self.model_nonfood_long.fittedvalues

            # 对齐索引：用 union 而非 intersection，避免子项数据起始日期不同时互相拖后腿
            import numpy as np

            all_idx = nf_fv.index
            for fv in sub_fv_dict.values():
                all_idx = all_idx.union(fv.index)

            # 子项权重 → 数值
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            # 逐月加权合成：某月只有部分子项有拟合值时，仅用这些子项的权重归一化
            food_fv = pd.Series(0.0, index=all_idx)
            effective_w_sum = pd.Series(0.0, index=all_idx)
            for col, w in sub_w_vals.items():
                if col not in sub_fv_dict:
                    continue
                fv = sub_fv_dict[col].reindex(all_idx)
                mask = fv.notna()
                food_fv[mask] += fv[mask] * w
                effective_w_sum[mask] += w

            # 归一化：只有有效权重 > 0 的月份才有 food_ring 拟合值
            valid = effective_w_sum > 0
            food_fv[valid] /= effective_w_sum[valid]
            food_fv[~valid] = np.nan

            # 合成 cpi_ring 拟合值
            fw_reindexed = self.food_weight.reindex(all_idx).dropna()
            fw = fw_reindexed.iloc[-12:].mean() / 100 if len(fw_reindexed) > 0 else 0.30
            nf_reindexed = nf_fv.reindex(all_idx)
            cpi_fv = food_fv * fw + nf_reindexed * (1 - fw)
            cpi_fv.name = "cpi_ring"
            result = pd.DataFrame(cpi_fv)
            result.index.name = "date"
            return result

        return get_predictions(self.model_food_long, self.model_nonfood_long, self.food_weight)

    # ═══════════════════════════════════════════════════════════════
    #  外生变量未来值预测
    # ═══════════════════════════════════════════════════════════════

    def predict_exog_future(self, steps: int = 12) -> pd.DataFrame:
        """预测未来外生变量。

        Parameters
        ----------
        steps : int
            预测步数（月数），默认 12

        Returns
        -------
        pd.DataFrame
            未来外生变量 DataFrame
        """
        from .exog_predictor import predict_exog_future as pef

        cache_dir = Path(__file__).resolve().parents[5] / "data" / "cache"
        return pef(
            data=self.data,
            data_raw=self.data_raw,
            train_end_date=self.train_end_date,
            stationarity=self.stationarity,
            train_window_months=self.train_window_months,
            steps=steps,
            cache_dir=str(cache_dir),
        )

    # ═══════════════════════════════════════════════════════════════
    #  长期CPI预测
    # ═══════════════════════════════════════════════════════════════

    def forecast_long_cpi(self, steps: int = 12, exog_fut: pd.DataFrame = None) -> pd.DataFrame:
        """长期CPI预测：基于已训练模型进行多步前瞻。

        - 方案A (sub_synthesis): SARIMAX（训练目标=子项合成food_ring）用标准外生变量预测
        - 方案B (sub_exog): 先预测子项未来值→注入为外生变量→SARIMAX预测food_ring
        - 标准模式: SARIMAX（训练目标=原始food_ring）用标准外生变量预测

        Parameters
        ----------
        steps : int
            预测步数（月数），默认 12
        exog_fut : pd.DataFrame, optional
            未来外生变量，None 时自动调用 predict_exog_future 生成

        Returns
        -------
        pd.DataFrame
            包含环比预测、同比预测和置信区间的 DataFrame
        """
        if exog_fut is None:
            exog_fut = self.predict_exog_future(steps=steps)

        from .forecaster import forecast_long_cpi as fc

        # ══ 分阶段预测 ══
        if self.food_sub_mode == "staged":
            from .forecaster import forecast_staged_cpi

            if self._staged_models is None or self._staged_fusion_weights is None:
                raise ValueError("请先训练分阶段模型 (train_long_model)")

            return forecast_staged_cpi(
                staged_models=self._staged_models,
                fusion_weights=self._staged_fusion_weights,
                food_weight=self.food_weight,
                steps=steps,
                exog_fut=exog_fut,
                data=self.data,
            )

        # ══ Hybrid 混合：SARIMAX优先 + HW回退 ══
        if self.food_sub_mode == "hybrid":
            import numpy as np

            from .forecaster import _compute_cpi_yoy, forecast_sub_items_hybrid, sub_synthesis_forecast

            sub_pred = forecast_sub_items_hybrid(
                self.hybrid_sub_models, self.sub_model_types, steps, exog_fut, SUB_ENDOG_MAP
            )
            sub_pred.index = exog_fut.index[:steps]

            nonfood_exog_cols = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
            if self.model_nonfood_long and nonfood_exog_cols:
                nf_pred_obj = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog_cols])
                nf_pred = nf_pred_obj.predicted_mean
                try:
                    nf_se = nf_pred_obj.summary_frame().iloc[:, 1]
                except Exception as e:
                    logger.exception("Unexpected error in engine")

                    import pandas as _pd

                    nf_se = _pd.Series(0.0, index=nf_pred.index)
                # 强制对齐索引到 exog_fut（SARIMAX get_forecast 在提供 exog 时可能偏移预测索引）
                nf_pred.index = exog_fut.index[:steps]
                nf_se.index = exog_fut.index[:steps]
            else:
                nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])
                nf_se = pd.Series(0.0, index=exog_fut.index[:steps])

            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            food_weight_pct = self.food_weight.iloc[-12:].mean()
            result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
            result["nonfood_ring"] = nf_pred.values

            w = self.food_weight.iloc[-12:].mean() / 100
            combined_se = (1 - w) * nf_se.values
            z = 1.96
            result["lower"] = result["cpi_ring"] - z * combined_se
            result["upper"] = result["cpi_ring"] + z * combined_se

            hist_ring = self.data["cpi_ring"].dropna().iloc[-11:].values
            result["cpi_yoy"] = _compute_cpi_yoy(result["cpi_ring"], hist_ring, steps)

            for col in sub_pred.columns:
                result[col] = sub_pred[col].values

            sub_cols = [c for c in result.columns if c.startswith("food_") and c.endswith("_ring")]
            if sub_cols:
                sarimax_n = sum(1 for v in self.sub_model_types.values() if v == "sarimax")
                hw_n = sum(1 for v in self.sub_model_types.values() if v == "hw")
                logger.info("Hybrid 子项预测汇总（未来 %d 期 | SARIMAX:%d HW:%d）:", steps, sarimax_n, hw_n)
                for col in sub_cols:
                    vals = result[col].values
                    mean_val = np.nanmean(vals) if len(vals) > 0 else float("nan")
                    logger.info(
                        "  %-20s | 均值=%.4f | 范围=[%.4f, %.4f]", col, mean_val, np.nanmin(vals), np.nanmax(vals)
                    )

            return result

        # ══ HW 合成：子项 Holt-Winters 加权合成 food_ring ══
        if self.food_sub_mode == "hw_synthesis":
            logger.warning("hw_synthesis 模式已废弃，建议切换到 hybrid 模式")
            import numpy as np

            from .forecaster import _compute_cpi_yoy, sub_synthesis_forecast
            from .hw_subitem import forecast_sub_items_hw

            # 1. HW 预测子项（无需外生变量）
            sub_pred = forecast_sub_items_hw(self.hw_sub_models, steps)
            sub_pred.index = exog_fut.index[:steps]

            # 2. 预测非食品
            nonfood_exog_cols = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
            if self.model_nonfood_long and nonfood_exog_cols:
                nf_pred_obj = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog_cols])
                nf_pred = nf_pred_obj.predicted_mean
                try:
                    nf_se = nf_pred_obj.summary_frame().iloc[:, 1]
                except Exception as e:
                    logger.exception("Unexpected error in engine")

                    import pandas as _pd

                    nf_se = _pd.Series(0.0, index=nf_pred.index)
                # 强制对齐索引到 exog_fut（SARIMAX get_forecast 在提供 exog 时可能偏移预测索引）
                nf_pred.index = exog_fut.index[:steps]
                nf_se.index = exog_fut.index[:steps]
            else:
                nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])
                nf_se = pd.Series(0.0, index=exog_fut.index[:steps])

            # 3. 子项权重 → 数值（取最后一年均值）
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            # 4. 加权合成 food_ring + cpi_ring
            food_weight_pct = self.food_weight.iloc[-12:].mean()
            result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
            result["nonfood_ring"] = nf_pred.values

            # 5. 置信区间
            w = self.food_weight.iloc[-12:].mean() / 100
            combined_se = (1 - w) * nf_se.values
            z = 1.96
            result["lower"] = result["cpi_ring"] - z * combined_se
            result["upper"] = result["cpi_ring"] + z * combined_se

            # 6. 同比
            hist_ring = self.data["cpi_ring"].dropna().iloc[-11:].values
            result["cpi_yoy"] = _compute_cpi_yoy(result["cpi_ring"], hist_ring, steps)

            # 附加子项预测列
            for col in sub_pred.columns:
                result[col] = sub_pred[col].values

            # 子项预测汇总日志
            sub_cols = [c for c in result.columns if c.startswith("food_") and c.endswith("_ring")]
            if sub_cols:
                logger.info("HW 子项预测汇总（未来 %d 期）:", steps)
                for col in sub_cols:
                    vals = result[col].values
                    mean_val = np.nanmean(vals) if len(vals) > 0 else float("nan")
                    logger.info(
                        "  %-20s | 均值=%.4f | 范围=[%.4f, %.4f]", col, mean_val, np.nanmin(vals), np.nanmax(vals)
                    )

            return result

        # ══ 方案A：子项加权合成food_ring，不经过SARIMAX ══
        if self.food_sub_mode == "sub_synthesis":
            from .forecaster import forecast_sub_items, sub_synthesis_forecast

            # 1. 预测子项
            sub_pred = forecast_sub_items(self.sub_models, self.sub_best_orders, steps, exog_fut)
            sub_pred.index = exog_fut.index[:steps]

            # 2. 预测非食品
            nonfood_exog_cols = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
            if self.model_nonfood_long and nonfood_exog_cols:
                nf_pred_obj = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog_cols])
                nf_pred = nf_pred_obj.predicted_mean
                try:
                    nf_se = nf_pred_obj.summary_frame().iloc[:, 1]
                except Exception as e:
                    logger.exception("Unexpected error in engine")

                    import pandas as _pd

                    nf_se = _pd.Series(0.0, index=nf_pred.index)
                # 强制对齐索引到 exog_fut（SARIMAX get_forecast 在提供 exog 时可能偏移预测索引）
                nf_pred.index = exog_fut.index[:steps]
                nf_se.index = exog_fut.index[:steps]
            else:
                nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])
                nf_se = pd.Series(0.0, index=exog_fut.index[:steps])

            # 3. 子项权重 → 数值（取最后一年均值）
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            # 4. 加权合成 food_ring + cpi_ring
            food_weight_pct = self.food_weight.iloc[-12:].mean()
            result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
            result["nonfood_ring"] = nf_pred.values

            # 5. 置信区间（非食品有SARIMAX置信区间，食品无SARIMAX故SE=0）
            w = self.food_weight.iloc[-12:].mean() / 100
            combined_se = (1 - w) * nf_se.values  # food_se=0
            z = 1.96
            result["lower"] = result["cpi_ring"] - z * combined_se
            result["upper"] = result["cpi_ring"] + z * combined_se

            # 6. 同比
            from .forecaster import _compute_cpi_yoy

            hist_ring = self.data["cpi_ring"].dropna().iloc[-11:].values
            result["cpi_yoy"] = _compute_cpi_yoy(result["cpi_ring"], hist_ring, steps)

            # 附加子项预测列
            for col in sub_pred.columns:
                result[col] = sub_pred[col].values

            return result

        # ══ 方案B：用子项预测值替换食品外生变量 ══
        if self.food_sub_mode == "sub_exog" and self._sub_exog_cols:
            from .forecaster import forecast_sub_items

            # 先预测子项未来值
            sub_pred = forecast_sub_items(self.sub_models, self.sub_best_orders, steps, exog_fut)
            sub_pred.index = exog_fut.index[:steps]

            # 将子项预测值作为食品外生变量注入 exog_fut
            for col in self._sub_exog_cols:
                if col in sub_pred.columns:
                    exog_fut[col] = sub_pred[col]

            # 临时替换 best_long_exog["food"] 为子项列名（防御性拷贝，避免修改实例状态）
            food_exog_for_fc = self._sub_exog_cols

            try:
                # 构建临时 best_long_exog 副本传入 fc()，不修改 self.best_long_exog
                temp_long_exog = {
                    "food": food_exog_for_fc,
                    "nonfood": self.best_long_exog["nonfood"],
                }
                result = fc(
                    model_food=self.model_food_long,
                    model_nonfood=self.model_nonfood_long,
                    food_weight=self.food_weight,
                    steps=steps,
                    exog_fut=exog_fut,
                    best_long_exog=temp_long_exog,
                    data=self.data,
                )
            finally:
                # 无需恢复 — temp_long_exog 是局部变量
                pass

            return result

        return fc(
            model_food=self.model_food_long,
            model_nonfood=self.model_nonfood_long,
            food_weight=self.food_weight,
            steps=steps,
            exog_fut=exog_fut,
            best_long_exog=self.best_long_exog,
            data=self.data,
        )

    # ═══════════════════════════════════════════════════════════════
    #  短期单点预测
    # ═══════════════════════════════════════════════════════════════

    def forecast_short_single(self, pred_date) -> float:
        """短期单点预测：基于预测日期前132个月数据预测单个月份。

        Parameters
        ----------
        pred_date : pd.Timestamp or str
            预测目标月份

        Returns
        -------
        float
            预测的 CPI 环比值
        """
        from .forecaster import forecast_short_single as fss

        return fss(
            data=self.data,
            food_weight=self.food_weight,
            best_short_exog=self.best_short_exog,
            short_params=self.short_params,
            pred_date=pd.Timestamp(pred_date),
        )

    # ═══════════════════════════════════════════════════════════════
    #  子项合成预测（方案A）
    # ═══════════════════════════════════════════════════════════════

    def forecast_with_sub_items(self, steps: int, exog_fut: pd.DataFrame) -> pd.DataFrame:
        """方案A：子项加权合成预测。

        1. 用各子项 SARIMAX 模型预测未来环比
        2. 子项加权合成 food_ring（w_i / W_food 折算）
        3. food_ring × 17.65% + nonfood_ring × 82.35% → cpi_ring

        Parameters
        ----------
        steps : int
            预测步数
        exog_fut : pd.DataFrame
            未来外生变量

        Returns
        -------
        pd.DataFrame
            含 food_ring, cpi_ring 及 6 个子项环比列
        """
        from .forecaster import forecast_sub_items, sub_synthesis_forecast

        if self.food_sub_mode == "hybrid":
            from .forecaster import forecast_sub_items_hybrid

            sub_pred = forecast_sub_items_hybrid(
                self.hybrid_sub_models, self.sub_model_types, steps, exog_fut, SUB_ENDOG_MAP
            )
            sub_pred.index = exog_fut.index[:steps]

            nonfood_exog = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
            if self.model_nonfood_long and nonfood_exog:
                nf_pred = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog]).predicted_mean
            else:
                nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])

            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            food_weight_pct = self.food_weight.iloc[-12:].mean()
            result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
            for col in sub_pred.columns:
                result[col] = sub_pred[col]
            return result

        if self.food_sub_mode == "hw_synthesis":
            from .hw_subitem import forecast_sub_items_hw

            sub_pred = forecast_sub_items_hw(self.hw_sub_models, steps)
            sub_pred.index = exog_fut.index[:steps]

            # 预测非食品
            nonfood_exog = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
            if self.model_nonfood_long and nonfood_exog:
                nf_pred = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog]).predicted_mean
            else:
                nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])

            # 子项权重 → 数值
            sub_w_vals = {}
            for endog_col, ws in self.sub_weights.items():
                if ws is not None and len(ws.dropna()) > 0:
                    sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

            food_weight_pct = self.food_weight.iloc[-12:].mean()
            result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
            for col in sub_pred.columns:
                result[col] = sub_pred[col]
            return result

        # 预测子项
        sub_pred = forecast_sub_items(self.sub_models, self.sub_best_orders, steps, exog_fut)
        sub_pred.index = exog_fut.index[:steps]

        # 预测非食品
        nonfood_exog = [c for c in self.best_long_exog["nonfood"] if c in exog_fut.columns]
        if self.model_nonfood_long and nonfood_exog:
            nf_pred = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[nonfood_exog]).predicted_mean
        else:
            nf_pred = pd.Series(0.0, index=exog_fut.index[:steps])

        # 子项权重 → 数值（取最后一年均值）
        sub_w_vals = {}
        for endog_col, ws in self.sub_weights.items():
            if ws is not None and len(ws.dropna()) > 0:
                sub_w_vals[endog_col] = ws.dropna().iloc[-12:].mean()

        food_weight_pct = self.food_weight.iloc[-12:].mean()
        result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
        for col in sub_pred.columns:
            result[col] = sub_pred[col]

        return result

    # ═══════════════════════════════════════════════════════════════
    #  模型缓存
    # ═══════════════════════════════════════════════════════════════

    def compute_cache_key(self, config: dict = None) -> str:
        """基于数据+配置生成缓存指纹。

        Parameters
        ----------
        config : dict, optional
            保留参数（兼容旧版，实际不使用）

        Returns
        -------
        str
            MD5 哈希字符串
        """
        from .cache import compute_cache_key as cck

        return cck(
            data=self.data,
            food_weight=self.food_weight,
            food_exog=self.best_long_exog["food"],
            nonfood_exog=self.best_long_exog["nonfood"],
            long_params=self.long_params,
            train_window_months=self.train_window_months,
            food_sub_mode=self.food_sub_mode,
        )

    def save_model_cache(self, cache_dir: str, cache_key: str):
        """将训练好的两个模型序列化到磁盘。

        Parameters
        ----------
        cache_dir : str
            缓存目录路径
        cache_key : str
            缓存键
        """
        from .cache import save_model_cache as smc

        smc(cache_dir, cache_key, self.model_food_long, self.model_nonfood_long, self.train_end_date)

    def load_model_cache(self, cache_dir: str, cache_key: str) -> bool:
        """从磁盘加载已训练的模型。

        Parameters
        ----------
        cache_dir : str
            缓存目录路径
        cache_key : str
            缓存键

        Returns
        -------
        bool
            True 表示加载成功
        """
        from .cache import load_model_cache as lmc

        result = lmc(cache_dir, cache_key)
        if result is not None:
            self.model_food_long, self.model_nonfood_long, self.train_end_date = result
            return True
        return False
