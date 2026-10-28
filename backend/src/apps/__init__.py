"""Art Data Platform - 量化交易平台应用模块"""

# 统一 API 前缀常量
# 版本段已移除（2026-10-28）：前后端同仓库同发布、无独立 API 消费者，
# /api/v1 的版本号只是路径噪音。破坏性变更策略 = 原地修改 + 同批发布。
ROUTER_PREFIX = "/api"
API_VERSION = ""

# 延迟导入，避免循环导入
# 各应用的 router 在实际使用时单独导入

__all__ = ["API_VERSION", "ROUTER_PREFIX"]
