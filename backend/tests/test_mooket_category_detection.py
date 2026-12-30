"""牧集全品类入口分类识别回归测试。

真实详情页没有分类 Tab，牛/猪/禽是左侧树的 level=0 节点；
此前只扫 Tab 导致「全品类」按钮仅爬牛肉后即结束。
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import NamedTuple

import pytest

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket import mooket_crawler
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_page_crawler import (
    MooketPageCrawlerMixin,
)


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


class _Node(NamedTuple):
    level: str
    text: str
    sku: str = ""


class VirtualScrollFakePage:
    """模拟虚拟滚动树：DOM 只渲染 [scrollTop, scrollTop+viewport) 窗口内的节点。

    节点随滚动被"回收重建"，用于验证全树滚动收集能拿回完整目录。
    """

    def __init__(self, nodes: list[_Node], viewport: int = 3) -> None:
        self.nodes = nodes
        self.viewport = viewport
        self.scroll_top = 0.0

    @property
    def _max_top(self) -> float:
        return float(max(0, len(self.nodes) - self.viewport))

    def _window_nodes(self) -> list[dict]:
        start = int(self.scroll_top)
        window = self.nodes[start : start + self.viewport]
        rendered = [
            {
                "domIndex": start + i,
                "level": n.level,
                "text": n.text,
                "sku": n.sku,
                "expanded": False,
            }
            for i, n in enumerate(window)
        ]
        # 复刻 _TREE_SCOPE_FN：先找目标 level-0 根节点，再收集到下一个 level-0 为止
        root_idx = next(
            (i for i, n in enumerate(rendered) if n["level"] == "0" and "牛" in n["text"]),
            -1,
        )
        if root_idx < 0:
            return []
        scoped = []
        for n in rendered[root_idx + 1 :]:
            if n["level"] == "0":
                break
            scoped.append(n)
        return scoped

    async def evaluate(self, script: str, arg=None):
        if "scrollTop = top" in script:
            self.scroll_top = float(min(max(0.0, float(arg)), self._max_top))
            return None
        if "scrollTop += delta" in script:
            self.scroll_top = float(min(self.scroll_top + float(arg), self._max_top))
            return self.scroll_top
        if "scrollHeight" in script:
            return self.scroll_top >= self._max_top
        if "return t ? t.scrollTop : -1" in script:
            return self.scroll_top
        if "cat" in script:
            # _TREE_WINDOW_FN：窗口节点 + 窗口内分类归属（最近 level-0 前驱）
            start = int(self.scroll_top)
            cat = None
            out = []
            for n in self.nodes[start : start + self.viewport]:
                if n.level == "0":
                    cat = n.text
                out.append(
                    {
                        "level": n.level,
                        "text": n.text,
                        "sku": n.sku,
                        "cat": n.text if n.level == "0" else cat,
                    }
                )
            return out
        if "domIndex" in script:
            return self._window_nodes()
        return []


def test_build_origin_sku_map_groups_by_tree_order():
    """产地 -> SKU 归属按树顺序回放：level=1 开启分组，其后 level=2 归属该产地。"""
    nodes = [
        {"level": "1", "text": "巴西", "sku": "", "scroll_top": 0},
        {"level": "2", "text": "草饲-牛腩", "sku": "SKU1", "scroll_top": 120},
        {"level": "2", "text": "谷饲-西冷", "sku": "SKU2", "scroll_top": 160},
        {"level": "1", "text": "美国", "sku": "", "scroll_top": 400},
        {"level": "2", "text": "谷饲SELECT-胸腹肋条", "sku": "SKU3", "scroll_top": 480},
    ]
    mapping = MooketPageCrawlerMixin._build_origin_sku_map(nodes)
    assert set(mapping.keys()) == {"巴西", "美国"}
    assert set(mapping["巴西"].keys()) == {"SKU1", "SKU2"}
    assert mapping["美国"]["SKU3"] == 480.0


def test_build_origin_sku_map_ignores_sku_before_any_origin():
    nodes = [{"level": "2", "text": "孤儿叶子", "sku": "SKU9", "scroll_top": 0}]
    assert MooketPageCrawlerMixin._build_origin_sku_map(nodes) == {}


@pytest.mark.asyncio()
async def test_collect_full_scoped_nodes_recovers_all_nodes_under_virtual_scroll(crawler):
    """单次快照只含渲染窗口（牛 3000+ SKU 只见 ~42 个）；滚动收集必须拿回完整目录。"""
    page = VirtualScrollFakePage(
        [
            _Node("0", "牛"),
            _Node("1", "巴西"),
            _Node("2", "草饲-牛腩", "SKU1"),
            _Node("2", "谷饲-西冷", "SKU2"),
            _Node("1", "美国"),
            _Node("2", "谷饲SELECT-胸腹肋条", "SKU3"),
        ],
        viewport=3,
    )
    # 单次快照（不滚动）只能看到窗口内的巴西 + SKU1
    snapshot = await crawler._scoped_tree_nodes(page, "牛")
    assert [n["sku"] for n in snapshot if n["level"] == "2"] == ["SKU1"]

    full_nodes = await crawler._collect_full_scoped_nodes(page, "牛")
    skus = [n["sku"] for n in full_nodes if n["level"] == "2"]
    assert skus == ["SKU1", "SKU2", "SKU3"]

    mapping = crawler._build_origin_sku_map(full_nodes)
    assert set(mapping.keys()) == {"巴西", "美国"}
    assert set(mapping["巴西"].keys()) == {"SKU1", "SKU2"}
    assert set(mapping["美国"].keys()) == {"SKU3"}
