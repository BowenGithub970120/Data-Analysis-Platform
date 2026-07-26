"""
期货数据适配
============
优先通过 easy_xt.futures_data 获取，失败时 fallback 到 akshare。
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
    """检查 akshare 是否可用"""
    try:
        import akshare  # noqa: F401
        return True
    except ImportError:
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# 公开接口（优先 easy_xt，fallback akshare）
# ═══════════════════════════════════════════════════════════════════════════════


def get_futures_list(category: str = "futures") -> list[dict[str, Any]]:
    """获取期货合约列表。返回 [{symbol, exchange, underlying, ...}]"""
    try:
        from easy_xt.futures_data import FuturesData
        fd = FuturesData()
        result = fd.get_list(category)
        if result:
            return result
    except Exception as e:
        logger.debug("[futures adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_futures_list(category)


def get_futures_quote(symbols: list[str]) -> dict[str, dict]:
    """批量获取期货实时行情。返回 {symbol: {price, open, ...}}"""
    try:
        from easy_xt.futures_data import FuturesData
        fd = FuturesData()
        result = fd.get_quotes(symbols)
        if result:
            return result
    except Exception as e:
        logger.debug("[futures adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_futures_quote(symbols)


def get_futures_kline(
    symbol: str,
    period: str = "1d",
    count: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """获取期货历史 K 线。返回中文列名列表，兼容 _normalize_price_df()"""
    try:
        from easy_xt.futures_data import FuturesData
        fd = FuturesData()
        result = fd.get_kline(symbol, period, count, start_date, end_date)
        if result:
            return result
    except Exception as e:
        logger.debug("[futures adapter] easy_xt 失败: %s, fallback akshare", e)

    return _ak_futures_kline(symbol, period, count, start_date, end_date)


# ═══════════════════════════════════════════════════════════════════════════════
# akshare fallback 实现
# ═══════════════════════════════════════════════════════════════════════════════

_EXCHANGE_FUNCS: dict[str, tuple[str, bool]] = {
    "SHFE": ("futures_contract_info_shfe", True),
    "DCE": ("futures_contract_info_dce", False),
    "CZCE": ("futures_contract_info_czce", True),
    "CFFEX": ("futures_contract_info_cffex", True),
    "INE": ("futures_contract_info_ine", True),
    "GFEX": ("futures_contract_info_gfex", False),
}


def _ak_futures_list(category: str) -> list[dict[str, Any]]:
    """通过 akshare 获取期货合约列表"""
    if not _akshare_available():
        logger.warning("[futures adapter] akshare 不可用")
        return []

    import akshare as ak

    results: list[dict[str, Any]] = []
    today = datetime.now().strftime("%Y%m%d")

    targets = (
        {category.upper(): _EXCHANGE_FUNCS[category.upper()]}
        if category and category.upper() in _EXCHANGE_FUNCS
        else _EXCHANGE_FUNCS
    )

    with _no_proxy():
        for exchange, (func_name, needs_date) in targets.items():
            try:
                func = getattr(ak, func_name)
                df = func(date=today) if needs_date else func()

                if df is None or df.empty:
                    continue

                for _, row in df.iterrows():
                    code = str(row.iloc[0]).strip()
                    if not code or len(code) < 4:
                        continue

                    item: dict[str, Any] = {
                        "symbol": code,
                        "exchange": exchange,
                        "underlying": _extract_underlying(code),
                    }

                    if "到期日" in df.columns:
                        item["expiry"] = str(row.get("到期日", ""))
                    if "上市日" in df.columns:
                        item["listing_date"] = str(row.get("上市日", ""))

                    results.append(item)
            except Exception as e:
                logger.debug("[futures adapter] akshare %s 失败: %s", exchange, e)

    logger.info("[futures adapter] akshare 返回 %d 条合约", len(results))
    return results


def _ak_futures_quote(symbols: list[str]) -> dict[str, dict]:
    """通过 akshare 获取期货实时行情"""
    if not _akshare_available():
        return {}

    import akshare as ak

    result: dict[str, dict] = {}
    today_str = datetime.now().strftime("%Y%m%d")

    with _no_proxy():
        for symbol in symbols:
            try:
                underlying = _extract_underlying_from_symbol(symbol)
                df = ak.futures_main_sina(
                    symbol=f"{underlying}0",
                    start_date=today_str,
                    end_date=today_str,
                )

                if df is not None and not df.empty:
                    last = df.iloc[-1].to_dict()
                    result[symbol] = {
                        "symbol": symbol,
                        "price": float(last.get("收盘价", 0)),
                        "open": float(last.get("开盘价", 0)),
                        "high": float(last.get("最高价", 0)),
                        "low": float(last.get("最低价", 0)),
                        "volume": float(last.get("成交量", 0)),
                        "open_interest": float(last.get("持仓量", 0)),
                        "settlement": float(last.get("动态结算价", 0)),
                        "date": str(last.get("日期", "")),
                    }
            except Exception as e:
                logger.debug("[futures adapter] akshare quote %s 失败: %s", symbol, e)

    return result


def _ak_futures_kline(
    symbol: str,
    period: str = "1d",
    count: int = 100,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """通过 akshare 获取期货K线。返回中文列名，兼容 _normalize_price_df()"""
    if not _akshare_available():
        return []

    import akshare as ak

    try:
        underlying = _extract_underlying_from_symbol(symbol)
        sd = (start_date or "").replace("-", "") or "20200101"
        ed = (end_date or "").replace("-", "") or datetime.now().strftime("%Y%m%d")

        with _no_proxy():
            df = ak.futures_main_sina(symbol=f"{underlying}0", start_date=sd, end_date=ed)

        if df is None or df.empty:
            logger.debug("[futures adapter] akshare kline %s 无数据", symbol)
            return []

        records = df.to_dict(orient="records")
        if len(records) > count:
            records = records[-count:]

        logger.info("[futures adapter] akshare kline %s: %d 条", symbol, len(records))
        return records

    except Exception as e:
        logger.warning("[futures adapter] akshare kline %s 失败: %s", symbol, e)
        return []


# ═══════════════════════════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════════════════════════


def _extract_underlying(code: str) -> str:
    """从合约代码提取品种前缀: cu2606→cu, rb2610→rb, IF2606→IF"""
    for i, ch in enumerate(code):
        if ch.isdigit():
            return code[:i]
    return code


def _extract_underlying_from_symbol(symbol: str) -> str:
    """从任意格式合约代码提取品种名: cu2606→cu, CU2610→cu, RB0→rb"""
    clean = symbol.split(".")[-1] if "." in symbol else symbol
    clean = clean.upper()
    return _extract_underlying(clean).lower()
