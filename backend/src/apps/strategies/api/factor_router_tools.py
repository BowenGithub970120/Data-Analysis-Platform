"""
因子分析路由 — 工具端点
========================
路由前缀: /api/v1/factor

端点:
  GET  /catalog              因子目录
  GET  /industry-classification  行业分类映射
  GET  /status               引擎状态检查
  GET  /registry-stats       统一因子注册表统计
  GET  /registry-files       因子文件列表
  GET  /registry-source/{name}  因子源码
  GET  /demo                  演示数据生成
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.apps.strategies.infrastructure.factor.service import FactorService, get_factor_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.safe_api import safe_api_call

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["因子分析 — 工具"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/catalog")
async def get_factor_catalog(service: FactorService = Depends(get_factor_service)):
    """获取后端当前支持的因子目录。"""
    return safe_api_call(service.get_factor_catalog, error_msg="获取因子目录失败")


@router.get("/industry-classification", summary="获取行业分类映射（申万/东方财富）")
async def get_industry_classification():
    """
    获取 A 股行业分类映射表。
    返回 {股票代码: 行业名称} 字典，用于行业中性化。
    数据来源：akshare → 东方财富行业板块。
    """
    from functools import lru_cache

    from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import SectorData

    @lru_cache(maxsize=1)
    def _load_sectors():
        sd = SectorData()
        sectors = sd.get_all_sectors(sector_type="industry")
        mapping: dict[str, str] = {}
        for sector in sectors:
            sector_name = sector.get("name", "")
            if not sector_name:
                continue
            try:
                stocks = sd.get_sector_stocks(sector_name)
                for stock in stocks:
                    sym = stock.get("symbol", "")
                    if sym:
                        code = sym.replace(".SZ", "").replace(".SH", "").replace(".BJ", "")
                        if code.isdigit() and len(code) == 6:
                            suffix = ".SH" if code[0] in ("6",) else ".SZ" if code[0] in ("0", "3") else ".BJ"
                            mapping[f"{code}{suffix}"] = sector_name
            except Exception:
                logger.exception("Unexpected error in factor_router_tools")

                continue
        return mapping

    def _get():
        mapping = _load_sectors()
        return {
            "mapping": mapping,
            "industries": sorted(set(mapping.values())),
            "total_stocks": len(mapping),
            "total_industries": len(set(mapping.values())),
        }

    return safe_api_call(_get, error_msg="获取行业分类失败")


@router.get("/status")
async def get_status(service: FactorService = Depends(get_factor_service)):
    """检查 Alphalens 引擎是否可用。"""
    return service.get_engine_status()


@router.get("/registry-stats", summary="统一因子注册表统计")
async def get_registry_stats():
    """获取统一因子注册表的统计信息：按来源分类、已实现数量等。"""
    from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

    registry = get_unified_registry()
    return {
        "data": registry.stats(),
        "error": None,
        "message": "OK",
    }


@router.get("/registry-files", summary="因子文件列表")
async def get_registry_files(
    source: str | None = Query(None, description="按来源筛选: builtin/alpha101/alpha191/custom"),
):
    """列出统一因子目录下的文件及其元数据。"""
    from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

    registry = get_unified_registry()
    catalog = registry.get_catalog()
    if source:
        catalog = [item for item in catalog if item.get("source") == source]
    return {
        "data": {"items": catalog, "total": len(catalog)},
        "error": None,
        "message": "OK",
    }


@router.get("/registry-source/{factor_name}", summary="因子源码")
async def get_registry_source(factor_name: str):
    """获取指定因子的源代码（.py 文件内容或公式字符串），供 Monaco 编辑器加载。"""
    from pathlib import Path

    from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

    registry = get_unified_registry()
    meta = registry.get_factor_meta(factor_name)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"因子 '{factor_name}' 不存在")

    source_code = ""
    code_type = "公式"

    # 优先读 .py 源文件
    if meta.file_path and Path(meta.file_path).exists():
        try:
            source_code = Path(meta.file_path).read_text(encoding="utf-8")
            code_type = "Python"
        except Exception:
            logger.exception("Unexpected error in factor_router_tools")

            logger.exception("读取因子源码失败")
            source_code = ""
    # 退回到公式
    if not source_code and meta.formula:
        source_code = meta.formula
        code_type = "公式"

    return {
        "data": {
            "name": meta.name,
            "label": meta.label,
            "description": meta.description,
            "category": meta.category,
            "formula": meta.formula,
            "source": meta.source,
            "code_type": code_type,
            "source_code": source_code,
            "implemented": meta.implemented,
        },
        "error": None,
        "message": "OK",
    }


@router.get("/demo")
async def get_demo_data(
    n_assets: int = Query(20, ge=3, le=100),
    n_dates: int = Query(250, ge=30, le=750),
    service: FactorService = Depends(get_factor_service),
):
    """生成演示用截面因子数据。"""

    def _get_demo():
        data = service.get_demo_data(n_assets=n_assets, n_dates=n_dates)
        return {
            "data": data,
            "error": None,
            "message": f"演示数据已生成：{data['n_prices']} 条行情 × {n_assets} 资产",
        }

    return safe_api_call(_get_demo, error_msg="生成演示数据失败", reraise=(HTTPException,))
