"""
backend.core — 核心基础设施层

包含：认证、缓存、错误处理、日志、中间件、系统监控
"""

__all__ = ["GatewayManager", "GatewaySession"]

from .gateway_manager import GatewayManager, GatewaySession
