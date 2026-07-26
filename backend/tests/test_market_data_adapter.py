"""MarketDataAdapter 模块测试"""


class TestMarketDataAdapterModule:
    def test_module_importable(self):
        from backend.src.apps.market_data.infrastructure import market_data_adapter

        assert market_data_adapter is not None

    def test_supported_sources(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _SUPPORTED_SOURCES

        assert isinstance(_SUPPORTED_SOURCES, set)
        assert "demo" in _SUPPORTED_SOURCES
