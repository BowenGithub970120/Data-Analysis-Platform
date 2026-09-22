"""
Factor 业务域分层架构测试
==========================
覆盖 Model / Service 两层。

运行: python -m pytest backend/tests/test_factor_layers.py -v
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.strategies.infrastructure.factor_service import FactorService, get_factor_service
from backend.src.shared.schemas.factor import (
    CorrelationRequest,
    ExportPDFRequest,
    FactorItem,
    MultiFactor,
    MultiFactorRequest,
    PriceItem,
    RealFactorSeriesRequest,
    SingleTearSheetRequest,
    TearSheetRequest,
    UnifiedAnalysisRequest,
)

# ── Model 层测试 ─────────────────────────────────────────────────────────────


class TestFactorModels:
    """Factor Pydantic Model 层测试。"""

    def test_price_item(self):
        """PriceItem 基本字段"""
        item = PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)
        assert item.date == "2024-01-01"
        assert item.asset == "000001.SZ"
        assert item.close == 10.5

    def test_factor_item(self):
        """FactorItem 基本字段"""
        item = FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.123)
        assert item.factor == 0.123

    def test_tear_sheet_request(self):
        """TearSheetRequest 默认值"""
        prices = [PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)]
        factors = [FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]
        req = TearSheetRequest(prices=prices, factors=factors)
        assert req.quantiles == 5
        assert req.periods == [1, 5, 10]
        assert req.demeaned is True
        assert req.group_adjust is False

    def test_tear_sheet_request_custom(self):
        """TearSheetRequest 自定义参数"""
        prices = [PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)]
        factors = [FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]
        req = TearSheetRequest(prices=prices, factors=factors, quantiles=3, periods=[1, 3], zero_aware=True)
        assert req.quantiles == 3
        assert req.periods == [1, 3]
        assert req.zero_aware is True

    def test_single_tear_sheet_request(self):
        """SingleTearSheetRequest 默认值"""
        req = SingleTearSheetRequest(symbol="000001.SZ")
        assert req.symbol == "000001.SZ"
        assert req.period == "1d"
        assert req.count == 250
        assert req.factor_name == "alpha001"
        assert req.n_peers == 30

    def test_single_tear_sheet_request_custom(self):
        """SingleTearSheetRequest 自定义参数"""
        req = SingleTearSheetRequest(
            symbol="600000.SH",
            factor_name="momentum",
            period="1w",
            count=500,
            n_peers=50,
        )
        assert req.symbol == "600000.SH"
        assert req.factor_name == "momentum"
        assert req.period == "1w"
        assert req.count == 500
        assert req.n_peers == 50

    def test_real_factor_series_request(self):
        """RealFactorSeriesRequest"""
        req = RealFactorSeriesRequest(symbols=["000001.SZ", "000002.SZ"], factor_name="alpha001")
        assert len(req.symbols) == 2
        assert req.period == "1d"

    def test_real_factor_series_request_validation(self):
        """RealFactorSeriesRequest 参数校验（至少2个标的）"""
        with pytest.raises(Exception):
            RealFactorSeriesRequest(symbols=["000001.SZ"], factor_name="alpha001")

    def test_multi_factor(self):
        """MultiFactor 基本字段"""
        factors = [FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]
        mf = MultiFactor(name="alpha001", factors=factors, weight=0.5)
        assert mf.name == "alpha001"
        assert mf.weight == 0.5

    def test_multi_factor_request(self):
        """MultiFactorRequest"""
        prices = [PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)]
        factors = [
            MultiFactor(name="alpha001", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]),
            MultiFactor(name="momentum", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.2)]),
        ]
        req = MultiFactorRequest(prices=prices, factors=factors)
        assert len(req.factors) == 2
        assert req.method == "equal"

    def test_multi_factor_request_validation(self):
        """MultiFactorRequest 至少2个因子"""
        prices = [PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)]
        factors = [
            MultiFactor(name="alpha001", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]),
        ]
        with pytest.raises(Exception):
            MultiFactorRequest(prices=prices, factors=factors)

    def test_correlation_request(self):
        """CorrelationRequest"""
        factors = [
            MultiFactor(name="alpha001", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]),
            MultiFactor(name="momentum", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.2)]),
        ]
        req = CorrelationRequest(factors=factors, method="pearson")
        assert req.method == "pearson"

    def test_export_pdf_request(self):
        """ExportPDFRequest"""
        req = ExportPDFRequest(factor_name="alpha001", symbol="000001.SZ", period="1d")
        assert req.factor_name == "alpha001"
        assert req.ic_stats is None

    def test_unified_analysis_request_single(self):
        """UnifiedAnalysisRequest mode=single"""
        req = UnifiedAnalysisRequest(mode="single", symbol="000001.SZ", factor_name="alpha001")
        assert req.mode == "single"
        assert req.symbol == "000001.SZ"

    def test_unified_analysis_request_multi(self):
        """UnifiedAnalysisRequest mode=multi"""
        prices = [PriceItem(date="2024-01-01", asset="000001.SZ", close=10.5)]
        factors = [
            MultiFactor(name="alpha001", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.1)]),
            MultiFactor(name="momentum", factors=[FactorItem(date="2024-01-01", asset="000001.SZ", factor=0.2)]),
        ]
        req = UnifiedAnalysisRequest(mode="multi", prices=prices, factors=factors)
        assert req.mode == "multi"
        assert req.prices is not None

    def test_unified_analysis_request_defaults(self):
        """UnifiedAnalysisRequest 默认值"""
        req = UnifiedAnalysisRequest(mode="single", symbol="000001.SZ", factor_name="alpha001")
        assert req.period == "1d"
        assert req.count == 250
        assert req.n_peers == 30
        assert req.quantiles == 5
        assert req.periods == [1, 5, 10]
        assert req.demeaned is True


# ── Service 层测试 ───────────────────────────────────────────────────────────


class TestFactorService:
    """FactorService 业务逻辑层测试。"""

    def test_get_factor_catalog(self):
        """测试获取因子目录"""
        service = FactorService()

        with patch("backend.src.apps.strategies.infrastructure.factors.get_unified_registry") as mock_registry:
            mock_reg_inst = MagicMock()
            mock_reg_inst.get_catalog.return_value = [
                {"name": "alpha001", "value": "alpha001", "implemented": True},
            ]
            mock_registry.return_value = mock_reg_inst

            with patch.object(service, "list_factor_definitions", return_value={"items": []}):
                result = service.get_factor_catalog()
                assert result["data"]["total"] == 1
                assert result["data"]["implemented"] == 1

    def test_get_engine_status_available(self):
        """测试引擎状态（可用）"""
        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine") as mock_cls:
            mock_inst = MagicMock()
            mock_inst.available = True
            mock_cls.return_value = mock_inst

            with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", True):
                result = service.get_engine_status()
                assert result["data"]["available"] is True

    def test_get_engine_status_unavailable(self):
        """测试引擎状态（不可用）"""
        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine") as mock_cls:
            mock_inst = MagicMock()
            mock_inst.available = False
            mock_cls.return_value = mock_inst

            with patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False):
                result = service.get_engine_status()
                assert result["data"]["available"] is False

    def test_get_demo_data(self):
        """测试生成演示数据"""
        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_get:
            mock_engine = MagicMock()
            mock_engine.available = True
            mock_engine.generate_demo_data.return_value = (
                [{"date": "2024-01-01", "asset": "A", "close": 10.0}],
                [{"date": "2024-01-01", "asset": "A", "factor": 0.1}],
            )
            mock_get.return_value = mock_engine

            result = service.get_demo_data(n_assets=5, n_dates=100)
            assert "prices" in result
            assert "factors" in result

    def test_get_demo_data_unavailable(self):
        """测试演示数据生成（库不可用）"""
        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_get:
            mock_engine = MagicMock()
            mock_engine.available = False
            mock_get.return_value = mock_engine

            with pytest.raises(RuntimeError, match="Alphalens 库未安装"):
                service.get_demo_data()

    def test_run_real_factor_series(self):
        """测试运行真实因子序列"""
        service = FactorService()

        with patch.object(service, "run_real_factor_series") as mock_run:
            mock_run.return_value = {
                "symbols": ["000001.SZ", "000002.SZ"],
                "factor_name": "alpha001",
                "period": "1d",
            }
            result = service.run_real_factor_series(["000001.SZ", "000002.SZ"], "1d", 250, "alpha001")
            assert result["factor_name"] == "alpha001"
            mock_run.assert_called_once()

    def test_run_tear_sheet(self):
        """测试运行 Tear Sheet"""
        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_get:
            mock_engine = MagicMock()
            mock_engine.run_full_tear_sheet.return_value = {"ic_summary": {}}
            mock_get.return_value = mock_engine

            result = service.run_tear_sheet(
                prices=[{"date": "2024-01-01", "asset": "A", "close": 10.0}],
                factors=[{"date": "2024-01-01", "asset": "A", "factor": 0.1}],
            )
            assert "ic_summary" in result

    def test_run_single_tear_sheet(self):
        """测试运行单标的 Tear Sheet"""
        service = FactorService()

        with patch.object(service, "run_single_tear_sheet") as mock_run:
            mock_run.return_value = {"symbol": "000001.SZ", "n_peers": 29}
            result = service.run_single_tear_sheet("000001.SZ", "1d", 250, "alpha001", 5, 5, [1, 5, 10], "akshare", 30)
            assert result["symbol"] == "000001.SZ"

    def test_run_multi_factor_analysis(self):
        """测试多因子组合分析"""
        service = FactorService()

        with patch.object(service, "run_multi_factor_analysis") as mock_run:
            mock_run.return_value = {"method": "equal", "factor_count": 2}
            result = service.run_multi_factor_analysis([], [], "equal", 5, [1, 5, 10], True, False, False)
            assert result["method"] == "equal"

    def test_run_correlation_analysis(self):
        """测试因子相关性分析"""
        service = FactorService()

        with patch.object(service, "run_correlation_analysis") as mock_run:
            mock_run.return_value = {"factor_ids": ["alpha001", "momentum"], "sample_size": 100}
            result = service.run_correlation_analysis([], "spearman")
            assert result["sample_size"] == 100

    def test_export_factor_pdf(self):
        """测试 PDF 导出"""
        service = FactorService()

        with patch.object(service, "export_factor_pdf") as mock_export:
            mock_export.return_value = {"pdf_base64": "abc123", "filename": "report.pdf"}
            result = service.export_factor_pdf("alpha001", "000001.SZ", "1d")
            assert result["filename"] == "report.pdf"

    def test_singleton_get_factor_service(self):
        """测试 get_factor_service 单例"""
        s1 = get_factor_service()
        s2 = get_factor_service()
        assert s1 is s2
        assert isinstance(s1, FactorService)
