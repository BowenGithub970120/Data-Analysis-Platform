"""牧集全品类入口分类识别回归测试。

真实详情页没有分类 Tab，牛/猪/禽是左侧树的 level=0 节点；
此前只扫 Tab 导致「全品类」按钮仅爬牛肉后即结束。
"""

from __future__ import annotations

import asyncio
import contextlib

import pytest

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket import mooket_crawler


class FakePage:
    def __init__(self, entries: list[str]) -> None:
        self.entries = entries
        self.last_arg: object = None
        self.last_script: str = ""

    async def evaluate(self, script: str, arg=None):
        self.last_arg = arg
        self.last_script = script
        if "arco-tree-node" in script and "domIndex" in script:
            return [
                {"domIndex": 1, "level": "1", "text": "巴西", "sku": "", "expanded": False},
                {"domIndex": 2, "level": "2", "text": "草饲-牛腩", "sku": "SKU1", "expanded": False},
            ]
        return list(self.entries)


@pytest.fixture()
def crawler(monkeypatch, tmp_path):
    monkeypatch.setattr(mooket_crawler, "init_db", lambda *a, **k: None)
    monkeypatch.setattr(mooket_crawler, "get_db_path", lambda name: str(tmp_path / name))
    instance = mooket_crawler.MooketCrawler()
    yield instance
    with contextlib.suppress(RuntimeError):
        loop = asyncio.get_event_loop_policy().get_event_loop()
        if loop is not None and loop.is_closed():
            asyncio.set_event_loop(None)


@pytest.mark.asyncio()
async def test_detect_categories_from_level0_tree_nodes(crawler):
    """页面无 Tab、只有 level-0 树节点时，按 牛→猪→禽 固定顺序返回全部三类。"""
    page = FakePage(["禽", "牛", "猪"])
    assert await crawler._detect_categories(page) == ["牛", "猪", "禽"]


@pytest.mark.asyncio()
async def test_detect_categories_from_tabs(crawler):
    page = FakePage(["牛肉", "猪肉", "禽肉"])
    assert await crawler._detect_categories(page) == ["牛肉", "猪肉", "禽肉"]


@pytest.mark.asyncio()
async def test_detect_categories_fallback_and_unknown(crawler):
    assert await crawler._detect_categories(FakePage([])) == ["牛"]
    assert await crawler._detect_categories(FakePage(["行情", "资讯"])) == ["行情", "资讯"]


@pytest.mark.asyncio()
async def test_scoped_tree_nodes_uses_target_category(crawler):
    page = FakePage([])
    nodes = await crawler._scoped_tree_nodes(page, "猪")
    assert page.last_arg == "猪"
    # Playwright 会把 script 作为函数、把 arg 作为首个形参传入；
    # 写成 "(fn)(target)" 会让 target 在 evaluate 作用域未定义（ReferenceError）。
    assert page.last_script.strip().startswith("((target) =>")
    assert not page.last_script.rstrip().endswith(")(target)")
    assert len(nodes) == 2
    assert nodes[0]["domIndex"] == 1
