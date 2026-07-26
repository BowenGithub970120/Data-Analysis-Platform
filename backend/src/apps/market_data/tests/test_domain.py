"""market_data 领域层单元测试。

测试 domain/entities.py、domain/value_objects.py、domain/services.py。
所有测试均为纯单元测试，不依赖数据库或网络。
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from backend.src.apps.market_data.domain.entities import (
    AssetType,
    DataSource,
    MarketData,
    Symbol,
)
from backend.src.apps.market_data.domain.services import MarketDataService
from backend.src.apps.market_data.domain.value_objects import (
    MarketDataQuery,
    Price,
    Volume,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 枚举
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceEnum:
    """DataSource 枚举测试。"""

    def test_values(self) -> None:
        """枚举值正确。"""
        assert DataSource.TUSHARE.value == "tushare"
        assert DataSource.AKSHARE.value == "akshare"
        assert DataSource.EASTMONEY.value == "eastmoney"
        assert DataSource.MOCK.value == "mock"

    def test_from_value(self) -> None:
        """通过值创建枚举。"""
        assert DataSource("tushare") == DataSource.TUSHARE
        assert DataSource("akshare") == DataSource.AKSHARE

    def test_all_members(self) -> None:
        """遍历所有成员。"""
        members = list(DataSource)
        assert len(members) == 4


class TestAssetTypeEnum:
    """AssetType 枚举测试。"""

    def test_values(self) -> None:
        """枚举值正确。"""
        assert AssetType.STOCK.value == "stock"
        assert AssetType.FUTURES.value == "futures"
        assert AssetType.OPTION.value == "option"
        assert AssetType.INDEX.value == "index"
        assert AssetType.FUND.value == "fund"

    def test_all_members(self) -> None:
        """遍历所有成员。"""
        members = list(AssetType)
        assert len(members) == 5


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MarketData 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarketData:
    """MarketData 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认市场数据。"""
        md = MarketData()
        assert md.id is None
        assert md.symbol == ""
        assert md.asset_type == AssetType.STOCK
        assert md.data_source == DataSource.MOCK
        assert md.open == 0.0
        assert md.high == 0.0
        assert md.low == 0.0
        assert md.close == 0.0
        assert md.volume == 0.0
        assert md.amount == 0.0
        assert isinstance(md.trade_date, date)
        assert isinstance(md.created_at, datetime)

    def test_create_with_fields(self) -> None:
        """创建带字段的市场数据。"""
        md = MarketData(
            id=1,
            symbol="000001.SZ",
            asset_type=AssetType.STOCK,
            trade_date=date(2026, 1, 15),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000,
            amount=10500000,
            data_source=DataSource.TUSHARE,
        )
        assert md.id == 1
        assert md.symbol == "000001.SZ"
        assert md.trade_date == date(2026, 1, 15)
        assert md.open == 10.0
        assert md.close == 10.5

    def test_change_property(self) -> None:
        """涨跌额计算。"""
        md = MarketData(open=10.0, close=11.0)
        assert md.change == pytest.approx(1.0)

    def test_change_rate_property(self) -> None:
        """涨跌幅计算。"""
        md = MarketData(open=10.0, close=11.0)
        assert md.change_rate == pytest.approx(0.1)

    def test_change_rate_open_zero(self) -> None:
        """开盘价为 0 时涨跌幅为 0。"""
        md = MarketData(open=0.0, close=10.0)
        assert md.change_rate == 0.0

    def test_is_up_true(self) -> None:
        """收盘价 >= 开盘价时为上涨。"""
        md = MarketData(open=10.0, close=10.5)
        assert md.is_up is True

    def test_is_up_flat(self) -> None:
        """收盘价 == 开盘价时也算上涨。"""
        md = MarketData(open=10.0, close=10.0)
        assert md.is_up is True

    def test_is_up_false(self) -> None:
        """收盘价 < 开盘价时为下跌。"""
        md = MarketData(open=10.0, close=9.5)
        assert md.is_up is False

    def test_to_dict(self) -> None:
        """to_dict() 返回正确字典。"""
        md = MarketData(
            id=1,
            symbol="000001.SZ",
            asset_type=AssetType.STOCK,
            trade_date=date(2026, 1, 15),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000,
            amount=10500000,
            data_source=DataSource.TUSHARE,
        )
        d = md.to_dict()
        assert d["id"] == 1
        assert d["symbol"] == "000001.SZ"
        assert d["asset_type"] == "stock"
        assert d["trade_date"] == "2026-01-15"
        assert d["open"] == 10.0
        assert d["close"] == 10.5
        assert d["change"] == pytest.approx(0.5)
        assert d["change_rate"] == pytest.approx(0.05)
        assert d["data_source"] == "tushare"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Symbol 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSymbol:
    """Symbol 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认标的。"""
        sym = Symbol()
        assert sym.symbol == ""
        assert sym.name == ""
        assert sym.asset_type == AssetType.STOCK
        assert sym.exchange == ""
        assert sym.list_date is None
        assert sym.delist_date is None
        assert sym.is_active is True

    def test_create_with_fields(self) -> None:
        """创建带字段的标的。"""
        sym = Symbol(
            symbol="000001.SZ",
            name="平安银行",
            asset_type=AssetType.STOCK,
            exchange="SZ",
            list_date=date(1991, 4, 3),
            is_active=True,
        )
        assert sym.symbol == "000001.SZ"
        assert sym.name == "平安银行"
        assert sym.exchange == "SZ"
        assert sym.list_date == date(1991, 4, 3)

    def test_to_dict(self) -> None:
        """to_dict() 返回正确字典。"""
        sym = Symbol(
            symbol="600036.SH",
            name="招商银行",
            asset_type=AssetType.STOCK,
            exchange="SH",
            list_date=date(2002, 4, 9),
            delist_date=None,
            is_active=True,
        )
        d = sym.to_dict()
        assert d["symbol"] == "600036.SH"
        assert d["name"] == "招商银行"
        assert d["asset_type"] == "stock"
        assert d["exchange"] == "SH"
        assert d["list_date"] == "2002-04-09"
        assert d["delist_date"] is None
        assert d["is_active"] is True

    def test_to_dict_delisted(self) -> None:
        """退市标的的 to_dict()。"""
        sym = Symbol(
            symbol="000033.SZ",
            name="退市股票",
            is_active=False,
            delist_date=date(2020, 1, 1),
        )
        d = sym.to_dict()
        assert d["is_active"] is False
        assert d["delist_date"] == "2020-01-01"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Price 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestPrice:
    """Price 值对象测试。"""

    def test_create_from_float(self) -> None:
        """从 float 创建。"""
        p = Price(10.5)
        assert p.value == Decimal("10.5")

    def test_create_from_int(self) -> None:
        """从 int 创建。"""
        p = Price(10)
        assert p.value == Decimal("10")

    def test_create_from_str(self) -> None:
        """从 str 创建。"""
        p = Price("10.5")
        assert p.value == Decimal("10.5")

    def test_create_from_decimal(self) -> None:
        """从 Decimal 创建。"""
        p = Price(Decimal("10.5"))
        assert p.value == Decimal("10.5")

    def test_create_negative_raises(self) -> None:
        """负价格抛 ValueError。"""
        with pytest.raises(ValueError, match="不能为负"):
            Price(-1.0)

    def test_str_representation(self) -> None:
        """字符串表示。"""
        p = Price(10.5)
        assert str(p) == "¥10.50"

    def test_equality(self) -> None:
        """相等比较。"""
        assert Price(10.0) == Price(10.0)
        assert Price(10.0) != Price(11.0)

    def test_less_than(self) -> None:
        """小于比较。"""
        assert Price(10.0) < Price(11.0)
        assert not Price(11.0) < Price(10.0)

    def test_greater_than(self) -> None:
        """大于比较。"""
        assert Price(11.0) > Price(10.0)
        assert not Price(10.0) > Price(11.0)

    def test_addition(self) -> None:
        """加法。"""
        result = Price(10.0) + Price(5.0)
        assert result == Price(15.0)

    def test_subtraction(self) -> None:
        """减法。"""
        result = Price(10.0) - Price(3.0)
        assert result == Price(7.0)

    def test_multiplication(self) -> None:
        """乘法（标量乘法）。"""
        result = Price(10.0) * 2
        assert result == Price(20.0)

    def test_to_float(self) -> None:
        """转 float。"""
        p = Price("10.5")
        assert p.to_float() == 10.5

    def test_from_float_classmethod(self) -> None:
        """from_float 类方法。"""
        p = Price.from_float(10.5)
        assert p.value == Decimal("10.5")

    def test_is_frozen(self) -> None:
        """Price 是不可变的。"""
        p = Price(10.0)
        with pytest.raises(AttributeError):
            p.value = Decimal("20.0")  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Volume 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestVolume:
    """Volume 值对象测试。"""

    def test_create(self) -> None:
        """创建成交量。"""
        v = Volume(1000)
        assert v.value == 1000

    def test_create_negative_raises(self) -> None:
        """负成交量抛 ValueError。"""
        with pytest.raises(ValueError, match="不能为负"):
            Volume(-1)

    def test_create_non_int_raises(self) -> None:
        """非整数成交量抛 ValueError。"""
        with pytest.raises(ValueError, match="必须是整数"):
            Volume(10.5)  # type: ignore[arg-type]

    def test_str_small(self) -> None:
        """小于 1 万的成交量字符串。"""
        assert str(Volume(500)) == "500股"

    def test_str_wan(self) -> None:
        """1 万以上的成交量字符串。"""
        assert str(Volume(15000)) == "1.50万股"

    def test_str_yi(self) -> None:
        """1 亿以上的成交量字符串。"""
        assert str(Volume(150000000)) == "1.50亿股"

    def test_equality(self) -> None:
        """相等比较。"""
        assert Volume(1000) == Volume(1000)
        assert Volume(1000) != Volume(2000)

    def test_less_than(self) -> None:
        """小于比较。"""
        assert Volume(1000) < Volume(2000)

    def test_to_int(self) -> None:
        """转 int。"""
        assert Volume(1000).to_int() == 1000

    def test_from_int_classmethod(self) -> None:
        """from_int 类方法。"""
        v = Volume.from_int(5000)
        assert v.value == 5000

    def test_is_frozen(self) -> None:
        """Volume 是不可变的。"""
        v = Volume(1000)
        with pytest.raises(AttributeError):
            v.value = 2000  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MarketDataQuery 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarketDataQuery:
    """MarketDataQuery 值对象测试。"""

    def test_create_default(self) -> None:
        """创建默认查询。"""
        q = MarketDataQuery()
        assert q.symbol is None
        assert q.start_date is None
        assert q.end_date is None
        assert q.limit == 100
        assert q.offset == 0

    def test_create_with_fields(self) -> None:
        """创建带字段的查询。"""
        q = MarketDataQuery(
            symbol="000001.SZ",
            start_date="2026-01-01",
            end_date="2026-12-31",
            limit=50,
            offset=10,
        )
        assert q.symbol == "000001.SZ"
        assert q.limit == 50
        assert q.offset == 10

    def test_invalid_limit_zero(self) -> None:
        """limit=0 抛 ValueError。"""
        with pytest.raises(ValueError, match="limit 必须大于0"):
            MarketDataQuery(limit=0)

    def test_invalid_limit_negative(self) -> None:
        """limit 为负抛 ValueError。"""
        with pytest.raises(ValueError, match="limit 必须大于0"):
            MarketDataQuery(limit=-1)

    def test_invalid_limit_too_large(self) -> None:
        """limit 超过 10000 抛 ValueError。"""
        with pytest.raises(ValueError, match="limit 不能超过10000"):
            MarketDataQuery(limit=10001)

    def test_invalid_offset_negative(self) -> None:
        """offset 为负抛 ValueError。"""
        with pytest.raises(ValueError, match="offset 不能为负"):
            MarketDataQuery(offset=-1)

    def test_is_frozen(self) -> None:
        """MarketDataQuery 是不可变的。"""
        q = MarketDataQuery()
        with pytest.raises(AttributeError):
            q.limit = 50  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MarketDataService
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarketDataService:
    """MarketDataService 测试。"""

    def test_validate_data_valid(self) -> None:
        """验证有效数据。"""
        mock_data_repo = MagicMock()
        mock_symbol_repo = MagicMock()
        service = MarketDataService(mock_data_repo, mock_symbol_repo)

        data = MarketData(
            symbol="000001.SZ",
            trade_date=date(2026, 1, 1),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
        )
        assert service.validate_data(data) is True

    def test_validate_data_empty_symbol(self) -> None:
        """空标的代码验证失败。"""
        service = MarketDataService(MagicMock(), MagicMock())
        data = MarketData(symbol="", close=10.0)
        assert service.validate_data(data) is False

    def test_validate_data_future_date(self) -> None:
        """未来日期验证失败。"""
        service = MarketDataService(MagicMock(), MagicMock())
        future = date.today().replace(year=date.today().year + 1)
        data = MarketData(symbol="000001.SZ", trade_date=future, close=10.0)
        assert service.validate_data(data) is False

    def test_validate_data_zero_close(self) -> None:
        """收盘价为 0 验证失败。"""
        service = MarketDataService(MagicMock(), MagicMock())
        data = MarketData(symbol="000001.SZ", close=0.0)
        assert service.validate_data(data) is False

    def test_validate_data_high_less_than_low(self) -> None:
        """最高价低于最低价验证失败。"""
        service = MarketDataService(MagicMock(), MagicMock())
        data = MarketData(
            symbol="000001.SZ",
            high=9.0,
            low=10.0,
            close=10.0,
        )
        assert service.validate_data(data) is False

    def test_calculate_indicators(self) -> None:
        """计算技术指标。"""
        service = MarketDataService(MagicMock(), MagicMock())
        data = MarketData(
            open=10.0,
            high=11.0,
            low=9.0,
            close=10.5,
        )
        indicators = service.calculate_indicators(data)
        assert indicators["change"] == pytest.approx(0.5)
        assert indicators["change_rate"] == pytest.approx(0.05)
        assert indicators["is_up"] is True
        assert indicators["mid_price"] == pytest.approx(10.0)

    def test_get_latest_price_found(self) -> None:
        """获取最新价格（存在）。"""
        mock_data_repo = MagicMock()
        mock_data_repo.list_by_symbol.return_value = [
            MarketData(close=15.5),
        ]
        service = MarketDataService(mock_data_repo, MagicMock())
        price = service.get_latest_price("000001.SZ")
        assert price == 15.5

    def test_get_latest_price_not_found(self) -> None:
        """获取最新价格（不存在）。"""
        mock_data_repo = MagicMock()
        mock_data_repo.list_by_symbol.return_value = []
        service = MarketDataService(mock_data_repo, MagicMock())
        price = service.get_latest_price("000001.SZ")
        assert price is None

    def test_get_price_history(self) -> None:
        """获取价格历史。"""
        mock_data_repo = MagicMock()
        mock_data_repo.list_by_symbol.return_value = [
            MarketData(close=10.0),
            MarketData(close=11.0),
        ]
        service = MarketDataService(mock_data_repo, MagicMock())
        history = service.get_price_history(
            "000001.SZ",
            date(2026, 1, 1),
            date(2026, 1, 31),
        )
        assert len(history) == 2
        mock_data_repo.list_by_symbol.assert_called_once_with(
            "000001.SZ",
            date(2026, 1, 1),
            date(2026, 1, 31),
        )
