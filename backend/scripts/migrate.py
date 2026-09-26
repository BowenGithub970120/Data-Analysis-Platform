#!/usr/bin/env python3
"""迁移 CLI（G02 / ADR-036）。默认 **dry-run**，只有 ``--apply`` 才写库。

    python backend/scripts/migrate.py --status                     # 只读状态
    python backend/scripts/migrate.py                              # 空跑：显示将要执行什么
    python backend/scripts/migrate.py --apply --db app/unified     # 真正执行（写入口唯一）

⚠️ 这个脚本**不会**、也不应该被任何启动路径调用（自动迁移是禁止的，见 runner 的
``check_not_auto_wired``）。它只在你手动敲命令时运行。

实现全部在 ``backend/src/db/migrations/runner.py``；本文件只是让它可被
``backend/scripts/`` 下的脚本惯例发现（与 backup_sqlite.py / weekly_check.py 一致）。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.src.db.migrations.runner import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
