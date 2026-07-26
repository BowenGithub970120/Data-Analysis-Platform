"""Art Data Platform - 量化交易平台应用模块"""

# 统一 API 版本常量
API_VERSION = "v1"
ROUTER_PREFIX = f"/api/{API_VERSION}"

# 延迟导入，避免循环导入
# 各应用的 router 在实际使用时单独导入

__all__ = ["API_VERSION", "ROUTER_PREFIX"]
