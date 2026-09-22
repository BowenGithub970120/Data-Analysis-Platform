"""
因子分析 Pydantic 请求/响应模型（向后兼容）
============================================
已迁移至 backend/models/factor.py。
本文件保留 re-export 以维持向后兼容。
"""

from backend.src.shared.schemas.factor import (  # noqa: F401
    CorrelationRequest,
    ExportPDFRequest,
    FactorItem,
    MultiFactor,
    MultiFactorRequest,
    PriceItem,
    RealFactorSeriesRequest,
    SingleTearSheetRequest,
    TearSheetRequest,
    UnifiedAnalysisRequest,
)
