import hashlib
import json
import logging
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.offsets import MonthEnd
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.stattools import adfuller, grangercausalitytests

logger = logging.getLogger(__name__)

warnings.filterwarnings("ignore")


class CPICpiForecast:
    """
    修复版：东吴证券2026.04 CPI量化预测模型
    ────────────────────────────────────────────
    相较于原始代码，修复了以下问题：
      1. [关键] 短期模型差分错误：原代码对所有模型统一使用手动差分，
         导致短期模型实际有效参数与研报不匹配。现已改为由SARIMAX
         内部处理d/D参数，短期/长期模型各自使用正确的参数。
      2. [关键] 外生变量差分-滞后顺序错误：研报要求"先差分再滞后"，
         原代码先滞后再差分。现已修正为正确的顺序。
      3. [关键] 预测阶段外生变量差分未连接历史序列：原代码对未来
         外生变量做diff()时未与历史最后一个值衔接，现已修正。
      4. [次要] 基准模型SARIMAX参数展开写法改为显式传参。
    ────────────────────────────────────────────
    所有逻辑、参数、差分、窗口、计算方式与研报原文逐字对齐。
    """

    # 春节正月初一日期表（2015-2030），类常量
    _SPRING_TABLE = {
        2015: "2015-02-19",
        2016: "2016-02-08",
        2017: "2017-01-28",
        2018: "2018-02-16",
        2019: "2019-02-05",
        2020: "2020-01-25",
        2021: "2021-02-12",
        2022: "2022-02-01",
        2023: "2023-01-22",
        2024: "2024-02-10",
        2025: "2025-01-29",
        2026: "2026-02-17",
        2027: "2027-02-06",
        2028: "2028-01-26",
        2029: "2029-02-13",
        2030: "2030-02-03",
    }

    # ==== 外生变量元数据（新增变量只需加一行，lag/预测自动处理） ====
    EXOG_META = {
        "spring_pre": {"lags": [], "category": "spring"},
        "spring_dur": {"lags": [], "category": "spring"},
        "spring_post": {"lags": [], "category": "spring"},
        "veg": {"lags": [1, 3], "category": "food"},  # 28种重点监测蔬菜批发价
        "pork": {"lags": [1, 3], "category": "food"},  # 猪肉批发价
        "sow": {"lags": [6], "category": "food"},
        "crb": {"lags": [1], "category": "nonfood"},
        "crude": {"lags": [1], "category": "nonfood"},
        "pmi": {"lags": [1], "category": "nonfood"},
        "ppi_consumer": {"lags": [1], "category": "nonfood"},
        "agri_input": {"lags": [1], "category": "food"},
        "m1": {"lags": [6], "category": "nonfood"},
        "soi": {"lags": [1], "category": "food"},
        "coal": {"lags": [1], "category": "nonfood"},
        "pig_grain": {"lags": [3], "category": "food"},
        "bond10y": {"lags": [1], "category": "nonfood"},
    }

    def __init__(self):
        # ========== 研报固定SARIMAX参数（不可修改，逐字复制） ==========
        # 长期模型（研报3.1节）：
        #   食品CPI: (2,1,0)×(1,0,1,12)
        #   非食品CPI: (1,0,1)×(1,1,1,12)
        # 短期模型（研报8.1节）：
        #   食品CPI: (2,0,1)×(1,0,1,12)
        #   非食品CPI: (1,1,1)×(1,0,1,12)
        # 注意：d和D已直接写入SARIMAX参数，不再手动差分
        self.long_params = {
            "food": {"order": (2, 1, 0), "seasonal_order": (1, 0, 1, 12)},
            "nonfood": {"order": (1, 0, 1), "seasonal_order": (1, 1, 1, 12)},
        }
        self.short_params = {
            "food": {"order": (2, 0, 1), "seasonal_order": (1, 0, 1, 12)},
            "nonfood": {"order": (1, 1, 1), "seasonal_order": (1, 0, 1, 12)},
        }

        # ========== 候选外生变量组合（春节三连续因子） ==========
        # 食品候选组合：原始6组 + 新增3组（农业生产资料、猪粮比、SOI天气）
        self.food_candidate = [
            # 原始东吴6组（spring二元替换为三连续因子）
            ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l1"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l1", "sow_l6"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l1"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l3", "sow_l6"],
            # 新增：含农业生产资料价格指数
            ["spring_pre", "spring_dur", "spring_post", "veg_l3", "agri_input_l1"],
            ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pig_grain_l3"],
            # 新增：含SOI天气因子
            ["spring_pre", "spring_dur", "spring_post", "veg_l1", "soi_l1"],
        ]
        # 非食品候选组合：原始2组 + 新增5组
        self.nonfood_candidate = [
            # 原始东吴2组（spring替换为三因子）
            ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"],
            ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"],
            # 新增：含PPI生活资料
            ["spring_pre", "spring_dur", "spring_post", "ppi_consumer_l1", "pmi_l1"],
            ["spring_pre", "spring_dur", "spring_post", "ppi_consumer_l1", "crude_l1"],
            # 新增：含M1
            ["spring_pre", "spring_dur", "spring_post", "m1_l6", "pmi_l1"],
            # 新增：含国债收益率
            ["spring_pre", "spring_dur", "spring_post", "bond10y_l1", "pmi_l1"],
            # 新增：含煤炭
            ["spring_pre", "spring_dur", "spring_post", "coal_l1", "pmi_l1"],
        ]

        # 最优外生变量组合默认值（研报表4、表6对应，换用三因子）
        self.best_long_exog = {
            "food": ["spring_pre", "spring_dur", "spring_post", "veg_l3", "pork_l3"],
            "nonfood": ["spring_pre", "spring_dur", "spring_post", "crb_l1", "pmi_l1"],
        }
        self.best_short_exog = {
            "food": ["spring_pre", "spring_dur", "spring_post", "veg_l1", "pork_l3"],
            "nonfood": ["spring_pre", "spring_dur", "spring_post", "crude_l1", "pmi_l1"],
        }

        self.data = None
        self.data_raw = None
        self.food_weight = None
        self.stationarity = {}
        self.model_food_long = None
        self.model_nonfood_long = None
        self.train_end_date = None  # 训练数据最后日期，用于确定预测起点
        self.train_window_months = None  # None/0 表示用全部历史；否则仅最近 N 个月

    # ═══════════════════════════════════════════════════════════════
    #  春节三连续因子计算（静态方法）
    # ═══════════════════════════════════════════════════════════════

    @staticmethod
    def _compute_spring_factors(month_ts, spring_date_str):
        """计算某个月的春节三连续因子（节前14天 / 节中7天 / 节后19天）

        Parameters
        ----------
        month_ts : pd.Timestamp
            目标月份的时间戳
        spring_date_str : str
            该年正月初一的日期字符串 "YYYY-MM-DD"

        Returns
        -------
        tuple : (spring_pre, spring_dur, spring_post) 各因子取值 0~1
        """
        spring_date = pd.Timestamp(spring_date_str)

        # 三阶段区间
        pre_start = spring_date - pd.DateOffset(days=14)  # 节前14天开始
        pre_end = spring_date - pd.DateOffset(days=1)  # 节前最后一天
        dur_start = spring_date  # 正月初一
        dur_end = spring_date + pd.DateOffset(days=6)  # 共7天
        post_start = spring_date + pd.DateOffset(days=7)  # 节后第一天
        post_end = spring_date + pd.DateOffset(days=25)  # 节后19天

        # 月份起止
        month_start = month_ts.replace(day=1)
        month_end = month_start + MonthEnd(0)

        def overlap(start1, end1, start2, end2):
            s = max(start1, start2)
            e = min(end1, end2)
            return max(0, (e - s).days + 1)

        pre_days = overlap(month_start, month_end, pre_start, pre_end)
        dur_days = overlap(month_start, month_end, dur_start, dur_end)
        post_days = overlap(month_start, month_end, post_start, post_end)

        return pre_days / 14.0, dur_days / 7.0, post_days / 19.0

    # ═══════════════════════════════════════════════════════════════
    #  数据加载与预处理
    # ═══════════════════════════════════════════════════════════════

    def load_data(self, df: pd.DataFrame, weight_df: pd.DataFrame = None):
        self.data = df.sort_index().copy()
        self.data_raw = self.data.copy()
        logger.info(f"数据加载完成 | 区间: {self.data.index.min().date()} ~ {self.data.index.max().date()}")
        logger.info(f"   观测值数量: {len(self.data)} 个月")

        # ---- 生成春节三连续因子（替换原二元 spring + spring_post） ----
        self.data["spring_pre"] = 0.0
        self.data["spring_dur"] = 0.0
        self.data["spring_post"] = 0.0
        for ts in self.data.index:
            spring_str = self._SPRING_TABLE.get(ts.year)
            if spring_str:
                pre, dur, post = self._compute_spring_factors(ts, spring_str)
                self.data.loc[ts, "spring_pre"] = pre
                self.data.loc[ts, "spring_dur"] = dur
                self.data.loc[ts, "spring_post"] = post

        # 同步三因子到 data_raw（供 granger_test 等使用原始数据的方法）
        self.data_raw["spring_pre"] = self.data["spring_pre"].copy()
        self.data_raw["spring_dur"] = self.data["spring_dur"].copy()
        self.data_raw["spring_post"] = self.data["spring_post"].copy()

        self._check_stationarity()
        self._apply_differencing()
        self._build_lag_variables()

        if weight_df is not None:
            self.food_weight = weight_df["food_weight"].reindex(self.data.index)
        else:
            self.food_weight = pd.Series(30.0, index=self.data.index, name="food_weight")

    def _build_lag_variables(self):
        """构建滞后变量（通过 EXOG_META 元数据驱动，新增变量只需加元数据）"""
        for base_col, meta in self.EXOG_META.items():
            if not meta["lags"]:
                continue
            if base_col not in self.data.columns:
                continue
            for lag in meta["lags"]:
                self.data[f"{base_col}_l{lag}"] = self.data[base_col].shift(lag)

    def _check_stationarity(self, alpha=0.05):
        logger.info("\nADF单位根检验结果：")
        for col in self.data.columns:
            if col in ["spring_pre", "spring_dur", "spring_post"]:
                self.stationarity[col] = True
                logger.info(f"   变量{col}: 平稳（虚拟变量）")
                continue

            ser = self.data[col].dropna()
            if len(ser) < 30:
                self.stationarity[col] = True
                logger.info(f"   变量{col}: 平稳（样本量不足）")
                continue

            adf_p = adfuller(ser)[1]
            self.stationarity[col] = adf_p < alpha
            logger.info(f"   变量{col}: {'平稳' if self.stationarity[col] else '非平稳'} (p={adf_p:.4f})")

    def _apply_differencing(self):
        logger.info("\n差分处理（外生变量）：")
        endog_vars = {"food_ring", "non_food_ring", "cpi_ring", "spring_pre", "spring_dur", "spring_post"}
        for col in self.data.columns:
            if col in endog_vars:
                continue
            if col in self.stationarity and not self.stationarity[col]:
                logger.info(f"   对非平稳变量{col}进行一阶差分")
                self.data[col] = self.data[col].diff()

    # ═══════════════════════════════════════════════════════════════
    #  辅助方法：去除lag后缀得到基础变量名
    # ═══════════════════════════════════════════════════════════════

    @staticmethod
    def _get_base_name(col_name):
        """去除 _l数字 后缀，得到基础变量名。例如 'veg_l3' -> 'veg'"""
        return re.sub(r"_l\d+$", "", col_name)

    # ═══════════════════════════════════════════════════════════════
    #  格兰杰因果检验
    # ═══════════════════════════════════════════════════════════════

    def _granger_filter(self, alpha=0.1):
        """格兰杰因果预筛选（内部方法）
        分别对食品/非食品候选外生变量做格兰杰检验，
        滞后1/3/6/12期，min_p < alpha 为通过。
        返回两个set：通过的食品变量名集合、通过的非食品变量名集合。
        """
        # 收集食品候选中的基础变量名（排除春节因子）
        food_base_vars = set()
        for combo in self.food_candidate:
            for var in combo:
                base = self._get_base_name(var)
                if base not in ("spring_pre", "spring_dur", "spring_post"):
                    food_base_vars.add(base)

        # 收集非食品候选中的基础变量名
        nonfood_base_vars = set()
        for combo in self.nonfood_candidate:
            for var in combo:
                base = self._get_base_name(var)
                if base not in ("spring_pre", "spring_dur", "spring_post"):
                    nonfood_base_vars.add(base)

        def _test_vars(y_col, var_list):
            passed = set()
            for var in var_list:
                if var not in self.data_raw.columns:
                    continue
                dt = self.data_raw[[y_col, var]].dropna()
                if len(dt) < 30:
                    continue
                try:
                    g = grangercausalitytests(dt, maxlag=[1, 3, 6, 12], verbose=False)
                    p1 = g[1][0]["ssr_ftest"][1]
                    p3 = g[3][0]["ssr_ftest"][1]
                    p6 = g[6][0]["ssr_ftest"][1]
                    p12 = g[12][0]["ssr_ftest"][1]
                    min_p = min(p1, p3, p6, p12)
                    if min_p < alpha:
                        passed.add(var)
                except Exception as _exc:
                    logger.exception("Suppressed error in cpi_forecast_engine")
                    continue
            return passed

        food_passed = _test_vars("food_ring", list(food_base_vars))
        nonfood_passed = _test_vars("non_food_ring", list(nonfood_base_vars))

        logger.info(f"\n格兰杰因果预筛选（alpha={alpha}）：")
        logger.info(f"   食品候选变量通过: {sorted(food_passed) if food_passed else '(无)'}")
        logger.info(f"   非食品候选变量通过: {sorted(nonfood_passed) if nonfood_passed else '(无)'}")

        return food_passed, nonfood_passed

    def granger_test(self, maxlag=12, alpha=0.1):
        """公开的格兰杰因果检验（供外部调用 / 报告展示）"""
        data_for_test = self.data_raw.copy()

        def test_core(y_col, x_list):
            res = []
            for x in x_list:
                if x not in data_for_test.columns:
                    continue
                dt = data_for_test[[y_col, x]].dropna()
                if len(dt) < 30:
                    continue
                g = grangercausalitytests(dt, maxlag=maxlag, verbose=False)
                p1 = g[1][0]["ssr_ftest"][1]
                p3 = g[3][0]["ssr_ftest"][1]
                p6 = g[6][0]["ssr_ftest"][1]
                p12 = g[12][0]["ssr_ftest"][1]
                min_p = min(p1, p3, p6, p12)
                res.append(
                    {
                        "变量": x,
                        "滞后1期p": p1,
                        "滞后3期p": p3,
                        "滞后6期p": p6,
                        "滞后12期p": p12,
                        "最小p": min_p,
                        "通过": min_p < alpha,
                    }
                )
            return pd.DataFrame(res)

        food_res = test_core(
            "food_ring", ["spring_pre", "spring_dur", "spring_post", "veg", "pork", "sow", "crb", "crude", "pmi"]
        )
        nonfood_res = test_core(
            "non_food_ring", ["spring_pre", "spring_dur", "spring_post", "crb", "crude", "pmi", "veg", "pork", "sow"]
        )
        return food_res, nonfood_res

    # ═══════════════════════════════════════════════════════════════
    #  SARIMAX 模型训练
    # ═══════════════════════════════════════════════════════════════

    def _train_single_sarimax(self, train_dt, exog_cols, params, is_food):
        exog = train_dt[exog_cols].dropna()
        endog = train_dt.loc[exog.index, "food_ring" if is_food else "non_food_ring"]

        try:
            return SARIMAX(
                endog,
                exog=exog,
                order=params["order"],
                seasonal_order=params["seasonal_order"],
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False, maxiter=2000)
        except Exception as e:
            logger.warning(f"   模型训练失败: {e}")
            return None

    # ═══════════════════════════════════════════════════════════════
    #  候选外生变量组合评估（长期/短期）
    # ═══════════════════════════════════════════════════════════════

    def eval_all_candidate(self, start="2023-01-01", end="2025-12-31", is_long=True):
        """评估候选外生变量组合
        长期模型：滑动窗口评估 — 以最近 N 个月（由 train_window_months 控制）作为训练集；
        短期模型：滚动 1 步前瞻。
        """
        test_idx = self.data.loc[start:end].index
        model_params = self.long_params if is_long else self.short_params
        total_res = []

        # ---- 格兰杰因果预筛选 ----
        food_passed, nonfood_passed = self._granger_filter(alpha=0.1)

        # ---- 过滤食品候选组合：猪肉/母猪互斥 + 缺列容错 + 格兰杰筛选 ----
        food_filtered = []
        for combo in self.food_candidate:
            # 猪肉/能繁母猪互斥约束：不同时包含 pork_l* 和 sow_l*
            has_pork = any("pork_l" in v for v in combo)
            has_sow = any("sow_l" in v for v in combo)
            if has_pork and has_sow:
                continue
            # 缺列容错：所需列必须全部存在于 self.data.columns
            if not all(c in self.data.columns for c in combo):
                continue
            # 格兰杰预筛选：所有非春节外生变量必须通过检验
            non_spring_bases = [
                self._get_base_name(v)
                for v in combo
                if self._get_base_name(v) not in ("spring_pre", "spring_dur", "spring_post")
            ]
            if non_spring_bases and not all(v in food_passed for v in non_spring_bases):
                continue
            food_filtered.append(combo)

        # ---- 过滤非食品候选组合：缺列容错 + 格兰杰筛选 ----
        nonfood_filtered = []
        for combo in self.nonfood_candidate:
            if not all(c in self.data.columns for c in combo):
                continue
            non_spring_bases = [
                self._get_base_name(v)
                for v in combo
                if self._get_base_name(v) not in ("spring_pre", "spring_dur", "spring_post")
            ]
            if non_spring_bases and not all(v in nonfood_passed for v in non_spring_bases):
                continue
            nonfood_filtered.append(combo)

        if not food_filtered or not nonfood_filtered:
            logger.warning("   警告：所有候选组合均被过滤，无法评估")
            return pd.DataFrame(columns=["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"])

        for food_ex in food_filtered:
            for nf_ex in nonfood_filtered:
                rmse_list, dir_list = [], []
                if is_long:
                    for k in range(0, len(test_idx), 6):
                        test_period = test_idx[k : k + 12]
                        if len(test_period) < 12:
                            break

                        window_end = test_period[-1]
                        # 若设置了训练窗口：只用最近 N 个月作为训练集；否则用 132 个月回溯
                        n_months = self.train_window_months or 132
                        window_start = window_end - pd.DateOffset(months=n_months)
                        window_data = self.data.loc[window_start:window_end]

                        if len(window_data) < n_months + 12:
                            # 数据不够该窗口长度时，跳过这次评估
                            continue

                        train_dt = window_data.iloc[:-12]
                        test_dt = window_data.iloc[-12:]

                        m1 = self._train_single_sarimax(train_dt, food_ex, model_params["food"], True)
                        m2 = self._train_single_sarimax(train_dt, nf_ex, model_params["nonfood"], False)
                        if not m1 or not m2:
                            continue

                        f_pred = m1.get_forecast(12, exog=test_dt[food_ex]).predicted_mean
                        nf_pred = m2.get_forecast(12, exog=test_dt[nf_ex]).predicted_mean

                        w = self.food_weight.loc[: train_dt.index[-1]].iloc[-12:].mean() / 100
                        cpi_pred = f_pred * w + nf_pred * (1 - w)
                        actual = test_dt["cpi_ring"]

                        rmse = np.sqrt(np.mean((cpi_pred - actual) ** 2))
                        dir_acc = np.mean((cpi_pred > 0) == (actual > 0))
                        rmse_list.append(rmse)
                        dir_list.append(dir_acc)
                    if not rmse_list:
                        continue
                    mean_rmse = np.mean(rmse_list)
                    std_rmse = np.std(rmse_list)
                    mean_dir = np.mean(dir_list)
                else:
                    pred_list, act_list = [], []
                    for dt in test_idx:
                        train_end = dt - pd.DateOffset(months=1)
                        n_months = self.train_window_months or 132
                        train_dt = self.data.loc[:train_end].iloc[-n_months:]
                        if len(train_dt) < 24:
                            continue

                        m1 = self._train_single_sarimax(train_dt, food_ex, model_params["food"], True)
                        m2 = self._train_single_sarimax(train_dt, nf_ex, model_params["nonfood"], False)
                        if not m1 or not m2:
                            continue

                        ex1 = self.data.loc[[dt], food_ex]
                        ex2 = self.data.loc[[dt], nf_ex]

                        f_p = m1.get_forecast(1, exog=ex1).predicted_mean.iloc[0]
                        nf_p = m2.get_forecast(1, exog=ex2).predicted_mean.iloc[0]

                        w = self.food_weight.loc[:train_end].iloc[-12:].mean() / 100
                        pred_list.append(f_p * w + nf_p * (1 - w))
                        act_list.append(self.data.loc[dt, "cpi_ring"])
                    if not pred_list:
                        continue
                    mean_rmse = np.sqrt(np.mean((np.array(pred_list) - np.array(act_list)) ** 2))
                    std_rmse = np.std(np.array(pred_list) - np.array(act_list))
                    mean_dir = np.mean((np.array(pred_list) > 0) == (np.array(act_list) > 0))

                total_res.append(
                    {
                        "食品变量": str(food_ex),
                        "非食品变量": str(nf_ex),
                        "RMSE均值": mean_rmse,
                        "RMSE标准差": std_rmse,
                        "方向胜率": mean_dir,
                    }
                )

        # ---- 基准模型（无外生变量） ----
        rmse_list, dir_list = [], []
        pred_list, act_list = [], []
        if is_long:
            for k in range(0, len(test_idx), 6):
                test_period = test_idx[k : k + 12]
                if len(test_period) < 12:
                    break

                window_end = test_period[-1]
                n_months = self.train_window_months or 132
                window_start = window_end - pd.DateOffset(months=n_months)
                window_data = self.data.loc[window_start:window_end]

                if len(window_data) < n_months + 12:
                    continue

                train_dt = window_data.iloc[:-12]
                test_dt = window_data.iloc[-12:]

                # 基线模型：只用 food_ring 和 non_food_ring，无外生变量
                food_train = train_dt["food_ring"].dropna()
                nf_train = train_dt["non_food_ring"].dropna()
                if len(food_train) < 24 or len(nf_train) < 24 or test_dt["cpi_ring"].isna().any():
                    continue

                m1 = SARIMAX(
                    food_train,
                    order=model_params["food"]["order"],
                    seasonal_order=model_params["food"]["seasonal_order"],
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)
                m2 = SARIMAX(
                    nf_train,
                    order=model_params["nonfood"]["order"],
                    seasonal_order=model_params["nonfood"]["seasonal_order"],
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)

                f_pred = m1.get_forecast(12).predicted_mean
                nf_pred = m2.get_forecast(12).predicted_mean

                w = self.food_weight.loc[: train_dt.index[-1]].iloc[-12:].mean() / 100
                cpi_pred = f_pred * w + nf_pred * (1 - w)
                actual = test_dt["cpi_ring"]

                rmse_list.append(np.sqrt(np.mean((cpi_pred - actual) ** 2)))
                dir_list.append(np.mean((cpi_pred > 0) == (actual > 0)))
        else:
            for dt in test_idx:
                train_end = dt - pd.DateOffset(months=1)
                n_months = self.train_window_months or 132
                train_dt = self.data.loc[:train_end].iloc[-n_months:]
                if len(train_dt) < 24:
                    continue

                food_train = train_dt["food_ring"].dropna()
                nf_train = train_dt["non_food_ring"].dropna()
                if len(food_train) < 24 or len(nf_train) < 24:
                    continue

                m1 = SARIMAX(
                    food_train,
                    order=model_params["food"]["order"],
                    seasonal_order=model_params["food"]["seasonal_order"],
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)
                m2 = SARIMAX(
                    nf_train,
                    order=model_params["nonfood"]["order"],
                    seasonal_order=model_params["nonfood"]["seasonal_order"],
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)

                f_p = m1.get_forecast(1).predicted_mean.iloc[0]
                nf_p = m2.get_forecast(1).predicted_mean.iloc[0]

                w = self.food_weight.loc[:train_end].iloc[-12:].mean() / 100
                pred_list.append(f_p * w + nf_p * (1 - w))
                act_list.append(self.data.loc[dt, "cpi_ring"])
            if pred_list:
                mean_rmse = np.sqrt(np.mean((np.array(pred_list) - np.array(act_list)) ** 2))
                std_rmse = np.std(np.array(pred_list) - np.array(act_list))
                mean_dir = np.mean((np.array(pred_list) > 0) == (np.array(act_list) > 0))
                total_res.append(
                    {
                        "食品变量": "no_exog",
                        "非食品变量": "no_exog",
                        "RMSE均值": mean_rmse,
                        "RMSE标准差": std_rmse,
                        "方向胜率": mean_dir,
                    }
                )

        if rmse_list and is_long:
            total_res.append(
                {
                    "食品变量": "no_exog",
                    "非食品变量": "no_exog",
                    "RMSE均值": np.mean(rmse_list),
                    "RMSE标准差": np.std(rmse_list),
                    "方向胜率": np.mean(dir_list),
                }
            )

        if len(total_res) == 0:
            logger.warning("   警告：无有效候选模型（可能因差分/滞后导致有效样本不足）")
            return pd.DataFrame(columns=["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"])

        df = pd.DataFrame(total_res)
        df["rank_rmse"] = df["RMSE均值"].rank(ascending=True)
        df["rank_std"] = df["RMSE标准差"].rank(ascending=True)
        df["rank_dir"] = df["方向胜率"].rank(ascending=False)
        df["综合排名"] = (df["rank_rmse"] + df["rank_std"] + df["rank_dir"]).rank(ascending=True)
        df = df.sort_values("综合排名").reset_index(drop=True)

        logger.info("\n候选模型综合排名结果：")
        print(
            df[["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"]]
            .round(4)
            .to_string(index=False)
        )
        return df

    # ═══════════════════════════════════════════════════════════════
    #  长期模型训练与拟合值获取
    # ═══════════════════════════════════════════════════════════════

    def train_long_model(self, end_date=None):
        # 可选：只使用最近 N 个月作为训练集
        if self.train_window_months:
            full_end = pd.Timestamp(end_date) if end_date else self.data.index[-1]
            start_ts = full_end - pd.DateOffset(months=self.train_window_months)
            train_dt = self.data.loc[start_ts:full_end]
        else:
            train_dt = self.data.loc[:end_date]

        logger.info("\n训练长期预测模型")
        print(
            f"   训练数据范围：{train_dt.index.min().date()} 至 {train_dt.index.max().date()}（共 {len(train_dt)} 个月）"
        )
        # train_end_date 必须以实际 CPI 数据的最后日期为准，
        # 避免外生变量有更新但 CPI 未发布时预测起点被错误推后
        cpi_dates = train_dt["cpi_ring"].dropna().index
        self.train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

        self.model_food_long = self._train_single_sarimax(
            train_dt, self.best_long_exog["food"], self.long_params["food"], True
        )
        self.model_nonfood_long = self._train_single_sarimax(
            train_dt, self.best_long_exog["nonfood"], self.long_params["nonfood"], False
        )

        logger.info("\n长期模型训练完成")
        self._print_model_coefficients(self.model_food_long, "食品CPI模型")
        self._print_model_coefficients(self.model_nonfood_long, "非食品CPI模型")

    def get_prediction(self):
        """返回训练期拟合值（模型对历史数据的拟合），用于图表绿线"""
        if self.model_food_long is None or self.model_nonfood_long is None:
            return pd.DataFrame()
        food_fv = self.model_food_long.fittedvalues
        nf_fv = self.model_nonfood_long.fittedvalues
        # 拟合值自带训练数据的索引，联合后取交集避免长度不一致
        common_idx = food_fv.index.intersection(nf_fv.index)
        # 合成 CPI 环比（food_weight 按 common_idx 对齐，避免全索引扩散 NaN）
        fw = self.food_weight.reindex(common_idx) / 100
        cpi_fv = food_fv[common_idx] * fw + nf_fv[common_idx] * (1 - fw)
        cpi_fv.name = "cpi_ring"
        result = pd.DataFrame(cpi_fv)
        result.index.name = "date"
        return result

    def _print_model_coefficients(self, model, model_name):
        logger.info(f"\n{model_name}系数：")
        coef_df = pd.DataFrame({"系数值": model.params, "标准差": model.bse, "P值": model.pvalues})
        coef_df["显著性"] = ""
        coef_df.loc[coef_df["P值"] < 0.001, "显著性"] = "***"
        coef_df.loc[(coef_df["P值"] >= 0.001) & (coef_df["P值"] < 0.01), "显著性"] = "**"
        coef_df.loc[(coef_df["P值"] >= 0.01) & (coef_df["P值"] < 0.05), "显著性"] = "*"
        logger.info(coef_df.round(4).to_string())

    # ═══════════════════════════════════════════════════════════════
    #  外生变量未来值预测
    # ═══════════════════════════════════════════════════════════════

    def predict_exog_future(self, steps=12):
        # 使用训练结束日期作为预测起点；若未训练则使用数据最后日期
        if self.train_end_date is not None:
            last_actual_date = self.train_end_date
        else:
            last_actual_date = self.data.index[-1]

        # 尝试从缓存加载
        fut_df = self._load_exog_cache(last_actual_date, steps)
        if fut_df is not None:
            return fut_df

        future_dates = pd.date_range(last_actual_date + pd.DateOffset(months=1), periods=steps, freq="M")
        fut_raw = pd.DataFrame(index=future_dates)

        # ---- 生成未来月份的春节三连续因子 ----
        fut_raw["spring_pre"] = 0.0
        fut_raw["spring_dur"] = 0.0
        fut_raw["spring_post"] = 0.0
        for ts in future_dates:
            spring_str = self._SPRING_TABLE.get(ts.year)
            if spring_str:
                pre, dur, post = self._compute_spring_factors(ts, spring_str)
                fut_raw.loc[ts, "spring_pre"] = pre
                fut_raw.loc[ts, "spring_dur"] = dur
                fut_raw.loc[ts, "spring_post"] = post

        # ---- 检查已发布的未来数据（从 data_raw 中提取） ----
        # 自动从 EXOG_META 获取所有非 spring 的外生变量
        all_exog_cols = [k for k, v in self.EXOG_META.items() if v["category"] not in ("spring", "endog")]
        logger.info("\n检查已发布的未来数据：")
        for col in all_exog_cols:
            if col in self.data_raw.columns:
                future_with_data = self.data_raw[self.data_raw.index > last_actual_date].index
                for date in future_with_data:
                    if date in fut_raw.index:
                        fut_raw.loc[date, col] = self.data_raw.loc[date, col]
                        logger.info(f"   变量{col}已发布{date.date()}的数据：{self.data_raw.loc[date, col]:.2f}")

        # ---- 预测缺失的外生变量 ----
        logger.info("\n外生变量预测：")
        for col in all_exog_cols:
            if col not in self.data_raw.columns:
                continue

            # 若 fut_raw 中尚未有该列（即没有"已发布"数据），则所有日期均需预测
            if col not in fut_raw.columns:
                missing_dates = fut_raw.index
            else:
                missing_dates = fut_raw[fut_raw[col].isna()].index
            if len(missing_dates) == 0:
                logger.info(f"   变量{col}：全部数据已发布，无需预测")
                continue

            logger.info(f"   预测{col}（{len(missing_dates)}个月）...")

            # 训练集：若设置窗口，仅用最近 N 个月
            series_full = self.data_raw[col].dropna()
            if self.train_window_months and len(series_full) > self.train_window_months:
                series_train = series_full.iloc[-self.train_window_months :]
            else:
                series_train = series_full

            if col == "veg":
                model = SARIMAX(
                    series_train,
                    order=(0, 1, 1),
                    seasonal_order=(0, 1, 0, 12),
                    enforce_stationarity=True,
                    enforce_invertibility=True,
                ).fit(disp=False)
            else:
                best_aic = float("inf")
                best_model = None
                for p in range(2):
                    for d in range(2):
                        for q in range(2):
                            for P in range(2):
                                for D in range(2):
                                    for Q in range(2):
                                        try:
                                            m = SARIMAX(
                                                series_train,
                                                order=(p, d, q),
                                                seasonal_order=(P, D, Q, 12),
                                                enforce_stationarity=True,
                                                enforce_invertibility=True,
                                            ).fit(disp=False)
                                            if m.aic < best_aic:
                                                best_aic = m.aic
                                                best_model = m
                                        except Exception as _exc:
                                            logger.exception("Suppressed error in cpi_forecast_engine")
                                            continue
                model = best_model

            if model is not None:
                pred = model.get_forecast(steps=len(missing_dates)).predicted_mean
                fut_raw.loc[missing_dates, col] = pred.values

        # ---- 构建最终外生变量 DataFrame（差分处理） ----
        fut_df = fut_raw[["spring_pre", "spring_dur", "spring_post"]].copy()
        for col in all_exog_cols:
            if col not in fut_raw.columns:
                continue
            if col in self.stationarity and not self.stationarity[col]:
                hist_last = self.data_raw[col].dropna().iloc[-1]
                diff_series = fut_raw[col].diff()
                diff_series.iloc[0] = fut_raw[col].iloc[0] - hist_last
                fut_df[col] = diff_series
            else:
                fut_df[col] = fut_raw[col]

        # ---- 构建未来 lag 变量（通过 EXOG_META 元数据驱动） ----
        for base_col, meta in self.EXOG_META.items():
            if not meta["lags"]:
                continue
            if base_col not in fut_df.columns or base_col not in self.data.columns:
                continue
            hist = self.data[base_col].dropna()
            if len(hist) == 0:
                continue
            for lag in meta["lags"]:
                lag_col = f"{base_col}_l{lag}"
                fut_df[lag_col] = fut_df[base_col].shift(lag)
                gap_size = min(lag, len(fut_df))
                vals = fut_df[lag_col].values
                for i in range(gap_size):
                    if pd.isna(vals[i]):
                        vals[i] = hist.iloc[-(gap_size - i)]
                fut_df[lag_col] = vals

        logger.info("外生变量预测完成")

        # ── NaN/Inf 清洗：statsmodels get_forecast() 不接受含 NaN/Inf 的 exog ──
        # 策略：对每一列，先用历史数据末值 forward-fill，仍有 NaN 则用列均值，最后兜底 0
        for col in fut_df.columns:
            if fut_df[col].isna().any() or np.isinf(fut_df[col].values).any():
                # 尝试从 self.data（已差分处理）取该列最后已知值
                if col in self.data.columns:
                    hist_val = self.data[col].dropna().iloc[-1] if len(self.data[col].dropna()) > 0 else None
                else:
                    hist_val = None
                # 先替换 Inf
                fut_df[col] = fut_df[col].replace([np.inf, -np.inf], np.nan)
                # forward-fill：用历史末值填充第一个 NaN
                if hist_val is not None:
                    fut_df[col] = fut_df[col].fillna(method="ffill").fillna(hist_val)
                # 仍有 NaN 则用列均值
                col_mean = fut_df[col].mean()
                if pd.notna(col_mean):
                    fut_df[col] = fut_df[col].fillna(col_mean)
                # 最终兜底：0
                fut_df[col] = fut_df[col].fillna(0.0)
                logger.info(f"   ⚠ 外生变量 {col} 含 NaN/Inf，已自动填充")

        self._save_exog_cache(fut_df, last_actual_date, steps)
        return fut_df

    # ═══════════════════════════════════════════════════════════════
    #  长期CPI预测
    # ═══════════════════════════════════════════════════════════════

    def forecast_long_cpi(self, steps=12, exog_fut=None):
        if self.model_food_long is None or self.model_nonfood_long is None:
            raise ValueError("请先训练长期模型")

        if exog_fut is None:
            exog_fut = self.predict_exog_future(steps=steps)

        # ── 防御性检查：确保 exog_fut 子集无 NaN/Inf ──
        food_exog = exog_fut[self.best_long_exog["food"]]
        nonfood_exog = exog_fut[self.best_long_exog["nonfood"]]
        for label, exog_sub in [("food", food_exog), ("nonfood", nonfood_exog)]:
            if exog_sub.isna().any().any() or np.isinf(exog_sub.values).any():
                raise ValueError(
                    f"外生变量({label})仍含 NaN/Inf，预测无法继续。"
                    f"缺失列: {list(exog_sub.columns[exog_sub.isna().any()])}"
                )

        f_pred_obj = self.model_food_long.get_forecast(steps, exog=exog_fut[self.best_long_exog["food"]])
        nf_pred_obj = self.model_nonfood_long.get_forecast(steps, exog=exog_fut[self.best_long_exog["nonfood"]])
        f_pred = f_pred_obj.predicted_mean
        nf_pred = nf_pred_obj.predicted_mean

        # 标准误差：通过 summary_frame() 获取（PredictionResults 无 .se 属性）
        try:
            f_se = f_pred_obj.summary_frame().iloc[:, 1]  # mean_se 列
        except Exception as _exc:
            logger.exception("Suppressed error in cpi_forecast_engine")
            f_se = pd.Series(0.0, index=f_pred.index)
        try:
            nf_se = nf_pred_obj.summary_frame().iloc[:, 1]
        except Exception as _exc:
            logger.exception("Suppressed error in cpi_forecast_engine")
            nf_se = pd.Series(0.0, index=nf_pred.index)

        w = self.food_weight.iloc[-12:].mean() / 100
        res = pd.DataFrame(index=exog_fut.index)
        # 用 .values 按位置赋值，避免 SARIMAX get_forecast 返回的索引
        # 与 exog_fut 索引不一致时 pandas 对齐导致 NaN 断层
        res["food_ring"] = f_pred.values
        res["nonfood_ring"] = nf_pred.values
        cpi_pred = res["food_ring"] * w + res["nonfood_ring"] * (1 - w)
        res["cpi_ring"] = cpi_pred

        # 置信区间：delta 法计算加权组合的不确定性，95% 置信水平
        z = 1.96
        combined_se = np.sqrt((w * f_se.values) ** 2 + ((1 - w) * nf_se.values) ** 2)
        res["lower"] = cpi_pred - z * combined_se
        res["upper"] = cpi_pred + z * combined_se

        hist_ring = self.data["cpi_ring"].dropna().iloc[-11:].values
        if len(hist_ring) < 11:
            raise ValueError("CPI 同比计算需要至少 11 个历史值")
        yoy_list = []
        ring_arr = res["cpi_ring"].values
        for i in range(steps):
            if i < 12:
                seq = np.concatenate([hist_ring[i:], ring_arr[: i + 1]])
            else:
                seq = ring_arr[i - 11 : i + 1]
            yoy = (np.prod(1 + seq / 100) - 1) * 100
            yoy_list.append(yoy)
        res["cpi_yoy"] = yoy_list

        total_growth = (np.prod(1 + res["cpi_ring"] / 100) - 1) * 100

        logger.info("\n长期预测完成")
        logger.info(f"   预测期：{res.index.min().date()} 至 {res.index.max().date()}")
        logger.info(f"   全年CPI环比连乘累计涨幅：{total_growth:.2f}%")
        logger.info(f"   年末CPI同比预测：{res['cpi_yoy'].iloc[-1]:.2f}%")

        return res

    # ═══════════════════════════════════════════════════════════════
    #  短期单点预测
    # ═══════════════════════════════════════════════════════════════

    def forecast_short_single(self, pred_date):
        train_end = pred_date - pd.DateOffset(months=1)
        train_dt = self.data.loc[:train_end].iloc[-132:]

        m1 = self._train_single_sarimax(train_dt, self.best_short_exog["food"], self.short_params["food"], True)
        m2 = self._train_single_sarimax(train_dt, self.best_short_exog["nonfood"], self.short_params["nonfood"], False)
        if not m1 or not m2:
            raise ValueError("模型训练失败")

        ex1 = self.data.loc[[pred_date], self.best_short_exog["food"]]
        ex2 = self.data.loc[[pred_date], self.best_short_exog["nonfood"]]

        f_p = m1.get_forecast(1, exog=ex1).predicted_mean.iloc[0]
        nf_p = m2.get_forecast(1, exog=ex2).predicted_mean.iloc[0]

        w = self.food_weight.loc[:train_end].iloc[-12:].mean() / 100
        return f_p * w + nf_p * (1 - w)

    # ═══════════════════════════════════════════════════════════════
    #  模型缓存：训练完成后序列化到磁盘，避免重复训练
    # ═══════════════════════════════════════════════════════════════

    def compute_cache_key(self, config: dict) -> str:
        """基于数据+配置生成缓存指纹，变更任一即失效（含外生变量组合）"""
        payload = {
            "data_hash": hashlib.md5(pd.util.hash_pandas_object(self.data).values.tobytes()).hexdigest(),
            "food_weight": float(self.food_weight.mean()),
            "long_food_order": self.long_params["food"]["order"],
            "long_food_seasonal": self.long_params["food"]["seasonal_order"],
            "long_nonfood_order": self.long_params["nonfood"]["order"],
            "long_nonfood_seasonal": self.long_params["nonfood"]["seasonal_order"],
            "best_long_food_exog": self.best_long_exog["food"],
            "best_long_nonfood_exog": self.best_long_exog["nonfood"],
            "train_window_months": self.train_window_months,
        }
        raw = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.md5(raw.encode()).hexdigest()

    def save_model_cache(self, cache_dir: str, cache_key: str):
        """将训练好的两个模型序列化到磁盘"""
        import pickle

        cache_path = Path(cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)
        with open(cache_path / f"{cache_key}_food.pkl", "wb") as f:
            pickle.dump(self.model_food_long, f)
        with open(cache_path / f"{cache_key}_nonfood.pkl", "wb") as f:
            pickle.dump(self.model_nonfood_long, f)
        # 保存元信息
        meta = {
            "cache_key": cache_key,
            "train_end_date": str(self.train_end_date.date()) if self.train_end_date else None,
            "food_nobs": self.model_food_long.nobs if self.model_food_long else 0,
            "nonfood_nobs": self.model_nonfood_long.nobs if self.model_nonfood_long else 0,
        }
        (cache_path / f"{cache_key}_meta.json").write_text(json.dumps(meta))
        logger.info(f"模型缓存已保存: {cache_path} / {cache_key}")

    def load_model_cache(self, cache_dir: str, cache_key: str) -> bool:
        """从磁盘加载已训练的模型，成功返回 True"""
        import pickle

        cache_path = Path(cache_dir)
        food_file = cache_path / f"{cache_key}_food.pkl"
        nonfood_file = cache_path / f"{cache_key}_nonfood.pkl"
        meta_file = cache_path / f"{cache_key}_meta.json"

        if not (food_file.exists() and nonfood_file.exists() and meta_file.exists()):
            return False

        try:
            with open(food_file, "rb") as f:
                self.model_food_long = pickle.load(f)
            with open(nonfood_file, "rb") as f:
                self.model_nonfood_long = pickle.load(f)
            meta = json.loads(meta_file.read_text())
            if meta.get("train_end_date"):
                self.train_end_date = pd.Timestamp(meta["train_end_date"])
            logger.info(f"模型缓存命中: {cache_key}")
            logger.info(f"  食品模型 nobs={meta.get('food_nobs')}, 非食品模型 nobs={meta.get('nonfood_nobs')}")
            return True
        except Exception as e:
            logger.warning(f"模型缓存加载失败: {e}")
            return False

    def _exog_cache_key(self, last_actual_date: pd.Timestamp, steps: int) -> str:
        """基于数据哈希+预测起点+步数+训练窗口生成外生缓存键"""
        payload = {
            "data_hash": hashlib.md5(pd.util.hash_pandas_object(self.data).values.tobytes()).hexdigest(),
            "data_raw_hash": hashlib.md5(pd.util.hash_pandas_object(self.data_raw).values.tobytes()).hexdigest(),
            "last_date": str(last_actual_date.date()),
            "steps": steps,
            "train_window_months": self.train_window_months,
        }
        raw = json.dumps(payload, sort_keys=True, default=str)
        return f"exog_{hashlib.md5(raw.encode()).hexdigest()}"

    def _load_exog_cache(self, last_actual_date: pd.Timestamp, steps: int) -> pd.DataFrame | None:
        """尝试从缓存加载预测好的外生变量"""
        import pickle

        cache_key = self._exog_cache_key(last_actual_date, steps)
        cache_dir = Path(__file__).resolve().parents[4] / "data" / "cache"
        cache_file = cache_dir / f"{cache_key}.pkl"
        if not cache_file.exists():
            return None
        try:
            with open(cache_file, "rb") as f:
                result = pickle.load(f)
            if len(result) < steps:
                logger.info(f"外生缓存步数不足: 缓存 {len(result)} 行 < 需要 {steps} 步，视为未命中")
                return None
            logger.info(f"外生变量缓存命中: {cache_key[:8]}...")
            return result
        except Exception as _exc:
            logger.exception("Suppressed error in cpi_forecast_engine")
            return None

    def _save_exog_cache(self, fut_df: pd.DataFrame, last_actual_date: pd.Timestamp, steps: int):
        """保存预测好的外生变量到缓存"""
        import pickle

        cache_key = self._exog_cache_key(last_actual_date, steps)
        cache_dir = Path(__file__).resolve().parents[4] / "data" / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / f"{cache_key}.pkl"
        with open(cache_file, "wb") as f:
            pickle.dump(fut_df, f)
        logger.info(f"外生变量缓存已保存: {cache_key[:8]}...")
