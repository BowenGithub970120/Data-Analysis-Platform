"""牧集 Arco 树虚拟滚动适配 Mixin。

目标页树为虚拟滚动：DOM 只渲染视口内节点，且节点随滚动被回收重建。
这里集中提供全树滚动收集、按文本实时定位/展开产地、滚动到 SKU 等方法，
供 MooketPageCrawlerMixin 继承，避免单文件超过 800 行门禁。
要求宿主类提供: self._log(), self._log_interrupted(), self._is_interrupted(), self.stop_flag。
"""

import asyncio

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_tree_js import (
    _CLICK_SCOPED_ORIGIN_FN,
    _ORIGIN_LEAF_SKUS_FN,
    _TREE_AT_BOTTOM_FN,
    _TREE_SCROLL_BY_FN,
    _TREE_SCROLL_TO_FN,
    _TREE_SCROLL_TOP_FN,
    _TREE_WINDOW_FN,
)


class MooketTreeScrollMixin:
    async def _collect_full_scoped_nodes(self, page, target_category: str) -> list[dict]:
        """滚动整棵分类子树，增量收集完整节点集（虚拟滚动兜底）。

        目标页 Arco 树为虚拟滚动：DOM 里永远只有渲染窗口内的节点（牛 3000+ SKU
        单次快照只见 ~42 个），且节点随滚动被回收重建、domIndex 不稳定。
        这里逐段滚动，用 _TREE_WINDOW_FN 读取窗口节点并按 (level, text, sku) 去重
        合并；分类归属跨滚动步持续追踪（滚过根节点后窗口内不再有 level-0），
        直到滚到底且连续两轮无新节点。每个节点记录首次出现时的 scrollTop，
        供后续把树滚回去定位。
        """
        collected: dict[tuple, dict] = {}
        try:
            await page.evaluate(_TREE_SCROLL_TO_FN, 0)
            await asyncio.sleep(0.4)
        except Exception as e:
            if self._is_interrupted(e):
                self._log_interrupted("滚动分类树", e)
                return []
            self._log(f"滚动分类树失败: {e}")
            return []

        target = (target_category or "").strip()
        current_cat = ""
        saw_level0 = False
        last_top = -1.0
        stale_rounds = 0
        for _ in range(200):
            if self.stop_flag:
                break
            try:
                window_nodes = await page.evaluate(_TREE_WINDOW_FN)
                top = await page.evaluate(_TREE_SCROLL_TOP_FN)
            except Exception as e:
                if self._is_interrupted(e):
                    self._log_interrupted("滚动分类树", e)
                    break
                self._log(f"滚动收集树节点失败: {e}")
                break

            new_count = 0
            for node in window_nodes:
                if node.get("level") == "0":
                    saw_level0 = True
                    current_cat = node.get("text") or ""
                    continue
                if node.get("cat"):
                    current_cat = node["cat"]
                if saw_level0 and current_cat != target:
                    continue
                key = (node.get("level"), node.get("text"), node.get("sku") or "")
                if key not in collected:
                    node["scroll_top"] = top
                    collected[key] = node
                    new_count += 1

            if new_count == 0 and abs(top - last_top) < 1:
                stale_rounds += 1
                if stale_rounds >= 2:
                    break
            else:
                stale_rounds = 0
            last_top = top

            try:
                scrolled = await page.evaluate(_TREE_SCROLL_BY_FN, 400)
            except Exception as e:
                if self._is_interrupted(e):
                    self._log_interrupted("滚动分类树", e)
                    break
                self._log(f"滚动分类树失败: {e}")
                break
            if scrolled < 0:
                break
            await asyncio.sleep(0.35)

        return list(collected.values())

    @staticmethod
    def _build_origin_sku_map(nodes: list[dict]) -> dict[str, dict[str, float]]:
        """按树顺序回放节点，恢复 产地 -> {SKU: 首次出现 scrollTop}。

        防串产地的白名单真源：level=1 开启新产地分组，其后 level=2 叶子归属该产地。
        """
        mapping: dict[str, dict[str, float]] = {}
        current = ""
        for node in nodes:
            level = node.get("level")
            text = (node.get("text") or "").strip()
            if level == "1" and text:
                current = text
                mapping.setdefault(current, {})
            elif level == "2" and current:
                sku = (node.get("sku") or "").strip()
                if sku:
                    mapping[current][sku] = float(node.get("scroll_top") or 0.0)
        return mapping

    async def _expand_origin_and_read_skus(
        self, page, target_category: str, origin_name: str, hint_top: float | None = None
    ) -> tuple[set[str], bool]:
        """实时定位产地 -> 确保展开 -> 读取其叶子 SKU 白名单。

        产地叶子默认折叠且展开存在异步渲染；再次点击已展开的产地反而会折叠，
        所以先读、为空再点标题、再不行点展开箭头兜底。全程按文本定位，不依赖下标。
        """
        payload = {"target": target_category, "text": origin_name}

        async def read_skus() -> set[str]:
            raw = await page.evaluate(_ORIGIN_LEAF_SKUS_FN, payload)
            return {sku for sku in raw if sku}

        async def click_part(part: str) -> bool:
            return bool(await page.evaluate(_CLICK_SCOPED_ORIGIN_FN, {**payload, "part": part}))

        try:
            skus = await read_skus()
            if not skus and hint_top is not None:
                await page.evaluate(_TREE_SCROLL_TO_FN, hint_top)
                await asyncio.sleep(0.4)
                skus = await read_skus()
            if skus:
                return skus, True

            if not await click_part("title"):
                return set(), False
            for _ in range(10):
                if self._is_interrupted():
                    return set(), False
                await asyncio.sleep(0.5)
                skus = await read_skus()
                if skus:
                    return skus, True

            # 兜底：点展开箭头（避免标题点击把已展开节点折叠后卡住）
            if await click_part("switcher"):
                for _ in range(10):
                    if self._is_interrupted():
                        return set(), False
                    await asyncio.sleep(0.5)
                    skus = await read_skus()
                    if skus:
                        return skus, True
            return set(), True
        except Exception as e:
            if self._is_interrupted(e):
                self._log_interrupted("展开产地", e)
                return set(), False
            self._log(f"  展开产地 '{origin_name}' 失败: {e}")
            return set(), False

    async def _ensure_sku_node_visible(self, page, sku_code: str, hint_scroll_top: float | None = None) -> bool:
        """确保 SKU 节点已进入虚拟滚动渲染窗口；必要时先跳到提示位置再逐步滚动查找。"""
        selector = f".detail-left .arco-tree-node[packagecode='{sku_code}']"
        loc = page.locator(selector)
        try:
            if await loc.count() > 0:
                return True
            if hint_scroll_top is not None and hint_scroll_top >= 0:
                await page.evaluate(_TREE_SCROLL_TO_FN, hint_scroll_top)
                await asyncio.sleep(0.4)
                if await loc.count() > 0:
                    return True
            for _ in range(80):
                await page.evaluate(_TREE_SCROLL_BY_FN, 400)
                await asyncio.sleep(0.3)
                if await loc.count() > 0:
                    return True
                if await page.evaluate(_TREE_AT_BOTTOM_FN):
                    break
            return await loc.count() > 0
        except Exception as e:
            if self._is_interrupted(e):
                self._log_interrupted("定位 SKU 节点", e)
                return False
            self._log(f"定位 SKU 节点失败: {e}")
            return False
