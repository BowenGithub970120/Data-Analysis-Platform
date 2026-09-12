"""
EasyXT 数据接口：状态、行情、K线、股票列表、QMT检测
"""

import logging

from fastapi import APIRouter, HTTPException, Query

from backend.src.apps.system.api.easyxt.helpers import (
    _detect_xtquant_runtime_info,
    _preferred_python_executable,
    _resolve_source,
    get_easyxt_client,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/status")
async def get_status():
    """获取 EasyXT 服务状态"""
    runtime_info = _detect_xtquant_runtime_info()
    try:
        client = get_easyxt_client()
        data = client.status()
        data["xtquant_runtime"] = runtime_info
        return {"data": data, "error": None, "message": "success"}
    except Exception as _exc:
        logger.exception("Suppressed error in market")
        return {
            "data": {"available": False, "error": "服务暂不可用", "xtquant_runtime": runtime_info},
            "error": None,
            "message": "EasyXT 不可用",
        }


@router.get("/sources/status")
async def get_sources_status():
    """
    获取各数据源可用性状态及降级链顺序。

    返回：
      - sources: 各数据源 { name, available, label }
      - chain: 当前默认降级链（过滤不可用源后的顺序）
      - default_chain: 完整默认链（含不可用源，标注可用性）
    """
    from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import _DEFAULT_CHAIN, _SOURCE_AVAILABLE

    sources = []
    for src in _DEFAULT_CHAIN:
        available = _SOURCE_AVAILABLE.get(src, lambda: False)()
        label_map = {
            "easy_xt": "EasyXT 本地",
            "xtquant": "QMT/xtquant",
            "xqshare": "QMT 远程订阅",
            "akshare": "akshare 开源",
            "tushare": "Tushare Pro",
        }
        sources.append(
            {
                "name": src,
                "available": available,
                "label": label_map.get(src, src),
            }
        )

    # 可用链
    available_chain = [s["name"] for s in sources if s["available"]]

    return {
        "data": {
            "sources": sources,
            "chain": available_chain,
            "default_chain": _DEFAULT_CHAIN,
        },
        "error": None,
        "message": "success",
    }


@router.get("/runtime")
async def get_runtime_info():
    """获取 EasyXT/xtquant 运行时信息"""
    runtime_info = _detect_xtquant_runtime_info()
    try:
        client = get_easyxt_client()
        return {
            "data": {
                "easyxt": client.status(),
                "xtquant_runtime": runtime_info,
            },
            "error": None,
            "message": "success",
        }
    except Exception as _exc:
        logger.exception("Suppressed error in market")
        return {
            "data": {"easyxt": None, "xtquant_runtime": runtime_info},
            "error": "服务暂不可用",
            "message": "runtime partial",
        }


@router.get("/qmt/detect")
async def detect_qmt():
    """自动检测 QMT 安装路径"""
    import os

    qmt_paths = []

    # 用户环境中的 xtquant 虚拟环境（如果已安装）
    [
        os.path.dirname(os.path.dirname(_preferred_python_executable())),
    ]

    # 常见的 QMT 安装路径
    search_paths = [
        "C:/国金证券QMT交易端",
        "C:/QMT",
        "C:/迅投极速交易终端",
        "D:/国金证券QMT交易端",
        "D:/QMT",
        "D:/迅投极速交易终端",
        "E:/国金证券QMT交易端",
        "E:/QMT",
        os.path.expanduser("~/Downloads"),
    ]

    # 常见券商目录
    for drive in ["C:/", "D:/", "E:/", "F:/"]:
        try:
            if os.path.exists(drive):
                for item in os.listdir(drive):
                    if any(k in item for k in ["QMT", "迅投", "国金"]):
                        search_paths.append(os.path.join(drive, item))
        except OSError:
            pass

    # 检测 userdata_mini 目录
    for base_path in search_paths:
        userdata_path = os.path.join(base_path, "userdata_mini")
        if os.path.exists(userdata_path) and os.path.isdir(userdata_path):
            qmt_paths.append(
                {"path": base_path.replace("\\", "/"), "userdata": userdata_path.replace("\\", "/"), "found": True}
            )
        elif os.path.exists(base_path) and os.path.isdir(base_path):
            try:
                files = os.listdir(base_path)
                if any("python" in f.lower() or "mini" in f.lower() or "xt" in f.lower() for f in files):
                    qmt_paths.append(
                        {
                            "path": base_path.replace("\\", "/"),
                            "found": True,
                            "userdata": userdata_path.replace("\\", "/") if os.path.exists(userdata_path) else None,
                        }
                    )
            except OSError:
                pass

    # 检查 xtquant Python 包（尝试多个环境）
    xtquant_installed = False
    xtquant_path = None

    for venv in [os.path.dirname(os.path.dirname(_preferred_python_executable()))]:
        python_path = os.path.join(venv, "Scripts", "python.exe")
        if os.path.exists(python_path):
            import subprocess

            try:
                result = subprocess.run(
                    [python_path, "-c", "import xtquant; print(xtquant.__path__[0])"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.returncode == 0:
                    xtquant_installed = True
                    xtquant_path = result.stdout.strip()
                    break
            except (subprocess.SubprocessError, FileNotFoundError):
                pass

    # 备用检查
    if not xtquant_installed:
        try:
            import xtquant

            xtquant_installed = True
            xtquant_path = xtquant.__path__[0]
        except ImportError:
            pass

    runtime_info = _detect_xtquant_runtime_info()
    return {
        "data": {
            "xtquant_installed": runtime_info.get("xtquant_available", xtquant_installed),
            "xtquant_path": runtime_info.get("xtquant_path") or xtquant_path,
            "xtquant_data_dir": runtime_info.get("data_dir"),
            "qmt_paths": qmt_paths,
            "recommended": qmt_paths[0]["path"] if qmt_paths else "C:/国金证券QMT交易端",
            "venv_python": runtime_info.get("venv_python", "C:/ML/.venv/Scripts/python.exe"),
        },
        "error": None,
        "message": "success",
    }


@router.get("/market/quote")
async def get_quote(
    symbol: str = Query(..., description="股票代码，如 000001.SZ"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取实时行情"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        quote = client.get_quote(symbol)
        return {"data": quote, "error": None, "message": "success"}
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/market/quotes")
async def get_quotes(symbols: str = Query(..., description="股票代码列表，逗号分隔")):
    """批量获取实时行情"""
    try:
        client = get_easyxt_client()
        symbol_list = [s.strip() for s in symbols.split(",")]
        quotes = client.get_quotes(symbol_list)
        return {"data": quotes, "error": None, "message": "success"}
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/market/kline")
async def get_kline(
    symbol: str = Query(..., description="股票代码"),
    period: str = Query("1d", description="周期: 1d, 1w, 1m, 5m, 15m, 30m, 60m"),
    count: int = Query(100, description="数量"),
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取 K 线数据"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        bars = client.get_kline(symbol, period, count, start_date, end_date)
        return {"data": bars, "error": None, "message": "success", "count": len(bars)}
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/market/stock-list")
@router.get("/market/stocks")
async def get_stock_list(
    market: str = Query("SH", description="市场: SH, SZ, BJ, all"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取股票列表"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        stocks = client.data.get_stock_list(market)
        message = "success" if stocks else "股票列表为空"
        return {"data": stocks, "error": None, "message": message, "count": len(stocks)}
    except Exception as e:
        logger.warning("[EasyXT] stock-list failed: market=%s source=%s error=%s", market, source, e)
        return {"data": [], "error": "获取失败", "message": "股票列表暂不可用", "count": 0}
