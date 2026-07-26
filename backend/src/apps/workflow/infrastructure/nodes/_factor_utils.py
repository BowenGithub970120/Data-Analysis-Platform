"""
因子节点共享工具函数

提取自各 factor_*_node.py 中的重复逻辑，统一维护。
"""

import logging

import pandas as pd

logger = logging.getLogger(__name__)

# ── 元数据列名常量 ──────────────────────────────────────────────
META_COLS = frozenset({"date", "symbol", "code", "stock_code"})

# 预处理场景需要额外排除的非因子列
PREPROCESS_SKIP_COLS = META_COLS | {"total_mv", "circ_mv", "industry", "unable_trade"}


def detect_factor_cols(
    df: pd.DataFrame,
    *,
    exclude: frozenset[str] | set[str] | None = None,
    require_numeric: bool = True,
) -> list[str]:
    """从 DataFrame 中自动检测因子列

    默认排除元数据列（date/symbol/code/stock_code），仅保留数值型列。

    Args:
        df: 包含因子数据的 DataFrame
        exclude: 额外排除的列名集合，默认使用 META_COLS
        require_numeric: 是否要求列类型为数值型，默认 True

    Returns:
        因子列名列表
    """
    skip = exclude if exclude is not None else META_COLS
    cols = []
    for col in df.columns:
        if col in skip:
            continue
        if require_numeric and not pd.api.types.is_numeric_dtype(df[col]):
            continue
        cols.append(col)
    return cols


def try_get_sample_market_data() -> pd.DataFrame | None:
    """尝试获取示例行情数据（降级策略：easy_xt → xtquant → akshare → tushare）

    当上游行情节点未连接时，通过 DataAPI 统一降级链获取少量样本数据
    供因子构建节点使用。DataAPI 内部自动处理数据源降级。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        sample_codes = ["000001.SZ", "000002.SZ", "600519.SH"]
        frames = []
        for code in sample_codes:
            try:
                df = api.fetch_ohlcv(code, period="1d", count=90, asset_type="stock")
                if df is not None and not df.empty:
                    df["symbol"] = code
                    frames.append(df)
            except Exception as _exc:
                logger.exception("Suppressed error in _factor_utils")
                pass
        if frames:
            return pd.concat(frames, ignore_index=True)
    except Exception as e:
        logger.debug("DataAPI 获取样本行情失败: %s", e)
    return None
