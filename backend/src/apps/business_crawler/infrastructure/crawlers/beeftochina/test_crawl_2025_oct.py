"""一次性采集脚本：爬取 2025 年 10 月工作日数据（跳过周末 + 国庆假期）。

⚠️ 这**不是测试**，尽管文件名以 ``test_`` 开头 —— 它没有任何断言或用例。
   2026-09-24 之前，pytest 收集它时会**在导入期直接启动一次真实 Selenium 爬取**
   （因为下面几行是模块级副作用），并且**在 ``backend/src/apps/business_crawler/data/app/``
   下造出一个 36KB 的影子库 market_prices.db**（真库在 ``data/app/``，784MB）。
   已用 ``if __name__ == "__main__"`` 隔离副作用；如需彻底消除误收集，
   后续可改名为 ``script_crawl_2025_oct.py``。

⚠️ 库路径原本用 ``os.path.dirname(__file__)`` + ``".."`` 链推算。ADR-033 之后
   顶层包迁入 ``backend/src/apps/``，目录深度 +2，于是「指到 data/app」变成了
   「指到本 app 包内的 data/app」——**写入「成功」但数据从未落真库，且不报错**。
   现改为使用唯一路径锚点 ``paths.DATA_APP_DIR``，并且**导入失败时直接退出**，
   不再退回路径推算（那样只会再次静默写错地方）。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from crawler import BeefToChinaCrawler


def _resolve_db_path() -> str:
    """用 ADR-033 的单一锚点解析库路径；**绝不退回 ``..`` 链推算**。"""
    try:
        from backend.src.shared.core.paths import DATA_APP_DIR
    except ImportError as exc:  # pragma: no cover - 手动运行时才会走到
        raise SystemExit(
            "无法导入路径锚点 backend.src.shared.core.paths。\n"
            "请在仓库根目录运行，例如：\n"
            f"    PYTHONPATH=. python {os.path.abspath(__file__)}\n"
            "（原实现用 '..' 链推算库路径，顶层包迁入 backend/src/apps 后深度 +2，"
            "会把数据静默写进影子库）"
        ) from exc
    return str(DATA_APP_DIR / "market_prices.db")


def main() -> None:
    crawler = BeefToChinaCrawler(db_path=_resolve_db_path())
    crawler._run_sync(start_date="2025-09-04", end_date="2025-09-05")


if __name__ == "__main__":
    main()
