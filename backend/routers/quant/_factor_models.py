"""
因子分析路由共享 Pydantic 模型
================================
提取自 factor_router.py，供各子路由文件共享使用。
"""

from pydantic import BaseModel, Field

# ── Phase 0 组合模型 ──────────────────────────────────────────────────────────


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


# ── Phase 1 高级分析模型 ──────────────────────────────────────────────────────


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


# ── Phase 2 高级分析模型 ──────────────────────────────────────────────────────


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


# ── 导出模型 ──────────────────────────────────────────────────────────────────


class ExportPythonRequest(BaseModel):
    """导出因子定义为 Python 文件（C2）"""

    factor_name: str = Field(..., min_length=1)
    code: str = Field(default="")
    code_type: str = Field(default="formula", description="formula / python")
    description: str = Field(default="")
    category: str = Field(default="自定义")
