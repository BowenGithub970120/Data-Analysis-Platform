"""应用级 Service 聚合层（ADR-016 授权）。

跨域只读聚合统一收敛于此，避免 dashboard 等无 domain/infra 层的模块直接
import 各 app 的 infrastructure 内部。仅承载跨域「读聚合」，不承载写路径。
"""
