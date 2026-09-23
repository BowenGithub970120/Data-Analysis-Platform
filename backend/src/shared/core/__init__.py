"""共享内核 — 基础设施（Shared Kernel: Infra）。

backend.core 迁移归位的共享基础设施：认证、缓存、配置、错误、日志、
中间件、事件、任务、安全（SSRF/脱敏）、指标。仅依赖 Python 标准库与
第三方库，不依赖任何业务 app；可被所有 app 与 backend.src.bootstrap 自由消费。
"""
