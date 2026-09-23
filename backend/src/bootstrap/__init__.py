"""应用装配层（Application Bootstrap）。

承载 FastAPI 应用启动链路：应用工厂、生命周期、路由注册、DB 初始化、
调度与网关编排。依赖共享内核（backend.src.shared）与各业务 app，
不被任何 app 反向依赖（DDD 单向：app/main → bootstrap → shared）。
"""
