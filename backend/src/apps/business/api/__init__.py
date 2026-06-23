"""API layer

ADR-007: break_even_router 已从 controllers.py 移除（双轨制收敛至 Legacy router）。
"""

from .controllers import router

__all__ = ["router"]
