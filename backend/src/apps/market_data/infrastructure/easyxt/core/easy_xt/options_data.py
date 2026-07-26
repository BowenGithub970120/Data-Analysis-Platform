"""
期权数据模块
============
基于 TDX / Eastmoney 数据源的期权合约列表、实时行情、K线数据。

与 DataAPI 解耦，可独立导入使用。

数据源优先级：TDX → Eastmoney

使用示例：
    from easy_xt.options_data import OptionsData

    od = OptionsData()
    underlyings = od.get_underlying_list()
    contracts = od.get_list("510050")
    quotes = od.get_quotes(["10003844"])
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 需要临时清除的代理环境变量（东方财富接口走代理会失败）
_PROXY_KEYS = ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]

# ── 常见期权标的 ────────────────────────────────────────────────
_DEFAULT_UNDERLYINGS: list[dict[str, str]] = [
    {"symbol": "510050.XSHG", "name": "上证50ETF"},
    {"symbol": "510300.XSHG", "name": "沪深300ETF"},
    {"symbol": "159919.XSHE", "name": "沪深300ETF(深)"},
    {"symbol": "510500.XSHG", "name": "中证500ETF"},
    {"symbol": "159915.XSHE", "name": "创业板ETF"},
    {"symbol": "000300.XSHG", "name": "沪深300指数"},
    {"symbol": "000852.XSHG", "name": "中证1000指数"},
    {"symbol": "588000.XSHG", "name": "科创50ETF"},
    {"symbol": "159901.XSHE", "name": "深证100ETF"},
]

# ── 期权类型映射 ────────────────────────────────────────────────
_OPTION_TYPE_MAP = {"CALL": "认购", "PUT": "认沽", "ALL": "全部"}

_PERIOD_MAP: dict[str, str] = {
    "1d": "1d", "1w": "1w", "1m": "1m", "5m": "5m",
    "15m": "15m", "30m": "30m", "60m": "1h", "1h": "1h",
}


class OptionsData:
    """期权数据接口（TDX / Eastmoney 数据源）"""

    def __init__(self):
        self._tdx: Optional[object] = None
        self._tdx_connected = False
        self._init_tdx()

    # ── TDX 初始化 ───────────────────────────────────────────────
    def _init_tdx(self):
        try:
            from pytdx.hq import TdxHq_API
            self._tdx = TdxHq_API()
            # pytdx 新版 connect() 不支持 auto_retry 参数，用 try/except 兼容
            try:
                self._tdx_connected = self._tdx.connect("119.147.212.81", 7709, auto_retry=True)
            except TypeError:
                self._tdx_connected = self._tdx.connect("119.147.212.81", 7709)
            if not self._tdx_connected:
                try:
                    self._tdx_connected = self._tdx.connect("115.238.56.198", 7709, auto_retry=True)
                except TypeError:
                    self._tdx_connected = self._tdx.connect("115.238.56.198", 7709)
            if self._tdx_connected:
                logger.info("[OptionsData] TDX 连接成功")
            else:
                logger.warning("[OptionsData] TDX 连接失败，将尝试 Eastmoney")
        except ImportError:
            logger.warning("[OptionsData] pytdx 未安装")
        except Exception as e:
            logger.warning("[OptionsData] TDX 初始化失败: %s", e)

    def _ensure_tdx(self) -> bool:
        if self._tdx_connected and self._tdx:
            return True
        self._init_tdx()
        return self._tdx_connected

    # ── 标的列表 ─────────────────────────────────────────────────
    def get_underlying_list(self) -> list[dict[str, str]]:
        """
        获取期权标的列表（ETF、指数）。

        Returns:
            [{"symbol": str, "name": str}, ...]
        """
        return list(_DEFAULT_UNDERLYINGS)

    # ── 合约列表 ─────────────────────────────────────────────────
    def get_list(
        self,
        underlying: Optional[str] = None,
        option_type: str = "ALL",
    ) -> list[dict]:
        """
        获取期权合约列表。

        Args:
            underlying: 标的代码，如 "510050"
            option_type: "CALL"(认购) / "PUT"(认沽) / "ALL"(全部)

        Returns:
            [{"symbol": str, "name": str, "underlying": str, "type": str, "strike": float, "expiry": str}, ...]
        """
        if self._ensure_tdx():
            try:
                return self._list_tdx(underlying, option_type)
            except Exception as e:
                logger.warning("[OptionsData] TDX 获取列表失败: %s", e)

        try:
            return self._list_eastmoney(underlying, option_type)
        except Exception as e:
            logger.error("[OptionsData] Eastmoney 获取列表失败: %s", e)
            return []

    def _list_tdx(self, underlying: Optional[str], option_type: str) -> list[dict]:
        """通过 TDX 获取期权合约列表"""
        # 期权在 TDX 中属于上海市场 (market=1)
        if not self._tdx:
            return []

        count = self._tdx.get_instrument_count(1)
        if count <= 0:
            return []

        result = []
        batch_size = 1000
        for start in range(0, count, batch_size):
            instruments = self._tdx.get_instrument_info(start, min(batch_size, count - start), 1)
            if not instruments:
                continue
            for inst in instruments:
                code = inst.get("code", "")
                name = inst.get("name", code)
                if not code:
                    continue
                # TDX 期权合约通常包含到期日信息
                parsed = self._parse_option_name(name, code)
                if underlying and parsed.get("underlying_code") != underlying:
                    continue
                if option_type != "ALL" and parsed.get("type") != option_type:
                    continue
                parsed["symbol"] = code
                parsed["name"] = name
                parsed["exchange"] = "XSHG" if name.endswith("沪") else "XSHE"
                result.append(parsed)
        return result

    def _list_eastmoney(self, underlying: Optional[str], option_type: str) -> list[dict]:
        """通过 Eastmoney HTTP 获取期权合约列表"""
        import requests

        result = []
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        params = {
            "pn": "1", "pz": "500",
            "po": "1", "np": "1",
            "fltt": "2", "invt": "2",
            "fid": "f3",
            "fs": "m:8+t:3",  # 期权市场
            "fields": "f12,f14,f16,f17,f18",
        }
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        items = data.get("data", {}).get("diff", [])
        for item in items:
            code = item.get("f12", "")
            name = item.get("f14", "")
            parsed = self._parse_option_name(name, code)
            if underlying and parsed.get("underlying_code") != underlying:
                continue
            if option_type != "ALL" and parsed.get("type") != option_type:
                continue
            parsed["symbol"] = code
            parsed["name"] = name
            parsed["exchange"] = "XSHE"  # Eastmoney 期权
            result.append(parsed)
        return result

    @staticmethod
    def _parse_option_name(name: str, code: str) -> dict:
        """
        从合约名称解析期权参数。

        常见命名规则：
        - 华夏上证50ETF购6月2500A  → type=CALL, strike=2.500, month=6
        - 50ETF沽6月2500A          → type=PUT, strike=2.500, month=6
        """
        result = {"underlying_code": "", "type": "UNKNOWN", "strike": 0.0, "expiry": ""}
        if not name:
            return result

        # 识别认购/认沽
        if "购" in name or "CALL" in name.upper():
            result["type"] = "CALL"
        elif "沽" in name or "PUT" in name.upper():
            result["type"] = "PUT"

        # 识别行权价（数字序列后接字母）
        import re
        strike_match = re.search(r"(\d{4,})[A-Z]?$", name)
        if strike_match:
            raw = strike_match.group(1)
            try:
                result["strike"] = float(raw) / 1000 if float(raw) > 10000 else float(raw) / 100
            except ValueError:
                pass

        # 识别到期月份
        month_match = re.search(r"(\d{1,2})月", name)
        if month_match:
            result["expiry"] = f"20{month_match.group(1)}"  # 简化处理

        return result

    # ── 实时行情 ─────────────────────────────────────────────────
    def get_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """
        批量获取期权实时行情。

        Args:
            symbols: 期权代码列表

        Returns:
            {symbol: {price, open, high, low, close, volume, ...}, ...}
        """
        if self._ensure_tdx():
            try:
                return self._quotes_tdx(symbols)
            except Exception as e:
                logger.warning("[OptionsData] TDX 获取行情失败: %s", e)

        try:
            return self._quotes_eastmoney(symbols)
        except Exception as e:
            logger.error("[OptionsData] Eastmoney 获取行情失败: %s", e)
            return {}

    def _quotes_tdx(self, symbols: list[str]) -> dict[str, dict]:
        """通过 TDX 获取期权行情"""
        result = {}
        if not self._tdx:
            return result

        for sym in symbols:
            try:
                # TDX 中期权在上海市场(market=1)
                quote = self._tdx.get_security_quotes([(1, sym)])
                if quote and len(quote) > 0:
                    q = quote[0]
                    result[sym] = {
                        "symbol": sym,
                        "name": q.get("name", sym),
                        "price": float(q.get("price", 0)),
                        "open": float(q.get("open", 0)),
                        "high": float(q.get("high", 0)),
                        "low": float(q.get("low", 0)),
                        "close": float(q.get("last_close", 0)),
                        "volume": float(q.get("vol", 0)),
                        "amount": float(q.get("amount", 0)),
                        "bid1": float(q.get("bid1", 0)),
                        "ask1": float(q.get("ask1", 0)),
                        "bid_vol1": float(q.get("bid_vol1", 0)),
                        "ask_vol1": float(q.get("ask_vol1", 0)),
                        "open_interest": float(q.get("position", 0)),
                    }
            except Exception as e:
                logger.debug("[OptionsData] TDX 单合约行情失败 [%s]: %s", sym, e)
        return result

    def _quotes_eastmoney(self, symbols: list[str]) -> dict[str, dict]:
        """通过 Eastmoney HTTP 获取期权行情"""
        import requests

        secids = ",".join(f"8.{s}" for s in symbols)  # 8 = 期权市场
        url = "https://push2.eastmoney.com/api/qt/ulist.np/get"
        params = {
            "fltt": "2",
            "fields": "f1,f2,f3,f4,f5,f6,f7,f8,f10,f11,f12,f13,f14,f15,f16,f17,f18",
            "secids": secids,
        }
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json().get("data", {}).get("diff", [])
        result = {}
        for item in data:
            code = item.get("f12", "")
            result[code] = {
                "symbol": code,
                "name": item.get("f14", code),
                "price": float(item.get("f2", 0)),
                "open": float(item.get("f17", 0)),
                "high": float(item.get("f15", 0)),
                "low": float(item.get("f16", 0)),
                "close": float(item.get("f18", 0)),
                "volume": float(item.get("f5", 0)),
                "amount": float(item.get("f6", 0)),
                "bid1": float(item.get("f7", 0) or 0),
                "ask1": float(item.get("f8", 0) or 0),
                "open_interest": float(item.get("f10", 0) or 0),
            }
        return result

    # ── 历史 K 线 ────────────────────────────────────────────────
    def get_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        """
        获取期权历史 K 线。

        Args:
            symbol: 期权代码
            period: 周期
            count: 返回条数
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            [{"date", "open", "high", "low", "close", "volume"}, ...]
        """
        if self._ensure_tdx():
            try:
                return self._kline_tdx(symbol, period, count, start_date, end_date)
            except Exception as e:
                logger.warning("[OptionsData] TDX 获取K线失败: %s", e)

        try:
            return self._kline_eastmoney(symbol, period, count, start_date, end_date)
        except Exception as e:
            logger.error("[OptionsData] Eastmoney 获取K线失败: %s", e)
            return []

    def _kline_tdx(
        self, symbol: str, period: str, count: int,
        start_date: Optional[str], end_date: Optional[str],
    ) -> list[dict]:
        """通过 TDX 获取期权 K 线"""
        from pytdx.params import TDXParams

        if not self._tdx:
            return []

        td_period_map = {
            "1d": TDXParams.KLINE_TYPE_DAILY,
            "1w": TDXParams.KLINE_TYPE_WEEKLY,
            "1m": TDXParams.KLINE_TYPE_1M,
            "5m": TDXParams.KLINE_TYPE_5M,
            "15m": TDXParams.KLINE_TYPE_15M,
            "30m": TDXParams.KLINE_TYPE_30M,
            "60m": TDXParams.KLINE_TYPE_1H,
        }
        kline_type = td_period_map.get(period, TDXParams.KLINE_TYPE_DAILY)

        data = self._tdx.get_security_bars(kline_type, 1, symbol, 0, count)
        if not data:
            return []

        result = []
        for bar in data:
            result.append({
                "date": bar.get("datetime", ""),
                "open": float(bar.get("open", 0)),
                "high": float(bar.get("high", 0)),
                "low": float(bar.get("low", 0)),
                "close": float(bar.get("close", 0)),
                "volume": float(bar.get("vol", 0)),
            })

        if start_date:
            result = [r for r in result if r["date"] >= start_date.replace("-", "")]
        if end_date:
            result = [r for r in result if r["date"] <= end_date.replace("-", "")]

        return result[-count:] if count and len(result) > count else result

    def _kline_eastmoney(
        self, symbol: str, period: str, count: int,
        start_date: Optional[str], end_date: Optional[str],
    ) -> list[dict]:
        """通过 Eastmoney HTTP 获取期权 K 线"""
        import requests

        em_period_map = {
            "1d": "101", "1w": "102",
            "1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60",
        }
        klt = em_period_map.get(period, "101")

        url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
        params = {
            "secid": f"8.{symbol}",
            "fields1": "f1,f2,f3,f4,f5",
            "fields2": "f51,f52,f53,f54,f55,f56",
            "klt": klt, "fqt": "0",
            "beg": start_date or "20200101",
            "end": end_date or "",
            "lmt": str(count),
        }
        resp = requests.get(url, params=params, timeout=10)
        klines = resp.json().get("data", {}).get("klines", [])
        result = []
        for line in klines:
            parts = line.split(",")
            if len(parts) >= 6:
                result.append({
                    "date": parts[0],
                    "open": float(parts[1]),
                    "close": float(parts[2]),
                    "high": float(parts[3]),
                    "low": float(parts[4]),
                    "volume": float(parts[5]),
                })
        return result

    def close(self):
        if self._tdx and self._tdx_connected:
            try:
                self._tdx.disconnect()
            except Exception as _exc:
                logger.exception("Suppressed error in options_data")
                pass
            self._tdx_connected = False
