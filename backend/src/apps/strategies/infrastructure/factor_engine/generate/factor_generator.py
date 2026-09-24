"""
因子生成器 — 高层接口

整合公式引擎和类模式两种因子构建方式：

  1. 公式模式（formula）：字符串公式 → FormulaEngine → pd.Series
  2. 类模式（class）：继承 FactorBase → 实现 compute() → pd.Series

提供统一的 FactorGenerator.run() 接口，供 work_nodes 调用。

典型用法：
    # 公式模式
    gen = FactorGenerator(formulas=["(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)"],
                          names=["momentum_1d"])
    result_df = gen.run(df_market)

    # 类模式（子类化）
    class MomentumFactor(FactorBase):
        name = "momentum_1d"
        def compute(self, df: pd.DataFrame) -> pd.Series:
            return (df["close"] - df["close"].shift(1)) / df["close"].shift(1)

    gen = FactorGenerator(factor_classes=[MomentumFactor])
    result_df = gen.run(df_market)
"""

import logging
from abc import ABC, abstractmethod

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import FormulaEngine

logger = logging.getLogger(__name__)


class FactorBase(ABC):
    """类模式因子基类

    子类需：
      1. 设置类属性 name（因子名称）
      2. 实现 compute(df) 方法返回 pd.Series
    """

    #: 因子唯一名称，子类必须覆盖
    name: str = "unnamed_factor"
    #: 因子描述（可选）
    description: str = ""
    #: 因子分类（可选）：如 'momentum' / 'value' / 'quality' / 'volatility'
    category: str = "custom"

    @abstractmethod
    def compute(self, df: pd.DataFrame) -> pd.Series:
        """计算因子值。

        Args:
            df: 行情数据 DataFrame，至少包含 date / symbol 列和行情字段

        Returns:
            pd.Series，index 与 df 一致
        """
        ...

    def run(self, df: pd.DataFrame) -> pd.Series:
        """执行因子计算，带异常捕获"""
        try:
            series = self.compute(df)
            if not isinstance(series, pd.Series):
                series = pd.Series(series, index=df.index)
            series = series.astype(float)
            series.name = self.name
            logger.info(
                "类因子计算完成: name=%s, non_null=%d/%d",
                self.name,
                series.notna().sum(),
                len(series),
            )
            return series
        except Exception as e:
            logger.error("类因子计算失败: name=%s, error=%s", self.name, e)
            return pd.Series(float("nan"), index=df.index, name=self.name)


# ─────────────────────────────────────────────
# 内置常用因子（类模式示例）
# ─────────────────────────────────────────────


class Momentum1dFactor(FactorBase):
    """1日动量因子"""

    name = "momentum_1d"
    description = "1日涨跌幅"
    category = "momentum"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        return (close - close.shift(1)) / close.shift(1).replace(0, float("nan"))


class Momentum5dFactor(FactorBase):
    """5日动量因子"""

    name = "momentum_5d"
    description = "5日涨跌幅"
    category = "momentum"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        return (close - close.shift(5)) / close.shift(5).replace(0, float("nan"))


class Volatility20dFactor(FactorBase):
    """20日波动率因子"""

    name = "volatility_20d"
    description = "20日收益率标准差"
    category = "volatility"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        ret = df["close"].pct_change()
        return ret.rolling(20).std()


class AmountRatioFactor(FactorBase):
    """成交量比率因子（当日/5日均量）"""

    name = "amount_ratio_5d"
    description = "当日成交额 / 5日均成交额"
    category = "liquidity"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        amount = df.get("amount", df.get("volume"))
        if amount is None:
            return pd.Series(float("nan"), index=df.index)
        avg5 = amount.rolling(5).mean()
        return (amount / avg5.replace(0, float("nan"))).fillna(float("nan"))


# 内置因子注册表（名称 → 类）
BUILTIN_FACTOR_REGISTRY: dict[str, type[FactorBase]] = {
    "momentum_1d": Momentum1dFactor,
    "momentum_5d": Momentum5dFactor,
    "volatility_20d": Volatility20dFactor,
    "amount_ratio_5d": AmountRatioFactor,
}


# ─────────────────────────────────────────────
# 高层接口：FactorGenerator
# ─────────────────────────────────────────────


class FactorGenerator:
    """因子生成器 — 统一的因子构建入口。

    支持三种构建方式：
      A. 字符串公式（formulas 参数）
      B. 内置因子名（builtin_names 参数）
      C. FactorBase 子类实例（factor_instances 参数）
      D. 三者混合

    用法:
        gen = FactorGenerator(
            formulas=["(CLOSE-REF(CLOSE,5))/REF(CLOSE,5)"],
            names=["mom5"],
            builtin_names=["volatility_20d"],
        )
        df_factor = gen.run(df_market)
    """

    def __init__(
        self,
        formulas: list[str] | None = None,
        names: list[str] | None = None,
        builtin_names: list[str] | None = None,
        factor_instances: list[FactorBase] | None = None,
    ):
        """
        Args:
            formulas: 字符串公式列表
            names: 对应的因子名列表（与 formulas 一一对应）
            builtin_names: 内置因子名列表（见 BUILTIN_FACTOR_REGISTRY）
            factor_instances: FactorBase 实例列表
        """
        self._formulas = formulas or []
        self._names = names or []
        self._builtin_names = builtin_names or []
        self._factor_instances = factor_instances or []
        self._engine = FormulaEngine()

    def run(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行所有因子计算，返回因子 DataFrame。

        Args:
            df: 行情数据 DataFrame（需含 date / symbol / close 等列）

        Returns:
            DataFrame，包含 date / symbol（若存在）+ 各因子列
        """
        if df.empty:
            logger.warning("FactorGenerator.run: 输入 DataFrame 为空")
            return pd.DataFrame()

        all_series: dict[str, pd.Series] = {}

        # A. 字符串公式
        if self._formulas:
            try:
                batch_df = self._engine.eval_batch(df, self._formulas, self._names or None)
                # 提取因子列（排除 meta 列）
                meta = {"date", "symbol", "code", "stock_code"}
                for col in batch_df.columns:
                    if col not in meta:
                        all_series[col] = batch_df[col]
                logger.info("公式模式因子计算完成: %d 个因子", len(self._formulas))
            except Exception as e:
                logger.error("公式模式因子计算失败: %s", e)

        # B. 内置因子
        for bname in self._builtin_names:
            cls = BUILTIN_FACTOR_REGISTRY.get(bname)
            if cls is None:
                logger.warning("内置因子 '%s' 不存在，跳过", bname)
                all_series[bname] = pd.Series(float("nan"), index=df.index, name=bname)
                continue
            instance = cls()
            all_series[bname] = instance.run(df)

        # C. 自定义实例
        for instance in self._factor_instances:
            all_series[instance.name] = instance.run(df)

        # 组装结果 DataFrame
        result = pd.DataFrame(all_series, index=df.index)

        # 补充 meta 列到前面
        meta_cols = ["date", "symbol", "code", "stock_code"]
        for col in reversed(meta_cols):
            if col in df.columns and col not in result.columns:
                result.insert(0, col, df[col])

        logger.info(
            "FactorGenerator.run 完成: %d 行 × %d 因子列",
            len(result),
            len(all_series),
        )
        return result

    @staticmethod
    def list_builtins() -> dict[str, str]:
        """列出所有内置因子及其描述"""
        return {name: cls().description for name, cls in BUILTIN_FACTOR_REGISTRY.items()}
