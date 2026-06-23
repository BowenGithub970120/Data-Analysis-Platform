"""CPI预测引擎 — 聚合器（DDD 应用层入口）

CPICpiForecast 类作为状态持有者，所有计算委托给 infrastructure/cpi_engine/ 子模块。
保持与原始 domain/cpi_forecast_engine.py 100% API 兼容。
"""

import warnings
from pathlib import Path

import pandas as pd

from .config import (
    BEST_LONG_EXOG,
    BEST_SHORT_EXOG,
    FOOD_CANDIDATE,
    LONG_PARAMS,
    NONFOOD_CANDIDATE,
    SHORT_PARAMS,
    SPRING_TABLE,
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
        self.granger_alpha = 0.1  # 格兰杰因果检验显著性水平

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

        self.data, self.data_raw, self.food_weight, self.stationarity = dp_load_data(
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
    #  长期模型训练
    # ═══════════════════════════════════════════════════════════════

    def train_long_model(self, end_date=None):
        """训练长期CPI预测模型（食品+非食品）。

        Parameters
        ----------
        end_date : str or pd.Timestamp, optional
            训练截止日期，None 表示用数据最后日期
        """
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

        Returns
        -------
        pd.DataFrame
            index 为日期，包含 cpi_ring 列
        """
        from .forecaster import get_predictions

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
