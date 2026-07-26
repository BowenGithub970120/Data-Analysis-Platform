"""
期权数据适配
============
优先通过 easy_xt.options_data 获取，失败时 fallback 到 akshare。
绝不回调 DataAPI（避免循环依赖）。
"""

import logging
import os
from contextlib import contextmanager
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

_PROXY_KEYS = ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]


@contextmanager
def _no_proxy():
    """临时清除代理环境变量（akshare 新浪接口走代理会失败）"""
    saved = {k: os.environ.pop(k, None) for k in _PROXY_KEYS}
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


def _akshare_available() -> bool:
    try:
        import akshare  # noqa: F401
        return True
    except ImportError:
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# 公开接口（优先 easy_xt，fallback akshare）
# ═══════════════════════════════════════════════════════════════════════════════


def get_option_underlying_list() -> list[dict[str, str]]:
    """获取期权标的列表。返回 [{code, name, exchange}]"""
    try:
        from easy_xt.options_data import OptionsData
        od = OptionsData()
        result = od.get_underlying_list()
        if result:
            return result
    except Exception as e:
        logger.debug("[options adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_option_underlying_list()


def get_option_list(
    underlying: str | None = None,
    option_type: str = "ALL",
) -> list[dict[str, Any]]:
    """获取期权合约列表。返回 [{symbol, code, underlying, type, expiry, exchange}]"""
    try:
        from easy_xt.options_data import OptionsData
        od = OptionsData()
        result = od.get_list(underlying, option_type)
        if result:
            return result
    except Exception as e:
        logger.debug("[options adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_option_list(underlying, option_type)


def get_option_quote(symbols: list[str]) -> dict[str, dict]:
    """批量获取期权实时行情。返回 {symbol: {price, ...}}"""
    try:
        from easy_xt.options_data import OptionsData
        od = OptionsData()
        result = od.get_quotes(symbols)
        if result:
            return result
    except Exception as e:
        logger.debug("[options adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_option_quote(symbols)


def get_option_kline(
    symbol: str,
    period: str = "1d",
    count: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """获取期权历史 K 线。返回中文列名列表，兼容 _normalize_price_df()"""
    try:
        from easy_xt.options_data import OptionsData
        od = OptionsData()
        result = od.get_kline(symbol, period, count, start_date, end_date)
        if result:
            return result
    except Exception as e:
        logger.debug("[options adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_option_kline(symbol, period, count, start_date, end_date)


# ═══════════════════════════════════════════════════════════════════════════════
# akshare fallback 实现
# ═══════════════════════════════════════════════════════════════════════════════

_UNDERLYING_MAP: dict[str, tuple[str, str]] = {
    "510050": ("50ETF", "SSE"),
    "510300": ("300ETF", "SSE"),
    "510500": ("500ETF", "SSE"),
    "159915": ("创业板ETF", "SSE"),
    "588000": ("科创50ETF", "SSE"),
    "159919": ("嘉实沪深300ETF期权", "SSE"),
    "159901": ("深100ETF", "SZSE"),
    "沪深300指数": ("沪深300指数", "CFFEX"),
    "中证1000指数": ("中证1000指数", "CFFEX"),
    "上证50指数": ("上证50指数", "CFFEX"),
}

_DEFAULT_UNDERLYINGS = [
    {"code": "510050", "name": "50ETF", "exchange": "SSE"},
    {"code": "510300", "name": "300ETF", "exchange": "SSE"},
    {"code": "510500", "name": "500ETF", "exchange": "SSE"},
    {"code": "159915", "name": "创业板ETF", "exchange": "SSE"},
    {"code": "588000", "name": "科创50ETF", "exchange": "SSE"},
    {"code": "沪深300指数", "name": "沪深300指数", "exchange": "CFFEX"},
    {"code": "中证1000指数", "name": "中证1000指数", "exchange": "CFFEX"},
    {"code": "上证50指数", "name": "上证50指数", "exchange": "CFFEX"},
]


def _ak_option_underlying_list() -> list[dict[str, str]]:
    if not _akshare_available():
        return []
    return [item.copy() for item in _DEFAULT_UNDERLYINGS]


def _ak_option_list(
    underlying: str | None = None,
    option_type: str = "ALL",
) -> list[dict[str, Any]]:
    """通过 akshare 获取期权合约列表"""
    if not _akshare_available():
        return []

    import akshare as ak

    ak_name, exchange = _resolve_underlying(underlying) if underlying else ("50ETF", "SSE")

    if exchange == "CFFEX":
        results = _ak_cffex_option_list(ak, ak_name, option_type)
    else:
        results = _ak_sse_option_list(ak, ak_name, option_type)

    logger.info("[options adapter] akshare 返回 %d 条合约", len(results))
    return results


def _ak_sse_option_list(ak, ak_name: str, option_type: str) -> list[dict[str, Any]]:
    """获取上交所/深交所 ETF 期权合约列表"""
    results: list[dict[str, Any]] = []
    underlying_code = _find_underlying_code(ak_name)

    try:
        with _no_proxy():
            expiry_months = ak.option_sse_list_sina(symbol=ak_name, exchange="null")

        if not isinstance(expiry_months, list):
            return results

        types_to_fetch: list[str] = []
        if option_type in ("ALL", "CALL"):
            types_to_fetch.append("看涨期权")
        if option_type in ("ALL", "PUT"):
            types_to_fetch.append("看跌期权")

        for month in expiry_months:
            for opt_type_cn in types_to_fetch:
                try:
                    with _no_proxy():
                        codes_df = ak.option_sse_codes_sina(
                            symbol=opt_type_cn,
                            trade_date=month,
                            underlying=underlying_code,
                        )
                    if codes_df is None or codes_df.empty:
                        continue

                    mapped_type = "CALL" if "看涨" in opt_type_cn else "PUT"
                    for _, row in codes_df.iterrows():
                        code = str(row.get("期权代码", "")).strip()
                        if code:
                            results.append({
                                "symbol": code,
                                "code": code,
                                "underlying": underlying_code,
                                "underlying_name": ak_name,
                                "type": mapped_type,
                                "expiry": month,
                                "exchange": "SSE",
                            })
                except Exception as e:
                    logger.debug("[options adapter] akshare SSE %s %s 失败: %s", month, opt_type_cn, e)

    except Exception as e:
        logger.warning("[options adapter] akshare SSE list 失败: %s", e)

    return results


def _ak_cffex_option_list(ak, ak_name: str, option_type: str) -> list[dict[str, Any]]:
    """获取中金所指数期权合约列表"""
    results: list[dict[str, Any]] = []

    func_map: dict[str, str] = {
        "沪深300指数": "option_cffex_hs300_list_sina",
        "上证50指数": "option_cffex_sz50_list_sina",
        "中证1000指数": "option_cffex_zz1000_list_sina",
    }

    func_name = func_map.get(ak_name)
    if not func_name:
        return results

    try:
        with _no_proxy():
            contracts = getattr(ak, func_name)()

        if isinstance(contracts, dict):
            for underlying_name, contract_list in contracts.items():
                if not isinstance(contract_list, list):
                    continue
                for code in contract_list:
                    results.append({
                        "symbol": code,
                        "code": code,
                        "underlying": ak_name,
                        "underlying_name": underlying_name,
                        "type": option_type if option_type != "ALL" else "CALL",
                        "exchange": "CFFEX",
                    })
    except Exception as e:
        logger.warning("[options adapter] akshare CFFEX list 失败: %s", e)

    return results


def _ak_option_quote(symbols: list[str]) -> dict[str, dict]:
    """通过 akshare 获取期权实时行情"""
    if not _akshare_available():
        return {}

    import akshare as ak

    result: dict[str, dict] = {}
    price_keys = ["最新价", "当前价", "收盘价", "price"]

    for symbol in symbols:
        try:
            with _no_proxy():
                df = ak.option_sse_spot_price_sina(symbol=symbol)

            if df is not None and not df.empty:
                last = df.iloc[-1].to_dict()
                price = 0.0
                for key in price_keys:
                    if key in last:
                        price = float(last[key])
                        break
                result[symbol] = {
                    "symbol": symbol,
                    "price": price,
                    "date": str(last.get("日期", datetime.now().strftime("%Y-%m-%d"))),
                }
        except Exception as e:
            logger.debug("[options adapter] akshare quote %s 失败: %s", symbol, e)

    return result


def _ak_option_kline(
    symbol: str,
    period: str = "1d",
    count: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """通过 akshare 获取期权K线。返回中文列名，兼容 _normalize_price_df()"""
    if not _akshare_available():
        return []

    import akshare as ak

    try:
        with _no_proxy():
            df = ak.option_sse_daily_sina(symbol=symbol)

        if df is None or df.empty:
            logger.debug("[options adapter] akshare option kline %s 无数据", symbol)
            return []

        # 日期过滤
        if "日期" in df.columns:
            if end_date:
                df = df[df["日期"] <= end_date.replace("-", "")]
            if start_date:
                df = df[df["日期"] >= start_date.replace("-", "")]

        records = df.to_dict(orient="records")
        if len(records) > count:
            records = records[-count:]

        logger.info("[options adapter] akshare option kline %s: %d 条", symbol, len(records))
        return records

    except Exception as e:
        logger.warning("[options adapter] akshare option kline %s 失败: %s", symbol, e)
        return []


# ═══════════════════════════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════════════════════════


def _resolve_underlying(underlying: str) -> tuple[str, str]:
    """解析标的代码到 (akshare_name, exchange)"""
    clean = underlying.split(".")[0] if "." in underlying else underlying

    if clean in _UNDERLYING_MAP:
        return _UNDERLYING_MAP[clean]

    for code, (name, exchange) in _UNDERLYING_MAP.items():
        if clean in code or code in clean:
            return name, exchange

    for key in ("沪深300", "中证1000", "上证50"):
        if key in clean:
            return _UNDERLYING_MAP.get(clean, (clean, "CFFEX"))

    return clean, "SSE"


def _find_underlying_code(ak_name: str) -> str:
    """从 akshare 名称反向查找标的代码"""
    for code, (name, _) in _UNDERLYING_MAP.items():
        if name == ak_name:
            return code
    return ak_name
