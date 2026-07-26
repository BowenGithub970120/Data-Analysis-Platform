"""
期货数据模块
============
基于 TDX / Eastmoney 数据源的期货合约列表、实时行情、K线数据。

与 DataAPI 解耦，可独立导入使用。

数据源优先级：TDX → Eastmoney

使用示例：
    from easy_xt.futures_data import FuturesData

    fd = FuturesData()
    contracts = fd.get_list("SHFE")
    quotes = fd.get_quotes(["CU2506.SHFE"])
    kline = fd.get_kline("CU2506.SHFE", period="1d", count=100)
"""

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

# 需要临时清除的代理环境变量（东方财富接口走代理会失败）
_PROXY_KEYS = ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]

# ── 交易所代码映射 ──────────────────────────────────────────────
_EXCHANGE_MAP: dict[str, list[str]] = {
    "SHFE": ["上海期货交易所", "上期所期货"],
    "DCE": ["大连商品交易所", "大商所期货"],
    "CZCE": ["郑州商品交易所", "郑商所期货"],
    "CFFEX": ["中国金融期货交易所", "中金所期货"],
    "GFEX": ["广州期货交易所", "广期所期货"],
}

_EXCHANGE_MARKET_MAP: dict[str, int] = {
    "SHFE": 0,
    "DCE": 0,
    "CZCE": 1,  # 郑商所使用中金所市场代码 pytdx
    "CFFEX": 2,
    "GFEX": 0,
}

_PERIOD_MAP: dict[str, str] = {
    "1d": "1d", "1w": "1w", "1m": "1m", "5m": "5m",
    "15m": "15m", "30m": "30m", "60m": "1h", "1h": "1h",
}


class FuturesData:
    """期货数据接口（TDX / Eastmoney 数据源）"""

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
                logger.info("[FuturesData] TDX 连接成功")
            else:
                logger.warning("[FuturesData] TDX 连接失败，将尝试 Eastmoney")
        except ImportError:
            logger.warning("[FuturesData] pytdx 未安装")
        except Exception as e:
            logger.warning("[FuturesData] TDX 初始化失败: %s", e)

    def _ensure_tdx(self) -> bool:
        if self._tdx_connected and self._tdx:
            return True
        self._init_tdx()
        return self._tdx_connected

    # ── 合约列表 ─────────────────────────────────────────────────
    def get_list(self, category: str = "futures") -> list[dict]:
        """
        获取期货合约列表。

        Args:
            category: 交易所，如 "futures"(全部) / "SHFE" / "DCE" / "CZCE" / "CFFEX" / "GFEX"

        Returns:
            [{"symbol": str, "name": str, "exchange": str}, ...]
        """
        # 优先 TDX
        if self._ensure_tdx():
            try:
                return self._list_tdx(category)
            except Exception as e:
                logger.warning("[FuturesData] TDX 获取列表失败: %s", e)

        # 备用 Eastmoney
        try:
            return self._list_eastmoney(category)
        except Exception as e:
            logger.error("[FuturesData] Eastmoney 获取列表失败: %s", e)
            return []

    def _list_tdx(self, category: str) -> list[dict]:
        """通过 TDX 获取期货合约列表"""
        exchanges = list(_EXCHANGE_MAP.keys()) if category == "futures" else [category]
        result = []
        for exc in exchanges:
            market = _EXCHANGE_MARKET_MAP.get(exc, 0)
            if not self._tdx:
                continue
            count = self._tdx.get_instrument_count(market)
            if count <= 0:
                continue
            batch_size = 1000
            for start in range(0, count, batch_size):
                instruments = self._tdx.get_instrument_info(start, min(batch_size, count - start), market)
                if not instruments:
                    continue
                for inst in instruments:
                    code = inst.get("code", "")
                    name = inst.get("name", code)
                    # 过滤掉非期货合约
                    if not code or len(code) < 4:
                        continue
                    result.append({
                        "symbol": f"{code}.{exc}",
                        "name": name,
                        "exchange": exc,
                    })
        return result

    def _list_eastmoney(self, category: str) -> list[dict]:
        """通过 Eastmoney HTTP 接口获取期货合约列表"""
        import requests

        # 清除代理环境变量，避免东方财富接口走代理失败
        saved_proxies = {k: os.environ.pop(k, None) for k in _PROXY_KEYS}
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "500",
                "po": "1", "np": "1",
                "fltt": "2", "invt": "2",
                "fid": "f3", "fs": f"m:{self._eastmoney_market(category)}",
                "fields": "f12,f14",
            }
            resp = requests.get(url, params=params, timeout=10)
            data = resp.json()
            items = data.get("data", {}).get("diff", [])
            exc_name = {"futures": "未知"}.get(category, category)
            return [
                {"symbol": i["f12"], "name": i["f14"], "exchange": exc_name}
                for i in items if i.get("f12")
            ]
        finally:
            for k, v in saved_proxies.items():
                if v is not None:
                    os.environ[k] = v

    @staticmethod
    def _eastmoney_market(category: str) -> str:
        """Eastmoney 市场代码"""
        mapping = {
            "futures": "0", "SHFE": "113", "DCE": "114",
            "CZCE": "115", "CFFEX": "8", "GFEX": "142",
        }
        return mapping.get(category, "0")

    # ── 实时行情 ─────────────────────────────────────────────────
    def get_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """
        批量获取期货实时行情。

        Args:
            symbols: 期货代码列表，如 ["CU2506.SHFE", "rb2510.SHFE"]

        Returns:
            {symbol: {price, open, high, low, close, volume, amount, ...}, ...}
        """
        if self._ensure_tdx():
            try:
                return self._quotes_tdx(symbols)
            except Exception as e:
                logger.warning("[FuturesData] TDX 获取行情失败: %s", e)

        try:
            return self._quotes_eastmoney(symbols)
        except Exception as e:
            logger.error("[FuturesData] Eastmoney 获取行情失败: %s", e)
            return {}

    def _quotes_tdx(self, symbols: list[str]) -> dict[str, dict]:
        """通过 TDX 获取期货行情"""

        result = {}
        if not self._tdx:
            return result

        for sym in symbols:
            try:
                code, _, exchange = sym.rpartition(".")
                market = _EXCHANGE_MARKET_MAP.get(exchange, 0)
                quote = self._tdx.get_security_quotes([(market, code)])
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
                logger.debug("[FuturesData] TDX 单合约行情失败 [%s]: %s", sym, e)
        return result

    def _quotes_eastmoney(self, symbols: list[str]) -> dict[str, dict]:
        """通过 Eastmoney HTTP 获取期货行情"""
        import requests

        # 清除代理环境变量，避免东方财富接口走代理失败
        saved_proxies = {k: os.environ.pop(k, None) for k in _PROXY_KEYS}
        try:
            # 构建查询参数
            secids = ",".join(symbols)
            url = "https://push2.eastmoney.com/api/qt/ulist.np/get"
            params = {
                "fltt": "2", "fields": "f1,f2,f3,f4,f5,f6,f7,f8,f10,f11,f12,f13,f14,f15,f16,f17,f18",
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
        finally:
            for k, v in saved_proxies.items():
                if v is not None:
                    os.environ[k] = v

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
        获取期货历史 K 线。

        Args:
            symbol: 期货代码，如 "CU2506.SHFE"
            period: 周期 "1d" / "1w" / "1m" / "5m" / "15m" / "30m" / "60m"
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
                logger.warning("[FuturesData] TDX 获取K线失败: %s", e)

        try:
            return self._kline_eastmoney(symbol, period, count, start_date, end_date)
        except Exception as e:
            logger.error("[FuturesData] Eastmoney 获取K线失败: %s", e)
            return []

    def _kline_tdx(
        self, symbol: str, period: str, count: int,
        start_date: Optional[str], end_date: Optional[str],
    ) -> list[dict]:
        """通过 TDX 获取期货 K 线"""
        from pytdx.params import TDXParams

        if not self._tdx:
            return []

        code, _, exchange = symbol.rpartition(".")
        market = _EXCHANGE_MARKET_MAP.get(exchange, 0)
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

        # TDX kline 接口
        data = self._tdx.get_security_bars(kline_type, market, code, 0, count)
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

        # 按日期过滤
        if start_date:
            result = [r for r in result if r["date"] >= start_date.replace("-", "")]
        if end_date:
            result = [r for r in result if r["date"] <= end_date.replace("-", "")]

        return result[-count:] if count and len(result) > count else result

    def _kline_eastmoney(
        self, symbol: str, period: str, count: int,
        start_date: Optional[str], end_date: Optional[str],
    ) -> list[dict]:
        """通过 Eastmoney HTTP 获取期货 K 线"""
        import requests

        em_period_map = {
            "1d": "101", "1w": "102",
            "1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60",
        }
        klt = em_period_map.get(period, "101")

        # 清除代理环境变量，避免东方财富接口走代理失败
        saved_proxies = {k: os.environ.pop(k, None) for k in _PROXY_KEYS}
        try:
            url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
            params = {
                "secid": symbol,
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
        finally:
            for k, v in saved_proxies.items():
                if v is not None:
                    os.environ[k] = v

    def close(self):
        if self._tdx and self._tdx_connected:
            try:
                self._tdx.disconnect()
            except Exception as _exc:
                logger.exception("Suppressed error in futures_data")
                pass
            self._tdx_connected = False
