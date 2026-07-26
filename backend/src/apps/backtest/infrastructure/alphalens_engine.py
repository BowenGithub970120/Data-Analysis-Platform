"""
Alphalens 因子分析引擎（融合层）
================================
将 Quantopian Alphalens 库封装为 JSON-in-JSON-out 服务。

职责：
1. 接收前端上传的截面数据（prices + factors）
2. 内部转为 Alphalens MultiIndex DataFrame
3. 调用 alphalens.utils/performance 核心计算
4. 输出 ECharts 可消费的 JSON（不含 matplotlib 依赖）

依赖：
- 优先使用当前 Python 环境已安装的 alphalens
- 若未安装，可通过环境变量 ALPHALENS_DIR 指向本地源码目录
- pandas, numpy, scipy, statsmodels, empyrical

使用方法:
    from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensEngine
    engine = AlphalensEngine()
    result = engine.prepare(prices_data, factor_data)
    ic_result = engine.analyze_ic(factor_data)
"""

import logging
import os
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── 内置因子目录 ────────────────────────────────────────────────────────────
# NOTE: FACTOR_CATALOG 和 _BUILTIN_FACTORS 已统一由 factor_engine 管理。
# 此处保留 _alpha001~_alpha010 的纯函数实现作为截面分析的快速因子计算入口，
# 因子目录通过 get_builtin_factor_catalog() 和 compute_builtin_factor() 访问。

FACTOR_CATALOG: list[dict[str, Any]] = [
    {
        "value": "alpha001",
        "label": "Alpha#1 - 动量",
        "description": "基于过去 20 个交易日收益率的动量强度。",
        "category": "价格动量",
        "implemented": True,
    },
    {
        "value": "alpha002",
        "label": "Alpha#2 - 均线偏离",
        "description": "收盘价相对 5 日均线的偏离度。",
        "category": "趋势",
        "implemented": True,
    },
    {
        "value": "alpha003",
        "label": "Alpha#3 - 量比",
        "description": "成交量相对短期均量的放大比例。",
        "category": "量价",
        "implemented": True,
    },
    {
        "value": "alpha004",
        "label": "Alpha#4 - 振幅",
        "description": "高低价振幅相对收盘价的比例。",
        "category": "波动",
        "implemented": True,
    },
    {
        "value": "alpha005",
        "label": "Alpha#5 - 开收比",
        "description": "开盘到收盘的日内收益率。",
        "category": "日内",
        "implemented": True,
    },
    {
        "value": "alpha006",
        "label": "Alpha#6 - 价量相关",
        "description": "价格与成交量的滚动相关性。",
        "category": "量价",
        "implemented": True,
    },
    {
        "value": "alpha007",
        "label": "Alpha#7 - 波动率",
        "description": "历史收益率滚动标准差的年化结果。",
        "category": "风险",
        "implemented": True,
    },
    {
        "value": "alpha008",
        "label": "Alpha#8 - RSI",
        "description": "基于 14 日窗口的 RSI 强弱指标。",
        "category": "震荡",
        "implemented": True,
    },
    {
        "value": "alpha009",
        "label": "Alpha#9 - MACD信号",
        "description": "MACD 与 signal 的差值序列。",
        "category": "趋势",
        "implemented": True,
    },
    {
        "value": "alpha010",
        "label": "Alpha#10 - 布林带位置",
        "description": "价格在布林带上下轨之间的位置。",
        "category": "波动",
        "implemented": True,
    },
]


def _alpha001(df: pd.DataFrame) -> pd.Series:
    """Alpha#1: 收益率动量（20日）"""
    return df["close"].pct_change(20)


def _alpha002(df: pd.DataFrame) -> pd.Series:
    """Alpha#2: 价格趋势（5日均线偏离度）"""
    ma5 = df["close"].rolling(5).mean()
    return (df["close"] - ma5) / ma5


def _alpha003(df: pd.DataFrame) -> pd.Series:
    """Alpha#3: 成交量动量比"""
    vol_ma5 = df["volume"].rolling(5).mean()
    return df["volume"] / vol_ma5 - 1


def _alpha004(df: pd.DataFrame) -> pd.Series:
    """Alpha#4: 高低价振幅"""
    return (df["high"] - df["low"]) / df["close"]


def _alpha005(df: pd.DataFrame) -> pd.Series:
    """Alpha#5: 开盘收益率"""
    return (df["close"] - df["open"]) / df["open"]


def _alpha006(df: pd.DataFrame) -> pd.Series:
    """Alpha#6: 价量相关系数（10日）"""
    return df["close"].rolling(10).corr(df["volume"])


def _alpha007(df: pd.DataFrame) -> pd.Series:
    """Alpha#7: 波动率（20日标准差，年化）"""
    return df["close"].pct_change().rolling(20).std() * np.sqrt(252)


def _alpha008(df: pd.DataFrame) -> pd.Series:
    """Alpha#8: RSI（14日）"""
    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _alpha009(df: pd.DataFrame) -> pd.Series:
    """Alpha#9: MACD信号（12-26-9）"""
    ema12 = df["close"].ewm(span=12).mean()
    ema26 = df["close"].ewm(span=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9).mean()
    return macd - signal


def _alpha010(df: pd.DataFrame) -> pd.Series:
    """Alpha#10: 布林带位置"""
    ma20 = df["close"].rolling(20).mean()
    std20 = df["close"].rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    return (df["close"] - lower) / (upper - lower + 1e-8)


_BUILTIN_FACTORS: dict[str, Any] = {
    "alpha001": _alpha001,
    "alpha002": _alpha002,
    "alpha003": _alpha003,
    "alpha004": _alpha004,
    "alpha005": _alpha005,
    "alpha006": _alpha006,
    "alpha007": _alpha007,
    "alpha008": _alpha008,
    "alpha009": _alpha009,
    "alpha010": _alpha010,
}


def get_builtin_factor_catalog() -> list[dict[str, Any]]:
    """返回内置因子目录"""
    return [dict(item) for item in FACTOR_CATALOG]


def compute_builtin_factor(df: pd.DataFrame, factor_name: str) -> pd.Series:
    """
    计算内置因子（无状态纯函数）。

    Args:
        df: 含 open/high/low/close/volume 列的 DataFrame
        factor_name: 如 alpha001

    Returns:
        pd.Series 与 df 等长的因子序列
    """
    func = _BUILTIN_FACTORS.get(factor_name, _alpha001)
    return func(df)


def _normalize_dates(frame: pd.DataFrame, field: str = "date") -> pd.DataFrame:
    """统一解析前端/数据源传入的日期列，兼容 YYYY-MM-DD、datetime、秒/毫秒时间戳。"""
    if field not in frame.columns:
        raise AlphalensError(f"缺少必要字段: {field}")

    normalized = frame.copy()
    series = normalized[field]
    if series.empty:
        normalized[field] = pd.to_datetime(series)
        return normalized

    numeric_series = pd.to_numeric(series, errors="coerce")
    parsed = pd.Series(pd.NaT, index=normalized.index, dtype="datetime64[ns]")

    numeric_mask = numeric_series.notna()
    if numeric_mask.any():
        abs_numeric = numeric_series[numeric_mask].abs()
        millis_mask = abs_numeric >= 1_000_000_000_000
        seconds_mask = ~millis_mask
        if millis_mask.any():
            parsed.loc[numeric_mask[numeric_mask].index[millis_mask]] = pd.to_datetime(
                numeric_series[numeric_mask][millis_mask], unit="ms", errors="coerce"
            )
        if seconds_mask.any():
            parsed.loc[numeric_mask[numeric_mask].index[seconds_mask]] = pd.to_datetime(
                numeric_series[numeric_mask][seconds_mask], unit="s", errors="coerce"
            )

    string_mask = ~numeric_mask
    if string_mask.any():
        parsed.loc[string_mask] = pd.to_datetime(series[string_mask], errors="coerce")

    invalid_mask = parsed.isna()
    if invalid_mask.any():
        sample_values = series[invalid_mask].astype(str).head(5).tolist()
        raise AlphalensError(f"日期解析失败，存在无效日期样本: {sample_values}")

    normalized[field] = parsed.dt.tz_localize(None)
    return normalized


def _prepare_prices_wide(prices: list[dict[str, Any]]) -> pd.DataFrame:
    prices_df = _normalize_dates(pd.DataFrame(prices))
    if prices_df.empty:
        raise AlphalensError("价格数据为空")

    required_columns = {"date", "asset", "close"}
    if not required_columns.issubset(prices_df.columns):
        missing = sorted(required_columns - set(prices_df.columns))
        raise AlphalensError(f"价格数据缺少必要字段: {missing}")

    prices_df = prices_df.dropna(subset=["date", "asset", "close"]).copy()
    if prices_df.empty:
        raise AlphalensError("价格数据清洗后为空")

    prices_df["asset"] = prices_df["asset"].astype(str).str.strip()
    prices_df["close"] = pd.to_numeric(prices_df["close"], errors="coerce")
    prices_df = prices_df.dropna(subset=["close"])
    prices_df = prices_df.sort_values(["date", "asset"])
    prices_df = prices_df.drop_duplicates(subset=["date", "asset"], keep="last")
    if prices_df.empty:
        raise AlphalensError("价格数据去重后为空")

    prices_wide = prices_df.pivot(index="date", columns="asset", values="close").sort_index()
    prices_wide = prices_wide[~prices_wide.index.duplicated(keep="last")]
    prices_wide = prices_wide.sort_index().ffill()
    prices_wide.index = pd.DatetimeIndex(prices_wide.index)
    prices_wide.index.name = "date"
    prices_wide.columns.name = "asset"
    return prices_wide


def _prepare_factor_series(factors: list[dict[str, Any]]) -> pd.Series:
    factor_df = _normalize_dates(pd.DataFrame(factors))
    if factor_df.empty:
        raise AlphalensError("因子数据为空")

    required_columns = {"date", "asset", "factor"}
    if not required_columns.issubset(factor_df.columns):
        missing = sorted(required_columns - set(factor_df.columns))
        raise AlphalensError(f"因子数据缺少必要字段: {missing}")

    factor_df = factor_df.dropna(subset=["date", "asset", "factor"]).copy()
    if factor_df.empty:
        raise AlphalensError("因子数据清洗后为空")

    factor_df["asset"] = factor_df["asset"].astype(str).str.strip()
    factor_df["factor"] = pd.to_numeric(factor_df["factor"], errors="coerce")
    factor_df = factor_df.dropna(subset=["factor"])
    factor_df = factor_df.sort_values(["date", "asset"])
    factor_df = factor_df.drop_duplicates(subset=["date", "asset"], keep="last")
    if factor_df.empty:
        raise AlphalensError("因子数据去重后为空")

    factor_series = factor_df.set_index(["date", "asset"])["factor"].astype(float).sort_index()
    factor_series.index.names = ["date", "asset"]
    return factor_series


def _clean_alphalens_inputs(
    prices: list[dict[str, Any]],
    factors: list[dict[str, Any]],
) -> tuple[pd.DataFrame, pd.Series]:
    prices_wide = _prepare_prices_wide(prices)
    factor_series = _prepare_factor_series(factors)

    common_assets = prices_wide.columns.intersection(factor_series.index.get_level_values("asset").unique())
    if len(common_assets) < 2:
        raise AlphalensError("有效资产不足 2 个，无法形成截面因子数据")

    prices_wide = prices_wide.loc[:, common_assets].sort_index()
    factor_series = factor_series[factor_series.index.get_level_values("asset").isin(common_assets)].sort_index()

    factor_dates = pd.DatetimeIndex(factor_series.index.get_level_values("date").unique()).sort_values()
    price_dates = pd.DatetimeIndex(prices_wide.index).sort_values()
    common_dates = factor_dates.intersection(price_dates)
    if common_dates.empty:
        raise AlphalensError("价格与因子数据不存在公共日期")

    prices_wide = prices_wide.loc[common_dates].sort_index().ffill()
    factor_series = factor_series[factor_series.index.get_level_values("date").isin(common_dates)].sort_index()

    if prices_wide.empty or factor_series.empty:
        raise AlphalensError("对齐价格与因子数据后结果为空")

    return prices_wide, factor_series


def _resolve_alphalens_dir() -> str | None:
    env_dir = os.getenv("ALPHALENS_DIR", "").strip()
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir))

    project_root = Path(__file__).resolve().parents[2]
    candidates.extend(
        [
            project_root / "alphalens-master",
            project_root.parent / "alphalens-master",
        ]
    )

    for candidate in candidates:
        if candidate.is_dir():
            return str(candidate)
    return None


# ── 注入 alphalens 到 path ──────────────────────────────────────
_ALPHALENS_DIR = _resolve_alphalens_dir()
if _ALPHALENS_DIR and _ALPHALENS_DIR not in sys.path:
    sys.path.insert(0, _ALPHALENS_DIR)

# 延迟导入：避免在 alphalens 不可用时阻断整个后端启动
_alphalens_available = False
_utils = None
_perf = None

try:
    from alphalens import performance as _perf
    from alphalens import utils as _utils

    _alphalens_available = True
    logger.info("[AlphalensEngine] Alphalens 库加载成功%s", f": {_ALPHALENS_DIR}" if _ALPHALENS_DIR else "")
except ImportError as e:
    logger.warning(
        "[AlphalensEngine] Alphalens 库加载失败（部分功能将不可用）: %s。"
        "请先在当前环境安装 alphalens，或设置 ALPHALENS_DIR 指向本地源码目录。",
        e,
    )


class AlphalensError(Exception):
    """Alphalens 分析异常"""

    pass


class AlphalensEngine:
    """Alphalens 融合引擎 — 截面因子性能分析"""

    def __init__(self, quantiles: int = 5, periods: tuple[int, ...] = (1, 5, 10), max_loss: float = 0.35):
        """
        Args:
            quantiles: 分组数（默认 5 组）
            periods: 前向收益期数元组（默认 1日/5日/10日）
            max_loss: 数据丢弃率上限
        """
        self.quantiles = quantiles
        self.periods = list(periods)
        self.max_loss = max_loss

    @property
    def available(self) -> bool:
        return _alphalens_available

    # ─── 数据准备 ───────────────────────────────────────────────

    def prepare(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        groupby: dict[str, str] | None = None,
        binning_by_group: bool = False,
        zero_aware: bool = False,
    ) -> dict[str, Any]:
        """
        准备并清洗因子数据，等价于 get_clean_factor_and_forward_returns

        Args:
            prices: 行情数据 [{"date": "2024-01-01", "asset": "000001.SZ", "close": 10.5}, ...]
            factors: 因子数据 [{"date": "2024-01-01", "asset": "000001.SZ", "factor": 0.23}, ...]
            groupby: 分组映射 {"000001.SZ": "tech", "600036.SH": "finance"}
            binning_by_group: 是否按组分箱
            zero_aware: 正负值分开分箱

        Returns:
            dict 含 factor_data 统计摘要 + 清洗后的数据信息
        """
        if not self.available:
            raise AlphalensError("Alphalens 库未正确安装")

        prices_wide, factor_series = _clean_alphalens_inputs(prices, factors)

        # 转换 groupby
        group_mapping = None
        if groupby and isinstance(groupby, dict):
            group_mapping = {k: v for k, v in groupby.items() if k in factor_series.index.get_level_values("asset")}

        try:
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message="The default fill_method='pad' in DataFrame.pct_change is deprecated",
                    category=FutureWarning,
                )
                factor_data = _utils.get_clean_factor_and_forward_returns(
                    factor_series,
                    prices_wide,
                    groupby=group_mapping,
                    binning_by_group=binning_by_group,
                    quantiles=self.quantiles,
                    periods=self.periods,
                    max_loss=self.max_loss,
                    zero_aware=zero_aware,
                )
        except Exception as e:
            raise AlphalensError(f"数据准备失败: {e}")  # noqa: B904

        # 提取统计信息
        n_dates = len(factor_data.index.get_level_values("date").unique())
        n_assets = len(factor_data.index.get_level_values("asset").unique())
        n_quantiles = int(factor_data["factor_quantile"].max()) if "factor_quantile" in factor_data.columns else 0
        fwd_cols = list(_utils.get_forward_returns_columns(factor_data.columns))

        return {
            "status": "ok",
            "summary": {
                "n_observations": len(factor_data),
                "n_dates": n_dates,
                "n_assets": n_assets,
                "n_quantiles": n_quantiles,
                "periods_days": [pd.Timedelta(p).days for p in fwd_cols],
                "forward_columns": fwd_cols,
            },
        }

    # ─── IC 分析（Spearman Rank IC）───────────────────────────────

    def analyze_ic(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        group_adjust: bool = False,
        by_time: str = "M",
    ) -> dict[str, Any]:
        """
        计算 Spearman Rank IC 及其统计量

        Returns:
            IC 时序数据 + 月度/周期聚合 + IC 统计表（JSON）
        """
        if not self.available:
            raise AlphalensError("Alphalens 库未正确安装")

        factor_data = self._build_factor_data(prices, factors)

        try:
            # 每日 IC
            ic = _perf.factor_information_coefficient(factor_data, group_adjust=group_adjust)

            normalized_by_time = (by_time or "M").upper()
            if normalized_by_time in {"M", "ME"}:
                normalized_by_time = "MS"

            # 聚合 IC（按月或按周）
            mean_ic = _perf.mean_information_coefficient(
                factor_data, group_adjust=group_adjust, by_time=normalized_by_time
            )

            # IC 统计摘要
            ic_summary = {}
            for col in ic.columns:
                s = ic[col].dropna()
                if len(s) == 0:
                    continue
                period_days = pd.Timedelta(col).days
                ic_summary[f"{period_days}D"] = {
                    "mean": round(float(s.mean()), 6),
                    "std": round(float(s.std()), 6),
                    "ir": round(float(s.mean() / s.std()), 4) if float(s.std()) > 0 else 0.0,
                    "positive_rate": round(float((s > 0).mean() * 100), 2),
                    "n_obs": int(len(s)),
                }
        except Exception as e:
            raise AlphalensError(f"IC 分析失败: {e}")  # noqa: B904

        # 将 IC 时序转为前端可渲染格式
        ic_timeseries = {}
        for col in ic.columns:
            period_days = pd.Timedelta(col).days
            s = ic[col].dropna()
            ic_timeseries[f"{period_days}D"] = [
                {"date": str(idx.date()), "value": round(float(val), 6)}
                for idx, val in zip(s.index, s.values, strict=False)
                if hasattr(idx, "date")
            ]

        mean_ic_json = {}
        if isinstance(mean_ic, pd.Series):
            for idx, val in mean_ic.items():
                date_key = str(idx.date()) if hasattr(idx, "date") else str(idx)
                if isinstance(val, pd.Series):
                    mean_ic_json[date_key] = {f"{pd.Timedelta(c).days}D": round(float(v), 6) for c, v in val.items()}
                else:
                    mean_ic_json[date_key] = round(float(val), 6)
        elif isinstance(mean_ic, pd.DataFrame):
            for col in mean_ic.columns:
                period_days = pd.Timedelta(col).days
                s = mean_ic[col].dropna()
                mean_ic_json[f"{period_days}D_agg"] = [
                    {"date": str(idx.date()), "mean_ic": round(float(val), 6)}
                    for idx, val in zip(s.index, s.values, strict=False)
                    if hasattr(idx, "date")
                ]

        return {
            "status": "ok",
            "ic_summary": ic_summary,
            "ic_timeseries": ic_timeseries,
            "mean_ic_by_period": mean_ic_json,
        }

    # ─── 收益分析（分层收益 + Alpha/Beta）─────────────────────────

    def analyze_returns(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        demeaned: bool = True,
        group_adjust: bool = False,
    ) -> dict[str, Any]:
        """
        分层收益分析：Quantile 年化收益 + 标准误差 + t-statistic + Alpha/Beta OLS 回归

        Returns:
            分层收益柱状图数据 + Alpha/Beta 表格 + 累计收益时序
        """
        if not self.available:
            raise AlphalensError("Alphalens 库未正确安装")

        factor_data = self._build_factor_data(prices, factors)

        try:
            # 平均分层收益（按 Quantile）
            mean_ret, std_quantile = _perf.mean_return_by_quantile(
                factor_data, by_group=False, demeaned=demeaned, group_adjust=group_adjust
            )
            # 转年化收益率
            fwd_cols = list(_utils.get_forward_returns_columns(factor_data.columns))
            if len(fwd_cols) > 0:
                base = fwd_cols[0]
                mean_ret_ann = mean_ret.apply(_utils.rate_of_return, axis=0, base_period=base)
            else:
                mean_ret_ann = mean_ret

            # 按日期的分层收益（用于累计曲线）
            mean_ret_bydate, std_daily = _perf.mean_return_by_quantile(
                factor_data, by_date=True, by_group=False, demeaned=demeaned, group_adjust=group_adjust
            )
            std_daily.apply(_utils.std_conversion, axis=0, base_period=fwd_cols[0] if fwd_cols else "1D")

            # Alpha / Beta OLS 回归
            alpha_beta = _perf.factor_alpha_beta(factor_data, demeaned=demeaned, group_adjust=group_adjust)

            # 分层收益差价（最高 - 最低 Quantile）
            int(factor_data["factor_quantile"].max())
            int(factor_data["factor_quantile"].min())
        except Exception as e:
            raise AlphalensError(f"收益分析失败: {e}")  # noqa: B904

        # 格式化分层收益（柱状图数据）
        quantile_bars = {}
        for col in mean_ret_ann.columns:
            period_days = pd.Timedelta(col).days
            row = mean_ret_ann[col]
            quantile_bars[f"{period_days}D"] = {
                f"Q{int(q)}": round(float(row[q] * 100), 4) if q in row.index else None
                for q in sorted(mean_ret_ann.index.unique())
            }

        # 格式化标准误差
        std_err_data = {}
        for col in std_quantile.columns:
            period_days = pd.Timedelta(col).days
            row = std_quantile[col]
            std_err_data[f"{period_days}D"] = {
                f"Q{int(q)}": round(float(row[q]) * 100, 4) if q in row.index else None
                for q in sorted(std_quantile.index.unique())
            }

        # Alpha / Beta
        ab_table = {}
        for col in alpha_beta.columns:
            period_days = pd.Timedelta(col).days
            ab_row = alpha_beta.loc[:, col]
            ab_table[f"{period_days}D"] = {
                "alpha": round(float(ab_row.get("Alpha", 0)) * 252 * 100, 4),
                "beta": round(float(ab_row.get("Beta", 0)), 4),
                "alpha_t_stat": round(float(ab_row.get("t-stat(Alpha)", 0)), 4),
                "r_squared": round(float(ab_row.get("R-squared", 0)), 4),
            }

        # 累计收益时序（用于画折线图）
        cumulative_returns = {}
        if isinstance(mean_ret_bydate, pd.DataFrame):
            for col in mean_ret_bydate.columns:
                period_days = pd.Timedelta(col).days
                s = mean_ret_bydate[col]
                if isinstance(s, pd.DataFrame):
                    # 按 quantile 列计算累计收益
                    for q_col in s.columns:
                        q_val = s[q_col]
                        cumret = (1 + q_val.fillna(0)).cumprod() - 1
                        key = f"{period_days}D_Q{int(q_col)}"
                        cumulative_returns[key] = [
                            {"date": str(idx.date()), "value": round(float(v), 6)}
                            for idx, v in zip(cumret.index, cumret.values, strict=False)
                            if hasattr(idx, "date")
                        ]
                else:
                    cumret = (1 + s.fillna(0)).cumprod() - 1
                    cumulative_returns[f"{period_days}D_mean"] = [
                        {"date": str(idx.date()), "value": round(float(v), 6)}
                        for idx, v in zip(cumret.index, cumret.values, strict=False)
                        if hasattr(idx, "date")
                    ]

        return {
            "status": "ok",
            "quantile_returns": quantile_bars,
            "std_error": std_err_data,
            "alpha_beta": ab_table,
            "cumulative_returns": cumulative_returns,
        }

    # ─── 换手率分析 ──────────────────────────────────────────────

    def analyze_turnover(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Quantile 换手率 + Factor Rank Autocorrelation

        Returns:
            各分组换手率时序 + FAC 自相关系数
        """
        if not self.available:
            raise AlphalensError("Alphalens 库未正确安装")

        factor_data = self._build_factor_data(prices, factors)

        try:
            quantile_factor = factor_data["factor_quantile"]
            max_q = int(quantile_factor.max())
            periods_days = [pd.Timedelta(p).days for p in _utils.get_forward_returns_columns(factor_data.columns)]

            quantile_turnover = {}
            for period in periods_days:
                turnover_list = []
                for q in range(1, max_q + 1):
                    tq = _perf.quantile_turnover(quantile_factor, q, period)
                    tq_s = tq.dropna()
                    turnover_list.append(
                        {
                            "quantile": q,
                            "values": [
                                {"date": str(idx.date()), "turnover": round(float(v), 4)}
                                for idx, v in zip(tq_s.index, tq_s.values, strict=False)
                                if hasattr(idx, "date")
                            ],
                            "mean": round(float(tq_s.mean()), 4),
                        }
                    )
                quantile_turnover[f"{period}D"] = turnover_list

            autocorr = {}
            for period in periods_days:
                fac = _perf.factor_rank_autocorrelation(factor_data, period)
                fac_s = fac.dropna()
                autocorr[f"{period}D"] = {
                    "mean": round(float(fac_s.mean()), 4),
                    "timeseries": [
                        {"date": str(idx.date()), "autocorr": round(float(v), 6)}
                        for idx, v in zip(fac_s.index, fac_s.values, strict=False)
                        if hasattr(idx, "date")
                    ],
                }
        except Exception as e:
            raise AlphalensError(f"换手率分析失败: {e}")  # noqa: B904

        return {
            "status": "ok",
            "quantile_turnover": quantile_turnover,
            "factor_autocorrelation": autocorr,
        }

    # ─── 完整 Tear Sheet（一次调用返回所有结果）────────────────────

    def run_full_tear_sheet(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        **kwargs,
    ) -> dict[str, Any]:
        """
        完整 Tear Sheet 分析（一次性返回所有维度）

        合并 prepare + ic + returns + turnover 为单次调用，
        减少前后端往返次数。
        """
        if not self.available:
            raise AlphalensError("Alphalens 库未正确安装")

        result = {
            "engine_info": {
                "quantiles": self.quantiles,
                "periods": self.periods,
                "alphalens_available": True,
            },
        }

        # 1. 数据准备
        prep_result = self.prepare(
            prices, factors, **{k: kwargs[k] for k in ("groupby", "binning_by_group", "zero_aware") if k in kwargs}
        )
        result["prepare"] = prep_result

        # 2. IC 分析
        ic_result = self.analyze_ic(prices, factors)
        result["ic_analysis"] = ic_result

        # 3. 收益分析
        ret_result = self.analyze_returns(
            prices,
            factors,
            demeaned=kwargs.get("demeaned", True),
            group_adjust=kwargs.get("group_adjust", False),
        )
        result["returns_analysis"] = ret_result

        # 4. 换手率
        to_result = self.analyze_turnover(prices, factors)
        result["turnover_analysis"] = to_result

        return result

    # ─── 内部工具方法 ────────────────────────────────────────────

    def _build_factor_data(self, prices, factors):
        """从 prices/factors JSON 构建 Alphalens factor_data DataFrame"""
        prices_wide, factor_series = _clean_alphalens_inputs(prices, factors)

        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="The default fill_method='pad' in DataFrame.pct_change is deprecated",
                category=FutureWarning,
            )
            factor_data = _utils.get_clean_factor_and_forward_returns(
                factor_series,
                prices_wide,
                quantiles=self.quantiles,
                periods=self.periods,
                max_loss=self.max_loss,
            )

        return factor_data

    @staticmethod
    def generate_demo_data(n_assets: int = 20, n_dates: int = 250) -> tuple[list[dict], list[dict]]:
        """
        生成演示用截面数据（模拟多资产 × 多日）

        Returns:
            (prices, factors) 元组，可直接传入上述分析方法
        """
        np.random.seed(42)
        dates = pd.bdate_range("2023-06-01", periods=n_dates)

        # 生成资产代码
        assets = [f"{i:06d}.SZ" for i in range(1, n_assets + 1)]

        # 价格数据（随机游走 + 公共趋势）
        base_price = np.random.uniform(8, 50, n_assets)
        prices = []
        for t_idx, dt in enumerate(dates):
            returns_t = np.random.normal(0.0005, 0.02, n_assets)
            for a_idx, asset in enumerate(assets):
                if t_idx == 0:
                    price = base_price[a_idx]
                else:
                    prev = next(
                        (p["close"] for p in reversed(prices) if p["asset"] == asset and p["date"] < str(dt.date())),
                        base_price[a_idx],
                    )
                    price = max(prev * (1 + returns_t[a_idx]), 0.01)
                prices.append(
                    {
                        "date": str(dt.date()),
                        "asset": asset,
                        "close": round(price, 2),
                    }
                )

        # 因子数据（带一定预测能力的合成因子）
        factors = []
        true_alpha = {a: np.random.uniform(-0.3, 0.3) for a in assets}
        for t_idx, dt in enumerate(dates):
            noise = np.random.normal(0, 1, n_assets)
            signal = np.array([true_alpha[a] + noise[i] for i, a in enumerate(assets)])
            # 加入一些均值回复特征
            if t_idx > 20:
                for i, a in enumerate(assets):
                    past_prices = [p["close"] for p in prices[-21:] if p["asset"] == a]
                    if len(past_prices) >= 20:
                        momentum = (past_prices[-1] / past_prices[0] - 1) if past_prices[0] != 0 else 0
                        signal[i] += momentum * 0.3

            for a_idx, asset in enumerate(assets):
                factors.append(
                    {
                        "date": str(dt.date()),
                        "asset": asset,
                        "factor": round(float(signal[a_idx]), 6),
                    }
                )

        return prices, factors


# 全局单例
_engine_instance: AlphalensEngine | None = None


def get_alphalens_engine(**kwargs) -> AlphalensEngine:
    """获取 Alphalens 引擎单例"""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = AlphalensEngine(**kwargs)
    return _engine_instance
