"""
EasyXT 分析接口：风险分析、因子计算
"""

import logging

import numpy as np
import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel

from backend.src.apps.system.api.easyxt.helpers import _resolve_source

logger = logging.getLogger(__name__)

router = APIRouter()


class RiskAnalysisRequest(BaseModel):
    symbol: str
    position: int = 0
    cost: float = 0.0
    confidence: float = 0.95
    days: int = 60
    source: str | None = None


class FactorComputeRequest(BaseModel):
    symbol: str
    period: str = "1d"
    count: int = 250
    forward_days: int = 5
    factor_name: str = "alpha001"
    source: str | None = None
    csv_path: str | None = None


@router.post("/risk/analysis")
async def analyze_risk(request: RiskAnalysisRequest):
    """执行风险分析"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.risk_analysis import get_analyzer

        analyzer = get_analyzer(_resolve_source(request.source))
        result = analyzer.analyze(
            symbol=request.symbol,
            position=request.position,
            cost=request.cost,
            confidence=request.confidence,
            days=request.days,
        )
        return {"data": result, "error": None, "message": "分析完成"}
    except Exception as e:
        logger.error("[EasyXT] 风险分析失败: %s", e)
        return {"data": None, "error": "分析失败", "message": "分析失败"}


@router.post("/factor/compute")
async def compute_factor(request: FactorComputeRequest):
    """计算因子值及IC分析"""
    try:
        from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor
        from backend.src.apps.market_data.infrastructure.easyxt.core import DataAPI

        # ── CSV 路径优先：直接读取本地 CSV 文件 ──────────────────────
        if request.csv_path:
            import os

            if not os.path.isfile(request.csv_path):
                return {"data": None, "error": f"CSV 文件不存在: {request.csv_path}", "message": "文件不存在"}
            df = pd.read_csv(request.csv_path)
            if df.empty:
                return {"data": None, "error": "CSV 数据为空", "message": "数据为空"}
        else:
            api = DataAPI(prefer_source=_resolve_source(request.source))
            bars = api.get_kline(request.symbol, period=request.period, count=request.count)
            if not bars:
                return {"data": None, "error": "无法获取K线数据", "message": "数据获取失败"}
            df = pd.DataFrame(bars)
            if df.empty:
                return {"data": None, "error": "K线数据为空", "message": "数据为空"}

        factor_series = compute_builtin_factor(df, request.factor_name)
        forward_return = df["close"].pct_change(request.forward_days).shift(-request.forward_days)
        kline = df.to_dict("records")

        # IC 统计
        valid = pd.concat([factor_series, forward_return], axis=1).dropna()
        rolling_ic, window = [], 20
        for i in range(window, len(valid)):
            w = valid.iloc[i - window : i]
            ic = w.iloc[:, 0].corr(w.iloc[:, 1])
            rolling_ic.append(float(ic) if not np.isnan(ic) else 0.0)
        ic_series = pd.Series(rolling_ic)
        ic_mean = float(ic_series.mean()) if len(ic_series) > 0 else 0.0
        ic_std = float(ic_series.std()) if len(ic_series) > 0 else 0.0

        # 因子统计
        s = factor_series.dropna()
        factor_stats = {}
        if len(s) > 0:
            factor_stats = {
                "count": float(len(s)),
                "mean": float(s.mean()),
                "std": float(s.std()),
                "min": float(s.min()),
                "q25": float(s.quantile(0.25)),
                "q50": float(s.quantile(0.50)),
                "q75": float(s.quantile(0.75)),
                "max": float(s.max()),
            }

        # 所有因子 IC
        all_factors = []
        for item in [
            {"key": "alpha001", "label": "Alpha#1 - 动量"},
            {"key": "alpha002", "label": "Alpha#2 - 均线偏离"},
            {"key": "alpha003", "label": "Alpha#3 - 量比"},
            {"key": "alpha004", "label": "Alpha#4 - 振幅"},
            {"key": "alpha005", "label": "Alpha#5 - 开收比"},
            {"key": "alpha006", "label": "Alpha#6 - 价量相关"},
            {"key": "alpha007", "label": "Alpha#7 - 波动率"},
            {"key": "alpha008", "label": "Alpha#8 - RSI"},
            {"key": "alpha009", "label": "Alpha#9 - MACD信号"},
            {"key": "alpha010", "label": "Alpha#10 - 布林带位置"},
        ]:
            try:
                fac = compute_builtin_factor(df, item["key"])
                valid_fac = pd.concat([fac, forward_return], axis=1).dropna()
                if len(valid_fac) >= 20:
                    ic_vals = []
                    for i in range(window, len(valid_fac)):
                        ic = valid_fac.iloc[i - window : i, 0].corr(valid_fac.iloc[i - window : i, 1])
                        ic_vals.append(float(ic) if not np.isnan(ic) else 0.0)
                    ic_s = pd.Series(ic_vals)
                    m, std = ic_s.mean(), ic_s.std()
                    all_factors.append(
                        {
                            "name": item["label"],
                            "ic_mean": round(m, 4),
                            "icir": round(m / std, 4) if std > 0 else 0.0,
                            "ic_positive_rate": round(float((ic_s > 0).mean() * 100), 2),
                        }
                    )
            except Exception as _exc:
                logger.exception("Suppressed error in analysis")
                pass
        all_factors.sort(key=lambda x: abs(x["icir"]), reverse=True)

        factor_values = []
        for i, (factor_val, fwd_ret) in enumerate(zip(factor_series, forward_return, strict=False)):
            if pd.notna(factor_val):
                factor_values.append(
                    {
                        "factor": round(float(factor_val), 6),
                        "forward_return": round(float(fwd_ret), 6) if pd.notna(fwd_ret) else None,
                        "ic": rolling_ic[i - 20] if i >= 20 and i - 20 < len(rolling_ic) else None,
                    }
                )

        return {
            "data": {
                "symbol": request.symbol,
                "period": request.period,
                "factor_name": request.factor_name,
                "kline": kline,
                "factor_values": factor_values,
                "ic_stats": {
                    "ic_mean": round(ic_mean, 4),
                    "ic_std": round(ic_std, 4),
                    "icir": round(ic_mean / ic_std, 4) if ic_std > 0 else 0.0,
                    "ic_positive_rate": round(float((ic_series > 0).mean() * 100), 2),
                    "rolling_ic": [round(x, 4) for x in rolling_ic],
                    "data_points": int(len(factor_series.dropna())),
                },
                "factor_stats": factor_stats,
                "all_factors": all_factors,
            },
            "error": None,
            "message": "计算完成",
        }
    except Exception as e:
        logger.error("[EasyXT] 因子计算失败: %s", e)
        return {"data": None, "error": "计算失败", "message": "计算失败"}


@router.get("/factor/list")
async def list_factors():
    """获取所有可用因子列表"""
    factors = [
        {"value": "alpha001", "label": "Alpha#1 - 动量", "desc": "20日收益率动量"},
        {"value": "alpha002", "label": "Alpha#2 - 均线偏离", "desc": "5日均线偏离度"},
        {"value": "alpha003", "label": "Alpha#3 - 量比", "desc": "成交量动量比"},
        {"value": "alpha004", "label": "Alpha#4 - 振幅", "desc": "高低价振幅"},
        {"value": "alpha005", "label": "Alpha#5 - 开收比", "desc": "开盘收益率"},
        {"value": "alpha006", "label": "Alpha#6 - 价量相关", "desc": "10日价量相关系数"},
        {"value": "alpha007", "label": "Alpha#7 - 波动率", "desc": "20日年化波动率"},
        {"value": "alpha008", "label": "Alpha#8 - RSI", "desc": "14日RSI指标"},
        {"value": "alpha009", "label": "Alpha#9 - MACD信号", "desc": "MACD柱状图信号"},
        {"value": "alpha010", "label": "Alpha#10 - 布林带位置", "desc": "布林带位置指标"},
    ]
    return {"data": factors, "error": None, "message": "success"}
