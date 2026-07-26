"""
backend.core — 核心基础设施层

包含：认证、缓存、错误处理、日志、中间件、系统监控、数据脱敏
"""

__all__ = ["GatewayManager", "GatewaySession"]

from .gateway_manager import GatewayManager, GatewaySession

# 数据脱敏工具
from .masking import hash_email, mask_api_key, mask_email, mask_name, mask_phone
