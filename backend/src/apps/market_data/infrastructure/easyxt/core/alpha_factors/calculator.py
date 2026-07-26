import logging

logger = logging.getLogger(__name__)

"""
因子计算器主类
=============
整合数据加载和 Alpha101/Alpha191 因子计算功能。

提供统一的因子计算接口，支持：
  - 单因子计算
  - 批量因子计算
  - 因子 IC 分析

Author: AI Assistant (基于 WorldQuant 实现)
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class FactorCalculator:
    """
    因子计算器主类

    整合数据获取、因子计算、分析功能。
    提供与 alpha_factors 模块的集成。
    """

    def __init__(self):
        """初始化因子计算器"""
        self.factor_data: dict[str, pd.Series] = {}
        self.raw_data: pd.DataFrame | None = None

    def load_data(self, data: dict[str, pd.DataFrame]) -> None:
        """
        加载数据（外部提供）

        Args:
            data: 宽表格式数据字典，格式为 {字段名: DataFrame}
                  必需字段：open, high, low, close, volume
        """
        required_fields = ["open", "high", "low", "close", "volume"]
        for field in required_fields:
            if field not in data:
                raise ValueError(f"缺少必需字段: {field}")

        self.raw_data = pd.concat(data.values(), axis=1)
        logger.info(f"数据加载完成，形状: {self.raw_data.shape}")

    def calculate_factors(
        self, factor_names: list[str] | None = None, data: dict[str, pd.DataFrame] | None = None
    ) -> dict[str, pd.Series]:
        """
        计算因子（批量）

        Args:
            factor_names: 要计算的因子名称列表，如果为 None 则计算所有可用因子
            data: 宽表格式数据（可选，如果不提供则使用已加载的数据）

        Returns:
            Dict[str, pd.Series]: 因子名称到因子值的映射
        """
        if data is not None:
            self.load_data(data)
        elif self.raw_data is None:
            raise ValueError("请先加载数据或提供 data 参数")

        from . import compute_alpha_factor, list_available_factors

        if factor_names is None:
            factor_names = list_available_factors()

        logger.info(f"开始计算 {len(factor_names)} 个因子...")

        for factor_name in factor_names:
            try:
                factor_value = compute_alpha_factor(
                    factor_name,
                    {
                        "open": self.raw_data["open"] if "open" in self.raw_data.columns else None,
                        "high": self.raw_data["high"] if "high" in self.raw_data.columns else None,
                        "low": self.raw_data["low"] if "low" in self.raw_data.columns else None,
                        "close": self.raw_data["close"] if "close" in self.raw_data.columns else self.raw_data,
                        "volume": self.raw_data["volume"] if "volume" in self.raw_data.columns else None,
                    },
                )
                if factor_value is not None:
                    self.factor_data[factor_name] = factor_value
                    logger.info(f"成功计算因子: {factor_name}")
            except Exception as e:
                logger.error(f"计算因子 {factor_name} 时出错: {e}")

        logger.info(f"因子计算完成，共计算了 {len(self.factor_data)} 个因子")
        return self.factor_data

    def calculate_single_factor(self, factor_name: str, data: dict[str, pd.DataFrame] | None = None) -> pd.Series:
        """
        计算单个因子

        Args:
            factor_name: 因子名称（如 'alpha001' 或 'alpha102'）
            data: 宽表格式数据（可选）

        Returns:
            pd.Series: 因子值（MultiIndex: date, symbol）
        """
        from . import compute_alpha_factor

        if data is not None:
            self.load_data(data)

        if self.raw_data is None:
            raise ValueError("请先加载数据或提供 data 参数")

        try:
            factor_value = compute_alpha_factor(
                factor_name,
                {
                    "open": self.raw_data["open"] if "open" in self.raw_data.columns else self.raw_data,
                    "high": self.raw_data["high"] if "high" in self.raw_data.columns else self.raw_data,
                    "low": self.raw_data["low"] if "low" in self.raw_data.columns else self.raw_data,
                    "close": self.raw_data["close"] if "close" in self.raw_data.columns else self.raw_data,
                    "volume": self.raw_data["volume"] if "volume" in self.raw_data.columns else self.raw_data,
                },
            )

            if factor_value is None:
                raise ValueError(f"因子 {factor_name} 计算失败")

            return factor_value

        except Exception as e:
            logger.error(f"计算因子 {factor_name} 时出错: {e}")
            raise

    def get_factor_names(self) -> list[str]:
        """
        获取所有可用的因子名称

        Returns:
            List[str]: 因子名称列表
        """
        from . import list_available_factors

        return list_available_factors()

    def analyze_factor(self, factor_name: str, returns: pd.Series | None = None) -> dict:
        """
        分析单个因子（计算 IC 指标）

        Args:
            factor_name: 因子名称
            returns: 收益率序列（MultiIndex: date, symbol），
                     如果不提供则从 raw_data 计算

        Returns:
            Dict: 分析结果，包含 ic_mean, ic_std, ic_ir 等
        """
        if factor_name not in self.factor_data:
            raise ValueError(f"因子 {factor_name} 未计算")

        factor_values = self.factor_data[factor_name]

        # 计算收益率（如果未提供）
        if returns is None:
            if self.raw_data is None:
                return {
                    "ic_mean": 0.0,
                    "ic_std": 0.0,
                    "ic_ir": 0.0,
                    "factor_desc": f"因子 {factor_name} 分析（无数据）",
                }
            try:
                close = self.raw_data["close"] if "close" in self.raw_data.columns else self.raw_data
                returns = close.pct_change().shift(-1).stack()
            except Exception as e:
                logger.error(f"计算收益率时出错: {e}")
                return {
                    "ic_mean": 0.0,
                    "ic_std": 0.0,
                    "ic_ir": 0.0,
                    "factor_desc": f"因子 {factor_name} 分析出错: {str(e)}",
                }

        try:
            # 对齐因子值和收益率
            aligned_factor, aligned_returns = factor_values.align(returns, join="inner")

            # 确保两者都有足够的数据
            if len(aligned_factor) > 1 and len(aligned_returns) > 1:
                # 计算 IC（信息系数）
                ic = aligned_factor.corr(aligned_returns)
                ic_mean = float(ic) if not np.isnan(ic) else 0.0

                # 计算 IC 的标准差和 IR
                ic_std = aligned_factor.std() * aligned_returns.std()
                ic_ir = ic_mean / ic_std if ic_std != 0 else 0.0
            else:
                ic_mean = 0.0
                ic_std = 0.0
                ic_ir = 0.0

            return {"ic_mean": ic_mean, "ic_std": ic_std, "ic_ir": ic_ir, "factor_desc": f"因子 {factor_name} IC 分析"}

        except Exception as e:
            logger.error(f"分析因子 {factor_name} 时出错: {e}")
            return {
                "ic_mean": 0.0,
                "ic_std": 0.0,
                "ic_ir": 0.0,
                "factor_desc": f"因子 {factor_name} 分析出错: {str(e)}",
            }

    def analyze_all_factors(self) -> dict[str, dict]:
        """
        分析所有已计算的因子

        Returns:
            Dict[str, Dict]: 所有因子的分析结果
        """
        analysis_results = {}
        for factor_name in self.factor_data:
            try:
                analysis_results[factor_name] = self.analyze_factor(factor_name)
            except Exception as e:
                logger.error(f"分析因子 {factor_name} 时出错: {e}")
                analysis_results[factor_name] = {
                    "ic_mean": 0.0,
                    "ic_std": 0.0,
                    "ic_ir": 0.0,
                    "factor_desc": f"因子 {factor_name} 分析出错",
                }

        return analysis_results

    def get_factor_metadata(self, factor_name: str) -> dict | None:
        """
        获取因子元数据

        Args:
            factor_name: 因子名称

        Returns:
            Dict: 因子元数据
        """
        from . import get_factor_metadata

        return get_factor_metadata(factor_name)


# ==================== 便捷函数 ====================


def calculate_factor(factor_name: str, data: dict[str, pd.DataFrame]) -> pd.Series:
    """
    计算单个因子的便捷函数

    Args:
        factor_name: 因子名称（如 'alpha001'）
        data: 宽表格式数据

    Returns:
        pd.Series: 因子值
    """
    calculator = FactorCalculator()
    return calculator.calculate_single_factor(factor_name, data)


def calculate_factors(factor_names: list[str], data: dict[str, pd.DataFrame]) -> dict[str, pd.Series]:
    """
    批量计算因子的便捷函数

    Args:
        factor_names: 因子名称列表
        data: 宽表格式数据

    Returns:
        Dict[str, pd.Series]: 因子结果字典
    """
    calculator = FactorCalculator()
    return calculator.calculate_factors(factor_names, data)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO)

    logger.info("=== FactorCalculator 测试 ===\n")

    # 创建测试数据
    dates = pd.date_range("2024-01-01", periods=10, freq="D")
    symbols = ["000001.SZ", "000002.SZ", "600000.SH"]

    test_data = {
        "open": pd.DataFrame(np.random.randn(10, 3) * 10 + 100, index=dates, columns=symbols),
        "high": pd.DataFrame(np.random.randn(10, 3) * 10 + 105, index=dates, columns=symbols),
        "low": pd.DataFrame(np.random.randn(10, 3) * 10 + 95, index=dates, columns=symbols),
        "close": pd.DataFrame(np.random.randn(10, 3) * 10 + 100, index=dates, columns=symbols),
        "volume": pd.DataFrame(np.random.randint(1000000, 10000000, (10, 3)), index=dates, columns=symbols),
    }

    # 创建计算器
    calculator = FactorCalculator()

    # 计算单个因子
    logger.info("计算单个因子...")
    try:
        result = calculator.calculate_single_factor("alpha001", test_data)
        logger.info(f"alpha001 结果形状: {result.shape}")
        logger.info(result.head())
    except Exception as e:
        logger.warning(f"alpha001 计算失败: {e}")

    # 计算多个因子
    logger.info("\n批量计算因子...")
    factors = calculator.calculate_factors(["alpha001", "alpha002"], test_data)
    logger.info(f"成功计算 {len(factors)} 个因子")

    # 分析因子
    logger.info("\n因子分析...")
    analysis = calculator.analyze_all_factors()
    for name, result in analysis.items():
        if "factor_desc" in result:
            logger.info(f"{name}: IC={result['ic_mean']:.4f}, IR={result['ic_ir']:.4f}")

    logger.info("\n=== 测试完成 ===")
