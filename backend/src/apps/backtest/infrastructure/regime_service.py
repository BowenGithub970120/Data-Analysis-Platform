"""
市场环境服务层
==============

薄服务层，桥接 regime_router 和 MarketRegimeService 模块。
使用 DataAPI.fetch_ohlcv() (akshare/xtquant 自动降级) 获取 OHLCV 数据。
"""

import asyncio
import logging
import re
from datetime import datetime, timedelta

import pandas as pd

from backend.src.apps.backtest.infrastructure.experiment.regime import MarketRegimeService

logger = logging.getLogger(__name__)

_regime_service = MarketRegimeService()

# ── 标的 → 市场类型自动推断 ──────────────────────────────────────────────────────
_A_SHARE_RE = re.compile(r"^\d{6}\.(SZ|SH|BJ)$", re.IGNORECASE)


def _infer_market(symbol: str) -> str:
    """根据标的代码格式推断市场类型。"""
    if _A_SHARE_RE.match(symbol):
        return "A股"
    if "/" in symbol:
        return "Crypto"
    return "A股"  # 默认 A 股


def _fetch_ohlcv_df(
    symbol: str,
    start_date: str,
    end_date: str,
    period: str = "1d",
) -> pd.DataFrame:
    """通过 DataAPI.fetch_ohlcv() 统一获取 OHLCV DataFrame。

    MarketRegimeService.detect() 需要 DataFrame 含 timestamp 列，
    fetch_ohlcv() 返回 date 列，此处 rename 即可。
    """
    from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

    api = DataAPI()
    df = api.fetch_ohlcv(
        symbol=symbol,
        period=period,
        count=800,
        start_date=start_date,
        end_date=end_date,
        asset_type="stock",
    )
    if df.empty:
        return df
    # date → timestamp (regime 模块内部依赖此列名)
    if "date" in df.columns:
        df = df.rename(columns={"date": "timestamp"})
    return df


class RegimeService:
    """市场环境识别服务"""

    async def detect_regime(self, user_id: str, payload: dict) -> dict:
        """检测市场环境"""
        logger.info("RegimeService.detect_regime: user_id=%s", user_id)
        try:
            symbol = str(payload.get("symbol") or "").strip()
            if not symbol:
                return {"code": 1, "data": None, "message": "缺少交易对参数"}

            market = str(payload.get("market") or "") or _infer_market(symbol)
            timeframe = str(payload.get("timeframe") or "1d")
            start_date = str(payload.get("start_date") or payload.get("startDate") or "2024-01-01")[:10]
            end_date = str(payload.get("end_date") or payload.get("endDate") or datetime.now().strftime("%Y-%m-%d"))[
                :10
            ]

            df = await asyncio.to_thread(
                _fetch_ohlcv_df,
                symbol,
                start_date,
                end_date,
                timeframe,
            )
            if df.empty:
                return {"code": 1, "data": None, "message": f"未获取到 {symbol} 的行情数据，请检查标的代码或数据源"}

            result = _regime_service.detect(df, symbol=symbol, market=market, timeframe=timeframe)
            # 补充前端模板所需的顶层便利字段
            features = result.get("features", {})
            result["volatility"] = features.get("realizedVolPct", 0.0) / 100.0  # 归一化到 0~1
            result["trend_strength"] = features.get("directionalEfficiency", 0.0)
            result["momentum"] = features.get("emaGapPct", 0.0) / 10.0  # 归一化
            result["detected_at"] = datetime.now().isoformat()
            return {"code": 0, "data": result, "message": "ok"}
        except ValueError as e:
            logger.warning("RegimeService.detect_regime: data insufficient: %s", e)
            return {"code": 1, "data": None, "message": f"数据不足: {e}"}
        except Exception as e:
            logger.error("RegimeService.detect_regime failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def get_regime_history(self, user_id: str, symbol: str, timeframe: str = "1d") -> dict:
        """获取市场环境历史

        获取过去1年的 OHLCV 数据，调用 MarketRegimeService.detect()
        返回环境分段历史供前端展示。
        """
        logger.info("RegimeService.get_regime_history: user_id=%s, symbol=%s", user_id, symbol)
        try:
            end_dt = datetime.now()
            start_dt = end_dt - timedelta(days=365)
            market = _infer_market(symbol)

            df = await asyncio.to_thread(
                _fetch_ohlcv_df,
                symbol=symbol,
                start_date=start_dt.strftime("%Y-%m-%d"),
                end_date=end_dt.strftime("%Y-%m-%d"),
                period=timeframe,
            )
            if df.empty:
                return {"code": 0, "data": [], "message": "no data available"}

            result = _regime_service.detect(df, symbol=symbol, market=market, timeframe=timeframe)
            segments = result.get("segments", []) or []

            # 将 segments 转为前端 timeline 可消费的格式
            history = [
                {
                    "regime": seg.get("regime", "transition"),
                    "label": seg.get("label", "Transition"),
                    "confidence": seg.get("confidence", 0.0),
                    "volatility": result.get("features", {}).get("realizedVolPct", 0.0),
                    "trend_strength": result.get("features", {}).get("directionalEfficiency", 0.0),
                    "detected_at": seg.get("startTime", ""),
                }
                for seg in segments
            ]
            return {"code": 0, "data": history, "message": "ok"}
        except ValueError as e:
            logger.warning("RegimeService.get_regime_history: data insufficient: %s", e)
            return {"code": 0, "data": [], "message": f"数据不足: {e}"}
        except Exception as e:
            logger.error("RegimeService.get_regime_history failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}
