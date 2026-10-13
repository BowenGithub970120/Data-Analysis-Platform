"""backend 级 pytest 配置：数据目录隔离（**为什么这个文件必须存在**）。

背景（2026-10-13 实测发现）
--------------------------
``backend/tests/conftest.py`` 顶部会把 ``ART_DATA_DIR`` 指到临时目录，让测试
进程**根本无法写生产库**。但它只作用于 ``backend/tests/**``：pytest 的
``confcutdir`` 默认等于 rootdir，而当参数是 ``backend/src/apps/...`` 时，
rootdir 解析到 ``backend/``（该目录下有 pyproject.toml），于是
``backend/tests/conftest.py`` **根本不会被加载** —— ``ART_DATA_DIR`` 为空，
settings 落回真实的 ``data/`` 目录。

后果不是理论风险：已入库的 13 个 app 契约测试此前一路绿灯，但那是因为它们
**读写的是生产库**（表都在）。手动把它们放到临时数据目录下一跑，立刻大面积
``no such table``。绿灯 ≠ 合规，与 B08a（门禁在跑、覆盖为 0）同款。

本文件把同一段隔离逻辑提到 ``backend/`` 层，使**任何**入口
（``pytest backend`` / ``pytest backend/src/apps/<x>`` / 单跑一个文件）
都先完成隔离。``tests/conftest.py`` 里的那段保留：它由
``if not os.environ.get("ART_DATA_DIR")`` 守卫，已设置时自动空转，二者不冲突。

与生产库的三道防线
------------------
1. 本文件：导入任何项目模块**之前**设 ``ART_DATA_DIR``；
2. ``tests/conftest.py`` 的 ``_guard_production_db``：会话前后清理污染表；
3. ``shared/testing/schema.py`` 的 ``ensure_test_schema``：建表前断言数据目录
   不是生产 ``data/``，否则拒绝执行。
"""

import os
import sys
import tempfile
from pathlib import Path

# ── 数据目录重定向（必须在导入任何项目模块之前）─────────────────────────────
if not os.environ.get("ART_DATA_DIR"):
    os.environ["ART_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="art_test_data_")))

# ── 路径设置（必须在导入任何项目模块之前）────────────────────────────────────
# backend/conftest.py → parent = 项目根目录
_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

_src_path = _project_root / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))
