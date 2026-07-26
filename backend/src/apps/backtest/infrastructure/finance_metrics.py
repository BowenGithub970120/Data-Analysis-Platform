"""金融指标计算工具集

提供常用的量化金融指标计算函数：夏普比率、最大回撤、年化收益等。
用于回测结果评估和策略表现分析。
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.02) -> float | None:
    clean_returns = returns.dropna()
    if clean_returns.empty:
        return None
    daily_returns = clean_returns.pct_change().dropna()
    if daily_returns.empty or float(daily_returns.std(ddof=0)) == 0:
        return None
    excess_returns = daily_returns - risk_free_rate / 252
    sharpe = math.sqrt(252) * float(excess_returns.mean()) / float(excess_returns.std(ddof=0))
    return round(sharpe, 4)


def calculate_max_drawdown(prices: pd.Series) -> float | None:
    clean_prices = prices.dropna()
    if clean_prices.empty:
        return None
    rolling_max = clean_prices.cummax()
    drawdown = (clean_prices - rolling_max) / rolling_max.replace(0, np.nan)
    if drawdown.dropna().empty:
        return None
    return round(float(drawdown.min()), 4)


def calculate_win_rate(actual: pd.Series, predicted: pd.Series) -> float | None:
    aligned = pd.concat([actual.rename("actual"), predicted.rename("predicted")], axis=1).dropna()
    if aligned.empty:
        return None
    actual_returns = aligned["actual"].pct_change().dropna()
    predicted_returns = aligned["predicted"].pct_change().dropna()
    compared = pd.concat([actual_returns.rename("actual"), predicted_returns.rename("predicted")], axis=1).dropna()
    if compared.empty:
        return None
    wins = (np.sign(compared["actual"]) == np.sign(compared["predicted"])).sum()
    return round(float(wins / len(compared)), 4)


def calculate_profit_loss_ratio(actual: pd.Series, predicted: pd.Series) -> float | None:
    aligned = pd.concat([actual.rename("actual"), predicted.rename("predicted")], axis=1).dropna()
    if aligned.empty:
        return None
    delta = aligned["predicted"] - aligned["actual"]
    wins = delta[delta > 0]
    losses = delta[delta < 0].abs()
    if wins.empty or losses.empty or float(losses.mean()) == 0:
        return None
    return round(float(wins.mean() / losses.mean()), 4)


def calculate_finance_metrics(series: pd.Series, fitted: pd.Series | None = None) -> dict[str, float | None]:
    actual = series.dropna()
    predicted = fitted.reindex(actual.index) if fitted is not None else actual.copy()
    return {
        "sharpe_ratio": calculate_sharpe_ratio(actual),
        "max_drawdown": calculate_max_drawdown(actual),
        "win_rate": calculate_win_rate(actual, predicted),
        "profit_loss_ratio": calculate_profit_loss_ratio(actual, predicted),
    }
