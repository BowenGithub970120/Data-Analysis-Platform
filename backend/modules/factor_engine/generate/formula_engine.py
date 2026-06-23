"""
因子公式引擎

将用户输入的字符串公式（如 "(CLOSE - REF(CLOSE,1)) / REF(CLOSE,1)"）
编译为可在 pandas DataFrame 上执行的因子计算表达式。

支持两种输入模式：
  1. 公式模式（formula）：字符串表达式，引用算子注册表中的函数和 DataFrame 列
  2. 序列模式（series）：直接传入已计算好的 pd.Series，跳过公式解析

核心设计：
  - 公式 → AST 安全检查 → compile → eval(namespace)
  - namespace = {算子注册表} ∪ {DataFrame 各列（大写/原始名）} ∪ {pd, np}
  - 支持截面分组（按 date + symbol MultiIndex 或 date 列）
  - 返回 pd.Series，index 与输入 DataFrame 一致
"""

import logging
import math
from typing import Any

import numpy as np
import pandas as pd

from backend.modules.factor_engine.generate.ast_sandbox import (
    safe_compile,
)
from backend.modules.factor_engine.operators.registry import FULL_REGISTRY

logger = logging.getLogger(__name__)

# 公式命名空间中 DataFrame 列的注入规则：
#   - 原始列名注入（如 close, open）
#   - 全大写列名注入（如 CLOSE, OPEN）
#   - 两者都注入，后者优先（大写覆盖小写同名情况可忽略）

_FORMULA_BUILTINS = {
    "pd": pd,
    "np": np,
    "math": math,
    "nan": float("nan"),
    "inf": float("inf"),
    # 常用 pandas 函数快捷引用
    "Series": pd.Series,
    "DataFrame": pd.DataFrame,
}


class FormulaEngine:
    """公式引擎 — 将字符串公式在 DataFrame 上求值，返回因子序列。

    用法:
        engine = FormulaEngine()
        df = ...  # 包含 date / symbol / open / close / volume 等列
        factor_series = engine.eval(df, "(CLOSE - REF(CLOSE,1)) / REF(CLOSE,1)")

    Notes:
        - df 应以 (date, symbol) 为索引或包含 date / symbol 列
        - 公式中的列名大小写不敏感（统一映射到大写）
        - 算子函数（RANK/EMA/MA...）直接在公式中调用，无需前缀
    """

    def __init__(self):
        self._operator_names: set[str] = set(FULL_REGISTRY.keys())
        # 预编译好的公式缓存 {formula_str: code_object}
        self._code_cache: dict[str, Any] = {}

    def _build_namespace(self, df: pd.DataFrame) -> dict:
        """构建公式执行命名空间"""
        ns: dict = {}
        ns.update(_FORMULA_BUILTINS)
        ns.update(FULL_REGISTRY)  # 算子函数

        # 注入 DataFrame 列（小写 + 大写）
        for col in df.columns:
            ns[col] = df[col]
            ns[col.upper()] = df[col]

        # 常用列别名
        if "close" in df.columns:
            ns["CLOSE"] = df["close"]
        if "open" in df.columns:
            ns["OPEN"] = df["open"]
        if "high" in df.columns:
            ns["HIGH"] = df["high"]
        if "low" in df.columns:
            ns["LOW"] = df["low"]
        if "volume" in df.columns:
            ns["VOLUME"] = df["volume"]
        if "amount" in df.columns:
            ns["AMOUNT"] = df["amount"]
        if "vwap" in df.columns:
            ns["VWAP"] = df["vwap"]
        if "total_mv" in df.columns:
            ns["TOTAL_MV"] = df["total_mv"]
            ns["CAP"] = df["total_mv"]

        return ns

    def _get_code(self, formula: str) -> Any:
        """获取公式编译结果（带缓存）"""
        if formula not in self._code_cache:
            code = safe_compile(formula, allowed_names=self._operator_names)
            self._code_cache[formula] = code
            logger.debug("公式编译完成并缓存: %s", formula[:80])
        return self._code_cache[formula]

    def eval(
        self,
        df: pd.DataFrame,
        formula: str,
        factor_name: str | None = None,
    ) -> pd.Series:
        """在 DataFrame 上执行公式，返回 pd.Series。

        Args:
            df: 行情数据 DataFrame
            formula: 因子计算公式字符串
            factor_name: 结果序列的名称（可选）

        Returns:
            pd.Series，index 与 df 一致，name = factor_name 或 formula[:20]

        Raises:
            ASTSandboxError: 公式包含不安全代码
            SyntaxError: 公式语法错误
            Exception: 运行时错误
        """
        if df.empty:
            return pd.Series(dtype=float, name=factor_name or formula[:20])

        code = self._get_code(formula)
        ns = self._build_namespace(df)

        try:
            result = eval(code, {"__builtins__": {}}, ns)  # noqa: S307
        except NameError as e:
            # 解析出未定义的名称，给出建议
            missing = str(e)
            similar = None
            for op_name in self._operator_names:
                if op_name.upper() in missing.upper():
                    similar = op_name
                    break
            msg = f"公式执行失败: 使用了未定义的变量或算子 {missing}"
            if similar:
                msg += f"。是否要用 '{similar}'？"
            raise RuntimeError(msg) from e
        except TypeError as e:
            raise RuntimeError(f"公式执行失败: 类型错误 {e}。请检查算子参数类型是否正确") from e
        except ZeroDivisionError:
            raise RuntimeError("公式执行失败: 除零错误。请添加条件: IF(denom!=0, ...)") from None
        except Exception as e:
            logger.error("公式执行失败: formula=%s, error=%s", formula[:80], e)
            raise RuntimeError(f"公式执行失败 [{formula[:40]}]: {e}") from e

        # 输出类型校验
        if not isinstance(result, (pd.Series, pd.DataFrame, int, float, np.floating, np.integer)):
            raise TypeError(f"公式返回值类型错误: 期望数值/Series，实际 {type(result).__name__}")

        # 统一转换为 Series
        if isinstance(result, pd.Series):
            series = result.copy()
        elif isinstance(result, pd.DataFrame):
            # 取第一列
            series = result.iloc[:, 0].copy()
        elif isinstance(result, (int, float, np.floating, np.integer)):
            series = pd.Series(float(result), index=df.index)
        else:
            try:
                series = pd.Series(result, index=df.index)
            except Exception as _exc:
                logger.exception("Suppressed error in formula_engine")
                raise TypeError(f"公式返回值无法转换为 Series: type={type(result)}")

        series = series.astype(float)
        series.name = factor_name or formula[:30]
        return series

    def eval_batch(
        self,
        df: pd.DataFrame,
        formulas: list[str],
        names: list[str] | None = None,
    ) -> pd.DataFrame:
        """批量执行多个公式，返回多列 DataFrame。

        Args:
            df: 行情数据 DataFrame
            formulas: 公式列表
            names: 对应的因子名列表（可选）

        Returns:
            包含 date / symbol 列（若存在）+ 各因子列的 DataFrame
        """
        results: dict[str, pd.Series] = {}

        for i, formula in enumerate(formulas):
            name = names[i] if names and i < len(names) else f"factor_{i + 1}"
            try:
                series = self.eval(df, formula, factor_name=name)
                results[name] = series
                logger.info("因子计算完成: name=%s, non_null=%d/%d", name, series.notna().sum(), len(series))
            except Exception as e:
                logger.error("因子计算失败: name=%s, error=%s", name, e)
                # 失败的因子填 NaN，不中断其他因子
                results[name] = pd.Series(float("nan"), index=df.index, name=name)

        # 保留 meta 列
        # 注意：算子（如 RANK）可能返回 MultiIndex Series，统一用 .values 提取避免 index 冲突
        meta_cols = ["date", "symbol", "code", "stock_code"]
        aligned: dict[str, any] = {}
        for name, s in results.items():
            if isinstance(s, pd.Series):
                aligned[name] = s.values if len(s) == len(df) else s.reset_index(drop=True).values[: len(df)]
            else:
                aligned[name] = s

        result_df = pd.DataFrame(aligned, index=range(len(df)))
        result_df.index = df.reset_index(drop=True).index

        df_reset = df.reset_index(drop=True)
        for col in reversed(meta_cols):
            if col in df.columns and col not in result_df.columns:
                result_df.insert(0, col, df_reset[col].values)

        return result_df
