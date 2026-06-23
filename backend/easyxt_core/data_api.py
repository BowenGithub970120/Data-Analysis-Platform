"""
EasyXT 数据 API 封装
====================
提供行情数据、历史 K 线、财务数据等统一接口。

数据源降级链（DataSourceChain 统一管理）：
  1. easy_xt   — 外部 easy_xt 库（内部走 xtquant SDK）
  2. xtquant   — QMT 本地/远程客户端（直接 import）
  3. xqshare   — QMT 远程订阅服务（Mac/Linux 用户远程连接）
  4. akshare   — 免费备选，东方财富数据
  5. tushare   — 需要 Token 的备选

降级机制：
  - 每种数据类型（kline / realtime / stock_list）维护独立的 fallback chain
  - prefer_source 决定链的起点，从该源开始依次尝试
  - 任何源失败自动降级到下一个，直到全部失败或成功返回
  - 在未安装任何数据源依赖时，所有接口返回空数据并记录警告日志，
    确保现有项目在未配置 EasyXT 时完全不受影响。
"""

import importlib
import logging
import os
from datetime import datetime
from typing import Any, Callable

import pandas as pd

from backend.easyxt_core.exceptions import EasyXTConnectionError, EasyXTDataError
from backend.easyxt_core.utils import clean_market_data, format_symbol, parse_period, safe_float

logger = logging.getLogger(__name__)

_xtdata = None
_XTQUANT_AVAILABLE = False


def _is_proxy_error(exc: Exception) -> bool:
    message = str(exc or "")
    lowered = message.lower()
    return any(
        keyword in lowered
        for keyword in [
            "proxyerror",
            "cannot connect to proxy",
            "remote end closed connection without response",
            "proxy",
        ]
    )


def _proxy_env_summary() -> str:
    flags = []
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ):
        value = os.environ.get(key)
        if value is None:
            continue
        flags.append(f"{key}=set")
    return ", ".join(flags) if flags else "no-proxy-env"


def _format_external_data_error(source: str, action: str, exc: Exception) -> str:
    detail = str(exc) if str(exc) and str(exc) != "None" else repr(exc)
    if _is_proxy_error(exc):
        return f"{source} {action}失败: 检测到代理连接异常（{_proxy_env_summary()}）: {detail}"
    return f"{source} {action}失败: {detail}"


def _ensure_xtquant_loaded() -> bool:
    global _xtdata, _XTQUANT_AVAILABLE
    if _xtdata is not None:
        return _XTQUANT_AVAILABLE
    try:
        _xtdata = importlib.import_module("xtquant.xtdata")
        _XTQUANT_AVAILABLE = True
        logger.info("[EasyXT] xtquant 已加载，QMT 数据接口可用")
    except ImportError:
        _xtdata = None
        _XTQUANT_AVAILABLE = False
        logger.info("[EasyXT] xtquant 未安装，QMT 数据接口不可用，将使用备用数据源")
    return _XTQUANT_AVAILABLE


# ── akshare / tushare 可用性检测（公共模块）─────────────────────────────────────
from backend.easyxt_core._compat import (
    _AKSHARE_AVAILABLE,
    _TUSHARE_AVAILABLE,
    _TUSHARE_PRO,
)
from backend.easyxt_core._compat import (
    AK as _ak,
)

# ── xqshare 动态导入（QMT 远程订阅服务，Mac/Linux 可用）─────────────────────────
# xqshare 是一个远程 QMT 数据订阅服务，需要服务端配置
# 配置方式：设置环境变量 XQSHARE_HOST 和 XQSHARE_TOKEN
_XQSHARE_HOST = os.environ.get("XQSHARE_HOST", "")
_XQSHARE_TOKEN = os.environ.get("XQSHARE_TOKEN", "")
_XQSHARE_AVAILABLE = bool(_XQSHARE_HOST and _XQSHARE_TOKEN)
_xqshare_client = None

if _XQSHARE_AVAILABLE:
    try:
        import requests as _requests

        _requests_session = _requests.Session()
        _requests_session.headers.update({"Authorization": f"Bearer {_XQSHARE_TOKEN}"})
        logger.info("[EasyXT] xqshare 远程服务已配置: %s", _XQSHARE_HOST)
    except ImportError:
        _requests = None
        _XQSHARE_AVAILABLE = False
        logger.info("[EasyXT] requests 未安装，xqshare 不可用")

# ── easy_xt 适配层可用性检测 ──────────────────────────────────────────────────
_EASY_XT_AVAILABLE = False
try:
    from backend.easyxt_core.easy_xt_adapter import is_available as _easy_xt_is_available

    _EASY_XT_AVAILABLE = _easy_xt_is_available()
except ImportError:
    _easy_xt_is_available = lambda: False


# ═══════════════════════════════════════════════════════════════════════════════
# 数据源注册表 + 降级链
# ═══════════════════════════════════════════════════════════════════════════════

# 所有可用数据源，按默认优先级排列
_DEFAULT_CHAIN = ["easy_xt", "xtquant", "xqshare", "akshare", "tushare"]

# 各数据源可用性检查函数
_SOURCE_AVAILABLE: dict[str, Callable[[], bool]] = {
    "easy_xt": lambda: _EASY_XT_AVAILABLE,
    "xtquant": lambda: _ensure_xtquant_loaded(),
    "xqshare": lambda: _XQSHARE_AVAILABLE,
    "akshare": lambda: _AKSHARE_AVAILABLE,
    "tushare": lambda: _TUSHARE_AVAILABLE,
}


def _build_chain(prefer_source: str | None = None) -> list[str]:
    """
    构建数据源降级链。

    1. 如果 prefer_source 指定且可用 → 从该源开始
    2. 否则按 _DEFAULT_CHAIN 默认顺序
    3. 跳过不可用的源

    Returns:
        可用数据源名称列表，优先级从高到低
    """
    if prefer_source and prefer_source in _SOURCE_AVAILABLE:
        # prefer_source 作为起点，后面跟上默认链中排在其后的源
        chain = [prefer_source]
        for src in _DEFAULT_CHAIN:
            if src != prefer_source:
                chain.append(src)
    else:
        chain = list(_DEFAULT_CHAIN)

    # 过滤不可用的源
    available = [src for src in chain if _SOURCE_AVAILABLE.get(src, lambda: False)()]
    return available


class DataAPI:
    """
    EasyXT 统一数据接口。

    所有数据方法通过统一的降级链执行：prefer_source → 依次降级 → 首个成功返回。
    easy_xt 作为普通数据源参与降级链，不再偷偷插队。

    Examples:
        api = DataAPI()

        # 获取实时行情
        quote = api.get_realtime_quote("000001.SZ")

        # 获取历史 K 线
        bars = api.get_kline("000001.SZ", period="1d", count=100)

        # 获取股票列表
        stocks = api.get_stock_list("SH")
    """

    def __init__(self, prefer_source: str | None = None):
        """
        Args:
            prefer_source: 指定优先数据源，可选 "easy_xt" | "xtquant" | "xqshare" | "akshare" | "tushare"
                           默认按优先级自动选择
        """
        self.prefer_source = prefer_source
        self._chain = _build_chain(prefer_source)
        self._source = self._chain[0] if self._chain else "none"
        logger.debug("[EasyXT DataAPI] 使用数据源: %s (chain=%s)", self._source, self._chain)

    @property
    def source(self) -> str:
        """当前使用的主数据源名称"""
        return self._source

    # ── 通用降级执行器 ──────────────────────────────────────────────────────────

    def _execute_chain(
        self,
        method_name: str,
        source_handlers: dict[str, Callable],
        *,
        empty_fallback: Any = None,
        error_msg: str = "获取数据失败",
        raise_on_exhaust: bool = False,
    ) -> Any:
        """
        沿降级链依次尝试各数据源，首个成功即返回。

        Args:
            method_name:   当前方法名（日志用）
            source_handlers: {数据源名: callable} 映射
            empty_fallback: 全部失败时的返回值（默认 None → 空 list/dict）
            error_msg:     日志中的错误描述
            raise_on_exhaust: 全部失败时是否抛异常

        Returns:
            第一个成功的数据源返回值；全部失败返回 empty_fallback
        """
        last_error: Exception | None = None
        tried_sources: list[str] = []

        for src in self._chain:
            handler = source_handlers.get(src)
            if handler is None:
                continue  # 该数据源不支持此方法
            tried_sources.append(src)
            try:
                result = handler()
                # 检查空结果：None / 空列表 / 空字典视为该源失败，继续降级
                if result is None:
                    logger.debug("[DataAPI.%s] %s 返回 None，继续降级", method_name, src)
                    continue
                if isinstance(result, (list, dict)) and not result:
                    logger.debug("[DataAPI.%s] %s 返回空数据，继续降级", method_name, src)
                    continue
                return result
            except Exception as e:
                last_error = e
                logger.debug("[DataAPI.%s] %s 失败: %s，继续降级", method_name, src, e)
                continue

        # 全部失败
        if tried_sources:
            logger.warning(
                "[DataAPI.%s] 所有数据源均失败 %s: %s", method_name, tried_sources, last_error
            )
        else:
            logger.warning("[DataAPI.%s] 无可用数据源 (chain=%s)", method_name, self._chain)

        if raise_on_exhaust and last_error:
            raise EasyXTDataError(f"{error_msg}: {last_error}") from last_error

        return empty_fallback if empty_fallback is not None else ([] if raise_on_exhaust else [])

    # ── 实时行情 ────────────────────────────────────────────────────────────────

    def get_realtime_quote(self, symbol: str) -> dict[str, Any]:
        """
        获取单个标的的实时行情。

        Args:
            symbol: 股票代码，支持 "000001" 或 "000001.SZ" 格式

        Returns:
            dict，包含 price, open, high, low, close, volume, amount, pct_change 等字段
            失败时返回空 dict {}
        """
        fmt_symbol = format_symbol(symbol)
        return self._execute_chain(
            "get_realtime_quote",
            {
                "easy_xt": lambda: self._easy_xt_realtime(fmt_symbol),
                "xtquant": lambda: self._xtquant_realtime(fmt_symbol),
                "xqshare": lambda: self._xqshare_realtime(fmt_symbol),
                "akshare": lambda: self._akshare_realtime(fmt_symbol),
            },
            empty_fallback={},
            error_msg=f"获取实时行情失败 [{symbol}]",
        )

    def get_realtime_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """
        批量获取实时行情。

        Args:
            symbols: 股票代码列表

        Returns:
            dict，key 为代码，value 为行情 dict
        """
        # easy_xt 支持批量，其他源逐个调用 get_realtime_quote
        fmt_symbols = [format_symbol(s) for s in symbols]

        # 先尝试 easy_xt 批量
        if "easy_xt" in self._chain:
            try:
                from backend.easyxt_core.easy_xt_adapter import get_adapter

                result = get_adapter().get_realtime_quotes(fmt_symbols)
                if result:
                    return result
            except Exception as e:
                logger.debug("[DataAPI] easy_xt batch quotes 失败: %s，逐个降级", e)

        # 逐个获取
        result = {}
        for sym in fmt_symbols:
            try:
                result[sym] = self.get_realtime_quote(sym)
            except EasyXTDataError:
                result[sym] = {}
        return result

    # ── 历史 K 线 ────────────────────────────────────────────────────────────────

    def get_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        获取历史 K 线数据。

        Args:
            symbol:     股票代码
            period:     周期，如 "1d", "60m", "1w"
            count:      返回条数（当不指定 start_date/end_date 时有效）
            start_date: 开始日期，格式 "YYYYMMDD" 或 "YYYY-MM-DD"
            end_date:   结束日期

        Returns:
            list of dict，每个 dict 包含 date, open, high, low, close, volume
        """
        fmt_symbol = format_symbol(symbol)
        parsed_period = parse_period(period)

        return self._execute_chain(
            "get_kline",
            {
                "easy_xt": lambda: self._easy_xt_kline(fmt_symbol, parsed_period, count, start_date, end_date),
                "xtquant": lambda: self._xtquant_kline(fmt_symbol, parsed_period, count, start_date, end_date),
                "xqshare": lambda: self._xqshare_kline(fmt_symbol, parsed_period, count, start_date, end_date),
                "akshare": lambda: self._akshare_kline(fmt_symbol, parsed_period, count, start_date, end_date),
                "tushare": lambda: self._tushare_kline(fmt_symbol, parsed_period, count, start_date, end_date),
            },
            empty_fallback=[],
            error_msg=f"获取 K 线失败 [{symbol}]",
            raise_on_exhaust=True,
        )

    # ── 股票列表 ────────────────────────────────────────────────────────────────

    def get_stock_list(self, market: str = "SH") -> list[str]:
        """
        获取指定市场的股票代码列表。

        Args:
            market: "SH" | "SZ" | "BJ" | "all"

        Returns:
            list of str，股票代码列表
        """
        mkt = (market or "SH").upper()
        return self._execute_chain(
            "get_stock_list",
            {
                "easy_xt": lambda: self._easy_xt_stock_list(mkt),
                "xtquant": lambda: self._xtquant_stock_list(mkt),
                "akshare": lambda: self._akshare_stock_list(mkt),
                "tushare": lambda: self._tushare_stock_list(mkt),
            },
            empty_fallback=[],
            error_msg=f"获取股票列表失败 [{market}]",
        )

    # ═══════════════════════════════════════════════════════════════════════════
    # easy_xt 适配层实现（从"独立第1级"降格为普通数据源）
    # ═══════════════════════════════════════════════════════════════════════════

    def _easy_xt_kline(self, symbol, period, count, start_date, end_date) -> list[dict]:
        """通过 easy_xt_adapter 获取 K 线"""
        if not _EASY_XT_AVAILABLE:
            raise EasyXTConnectionError("easy_xt 不可用")
        from backend.easyxt_core.easy_xt_adapter import get_adapter

        return get_adapter().get_kline(symbol, period, count, start_date, end_date)

    def _easy_xt_realtime(self, symbol) -> dict:
        """通过 easy_xt_adapter 获取实时行情"""
        if not _EASY_XT_AVAILABLE:
            raise EasyXTConnectionError("easy_xt 不可用")
        from backend.easyxt_core.easy_xt_adapter import get_adapter

        return get_adapter().get_realtime_quote(symbol)

    def _easy_xt_stock_list(self, market) -> list[str]:
        """通过 easy_xt_adapter 获取股票列表"""
        if not _EASY_XT_AVAILABLE:
            raise EasyXTConnectionError("easy_xt 不可用")
        from backend.easyxt_core.easy_xt_adapter import get_adapter

        return get_adapter().get_stock_list(market)

    # ── xtquant 实现 ─────────────────────────────────────────────────────────────

    def _xtquant_realtime(self, symbol: str) -> dict:
        if not _XTQUANT_AVAILABLE:
            raise EasyXTConnectionError("xtquant 不可用")
        try:
            full_list = _xtdata.get_full_tick([symbol])
        except Exception as e:
            raise EasyXTDataError(f"xtquant 获取实时行情失败: {e}") from e
        if not full_list or symbol not in full_list:
            raise EasyXTDataError("xtquant 未返回该标的实时行情")
        raw = full_list[symbol]
        return clean_market_data(
            {
                "price": raw.get("lastPrice", 0),
                "open": raw.get("open", 0),
                "high": raw.get("high", 0),
                "low": raw.get("low", 0),
                "close": raw.get("lastClose", 0),
                "volume": raw.get("volume", 0),
                "amount": raw.get("amount", 0),
                "pct_change": raw.get("pctChg", 0),
            }
        )

    def _xtquant_kline(self, symbol, period, count, start_date, end_date) -> list[dict]:
        if not _XTQUANT_AVAILABLE:
            raise EasyXTConnectionError("xtquant 不可用")
        _period_map = {
            "1d": "1d",
            "1w": "1w",
            "1m": "1m",
            "5m": "5m",
            "15m": "15m",
            "30m": "30m",
            "60m": "1h",
            "1h": "1h",
        }
        xt_period = _period_map.get(period, "1d")
        _start = start_date.replace("-", "") if start_date else ""
        _end = end_date.replace("-", "") if end_date else ""
        fields = ["time", "open", "high", "low", "close", "volume", "amount"]
        try:
            raw = _xtdata.get_market_data(
                field_list=fields,
                stock_list=[symbol],
                period=xt_period,
                start_time=_start,
                end_time=_end,
                count=count if not _start else -1,
            )
        except Exception as e:
            raise EasyXTDataError(f"xtquant 获取K线失败: {e}") from e

        result = self._parse_xtquant_kline(raw, symbol, count)
        if result:
            return result

        local_raw = _xtdata.get_local_data(
            field_list=fields,
            stock_list=[symbol],
            period=xt_period,
            start_time=_start,
            end_time=_end,
            count=count if not _start else -1,
        )
        return self._parse_xtquant_kline(local_raw, symbol, count)

    def _parse_xtquant_kline(self, raw: Any, symbol: str, count: int) -> list[dict[str, Any]]:
        if not raw:
            return []

        if symbol in raw:
            df = raw.get(symbol)
            if df is None or getattr(df, "empty", True):
                return []
            result = []
            for _, row in df.tail(count).iterrows():
                result.append(
                    {
                        "date": str(row.get("time", "")),
                        "open": safe_float(row.get("open")),
                        "high": safe_float(row.get("high")),
                        "low": safe_float(row.get("low")),
                        "close": safe_float(row.get("close")),
                        "volume": safe_float(row.get("volume")),
                        "amount": safe_float(row.get("amount")),
                    }
                )
            return result

        if symbol in raw.get("close", {}):
            closes = raw["close"][symbol]
            times = raw["time"][symbol]
            opens = raw.get("open", {}).get(symbol, [0] * len(closes))
            highs = raw.get("high", {}).get(symbol, [0] * len(closes))
            lows = raw.get("low", {}).get(symbol, [0] * len(closes))
            vols = raw.get("volume", {}).get(symbol, [0] * len(closes))
            amts = raw.get("amount", {}).get(symbol, [0] * len(closes))
            result = []
            for i, t in enumerate(times):
                result.append(
                    {
                        "date": str(t),
                        "open": safe_float(opens[i]),
                        "high": safe_float(highs[i]),
                        "low": safe_float(lows[i]),
                        "close": safe_float(closes[i]),
                        "volume": safe_float(vols[i]),
                        "amount": safe_float(amts[i]),
                    }
                )
            return result[-count:]

        return []

    def _xtquant_stock_list(self, market: str) -> list[str]:
        if not _XTQUANT_AVAILABLE:
            raise EasyXTConnectionError("xtquant 不可用")

        mkt = (market or "SH").upper()
        sector_map = {
            "SH": ["沪深A股", "上证A股", "沪A"],
            "SZ": ["沪深A股", "深证A股", "深A"],
            "BJ": ["北证A股", "北京A股", "沪深京A股"],
            "ALL": ["沪深京A股", "沪深A股", "A股", "沪深"],
        }

        raw_codes: list[str] = []
        for sector in sector_map.get(mkt, sector_map["SH"]):
            try:
                codes = _xtdata.get_stock_list_in_sector(sector) or []
            except Exception as _exc:
                logger.exception("Suppressed error in data_api")
                codes = []
            if codes:
                raw_codes.extend(codes)
                if mkt != "ALL":
                    break

        normalized = []
        for code in raw_codes:
            try:
                normalized.append(format_symbol(code))
            except Exception as _exc:
                logger.exception("Suppressed error in data_api")
                continue

        normalized = list(dict.fromkeys(normalized))
        if mkt == "SH":
            normalized = [code for code in normalized if code.endswith(".SH")]
        elif mkt == "SZ":
            normalized = [code for code in normalized if code.endswith(".SZ")]
        elif mkt == "BJ":
            normalized = [code for code in normalized if code.endswith(".BJ")]
        return normalized

    # ── xqshare 实现（QMT 远程订阅服务）────────────────────────────────────────

    def _xqshare_realtime(self, symbol: str) -> dict:
        """通过 xqshare 远程服务获取实时行情"""
        if not _XQSHARE_AVAILABLE:
            raise EasyXTConnectionError("xqshare 远程服务未配置")
        try:
            url = f"{_XQSHARE_HOST}/api/quote"
            params = {"symbol": symbol}
            resp = _requests_session.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return clean_market_data(
                {
                    "price": data.get("lastPrice", 0),
                    "open": data.get("open", 0),
                    "high": data.get("high", 0),
                    "low": data.get("low", 0),
                    "close": data.get("lastClose", 0),
                    "volume": data.get("volume", 0),
                    "amount": data.get("amount", 0),
                    "pct_change": data.get("pctChg", 0),
                }
            )
        except Exception as e:
            raise EasyXTDataError(f"xqshare 实时行情失败 [{symbol}]: {e}") from e

    def _xqshare_kline(self, symbol, period, count, start_date, end_date) -> list[dict]:
        """通过 xqshare 远程服务获取 K 线数据"""
        if not _XQSHARE_AVAILABLE:
            raise EasyXTConnectionError("xqshare 远程服务未配置")
        try:
            url = f"{_XQSHARE_HOST}/api/kline"
            params = {
                "symbol": symbol,
                "period": period,
                "count": count,
                "start_date": start_date or "",
                "end_date": end_date or "",
            }
            resp = _requests_session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            result = []
            for item in data.get("data", []):
                result.append(
                    {
                        "date": item.get("date", ""),
                        "open": safe_float(item.get("open")),
                        "high": safe_float(item.get("high")),
                        "low": safe_float(item.get("low")),
                        "close": safe_float(item.get("close")),
                        "volume": safe_float(item.get("volume")),
                        "amount": safe_float(item.get("amount")),
                    }
                )
            return result
        except Exception as e:
            raise EasyXTDataError(f"xqshare K线失败 [{symbol}]: {e}") from e

    # ── akshare 实现 ─────────────────────────────────────────────────────────────

    def _akshare_realtime(self, symbol: str) -> dict:
        if not _AKSHARE_AVAILABLE:
            raise EasyXTConnectionError("akshare 不可用")
        code = symbol.split(".")[0]
        try:
            df = _ak.stock_zh_a_spot_em()
            if df is None or df.empty:
                raise EasyXTDataError("akshare 返回空数据")
            row = df[df["代码"].astype(str) == code]
            if row.empty:
                raise EasyXTDataError(f"akshare 未找到代码 {code}")
            r = row.iloc[0]
            return {
                "price": safe_float(r.get("最新价")),
                "open": safe_float(r.get("今开")),
                "high": safe_float(r.get("最高")),
                "low": safe_float(r.get("最低")),
                "close": safe_float(r.get("最新价")),
                "volume": safe_float(r.get("成交量")),
                "amount": safe_float(r.get("成交额")),
                "pct_change": safe_float(r.get("涨跌幅")),
            }
        except EasyXTDataError:
            raise
        except Exception as e:
            raise EasyXTDataError(_format_external_data_error("akshare", "获取实时行情", e)) from e

    def _akshare_kline(self, symbol, period, count, start_date, end_date) -> list[dict]:
        if not _AKSHARE_AVAILABLE:
            raise EasyXTConnectionError("akshare 不可用")
        code = symbol.split(".")[0]
        _period_map = {"1d": "daily", "1w": "weekly", "1m": "1"}
        ak_period = _period_map.get(period, "daily")
        _start = start_date.replace("-", "") if start_date else "19700101"
        _end = end_date.replace("-", "") if end_date else datetime.now().strftime("%Y%m%d")
        try:
            if ak_period == "daily":
                df = _ak.stock_zh_a_hist(symbol=code, period="daily", start_date=_start, end_date=_end, adjust="qfq")
            else:
                df = _ak.stock_zh_a_hist(symbol=code, period=ak_period, start_date=_start, end_date=_end, adjust="qfq")
            if df is None or df.empty:
                return []
            result = []
            for _, row in df.tail(count).iterrows():
                result.append(
                    {
                        "date": str(row.get("日期", "")),
                        "open": safe_float(row.get("开盘")),
                        "high": safe_float(row.get("最高")),
                        "low": safe_float(row.get("最低")),
                        "close": safe_float(row.get("收盘")),
                        "volume": safe_float(row.get("成交量")),
                        "amount": safe_float(row.get("成交额")),
                        "pct_change": safe_float(row.get("涨跌幅")),
                    }
                )
            return result
        except Exception as e:
            raise EasyXTDataError(_format_external_data_error("akshare", "获取K线", e)) from e

    def _akshare_stock_list(self, market: str) -> list[str]:
        if not _AKSHARE_AVAILABLE:
            raise EasyXTConnectionError("akshare 不可用")
        market = (market or "SH").upper()
        try:
            df = _ak.stock_info_a_code_name()
            codes = df["code"].astype(str).tolist() if df is not None else []
            if market == "SH":
                return [f"{c}.SH" for c in codes if c.startswith(("5", "6", "9"))]
            if market == "SZ":
                return [f"{c}.SZ" for c in codes if c.startswith(("0", "2", "3"))]
            if market == "BJ":
                return [f"{c}.BJ" for c in codes if c.startswith(("4", "8"))]
            return [format_symbol(c) for c in codes]
        except Exception as e:
            if _is_proxy_error(e):
                logger.warning(
                    "[EasyXT] akshare stock_info_a_code_name failed due to proxy/network issue (%s): %s",
                    _proxy_env_summary(),
                    e,
                )
            else:
                logger.warning("[EasyXT] akshare stock_info_a_code_name failed: %s", e)

        # 某些网络 / 代理环境下 akshare 北交所接口会访问 bse.cn 并失败。
        # 此处退化为纯代码规则生成，至少保证前端标的选择与链路可用。
        fallback_codes = [
            "000001.SZ",
            "000002.SZ",
            "000333.SZ",
            "000651.SZ",
            "002415.SZ",
            "300059.SZ",
            "300750.SZ",
            "600000.SH",
            "600036.SH",
            "600519.SH",
            "600887.SH",
            "601318.SH",
            "601398.SH",
            "601857.SH",
            "688041.SH",
            "430047.BJ",
            "830799.BJ",
            "835185.BJ",
        ]
        if market == "SH":
            return [code for code in fallback_codes if code.endswith(".SH")]
        if market == "SZ":
            return [code for code in fallback_codes if code.endswith(".SZ")]
        if market == "BJ":
            return [code for code in fallback_codes if code.endswith(".BJ")]
        return fallback_codes

    def _tushare_stock_list(self, market: str) -> list[str]:
        if not _TUSHARE_AVAILABLE:
            raise EasyXTConnectionError("tushare 不可用或未配置 TUSHARE_TOKEN")
        try:
            market = (market or "SH").upper()
            df = _TUSHARE_PRO.stock_basic(exchange="", list_status="L", fields="ts_code")
            codes = df["ts_code"].astype(str).tolist() if df is not None else []
            if market == "SH":
                return [code for code in codes if code.endswith(".SH")]
            if market == "SZ":
                return [code for code in codes if code.endswith(".SZ")]
            if market == "BJ":
                return [code for code in codes if code.endswith(".BJ")]
            return codes
        except Exception as e:
            logger.error("[EasyXT] tushare stock list error: %s", e)
            raise EasyXTConnectionError(f"tushare 获取股票列表失败: {e}") from e

    # ── tushare 实现 ─────────────────────────────────────────────────────────────

    def _tushare_kline(self, symbol, period, count, start_date, end_date) -> list[dict]:
        if not _TUSHARE_AVAILABLE:
            raise EasyXTConnectionError("tushare 不可用或未配置 TUSHARE_TOKEN")
        try:
            ts_code = symbol  # tushare 使用 XXXXXX.SH/SZ 格式
            _start = start_date.replace("-", "") if start_date else None
            _end = end_date.replace("-", "") if end_date else None
            df = _TUSHARE_PRO.daily(ts_code=ts_code, start_date=_start, end_date=_end)
            if df is None or df.empty:
                return []
            df = df.sort_values("trade_date").tail(count)
            result = []
            for _, row in df.iterrows():
                result.append(
                    {
                        "date": str(row["trade_date"]),
                        "open": safe_float(row.get("open")),
                        "high": safe_float(row.get("high")),
                        "low": safe_float(row.get("low")),
                        "close": safe_float(row.get("close")),
                        "volume": safe_float(row.get("vol")),
                        "amount": safe_float(row.get("amount")),
                        "pct_change": safe_float(row.get("pct_chg")),
                    }
                )
            return result
        except Exception as e:
            raise EasyXTDataError(f"tushare 获取K线失败: {e}") from e

    # ═══════════════════════════════════════════════════════════════════════════
    # 期货数据接口（委托 easy_xt_adapter，外部 easy_xt.futures_data 主用）
    # ═══════════════════════════════════════════════════════════════════════════

    def get_futures_list(self, category: str = "futures") -> list[dict[str, Any]]:
        """
        获取期货合约列表。
        通过 easy_xt_adapter → easy_xt.futures_data，adapter 内部自带 akshare fallback。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._futures import get_futures_list as _get

            return _get(category)
        except Exception as e:
            logger.warning("[DataAPI] get_futures_list 失败: %s，返回空", e)
            return []

    def get_futures_quote(self, symbols: list[str]) -> dict[str, dict]:
        """
        批量获取期货实时行情。
        通过 easy_xt_adapter → easy_xt.futures_data，adapter 内部自带 akshare fallback。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._futures import get_futures_quote as _get

            return _get(symbols)
        except Exception as e:
            logger.warning("[DataAPI] get_futures_quote 失败: %s，返回空", e)
            return {}

    def get_futures_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        获取期货历史 K 线数据。
        通过 easy_xt_adapter → easy_xt.futures_data，adapter 内部自带 akshare fallback。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._futures import get_futures_kline as _get

            return _get(symbol, period, count, start_date, end_date)
        except Exception as e:
            logger.warning("[DataAPI] get_futures_kline 失败 [%s]: %s", symbol, e)
            return []

    # ═══════════════════════════════════════════════════════════════════════════
    # 期权数据接口（委托 easy_xt_adapter，fallback -> akshare）
    # ═══════════════════════════════════════════════════════════════════════════

    def get_option_underlying_list(self) -> list[dict[str, str]]:
        """
        获取期权标的列表。
        优先通过 easy_xt_adapter → easy_xt.options_data。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._options import get_option_underlying_list as _get

            return _get()
        except Exception as e:
            logger.warning("[DataAPI] get_option_underlying_list 失败: %s", e)
            return []

    def get_option_list(
        self,
        underlying: str = "510300.XSHG",
        dedate: str | None = None,
        opt_type: str = "ALL",
    ) -> list[dict[str, Any]]:
        """获取期权合约列表。通过 adapter -> easy_xt.options_data，fallback -> akshare。
        dedate 用于到期月过滤（透传到结果过滤）。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._options import get_option_list as _get

            results = _get(underlying, opt_type)
            if dedate and results:
                results = [r for r in results if dedate in str(r.get("expiry", ""))]
            return results
        except Exception as e:
            logger.warning("[DataAPI] get_option_list 失败: %s", e)
            return []

    def get_option_quote(self, symbols: list[str]) -> dict[str, dict]:
        """
        批量获取期权实时行情。
        优先通过 easy_xt_adapter → easy_xt.options_data。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._options import get_option_quote as _get

            return _get(symbols)
        except Exception as e:
            logger.warning("[DataAPI] get_option_quote 失败: %s", e)
            return {}

    def get_option_kline(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 100,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        获取期权历史 K 线数据。
        优先通过 easy_xt_adapter → easy_xt.options_data。
        """
        try:
            from backend.easyxt_core.easy_xt_adapter._options import get_option_kline as _get

            return _get(symbol, period, count, start_date, end_date)
        except Exception as e:
            logger.warning("[DataAPI] get_option_kline 失败 [%s]: %s", symbol, e)
            return []

    # ═══════════════════════════════════════════════════════════════════════════
    # 统一 DataFrame 获取（量化分析全菜单共享）
    # ═══════════════════════════════════════════════════════════════════════════

    def fetch_ohlcv(
        self,
        symbol: str,
        period: str = "1d",
        count: int = 800,
        start_date: str | None = None,
        end_date: str | None = None,
        asset_type: str = "stock",
    ) -> pd.DataFrame:
        """
        统一 OHLCV 数据获取入口，返回标准 DataFrame。

        自动根据 asset_type 选择底层接口：
          - stock  → get_kline()         （统一降级链自动降级）
          - futures → get_futures_kline() （adapter 内 easy_xt → akshare）
          - options → get_option_kline()  （adapter 内 easy_xt → akshare）

        返回的 DataFrame 保证包含以下列（非空）：
          date, open, high, low, close, volume

        可选列（有则保留）：
          amount

        Args:
            symbol:     标的代码，如 "000001.SZ" / "IF2506" / "10003720.SH"
            period:     K线周期 "1d" / "60m" / "1w" 等
            count:      返回条数
            start_date: 开始日期 "YYYY-MM-DD" 或 "YYYYMMDD"
            end_date:   结束日期
            asset_type: 资产类型 "stock" | "futures" | "options"

        Returns:
            标准化 DataFrame，空数据时返回空 DataFrame
        """
        try:
            normalized = asset_type.strip().lower()
            if normalized in ("futures", "future", "期货"):
                bars = self.get_futures_kline(symbol, period=period, count=count,
                                              start_date=start_date, end_date=end_date)
            elif normalized in ("options", "option", "期权"):
                bars = self.get_option_kline(symbol, period=period, count=count,
                                             start_date=start_date, end_date=end_date)
            else:
                bars = self.get_kline(symbol, period=period, count=count,
                                     start_date=start_date, end_date=end_date)
        except Exception as e:
            logger.warning("[DataAPI.fetch_ohlcv] 获取失败 [%s %s]: %s", symbol, asset_type, e)
            return pd.DataFrame()

        return to_ohlcv_dataframe(bars)


# ═══════════════════════════════════════════════════════════════════════════════
# 共享 DataFrame 标准化工具
# ═══════════════════════════════════════════════════════════════════════════════

def to_ohlcv_dataframe(bars: list[dict[str, Any]]) -> pd.DataFrame:
    """
    将 DataAPI 返回的 list[dict] K线数据标准化为统一 DataFrame。

    保证输出列：date, open, high, low, close, volume
    可选保留列：amount

    标准化内容：
      1. 日期列统一为 "date"（从 time/datetime/trade_date/日期 归一）
      2. 数值列强转 float，NaN 行剔除
      3. amount 缺失时用 close*volume 补充
      4. 按 date 升序排列

    Args:
        bars: DataAPI.get_kline / get_futures_kline / get_option_kline 的返回值

    Returns:
        标准化 DataFrame，空输入返回空 DataFrame
    """
    if not bars:
        return pd.DataFrame()

    df = pd.DataFrame(bars)
    if df.empty:
        return df

    # ── 1. 日期列归一 ──────────────────────────────────────────────────────
    if "date" not in df.columns:
        for candidate in ("time", "datetime", "trade_date", "日期", "时间"):
            if candidate in df.columns:
                df["date"] = df[candidate]
                break

    if "date" not in df.columns:
        logger.warning("[to_ohlcv_dataframe] 未找到日期列，columns=%s", list(df.columns))
        return pd.DataFrame()

    # ── 2. 数值列强转 ──────────────────────────────────────────────────────
    for col in ("open", "high", "low", "close", "volume", "amount"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── 3. amount 缺失时补充 ───────────────────────────────────────────────
    if "amount" not in df.columns:
        if "close" in df.columns and "volume" in df.columns:
            df["amount"] = df["close"].fillna(0) * df["volume"].fillna(0)
        else:
            df["amount"] = 0.0

    # ── 4. 剔除无效行 ──────────────────────────────────────────────────────
    df = df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)

    # ── 5. 日期字符串化 + 排序 ────────────────────────────────────────────
    df["date"] = df["date"].astype(str)
    df = df.sort_values("date").reset_index(drop=True)

    # ── 6. 只保留标准列 ────────────────────────────────────────────────────
    keep = [c for c in ("date", "open", "high", "low", "close", "volume", "amount") if c in df.columns]
    return df[keep]
