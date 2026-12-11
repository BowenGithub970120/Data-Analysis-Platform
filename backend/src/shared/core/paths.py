"""单一路径锚点 —— 全仓库唯一允许推算仓库/后端目录的地方。

背景（2026-09-23 修复）
----------------------
顶层 vendored 包（industry_news_crawler / business_crawler / backtrader_engine 等）从
``backend/<pkg>/`` 迁入 ``backend/src/apps/<pkg>/`` 后，模块相对仓库根的深度 +2，
于是所有基于 ``__file__`` 的 ``os.path.dirname(...)N`` / ``Path(__file__).parents[N]``
推算**静默指向错误目录**，典型症状：

* ``_env_dir = Path(__file__).parent.parent  # backend/`` 实际解析到
  ``backend/src/apps`` → ``backend/.env`` / ``.env.local`` 根本没被加载（翻译密钥等丢失）
* ``BASE_DIR = dirname(dirname(_CRAWLER_DIR))`` 实际解析到 ``backend/src``
  → 数据库降级路径指向不存在的 ``backend/src/data``
* ``_PROJECT_ROOT = dirname×3`` 实际解析到 ``backend/src/apps``
  → 子进程脚本目录 / PYTHONPATH 计算错误

这类问题**不会抛异常**（因为大量写法是 ``if p.exists(): load(...)``），
只会静默降级到默认值，是本次迁移引入的最危险的缺陷类别。

决策
----
* 本模块是唯一真相点，其余位置一律从此处导入，**禁止再自行用 ``__file__`` 推算**。
* 迁移/移动文件不会再影响本模块（锚点基于本文件位置，本文件不参与 app 迁移）。
* 配套门禁：``backend/scripts/architecture_gate.py`` 检查「``__file__`` + ≥2 层
  dirname/parent」的新增写法。

用法
----
    from backend.src.shared.core.paths import BACKEND_DIR, DATA_DIR, PROJECT_ROOT
"""

from __future__ import annotations

from pathlib import Path

# 本文件位于 backend/src/shared/core/paths.py
# parents[0]=core  [1]=shared  [2]=src  [3]=backend  [4]=仓库根
_BACKEND_SRC_SHARED_CORE = Path(__file__).resolve()

#: backend/ 目录（.env、cache_config.json、requirements.txt 所在）
BACKEND_DIR: Path = _BACKEND_SRC_SHARED_CORE.parents[3]

#: backend/src/ 目录
BACKEND_SRC_DIR: Path = _BACKEND_SRC_SHARED_CORE.parents[2]

#: 仓库根（Data-analysis），data/ 与 scripts/ 位于此
PROJECT_ROOT: Path = _BACKEND_SRC_SHARED_CORE.parents[4]

# ── 环境变量文件（按优先级：backend/.env → backend/.env.local → 仓库根/.env.local）
ENV_FILE: Path = BACKEND_DIR / ".env"
ENV_LOCAL_FILE: Path = BACKEND_DIR / ".env.local"
ROOT_ENV_LOCAL_FILE: Path = PROJECT_ROOT / ".env.local"

#: 依次尝试加载的环境变量文件（保持与 industry_news_crawler 原语义一致）
ENV_FILES: tuple[Path, ...] = (ENV_FILE, ENV_LOCAL_FILE, ROOT_ENV_LOCAL_FILE)

# ── 数据目录（仓库根/data）
DATA_DIR: Path = PROJECT_ROOT / "data"
DATA_APP_DIR: Path = DATA_DIR / "app"
DATA_CRAWLER_DIR: Path = DATA_DIR / "crawler"
DATA_CATTLE_GLOBAL_DIR: Path = DATA_DIR / "cattle_global"

#: 日志目录
LOGS_DIR: Path = PROJECT_ROOT / "logs"

#: 仓库根 scripts/（industry_news_crawler 子进程脚本落盘位置）
SCRIPTS_DIR: Path = PROJECT_ROOT / "scripts"

#: 缓存配置文件（backend/cache_config.json）
CACHE_CONFIG_FILE: Path = BACKEND_DIR / "cache_config.json"

__all__ = [
    "BACKEND_DIR",
    "BACKEND_SRC_DIR",
    "CACHE_CONFIG_FILE",
    "DATA_APP_DIR",
    "DATA_CATTLE_GLOBAL_DIR",
    "DATA_CRAWLER_DIR",
    "DATA_DIR",
    "ENV_FILE",
    "ENV_FILES",
    "ENV_LOCAL_FILE",
    "LOGS_DIR",
    "PROJECT_ROOT",
    "ROOT_ENV_LOCAL_FILE",
    "SCRIPTS_DIR",
]
