"""crawler app 测试目录的公共钩子。

本文件放在 ``apps/crawler/`` 层（而非 ``apps/crawler/tests/``），因为 crawler 的测试
分散在多个子目录：
    apps/crawler/tests/
    apps/crawler/cattle_global/tests/
    apps/crawler/cattle_global/shipping/tests/
只标其中一处会漏掉另外两处。
"""

import os

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))


def pytest_collection_modifyitems(config, items):
    """把 **crawler 子树下** 的全部测试标记为 slow。

    ⚠️ 必须按路径过滤：``pytest_collection_modifyitems`` 是**会话级**钩子，
    即使写在子目录的 conftest 里，``items`` 也是整个会话收集到的全部用例。
    不加过滤直接对 items 打标记，会把整个测试套件都标成 slow
    （实测：9398 个用例全部 deselected、一个都不跑）。这个坑很隐蔽 ——
    套件不报错，只是"静默地什么都不执行"。

    为什么整子树标 slow：这些用例大量依赖**真实网络 / 真实 Chrome / 真实库文件**：
      · test_http_error_handling  真实 HTTP 重试与超时
      · test_wasde_concurrent     asyncio 并发抓取
      · test_yfinance_guard       yfinance 真实请求
      · test_adapters (shipping)  BDI/BDTI 真实网页解析
      · business_crawler/.../test_chromedriver_version_fix  Chrome/chromedriver 探测
      · test_whitelist_auto_expire / test_data_integrity    依赖真实库内容

    2026-09-25 实测：把它们纳入默认套件后，耗时 3:49 → **22:55**，且结果取决于
    网络与机器环境（网络抖动会伪装成测试失败）。

    默认不跑；需要时用：
        pytest -m slow                                    # 只跑 slow
        pytest -m "slow or not slow"                      # 全量
        python backend/scripts/weekly_check.py --tests     # 巡检跑全量
    """
    for item in items:
        path = getattr(item, "fspath", None)
        if path is None or not os.path.abspath(str(path)).startswith(_HERE):
            continue
        item.add_marker(pytest.mark.slow)
