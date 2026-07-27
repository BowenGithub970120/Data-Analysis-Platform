"""
Unit tests for ScoringService and RegimeService.

External module dependencies (StrategyScoringService, MarketRegimeService,
DataAPI) are mocked to avoid heavy imports and network calls.
"""

from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

# ══════════════════════════════════════════════════════════════════════════════
# ScoringService
# ══════════════════════════════════════════════════════════════════════════════


class TestScoringService:
    """Tests for backend.src.apps.backtest.infrastructure.scoring_service.ScoringService."""

    @pytest.fixture()
    def svc(self):
        with patch("backend.src.apps.backtest.infrastructure.scoring_service.StrategyScoringService") as MockScorer:
            MockScorer.return_value.score_result.return_value = {"score": 0.85}
            MockScorer.return_value.rank_results.return_value = [{"rank": 1}]
            from backend.src.apps.backtest.infrastructure.scoring_service import ScoringService

            service = ScoringService()
            return service, MockScorer

    @pytest.mark.asyncio
    async def test_score_result_success(self, svc):
        service, _ = svc
        with patch("backend.src.apps.backtest.infrastructure.scoring_service._scoring_service") as mock_global:
            mock_global.score_result.return_value = {"score": 0.9}
            result = await service.score_result("u1", {"backtestResult": {"sharpe": 1.5}})
        assert result["code"] == 0
        assert "data" in result

    @pytest.mark.asyncio
    async def test_score_result_with_custom_weights(self, svc):
        service, MockScorer = svc
        MockScorer.return_value.score_result.return_value = {"score": 0.7}
        result = await service.score_result(
            "u1",
            {"customWeights": {"sharpe": 0.5}, "backtestResult": {"sharpe": 1.0}},
        )
        assert result["code"] == 0

    @pytest.mark.asyncio
    async def test_score_result_exception_returns_error(self, svc):
        service, _ = svc
        with patch("backend.src.apps.backtest.infrastructure.scoring_service._scoring_service") as mock_global:
            mock_global.score_result.side_effect = ValueError("bad input")
            result = await service.score_result("u1", {})
        assert result["code"] == 1
        assert "bad input" in result["message"]

    @pytest.mark.asyncio
    async def test_rank_results_success(self, svc):
        service, _ = svc
        with patch("backend.src.apps.backtest.infrastructure.scoring_service._scoring_service") as mock_global:
            mock_global.rank_results.return_value = [{"rank": 1}, {"rank": 2}]
            result = await service.rank_results("u1", {"items": [{}, {}]})
        assert result["code"] == 0
        assert len(result["data"]) == 2

    @pytest.mark.asyncio
    async def test_rank_results_empty_items(self, svc):
        service, _ = svc
        with patch("backend.src.apps.backtest.infrastructure.scoring_service._scoring_service") as mock_global:
            mock_global.rank_results.return_value = []
            result = await service.rank_results("u1", {})
        assert result["code"] == 0
        assert result["data"] == []

    @pytest.mark.asyncio
    async def test_rank_results_exception(self, svc):
        service, _ = svc
        with patch("backend.src.apps.backtest.infrastructure.scoring_service._scoring_service") as mock_global:
            mock_global.rank_results.side_effect = RuntimeError("crash")
            result = await service.rank_results("u1", {"items": []})
        assert result["code"] == 1


# ══════════════════════════════════════════════════════════════════════════════
# RegimeService
# ══════════════════════════════════════════════════════════════════════════════


def _make_ohlcv_df(n: int = 60) -> pd.DataFrame:
    """生成模拟 OHLCV DataFrame，满足 MarketRegimeService.detect 的最低要求。"""
    import numpy as np

    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    close = 100 + np.cumsum(np.random.randn(n) * 0.5)
    return pd.DataFrame(
        {
            "timestamp": dates,
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 10000.0,
        }
    )


class TestRegimeService:
    """Tests for backend.src.apps.backtest.infrastructure.regime_service.RegimeService."""

    @pytest.fixture()
    def svc(self):
        with patch("backend.src.apps.backtest.infrastructure.regime_service.MarketRegimeService") as MockRegime:
            mock_instance = MockRegime.return_value
            mock_instance.detect.return_value = {
                "regime": "bull_trend",
                "label": "Bull Trend",
                "confidence": 0.85,
                "features": {
                    "realizedVolPct": 2.5,
                    "directionalEfficiency": 0.7,
                    "emaGapPct": 1.2,
                },
                "segments": [
                    {
                        "regime": "bull_trend",
                        "label": "Bull Trend",
                        "confidence": 0.85,
                        "startTime": "2024-01-01",
                        "endTime": "2024-06-01",
                    }
                ],
            }
            from backend.src.apps.backtest.infrastructure.regime_service import RegimeService

            service = RegimeService()
            return service, mock_instance

    @pytest.mark.asyncio
    async def test_detect_regime_success(self, svc):
        """detect_regime 在 _fetch_ohlcv_df 返回有效 DataFrame 时正常工作。"""
        service, _ = svc
        mock_df = _make_ohlcv_df()
        mock_detect_result = {
            "regime": "bull_trend",
            "label": "Bull Trend",
            "confidence": 0.85,
            "features": {"realizedVolPct": 2.5, "directionalEfficiency": 0.7, "emaGapPct": 1.2},
            "segments": [
                {
                    "regime": "bull_trend",
                    "label": "Bull Trend",
                    "confidence": 0.85,
                    "startTime": "2024-01-01",
                    "endTime": "2024-06-01",
                }
            ],
        }
        with (
            patch("backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", return_value=mock_df),
            patch("backend.src.apps.backtest.infrastructure.regime_service._regime_service") as mock_rs,
        ):
            mock_rs.detect.return_value = mock_detect_result
            result = await service.detect_regime(
                "u1",
                {
                    "symbol": "000001.SZ",
                    "start_date": "2024-01-01",
                    "end_date": "2025-01-01",
                },
            )
        assert result["code"] == 0
        assert result["data"]["regime"] == "bull_trend"
        assert "volatility" in result["data"]
        assert "trend_strength" in result["data"]
        assert "detected_at" in result["data"]

    @pytest.mark.asyncio
    async def test_detect_regime_no_symbol_returns_error(self, svc):
        """缺少 symbol 时返回 code=1。"""
        service, _ = svc
        result = await service.detect_regime("u1", {})
        assert result["code"] == 1
        assert "缺少" in result["message"]

    @pytest.mark.asyncio
    async def test_detect_regime_empty_df_returns_error(self, svc):
        """数据源无数据时返回 code=1。"""
        service, _ = svc
        with patch(
            "backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", return_value=pd.DataFrame()
        ):
            result = await service.detect_regime("u1", {"symbol": "999999.SZ"})
        assert result["code"] == 1

    @pytest.mark.asyncio
    async def test_detect_regime_exception_returns_error(self, svc):
        """数据拉取异常时返回 code=1。"""
        service, _ = svc
        with patch(
            "backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df",
            side_effect=RuntimeError("fetch failed"),
        ):
            result = await service.detect_regime("u1", {"symbol": "000001.SZ"})
        assert result["code"] == 1

    @pytest.mark.asyncio
    async def test_get_regime_history_success(self, svc):
        """get_regime_history 正常返回 segments 格式的 history。"""
        service, _ = svc
        mock_df = _make_ohlcv_df()
        mock_detect_result = {
            "regime": "bull_trend",
            "label": "Bull Trend",
            "confidence": 0.85,
            "features": {"realizedVolPct": 2.5, "directionalEfficiency": 0.7, "emaGapPct": 1.2},
            "segments": [
                {
                    "regime": "bull_trend",
                    "label": "Bull Trend",
                    "confidence": 0.85,
                    "startTime": "2024-01-01",
                    "endTime": "2024-06-01",
                }
            ],
        }
        with (
            patch("backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", return_value=mock_df),
            patch("backend.src.apps.backtest.infrastructure.regime_service._regime_service") as mock_rs,
        ):
            mock_rs.detect.return_value = mock_detect_result
            result = await service.get_regime_history("u1", "000001.SZ", "1d")
        assert result["code"] == 0
        assert isinstance(result["data"], list)
        assert len(result["data"]) >= 1
        assert result["data"][0]["regime"] == "bull_trend"

    @pytest.mark.asyncio
    async def test_get_regime_history_empty_df(self, svc):
        """数据源无数据时返回空列表。"""
        service, _ = svc
        with patch(
            "backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", return_value=pd.DataFrame()
        ):
            result = await service.get_regime_history("u1", "ETH/USDT")
        assert result["code"] == 0
        assert result["data"] == []

    @pytest.mark.asyncio
    async def test_get_regime_history_exception(self, svc):
        """数据拉取异常时返回 code=1。"""
        service, _ = svc
        with patch(
            "backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", side_effect=RuntimeError("crash")
        ):
            result = await service.get_regime_history("u1", "BTC/USDT")
        assert result["code"] == 1

    @pytest.mark.asyncio
    async def test_infer_market_a_share(self, svc):
        """A 股代码格式自动推断。"""
        from backend.src.apps.backtest.infrastructure.regime_service import _infer_market

        assert _infer_market("000001.SZ") == "A股"
        assert _infer_market("600519.SH") == "A股"

    @pytest.mark.asyncio
    async def test_infer_market_crypto(self, svc):
        """Crypto 代码格式自动推断。"""
        from backend.src.apps.backtest.infrastructure.regime_service import _infer_market

        assert _infer_market("BTC/USDT") == "Crypto"

    @pytest.mark.asyncio
    async def test_detect_regime_field_compat(self, svc):
        """前端发 start_date 或 startDate 均可兼容。"""
        service, _ = svc
        mock_df = _make_ohlcv_df()
        with patch("backend.src.apps.backtest.infrastructure.regime_service._fetch_ohlcv_df", return_value=mock_df):
            result1 = await service.detect_regime(
                "u1",
                {
                    "symbol": "000001.SZ",
                    "start_date": "2024-01-01",
                    "end_date": "2025-01-01",
                },
            )
            result2 = await service.detect_regime(
                "u1",
                {
                    "symbol": "000001.SZ",
                    "startDate": "2024-01-01",
                    "endDate": "2025-01-01",
                },
            )
        assert result1["code"] == 0
        assert result2["code"] == 0
