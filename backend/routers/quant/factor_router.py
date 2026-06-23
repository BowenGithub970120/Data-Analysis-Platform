"""
因子分析 API 路由（薄路由版）
==============================
路由前缀: /api/v1/factor

所有业务逻辑委托给 FactorService，本文件只做：
  参数校验 + 调用 Service + 返回 {"data":..., "error":None, "message":"..."}。

分层架构:
  Model   → backend/models/factor.py
  Service → backend/services/factor_service.py (FactorService)
  Router  → 本文件

端点清单：
┌─ 单因子分析 ────────────────────────────────────────────────────┐
│ POST /api/v1/factor/single          单标的完整分析（自动构建截面）│
│ POST /api/v1/factor/tear-sheet      多标的完整分析（手动提供截面）│
└────────────────────────────────────────────────────────────────┘
┌─ 多因子组合 ────────────────────────────────────────────────────┐
│ POST /api/v1/factor/multi-factor    多因子组合分析（等权/IR/自定义）│
│ POST /api/v1/factor/correlation     因子相关性矩阵               │
│ POST /api/v1/factor/orthogonal      因子正交化分析               │
└────────────────────────────────────────────────────────────────┘
┌─ 工具端点 ──────────────────────────────────────────────────────┐
│ GET  /api/v1/factor/catalog         因子目录                     │
│ GET  /api/v1/factor/status          引擎状态检查                 │
│ GET  /api/v1/factor/demo            演示数据生成                 │
│ POST /api/v1/factor/real-factor-series 生成真实因子截面序列      │
│ POST /api/v1/factor/export/pdf      导出 PDF 报告               │
└──────────────────────────────────────────────────────────────────┘
┌─ 统一入口 ──────────────────────────────────────────────────────┐
│ POST /api/v1/factor/analyze         智能路由（根据 mode 自动分发）│
└──────────────────────────────────────────────────────────────────┘
"""

import logging

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.core.auth import get_current_user
from backend.core.safe_api import safe_api_call
from backend.models.factor import (
    CorrelationRequest,
    ExportPDFRequest,
    FactorDefinitionRequest,
    MultiFactorRequest,
    OrthogonalRequest,
    RealFactorSeriesRequest,
    SingleTearSheetRequest,
    TearSheetRequest,
    TestFormulaRequest,
    UnifiedAnalysisRequest,
)
from backend.services.factor_service import FactorService, get_factor_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/factor",
    tags=["因子分析（factor_engine + Alphalens 引擎）"],
    dependencies=[Depends(get_current_user)],
)


# ── 工具端点 ──────────────────────────────────────────────────────────────────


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

    from backend.easyxt_core.sector_data import SectorData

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
    from backend.factors import get_unified_registry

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
    from backend.factors import get_unified_registry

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

    from backend.factors import get_unified_registry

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
        except Exception as _exc:
            logger.exception("Suppressed error in factor_router")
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


# ── 数据获取端点 ──────────────────────────────────────────────────────────────


@router.post("/real-factor-series", summary="生成真实因子序列（多标的截面）")
async def get_real_factor_series(
    req: RealFactorSeriesRequest,
    service: FactorService = Depends(get_factor_service),
):
    """基于真实多资产行情生成截面因子序列。"""

    def _get_series():
        try:
            data = service.run_real_factor_series(
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_get_series, error_msg="生成真实因子序列失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"真实因子序列生成完成：{len(data['symbols'])} 个标的 / {req.factor_name}",
    }


# ── 分析端点 ──────────────────────────────────────────────────────────────────


@router.post("/tear-sheet", summary="完整 Tear Sheet（多标的截面分析）")
async def run_tear_sheet(
    req: TearSheetRequest,
    service: FactorService = Depends(get_factor_service),
):
    """完整 Alphalens Tear Sheet 分析（多标的截面，手动提供数据）。"""

    def _run_tear_sheet():
        result = service.run_tear_sheet(
            prices=[p.model_dump() for p in req.prices],
            factors=[f.model_dump() for f in req.factors],
            quantiles=req.quantiles,
            periods=tuple(req.periods),
            demeaned=req.demeaned,
            group_adjust=req.group_adjust,
            zero_aware=req.zero_aware,
        )
        return {"data": result, "error": None, "message": "Tear Sheet 分析完成"}

    return safe_api_call(_run_tear_sheet, error_msg="Tear Sheet 分析失败")


@router.post("/single", summary="单因子分析（单标的，自动构建截面）")
async def analyze_single_factor(
    req: SingleTearSheetRequest,
    service: FactorService = Depends(get_factor_service),
):
    """单标的因子回测：自动拉取同市场对标标的构建截面，走 Alphalens 管线。"""

    def _analyze_single():
        try:
            data = service.run_single_tear_sheet(
                symbol=req.symbol,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                forward_days=req.forward_days,
                quantiles=req.quantiles,
                periods=req.periods,
                source=req.source,
                n_peers=req.n_peers,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_single, error_msg="单因子分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"单标的 Tear Sheet 完成（{data['n_peers'] + 1} 标的截面 / {req.factor_name}）",
    }


@router.post("/multi-factor", summary="多因子组合分析")
async def analyze_multi_factor(
    req: MultiFactorRequest,
    service: FactorService = Depends(get_factor_service),
):
    """多因子组合分析：合成组合因子，计算 IC/收益/换手率。"""

    def _analyze_multi():
        try:
            data = service.run_multi_factor_analysis(
                prices_raw=[p.model_dump() for p in req.prices],
                factors=req.factors,
                method=req.method,
                quantiles=req.quantiles,
                periods=req.periods,
                demeaned=req.demeaned,
                group_adjust=req.group_adjust,
                zero_aware=req.zero_aware,
            )
            return data
        except (ValueError, RuntimeError) as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_multi, error_msg="多因子组合分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"多因子组合分析完成（{req.method} 加权，{len(req.factors)} 个因子）",
    }


@router.post("/correlation", summary="因子相关性分析")
async def analyze_correlation(
    req: CorrelationRequest,
    service: FactorService = Depends(get_factor_service),
):
    """基于多因子截面数据计算相关性矩阵。"""

    def _analyze_correlation():
        try:
            data = service.run_correlation_analysis(factors=req.factors, method=req.method)
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_correlation, error_msg="相关性分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"相关性分析完成：{len(data['factor_ids'])} 个因子 / {data['sample_size']} 个截面样本",
    }


@router.post("/orthogonal", summary="因子正交化分析")
async def analyze_orthogonal(
    req: OrthogonalRequest,
    service: FactorService = Depends(get_factor_service),
):
    """因子正交化分析：残差收益/增量信息/冗余检验。"""

    def _analyze_orthogonal():
        try:
            data = service.run_orthogonal_analysis(
                target_factor=req.target_factor,
                control_factors=req.control_factors,
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                source=req.source,
                method=req.method,
                quantiles=req.quantiles,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_orthogonal, error_msg="因子正交化分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"因子正交化分析完成：{req.target_factor} vs {len(req.control_factors)} 控制因子",
    }


@router.post("/export/pdf")
async def export_pdf(
    req: ExportPDFRequest,
    service: FactorService = Depends(get_factor_service),
):
    """导出因子分析 PDF 报告。"""

    def _export_pdf():
        data = service.export_factor_pdf(
            factor_name=req.factor_name,
            symbol=req.symbol,
            period=req.period,
            ic_stats=req.ic_stats,
            factor_stats=req.factor_stats,
            ic_series=req.ic_series,
        )
        return {"data": data, "error": None, "message": "PDF 导出成功"}

    return safe_api_call(_export_pdf, error_msg="PDF 导出失败")


class ExportPythonRequest(BaseModel):
    """导出因子定义为 Python 文件（C2）"""

    factor_name: str = Field(..., min_length=1)
    code: str = Field(default="")
    code_type: str = Field(default="formula", description="formula / python")
    description: str = Field(default="")
    category: str = Field(default="自定义")


@router.post("/export/python", summary="导出因子定义为 Python 文件")
async def export_python(
    req: ExportPythonRequest,
):
    """
    将因子定义导出为可直接使用的 Python 文件。
    返回文件内容，前端下载为 .py 文件。
    """
    import textwrap

    def _export():
        filename = f"factor_{req.factor_name.replace(' ', '_').lower()}.py"
        class_name = "".join(w.capitalize() for w in req.factor_name.replace("_", " ").split())

        if req.code_type == "python":
            code_body = textwrap.indent(req.code, "    ")
        else:
            code_body = textwrap.indent(f'"""Formula: {req.code}"""\n    # 请将公式翻译为 Python 代码', "    ")

        content = f'''"""
因子定义: {req.factor_name}
分类: {req.category}
描述: {req.description}
生成时间: {__import__("datetime").datetime.now().isoformat()}
来源: art-supabase-pro 因子研究平台
"""


class {class_name}Factor:
    """{req.description}"""

    name = "{req.factor_name}"
    category = "{req.category}"

    @staticmethod
    def calculate(df):
        """
        计算因子值

        Args:
            df: pandas DataFrame，包含 open/high/low/close/volume 等列

        Returns:
            pandas Series: 因子值
        """
{code_body}
        # return factor_values
        raise NotImplementedError("请实现因子计算逻辑")
'''
        return {
            "filename": filename,
            "content": content,
        }

    data = safe_api_call(_export, error_msg="Python 导出失败")
    return {"data": data, "error": None, "message": "Python 导出成功"}


# ── 因子编辑器端点 ────────────────────────────────────────────────────────────


@router.get("/operators")
async def get_operators(
    level: int | None = Query(None, ge=0, le=2),
    service: FactorService = Depends(get_factor_service),
):
    """获取因子算子注册表（供编辑器自动补全）。"""

    def _get():
        data = service.get_operators(level)
        return data

    return safe_api_call(_get, error_msg="获取算子列表失败")


@router.get("/editing-rules")
async def get_editing_rules(service: FactorService = Depends(get_factor_service)):
    """获取因子编辑规则（单一事实来源：算子注册表 + 安全策略）"""
    data = service.get_editing_rules()
    return {"data": data, "error": None, "message": "编辑规则获取成功"}


@router.post("/test-formula")
async def test_formula(
    req: TestFormulaRequest,
    service: FactorService = Depends(get_factor_service),
):
    """测试因子公式：AST 安全校验 + 演示数据评估 + IC 统计。"""

    def _test():
        result = service.test_formula(formula=req.formula, asset_class=req.asset_class, code_type=req.code_type)
        return {"data": result, "error": None, "message": "公式测试完成"}

    return safe_api_call(_test, error_msg="公式测试失败")


@router.post("/definitions")
async def save_factor_definition(
    req: FactorDefinitionRequest,
    service: FactorService = Depends(get_factor_service),
):
    """创建或更新因子定义。"""

    def _save():
        data = service.save_factor_definition(req.model_dump())
        return {"data": data, "error": None, "message": "因子定义已保存"}

    return safe_api_call(_save, error_msg="保存因子定义失败")


@router.get("/definitions")
async def list_factor_definitions(
    category: str | None = Query(None),
    service: FactorService = Depends(get_factor_service),
):
    """列出用户因子定义。"""

    def _list():
        data = service.list_factor_definitions(category=category)
        return {"data": data, "error": None, "message": f"共 {data['total']} 个因子定义"}

    return safe_api_call(_list, error_msg="获取因子定义列表失败")


@router.get("/definitions/{factor_id}")
async def get_factor_definition(
    factor_id: str,
    service: FactorService = Depends(get_factor_service),
):
    """获取单个因子定义。"""

    def _get():
        data = service.get_factor_definition(factor_id)
        if data is None:
            raise HTTPException(status_code=404, detail="因子定义不存在")
        return {"data": data, "error": None, "message": "获取成功"}

    return safe_api_call(_get, error_msg="获取因子定义失败", reraise=(HTTPException,))


@router.post("/definitions/{factor_id}/delete")
async def delete_factor_definition(
    factor_id: str,
    service: FactorService = Depends(get_factor_service),
):
    """删除因子定义。"""

    def _delete():
        service.delete_factor_definition(factor_id)
        return {"data": None, "error": None, "message": "因子定义已删除"}

    return safe_api_call(_delete, error_msg="删除因子定义失败")


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 0 新增端点：因子组合模型三端点 + 实盘评估
# ═══════════════════════════════════════════════════════════════════════════════


class SuitabilityRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=50)
    factor_name: str = Field(..., min_length=1)
    period: str = Field(default="1d")
    count: int = Field(default=250, ge=60, le=1000)
    source: str | None = Field(default="akshare")


class LoadingsRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=50)
    factor_name: str = Field(..., min_length=1)
    period: str = Field(default="1d")
    count: int = Field(default=250, ge=60, le=1000)
    extract_method: str = Field(default="pca", description="pca / efa")
    rotation: str = Field(default="varimax", description="varimax / promax / none")
    source: str | None = Field(default="akshare")


class ScoreRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=2, max_length=50)
    factor_name: str = Field(..., min_length=1)
    period: str = Field(default="1d")
    count: int = Field(default=250, ge=60, le=1000)
    score_method: str = Field(default="variance_weighted")
    loadings: list[list[float]] | None = Field(default=None)
    explained_variance: list[float] | None = Field(default=None)
    source: str | None = Field(default="akshare")


class CostAnalysisRequest(BaseModel):
    symbol: str = Field(..., min_length=1)
    factor_name: str = Field(..., min_length=1)
    period: str = Field(default="1d")
    count: int = Field(default=250, ge=60, le=1000)
    forward_days: int = Field(default=5, ge=1, le=20, description="预测期（天）")
    n_peers: int = Field(default=20, ge=5, le=100, description="同行标的数量")
    commission: float = Field(default=0.0003, ge=0.0, le=0.01)
    slippage: float = Field(default=0.001, ge=0.0, le=0.05)
    capital: float = Field(default=1000000.0, ge=10000.0)
    rebalance_freq: str = Field(default="monthly", description="daily / weekly / monthly")
    source: str | None = Field(default="akshare")


class RobustnessRequest(BaseModel):
    """因子稳定性分析请求（Phase 1）"""

    symbol: str = Field(..., min_length=1, description="标的代码，如 000001.SZ")
    factor_name: str = Field(..., min_length=1, description="因子名称，如 alpha001")
    period: str = Field(default="1d", description="K线周期：1d / 1w")
    count: int = Field(default=500, ge=120, le=2000, description="历史K线数（稳定性分析建议 ≥ 250）")
    forward_days: int = Field(default=5, ge=1, le=20, description="前向收益天数")
    source: str | None = Field(default="akshare")


class ClusteringRequest(BaseModel):
    """因子聚类分析请求（Phase 1）"""

    loadings: list[list[float]] = Field(..., description="载荷矩阵，shape=(n_assets, n_components)")
    labels: list[str] = Field(default_factory=list, description="标的名称列表")
    method: str = Field(default="ward", description="层次聚类方法：ward / complete / average / single")
    n_clusters: int | None = Field(default=None, description="聚类数，None 时自动选择")


class AttributionRequest(BaseModel):
    """因子归因分析请求（Phase 1）"""

    loadings: list[list[float]] = Field(..., description="载荷矩阵，shape=(n_assets, n_components)")
    explained_variance: list[float] = Field(..., description="各公因子方差贡献率")
    score_rank: list[dict] = Field(default_factory=list, description="评分排名列表")
    factor_names: list[str] | None = Field(default=None, description="公因子名称，None 时自动命名")


class LifecycleRequest(BaseModel):
    """因子生命周期分析请求（Phase 2）"""

    symbol: str = Field(..., min_length=1, description="标的代码")
    factor_name: str = Field(..., min_length=1, description="因子名称")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=500, ge=120, le=2000, description="历史K线数")
    forward_days: int = Field(default=5, ge=1, le=20, description="前向收益天数")
    source: str | None = Field(default="akshare")


class BootstrapRequest(BaseModel):
    """Bootstrap 检验请求（Phase 2）"""

    symbol: str = Field(..., min_length=1, description="标的代码")
    factor_name: str = Field(..., min_length=1, description="因子名称")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=500, ge=120, le=2000, description="历史K线数")
    forward_days: int = Field(default=5, ge=1, le=20, description="前向收益天数")
    n_bootstrap: int = Field(default=1000, ge=100, le=5000, description="重抽样次数")
    source: str | None = Field(default="akshare")


class EventStudyRequest(BaseModel):
    """事件驱动分析请求（Phase 2）"""

    symbol: str = Field(..., min_length=1, description="标的代码")
    factor_name: str = Field(..., min_length=1, description="因子名称")
    period: str = Field(default="1d", description="K线周期")
    count: int = Field(default=500, ge=120, le=2000, description="历史K线数")
    n_std: float = Field(default=2.0, ge=1.0, le=4.0, description="极端值阈值（标准差倍数）")
    forward_days: int = Field(default=10, ge=1, le=30, description="事件后观察天数")
    source: str | None = Field(default="akshare")


# 在 router 顶部需要导入 BaseModel/Field，但 factor_router.py 已 import APIRouter/Depends/Query，
# 在本文件顶部使用 pydantic 需额外 import（已在文件顶部 import，此注释保留说明）


@router.post("/suitability", summary="因子适合性检验（Bartlett + KMO）")
async def check_suitability(
    req: SuitabilityRequest,
    service: FactorService = Depends(get_factor_service),
):
    """Bartlett 球形检验 + KMO 取样充分性检验，判断因子数据是否适合进行因子分析。"""
    from backend.services import factor_service as fs

    def _check():
        try:
            data = fs.run_suitability_check(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_check, error_msg="适合性检验失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"适合性检验完成（KMO={data.get('kmo', '-'):.3f}，Bartlett p={data.get('bartlett_p', '-')}）"
        if isinstance(data.get("kmo"), float)
        else "适合性检验完成",
    }


@router.post("/loadings", summary="因子载荷矩阵（PCA / EFA）")
async def get_factor_loadings(
    req: LoadingsRequest,
    service: FactorService = Depends(get_factor_service),
):
    """计算因子载荷矩阵（PCA 或 EFA），返回各标的在公因子上的载荷。"""
    from backend.services import factor_service as fs

    def _get():
        try:
            data = fs.run_factor_loadings(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                extract_method=req.extract_method,
                rotation=req.rotation,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_get, error_msg="载荷矩阵计算失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"载荷矩阵计算完成：提取 {data.get('n_components', '?')} 个公因子，累计方差贡献 {data.get('cumulative_variance', 0):.1%}",
    }


@router.post("/score", summary="因子综合评分排名")
async def calc_factor_score(
    req: ScoreRequest,
    service: FactorService = Depends(get_factor_service),
):
    """计算各标的因子综合评分，返回排名表（可基于方差贡献加权 / 等权 / IC 加权）。"""
    from backend.services import factor_service as fs

    def _calc():
        try:
            data = fs.run_factor_score(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                score_method=req.score_method,
                loadings=req.loadings,
                explained_variance=req.explained_variance,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_calc, error_msg="因子评分计算失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"因子评分完成：{data.get('n_assets', '?')} 个标的（{data.get('method', '?')}加权）",
    }


@router.post("/cost-analysis", summary="实盘可行性评估（交易成本 + 容量）")
async def analyze_cost(
    req: CostAnalysisRequest,
    service: FactorService = Depends(get_factor_service),
):
    """
    基于单因子分析结果估算实盘可行性：
    - 换手率（复用 Alphalens）
    - 净收益 = 毛收益 - 手续费 - 滑点
    - 策略容量估算
    - 调仓频率优化建议
    - 成本敏感性矩阵
    """
    from backend.services.factor_engine.analysis.cost_analysis import run_cost_analysis

    def _analyze():
        try:
            # 获取单因子分析数据以提取换手率和 ICIR
            single_data = service.run_single_tear_sheet(
                symbol=req.symbol,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                forward_days=req.forward_days,
                quantiles=5,
                periods=[1, 5, 10],
                source=req.source,
                n_peers=req.n_peers,
            )

            # 从 tear_sheet 结果中提取换手率序列
            turnover_series = single_data.get("turnover_series", [])
            if not turnover_series:
                turnover_series = []

            # 提取 ICIR 用于毛收益估算
            ic_stats = single_data.get("ic_stats", {})
            first_period_stats = next(iter(ic_stats.values()), {}) if ic_stats else {}
            icir = abs(first_period_stats.get("ir", 0.5) or 0.5)

            # 调用 cost_analysis 服务模块
            result = run_cost_analysis(
                turnover_series=turnover_series,
                gross_return_annualized=0.0,  # 由 ICIR 估算
                icir=icir,
                commission=req.commission,
                slippage=req.slippage,
                capital=req.capital,
                rebalance_freq=req.rebalance_freq,
            )
            return result
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze, error_msg="实盘评估失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"实盘评估完成：净收益 {data.get('net_return_annualized', 0):.2%}，容量 ¥{data.get('capacity_rmb', 0):,.0f}",
    }


# ── 统一入口 ──────────────────────────────────────────────────────────────────


class BatchScanRequest(BaseModel):
    """批量因子扫描请求（C5）"""

    symbol: str = Field(..., min_length=1, description="标的代码")
    period: str = Field(default="1d")
    count: int = Field(default=250, ge=60, le=1000)
    forward_days: int = Field(default=5, ge=1, le=20)
    quantiles: int = Field(default=5, ge=3, le=10)
    periods: list[int] = Field(default=[1, 5, 10])
    source: str | None = Field(default="akshare")
    factor_names: list[str] = Field(default_factory=list, description="因子名列表，空=全部已实现因子")


@router.post("/batch-scan", summary="批量因子扫描（一次请求计算所有因子 IC）")
async def batch_scan_factors(
    req: BatchScanRequest,
    service: FactorService = Depends(get_factor_service),
):
    """
    批量扫描所有因子的 IC/评分，一次请求返回全量排名数据。
    后端串行执行（避免并发数据源压力），但省去了 N 次 HTTP 往返。
    """

    async def _scan():
        # 获取因子目录
        catalog = service.get_factor_catalog()
        items = catalog.get("items", [])

        # 确定要扫描的因子列表
        if req.factor_names:
            targets = [f for f in items if f.get("value") in req.factor_names]
        else:
            targets = [f for f in items if f.get("implemented")]

        import asyncio

        from backend.services.factor_service import _compute_quality_score, _score_to_grade

        results = []

        async def _scan_one(factor_info):
            fname = factor_info.get("value", "")
            try:
                loop = asyncio.get_event_loop()
                data = await loop.run_in_executor(
                    None,
                    lambda: service.run_single_tear_sheet(
                        symbol=req.symbol,
                        period=req.period,
                        count=req.count,
                        factor_name=fname,
                        forward_days=req.forward_days,
                        quantiles=req.quantiles,
                        periods=req.periods,
                        source=req.source,
                        n_peers=20,
                    ),
                )

                ic_summary = data.get("tear_sheet", {}).get("ic_analysis", {}).get("ic_summary", {})
                first_key = next(iter(ic_summary), None)
                s = ic_summary.get(first_key, {}) if first_key else {}

                if s:
                    quality_score = _compute_quality_score(data.get("tear_sheet"))
                    quality_grade = _score_to_grade(quality_score) if quality_score is not None else "D"
                    ic_mean = float(s.get("mean", 0))
                    icir = float(s.get("ir", 0))
                    ic_win_rate = float(s.get("positive_rate", 50)) / 100.0
                    return {
                        "factorName": fname,
                        "label": factor_info.get("label", fname),
                        "category": factor_info.get("category", "其他"),
                        "icMean": ic_mean,
                        "icir": icir,
                        "icWinRate": ic_win_rate,
                        "qualityScore": quality_score,
                        "qualityGrade": quality_grade,
                        "error": None,
                    }
                return {
                    "factorName": fname,
                    "label": factor_info.get("label", fname),
                    "category": factor_info.get("category", "其他"),
                    "icMean": 0,
                    "icir": 0,
                    "icWinRate": 0,
                    "qualityScore": 0,
                    "qualityGrade": "D",
                    "error": None,
                }
            except Exception as e:
                return {
                    "factorName": fname,
                    "label": factor_info.get("label", fname),
                    "category": factor_info.get("category", "其他"),
                    "icMean": 0,
                    "icir": 0,
                    "icWinRate": 0,
                    "qualityScore": 0,
                    "qualityGrade": "D",
                    "error": str(e),
                }

        # 并发扫描（最多 3 个并行，避免压垮数据源）
        sem = asyncio.Semaphore(3)

        async def _with_sem(factor_info):
            async with sem:
                return await _scan_one(factor_info)

        tasks = [_with_sem(f) for f in targets]
        results = await asyncio.gather(*tasks)

        success = [r for r in results if r["error"] is None]
        failed = [r for r in results if r["error"] is not None]
        return {
            "results": results,
            "total": len(results),
            "successCount": len(success),
            "failCount": len(failed),
        }

    try:
        data = await _scan()
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("批量扫描失败")
        return {
            "data": None,
            "error": f"批量扫描失败: {e}",
        }
    return {
        "data": data,
        "error": None,
        "message": f"批量扫描完成：{data['successCount']} 成功 / {data['failCount']} 失败",
    }


@router.post("/robustness", summary="因子稳定性分析（滚动IC + 环境分层 + 参数敏感性）")
async def analyze_robustness(
    req: RobustnessRequest,
):
    """
    稳定性分析端点：
    - 滚动窗口 IC（6m/1y/2y）
    - 市场环境分层（牛/熊/震荡）
    - 市值/行业分组 IC
    - 参数敏感性热力图（窗口 × 预测期）
    """
    from backend.services.factor_engine.analysis.robustness import run_robustness_analysis

    def _analyze():
        # 复用 factor_service 的数据获取路径
        from backend.services.factor_service import _get_factor_engine_and_api

        factor_engine = _get_factor_engine_and_api(req.source or "akshare")
        main_df = factor_engine.get_kline_data(req.symbol, req.period, req.count)
        if main_df.empty:
            raise ValueError(f"无法获取 {req.symbol} 的K线数据")

        main_factor = factor_engine.compute_factor(main_df, req.factor_name)
        if main_factor is None:
            raise ValueError(f"因子 {req.factor_name} 计算失败")

        price_series = main_df["close"].tolist()
        factor_median = float(main_factor.median()) if not main_factor.empty else 0.0
        factor_series = main_factor.fillna(factor_median).tolist()

        return run_robustness_analysis(factor_series, price_series, req.forward_days)

    data = safe_api_call(_analyze, error_msg="稳定性分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "稳定性分析完成",
    }


@router.post("/clustering", summary="因子聚类分析（层次聚类树状图）")
async def analyze_clustering(
    req: ClusteringRequest,
):
    """
    基于载荷矩阵对标的做层次聚类，返回树状图数据和聚类标签。
    需要先调用 /loadings 获取载荷矩阵，再传入此端点。
    """
    from backend.services.factor_engine.analysis.clustering import run_factor_clustering

    def _analyze():
        if not req.loadings or len(req.loadings) < 2:
            raise ValueError("载荷矩阵至少需要 2 行（2 个标的）")

        return run_factor_clustering(
            loadings=req.loadings,
            labels=req.labels,
            method=req.method,
            n_clusters=req.n_clusters,
        )

    data = safe_api_call(_analyze, error_msg="聚类分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "聚类分析完成",
    }


@router.post("/attribution", summary="因子归因分析（方差分解）")
async def analyze_attribution(
    req: AttributionRequest,
):
    """
    基于载荷矩阵和评分，计算各公因子对综合评分的贡献度（方差分解）。
    """
    from backend.services.factor_engine.analysis.attribution import run_factor_attribution

    def _analyze():
        if not req.loadings or not req.explained_variance:
            raise ValueError("载荷矩阵和方差贡献不能为空")

        return run_factor_attribution(
            loadings=req.loadings,
            explained_variance=req.explained_variance,
            score_rank=req.score_rank,
            factor_names=req.factor_names,
        )

    data = safe_api_call(_analyze, error_msg="归因分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "归因分析完成",
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 2 新增端点：生命周期 + Bootstrap + 事件驱动
# ═══════════════════════════════════════════════════════════════════════════════


@router.post("/lifecycle", summary="因子生命周期分析（滚动IC + PELT变点检测）")
async def analyze_lifecycle(
    req: LifecycleRequest,
):
    """
    因子生命周期分析：
    - 滚动 IC 时序
    - PELT 变点检测（因子结构变化）
    - 生命周期统计（stable / declining / recovering）
    """
    from backend.services.factor_engine.analysis.lifecycle import run_lifecycle_analysis

    def _analyze():
        from backend.services.factor_service import _get_factor_engine_and_api

        factor_engine = _get_factor_engine_and_api(req.source or "akshare")
        main_df = factor_engine.get_kline_data(req.symbol, req.period, req.count)
        if main_df.empty:
            raise ValueError(f"无法获取 {req.symbol} 的K线数据")

        main_factor = factor_engine.compute_factor(main_df, req.factor_name)
        if main_factor is None:
            raise ValueError(f"因子 {req.factor_name} 计算失败")

        price_series = main_df["close"].tolist()
        factor_median = float(main_factor.median()) if not main_factor.empty else 0.0
        factor_series = main_factor.fillna(factor_median).tolist()

        return run_lifecycle_analysis(factor_series, price_series, req.forward_days)

    data = safe_api_call(_analyze, error_msg="生命周期分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "生命周期分析完成",
    }


@router.post("/bootstrap", summary="Bootstrap IC 检验（重抽样 → 分布 → p-value）")
async def analyze_bootstrap(
    req: BootstrapRequest,
):
    """
    Bootstrap 检验：
    - IC 均值重抽样分布
    - 双侧 p-value
    - 95% 置信区间
    """
    from backend.services.factor_engine.analysis.bootstrap import run_bootstrap_analysis

    def _analyze():
        from backend.services.factor_service import _get_factor_engine_and_api

        factor_engine = _get_factor_engine_and_api(req.source or "akshare")
        main_df = factor_engine.get_kline_data(req.symbol, req.period, req.count)
        if main_df.empty:
            raise ValueError(f"无法获取 {req.symbol} 的K线数据")

        main_factor = factor_engine.compute_factor(main_df, req.factor_name)
        if main_factor is None:
            raise ValueError(f"因子 {req.factor_name} 计算失败")

        price_series = main_df["close"].tolist()
        factor_median = float(main_factor.median()) if not main_factor.empty else 0.0
        factor_series = main_factor.fillna(factor_median).tolist()

        # 计算 IC 序列（步长=1）
        n = len(factor_series)
        forward_days = req.forward_days
        ic_series: list[float] = []
        window = min(20, n // 5)
        for i in range(window, n - forward_days):
            f_seg = np.array(factor_series[max(0, i - window) : i + 1], dtype=float)
            p_seg = np.array(price_series[max(0, i - window) : i + 1], dtype=float)
            fwd = np.full(len(f_seg), float("nan"))
            for j in range(len(f_seg) - forward_days):
                if p_seg[j] > 0:
                    fwd[j] = (p_seg[j + forward_days] - p_seg[j]) / p_seg[j]
            valid = np.isfinite(f_seg) & np.isfinite(fwd)
            if valid.sum() >= 5:
                ic = float(
                    np.corrcoef(
                        pd.Series(f_seg[valid]).rank(),
                        pd.Series(fwd[valid]).rank(),
                    )[0, 1]
                )
                if np.isfinite(ic):
                    ic_series.append(ic)

        return run_bootstrap_analysis(ic_series, req.n_bootstrap)

    data = safe_api_call(_analyze, error_msg="Bootstrap 检验失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "Bootstrap 检验完成",
    }


@router.post("/event-study", summary="事件驱动分析（因子极端值事件）")
async def analyze_event_study(
    req: EventStudyRequest,
):
    """
    事件驱动分析：
    - 因子极端值事件识别
    - 事件前后收益统计
    - 事件窗口收益曲线
    """
    from backend.services.factor_engine.analysis.event_study import run_event_study

    def _analyze():
        from backend.services.factor_service import _get_factor_engine_and_api

        factor_engine = _get_factor_engine_and_api(req.source or "akshare")
        main_df = factor_engine.get_kline_data(req.symbol, req.period, req.count)
        if main_df.empty:
            raise ValueError(f"无法获取 {req.symbol} 的K线数据")

        main_factor = factor_engine.compute_factor(main_df, req.factor_name)
        if main_factor is None:
            raise ValueError(f"因子 {req.factor_name} 计算失败")

        price_series = main_df["close"].tolist()
        factor_median = float(main_factor.median()) if not main_factor.empty else 0.0
        factor_series = main_factor.fillna(factor_median).tolist()

        return run_event_study(factor_series, price_series, req.n_std, req.forward_days)

    data = safe_api_call(_analyze, error_msg="事件驱动分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "事件驱动分析完成",
    }


@router.post("/analyze", summary="统一分析入口（智能路由）")
async def analyze_factor_unified(
    req: UnifiedAnalysisRequest,
    service: FactorService = Depends(get_factor_service),
):
    """统一因子分析入口，根据 mode 自动路由到对应分析端点。"""
    try:
        if req.mode == "single":
            if not req.symbol or not req.factor_name:
                raise HTTPException(status_code=400, detail="mode=single 时 symbol 和 factor_name 必填")
            single_req = SingleTearSheetRequest(
                symbol=req.symbol,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                n_peers=req.n_peers,
                quantiles=req.quantiles,
                periods=req.periods,
                source=req.source,
            )
            return await analyze_single_factor(single_req, service)

        elif req.mode == "multi":
            if not req.prices or not req.factors:
                raise HTTPException(status_code=400, detail="mode=multi 时 prices 和 factors 必填")
            multi_req = MultiFactorRequest(
                prices=req.prices,
                factors=req.factors,
                method=req.method,
                quantiles=req.quantiles,
                periods=req.periods,
                demeaned=req.demeaned,
                group_adjust=req.group_adjust,
                zero_aware=req.zero_aware,
            )
            return await analyze_multi_factor(multi_req, service)

        elif req.mode == "correlation":
            if not req.factors:
                raise HTTPException(status_code=400, detail="mode=correlation 时 factors 必填")
            corr_req = CorrelationRequest(factors=req.factors, method="spearman")
            return await analyze_correlation(corr_req, service)

        elif req.mode == "orthogonal":
            if not req.target_factor or not req.control_factors or not req.symbols:
                raise HTTPException(
                    status_code=400, detail="mode=orthogonal 时 target_factor、control_factors 和 symbols 必填"
                )
            ortho_req = OrthogonalRequest(
                target_factor=req.target_factor,
                control_factors=req.control_factors,
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                source=req.source,
                method=req.orthogonal_method,
                quantiles=req.quantiles,
            )
            return await analyze_orthogonal(ortho_req, service)

        else:
            raise HTTPException(status_code=400, detail=f"不支持的分析模式: {req.mode}")

    except HTTPException:
        raise
    except Exception as e:
        logger.error("[Factor] 统一分析入口失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="统一因子分析失败") from e
