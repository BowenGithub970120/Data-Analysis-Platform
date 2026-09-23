"""
统一后端 API 入口
所有服务合并到单一 FastAPI 应用，统一运行在端口 8002

运行方式（在项目根目录）：
  python -m uvicorn backend.main:app --reload --port 8002
  或：python backend/start_simple.py 8002

架构说明：
  - main.py：应用入口，仅负责环境加载和创建 app 实例
  - src/bootstrap/app_factory.py：创建和配置 FastAPI 应用
  - src/bootstrap/lifespan.py：管理应用生命周期
  - src/bootstrap/db_init.py：数据库初始化
  - src/bootstrap/scheduler_init.py：调度器管理
  - src/bootstrap/router_registry.py：统一路由注册（支持 API 版本控制）
  - src/shared/core/：共享基础设施（认证、缓存、日志、中间件等）
"""

import sys

# [WARN] 阻止生成 .pyc 缓存文件（入口统一设置，确保无论哪个模块先被导入都生效）
sys.dont_write_bytecode = True

import os

# 确保项目根目录和 backend 目录都在 path 中
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND = os.path.dirname(os.path.abspath(__file__))
for _p in (_ROOT, _BACKEND):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# 加载环境变量（.env.local 优先级最高，会覆盖 .env）
# 优先加载 backend/ 目录的 .env（包含 TENCENT_SECRET_ID/GROQ_API_KEY/AI_CLASSIFIER_ENGINE 等）
# 然后加载项目根的 .env（可覆盖 backend 配置）
try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(_BACKEND, ".env.local"), override=True)
    load_dotenv(os.path.join(_BACKEND, ".env"), override=False)
    load_dotenv(os.path.join(_ROOT, ".env.local"), override=True)
    load_dotenv(os.path.join(_ROOT, ".env"), override=False)
except ImportError:
    import warnings

    warnings.warn("python-dotenv 未安装，无法加载 .env 文件。建议安装: pip install python-dotenv")

# ── 日志配置（必须在其他模块导入之前）─────────────────────────────────────────
from backend.src.shared.core.config import settings  # noqa: E402
from backend.src.shared.core.structured_logging import configure_logging, configure_uvicorn_access  # noqa: E402

configure_logging()
if settings.IS_PRODUCTION:
    configure_uvicorn_access()

# ── 创建应用 ──────────────────────────────────────────────────────────────────
from backend.src.bootstrap.app_factory import create_app  # noqa: E402

app = create_app()

# ── 导出常用对象供外部使用 ────────────────────────────────────────────────────
__all__ = ["app"]
