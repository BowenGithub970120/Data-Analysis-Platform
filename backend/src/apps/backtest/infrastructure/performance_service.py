"""
Performance Service Layer
=======================
量化绩效分析服务层（Pyfolio 集成封装）。

层级：Service 层
依赖：backend.src.apps.backtest.infrastructure.pyfolio_integration
"""

from __future__ import annotations

import hashlib
import json

import pandas as pd

from backend.src.shared.schemas.profit import (
    AdvancedAttributionRequest,
    EquityPoint,
    FactorExposureRequest,
    PerformanceRequest,
    RollingMetricsRequest,
    TradeRecord,
)


def _equity_to_returns(equity_curve: list[EquityPoint], initial_capital: float) -> pd.Series:
    """将资金曲线转为日度收益率序列。"""
    if not equity_curve:
        return pd.Series(dtype=float)

    dates = pd.to_datetime([p.date for p in equity_curve])
    values = [p.value for p in equity_curve]
    equity = pd.Series(values, index=dates)

    if equity.iloc[0] < 10:  # 净值模式
        returns = equity.pct_change().dropna()
    else:  # 金额模式，转净值
        nav = equity / initial_capital
        returns = nav.pct_change().dropna()

    return returns


def _trades_to_df(trades: list[TradeRecord] | None) -> pd.DataFrame | None:
    """将 TradeRecord 列表转为 DataFrame。"""
    if not trades:
        return None
    records = [t.model_dump() for t in trades]
    df = pd.DataFrame(records)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
    return df


def _params_hash(req_dict: dict) -> str:
    """生成参数指纹用于缓存命中。"""
    s = json.dumps(req_dict, sort_keys=True, default=str)
    return hashlib.md5(s.encode()).hexdigest()


class PerformanceService:
    """量化绩效分析服务。"""

    def compute_report(self, body: PerformanceRequest) -> dict:
        """生成完整绩效报告。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_performance_report

        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        if len(returns) == 0:
            raise ValueError("equity_curve 数据不足，无法计算绩效")

        benchmark_returns = None
        if body.benchmark_equity:
            benchmark_returns = _equity_to_returns(body.benchmark_equity, body.initial_capital)

        transactions = _trades_to_df(body.trades)
        if transactions is not None and not transactions.empty:
            transactions = transactions.reset_index().rename(columns={"index": "date"})

        return compute_performance_report(
            returns=returns,
            transactions=transactions,
            benchmark_returns=benchmark_returns,
            window=body.rolling_window,
        )

    def compute_rolling(self, body: RollingMetricsRequest) -> dict:
        """计算滚动窗口指标。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_rolling_metrics

        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        if len(returns) == 0:
            raise ValueError("equity_curve 数据不足")

        benchmark_returns = None
        if body.benchmark_equity:
            benchmark_returns = _equity_to_returns(body.benchmark_equity, body.initial_capital)

        return compute_rolling_metrics(returns, benchmark_returns, window=body.window)

    def compute_factor_exposure(self, body: FactorExposureRequest) -> dict:
        """计算因子暴露分析。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_factor_exposure

        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        if len(returns) == 0:
            raise ValueError("equity_curve 数据不足")

        return compute_factor_exposure(returns, rolling_window=body.rolling_window)

    def compute_capacity(self, body: AdvancedAttributionRequest) -> dict:
        """计算策略容量与市场吸收度。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_capacity_analysis

        transactions = _trades_to_df(body.trades)
        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        portfolio_value = None
        if body.equity_curve:
            dates = pd.to_datetime([p.date for p in body.equity_curve])
            values = [p.value for p in body.equity_curve]
            portfolio_value = pd.Series(values, index=dates)

        result = compute_capacity_analysis(transactions=transactions, portfolio_value=portfolio_value)
        result["meta"] = {
            "returns_points": int(len(returns)),
            "transaction_count": int(len(transactions)) if transactions is not None else 0,
        }
        return result

    def compute_round_trip(self, body: AdvancedAttributionRequest) -> dict:
        """计算 Round Trip 交易闭环分析。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_round_trip_analysis

        transactions = _trades_to_df(body.trades)
        return compute_round_trip_analysis(transactions)

    def compute_attribution(self, body: AdvancedAttributionRequest) -> dict:
        """计算轻量绩效归因。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_attribution_analysis

        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        if len(returns) == 0:
            raise ValueError("equity_curve 数据不足")

        benchmark_returns = None
        if body.benchmark_equity:
            benchmark_returns = _equity_to_returns(body.benchmark_equity, body.initial_capital)

        transactions = _trades_to_df(body.trades)
        return compute_attribution_analysis(
            returns=returns,
            benchmark_returns=benchmark_returns,
            transactions=transactions,
        )

    def compute_metrics_only(self, body: RollingMetricsRequest) -> dict:
        """仅计算全量绩效指标。"""
        from backend.src.apps.backtest.infrastructure.pyfolio_integration import compute_perf_stats

        returns = _equity_to_returns(body.equity_curve, body.initial_capital)
        if len(returns) == 0:
            raise ValueError("equity_curve 数据不足")

        benchmark_returns = None
        if body.benchmark_equity:
            benchmark_returns = _equity_to_returns(body.benchmark_equity, body.initial_capital)

        return compute_perf_stats(returns, benchmark_returns)


# ── 依赖注入单例 ───────────────────────────────────────────────────────────


_performance_service: PerformanceService | None = None


def get_performance_service() -> PerformanceService:
    """PerformanceService 单例。"""
    global _performance_service
    if _performance_service is None:
        _performance_service = PerformanceService()
    return _performance_service
