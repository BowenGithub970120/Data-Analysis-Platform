"""
牧集爬虫 - 页面爬取 Mixin
包含 _ensure_category_tab、_crawl_all_origins_products、_expand_category_origin_nodes、
_extract_tree_products、_extract_current_table_prices、_crawl_prices_by_products
"""

import asyncio
import logging

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    describe_exception,
    is_interruption_error,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_tree_scroll_mixin import (
    _TREE_SCROLL_TO_FN,
    MooketTreeScrollMixin,
)
from backend.src.apps.business_crawler.infrastructure.stealth_utils import human_click, jitter

logger = logging.getLogger(__name__)

# 限定在目标 level=0 分类子树内取节点；arco-tree 以扁平 DOM 呈现，
# 同一 level-0 后的 level-1/level-2 节点直到下一个 level-0 为止均属于该分类。
# 返回 domIndex 供 locator.nth() 精确点击，避免跨分类混入上一个分类的产地。
_TREE_SCOPE_FN = """(target) => {
  const all = Array.from(document.querySelectorAll('.detail-left .arco-tree-node'));
  const rootIdx = all.findIndex(n =>
    n.getAttribute('data-level') === '0' &&
    (n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '').includes(target)
  );
  if (rootIdx < 0) return [];
  const scoped = [];
  for (let i = rootIdx + 1; i < all.length; i++) {
    if (all[i].getAttribute('data-level') === '0') break;
    scoped.push(all[i]);
  }
  return scoped.map(n => ({
    domIndex: all.indexOf(n),
    level: n.getAttribute('data-level') || '',
    text: n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '',
    sku: n.getAttribute('packagecode') || '',
    expanded: n.classList.contains('arco-tree-node-expanded') ||
              n.classList.contains('arco-tree-node-selected')
  }));
}"""


class MooketPageCrawlerMixin(MooketTreeScrollMixin):
    """页面爬取方法混入类，供 MooketCrawler 继承使用。
    要求宿主类提供: self._log(), self._retry(), self.product_category,
    self.stop_flag, self.CATEGORY_FULL_MAP, self._clean_text(), self._to_float(),
    self._normalize_mmdd(), self._split_feeding_product().
    """

    def _is_interrupted(self, exc: BaseException | None = None) -> bool:
        """是否处于中断状态：已收到停止信号，或异常本身来自浏览器/页面被关闭。

        中断后继续在一个已失效的 page 上反复 evaluate/click，只会刷出一串
        `Target closed` 错误行，因此各循环的兜底逻辑据此提前收尾。
        """
        return bool(getattr(self, "stop_flag", False)) or is_interruption_error(exc)

    def _log_interrupted(self, stage: str, exc: BaseException | None = None) -> None:
        self._log(f"[{stage}] 检测到爬虫已中断（{describe_exception(exc) or '已收到停止信号'}），停止后续页面操作")

    async def _scoped_tree_nodes(self, page, target_category: str) -> list[dict]:
        """读取指定分类子树下的节点（含 domIndex），隔离不同分类的产地与产品。"""
        try:
            return await page.evaluate(
                f"({_TREE_SCOPE_FN})",
                (target_category or "").strip(),
            )
        except Exception as e:
            if self._is_interrupted(e):
                self._log_interrupted("读取分类树", e)
                return []
            self._log(f"读取分类树失败: {e}")
            return []

    async def _ensure_category_tab(self, page):
        """
        点击分类 Tab（如"牛肉"/"猪肉"），确保页面只加载目标分类的数据。
        策略1：点击页面 Tab 切换分类（Tab 文字可能是"牛肉"/"猪肉"，而 product_category 是"牛"/"猪"）
        策略2：如果没有 Tab，直接点击树中的分类节点（level=0）
        self.product_category 为空时跳过（爬取全部）。
        """
        if not self.product_category:
            self._log("未指定分类，将爬取全部分类")
            return

        target = self.product_category.strip()
        self._log(f"准备切换到分类: {target}")

        # 已请求停止时不再触碰 page：此时浏览器可能已经被 stop() 关掉了
        if self.stop_flag:
            self._log_interrupted("切换分类")
            return

        tab_clicked = False

        # ── 策略1：尝试点击分类 Tab ──────────────────────────────
        try:
            tab_nodes = await page.evaluate(
                """(target) => {
                  const selectors = [
                    '.arco-tabs-tab',
                    '.arco-tabs-nav-tab-list .arco-tabs-tab',
                    '[role="tab"]',
                  ];
                  const seen = new Set();
                  for (const sel of selectors) {
                    const tabs = Array.from(document.querySelectorAll(sel));
                    for (let i = 0; i < tabs.length; i++) {
                      const text = (tabs[i].textContent || '').trim();
                      if (text.includes(target) && !seen.has(text)) {
                        seen.add(text);
                        return [{ text, index: i, selector: sel }];
                      }
                    }
                  }
                  return [];
                }""",
                target,
            )

            if tab_nodes:
                node = tab_nodes[0]
                sel = node["selector"]
                idx = node["index"]
                tab_text = node["text"]
                try:
                    await page.locator(sel).nth(idx).click()
                    self._log(f"已点击分类 Tab [{tab_text}]（第{idx}个 {sel}）")
                    tab_clicked = True
                except Exception as e:
                    self._log(f"点击 Tab [{tab_text}] 失败: {e}")
        except Exception as e:
            if self._is_interrupted(e):
                self._log_interrupted("切换分类", e)
                return
            self._log(f"查找分类 Tab 失败: {e}")

        if self.stop_flag:
            self._log_interrupted("切换分类")
            return

        # ── 策略2：点击树中的分类节点（level=0）────────────────────
        if not tab_clicked:
            try:
                self._log("未找到 Tab，尝试点击树分类节点（level=0）")
                matched_nodes = await page.evaluate(
                    """(target) => {
                      const level0 = Array.from(document.querySelectorAll('.detail-left .arco-tree-node[data-level="0"]'));
                      const result = [];
                      for (let i = 0; i < level0.length; i++) {
                        const text = level0[i].querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                        if (text.includes(target)) {
                          result.push({ text, index: i });
                        }
                      }
                      return result;
                    }""",
                    target,
                )
                for m in matched_nodes:
                    try:
                        await page.locator('.detail-left .arco-tree-node[data-level="0"]').nth(m["index"]).click()
                        self._log(f"已点击树分类节点 [{m['text']}]（第{m['index']}个）")
                        tab_clicked = True
                        break
                    except asyncio.CancelledError:
                        raise
                    except Exception as _exc:
                        # 页面已失效（中断）时停止逐个重试，否则每个节点都会刷一条堆栈
                        if self._is_interrupted(_exc):
                            self._log_interrupted("点击树分类节点", _exc)
                            break
                        logger.debug("点击树分类节点失败: %s", _exc)
                        continue
            except Exception as e:
                self._log(f"点击树分类节点失败: {e}")

        if tab_clicked:
            await asyncio.sleep(jitter(2.0, 0.5))
            node_count = await page.locator(".detail-left .arco-tree-node").count()
            self._log(f"分类切换后树节点数量: {node_count}")

            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    const hasSwitcher = n.querySelector('.arco-tree-node-switcher') !== null;
                    const isSelected = n.classList.contains('arco-tree-node-selected');
                    result.push({ level, text: text.substring(0, 30), hasSwitcher, isSelected });
                  });
                  return result;
                }
                """
            )
            self._log(f"树结构详情: {tree_structure[:10]}")

            self._log(f"{target}分类：展开产地节点...")
            await self._expand_category_origin_nodes(page, target)
        else:
            self._log(f"未找到分类 '{target}'，将基于 DOM 过滤（可能不准确）")

    async def _crawl_all_origins_products(self, page, current_category: str) -> list[dict]:
        """
        切换所有产地节点，获取每个产地的产品数据。
        返回: 产品列表
        """
        all_products: list[dict] = []

        try:
            self._log("开始切换产地获取产品...")

            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    result.push({ level, text: text.substring(0, 30) });
                  });
                  return result;
                }
                """
            )
            self._log(f"当前树结构: {tree_structure}")

            async def read_scoped() -> list[dict]:
                return await self._scoped_tree_nodes(page, current_category)

            def scoped_origins(nodes: list[dict]) -> list[dict]:
                return [n for n in nodes if n.get("level") == "1" and n.get("text")]

            scoped: list[dict] = []
            for wait_round in range(10):
                await asyncio.sleep(0.5)
                scoped = await read_scoped()
                if scoped_origins(scoped):
                    self._log(f"产地节点已加载（第{wait_round + 1}次检查）")
                    break

            if not scoped_origins(scoped):
                self._log("未找到产地节点，尝试再次展开...")
                await self._expand_category_origin_nodes(page, current_category)
                for wait_round in range(10):
                    await asyncio.sleep(0.5)
                    scoped = await read_scoped()
                    if scoped_origins(scoped):
                        self._log(f"产地节点已加载（第{wait_round + 1}次检查）")
                        break

            origin_nodes = scoped_origins(scoped)
            if not origin_nodes:
                self._log("未找到产地节点，跳过产品爬取")
                return []

            origin_names = [n["text"] for n in origin_nodes]
            self._log(f"找到 {len(origin_names)} 个产地: {origin_names}")

            async def extract_current_products() -> list[dict]:
                nodes = await read_scoped()
                return [{"text": n["text"], "sku": n["sku"]} for n in nodes if n.get("level") == "2"]

            async def expand_and_extract(origin: dict) -> list[dict]:
                origin_name = origin["text"]
                try:
                    if origin.get("expanded"):
                        self._log(f"  产地 [{origin_name}] 已展开，直接读取")
                        nodes = await extract_current_products()
                        if nodes:
                            return nodes
                        for _ in range(6):
                            await asyncio.sleep(0.5)
                            nodes = await extract_current_products()
                            if nodes:
                                return nodes
                        return nodes

                    await page.locator(".detail-left .arco-tree-node").nth(origin["domIndex"]).click()
                    self._log(f"  已点击产地 [{origin_name}]")

                    for _ in range(10):
                        await asyncio.sleep(0.5)
                        nodes = await extract_current_products()
                        if nodes:
                            return nodes

                    return await extract_current_products()
                except Exception as e:
                    self._log(f"  展开产地 [{origin_name}] 失败: {e}")
                    return []

            for i, origin_name in enumerate(origin_names):
                if self.stop_flag:
                    self._log("收到停止信号，提前结束产品爬取")
                    break

                scoped_now = await read_scoped()
                origin = next(
                    (n for n in scoped_origins(scoped_now) if n["text"] == origin_name),
                    None,
                )
                if origin is None:
                    self._log(f"  未找到产地 [{origin_name}]，跳过")
                    continue

                nodes = await expand_and_extract(origin)
                self._log(f"  [{i + 1}/{len(origin_names)}] {origin_name}: {len(nodes)} 个产品")

                for node in nodes:
                    if self.stop_flag:
                        break
                    if node["sku"]:
                        feeding_mode, product_name = self._split_feeding_product(node["text"])
                        all_products.append(
                            {
                                "sku_code": node["sku"],
                                "data_source": "牧集数据",
                                "product_category": self.CATEGORY_FULL_MAP.get(current_category, current_category)
                                or "",
                                "origin": origin_name,
                                "feeding_mode": feeding_mode,
                                "product_name": product_name,
                            }
                        )

            unique = {}
            for item in all_products:
                unique[item["sku_code"]] = item

            # 虚拟滚动兜底：逐产地点击可能漏采未渲染子树，滚动全树补齐缺失 SKU
            full_nodes = await self._collect_full_scoped_nodes(page, current_category)
            current_origin = ""
            merged = 0
            for node in full_nodes:
                if node.get("level") == "1" and node.get("text"):
                    current_origin = node["text"]
                elif node.get("level") == "2" and node.get("sku"):
                    sku = node["sku"].strip()
                    if not sku or sku in unique:
                        continue
                    feeding_mode, product_name = self._split_feeding_product(node.get("text", ""))
                    unique[sku] = {
                        "sku_code": sku,
                        "data_source": "牧集数据",
                        "product_category": self.CATEGORY_FULL_MAP.get(current_category, current_category) or "",
                        "origin": current_origin,
                        "feeding_mode": feeding_mode,
                        "product_name": product_name,
                    }
                    merged += 1
            if merged:
                self._log(f"全树滚动补采 {merged} 个产品")

            self._log(f"产地切换完成：共 {len(unique)} 个产品")
            return list(unique.values())

        except Exception as e:
            if self._is_interrupted(e):
                # 中断属正常路径：不再记 "失败"，直接带着已抓到的部分返回
                self._log_interrupted("产地产品", e)
                return all_products
            self._log(f"获取产地产品失败: {e}")
            return []

    async def _expand_category_origin_nodes(self, page, target_category: str):
        """展开指定分类的产地节点。"""
        try:
            await asyncio.sleep(1.0)

            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    const hasSwitcher = !!n.querySelector('.arco-tree-node-switcher');
                    result.push({ level, text: text.substring(0, 20), hasSwitcher });
                  });
                  return result;
                }
                """
            )
            self._log(f"展开前树结构: {tree_structure}")

            scoped = await self._scoped_tree_nodes(page, target_category)
            origins = [n["text"] for n in scoped if n.get("level") == "1" and n.get("text")]
            if origins:
                self._log(f"分类 [{target_category}] 已找到 {len(origins)} 个产地节点: {origins}")
                return

            self._log(f"分类 [{target_category}] 未找到产地节点，尝试展开其 level=0 箭头...")
            try:
                root_idx = await page.evaluate(
                    """(target) => {
                      const nodes = Array.from(document.querySelectorAll('.detail-left .arco-tree-node[data-level="0"]'));
                      return nodes.findIndex(n =>
                        (n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '').includes(target)
                      );
                    }""",
                    target_category,
                )
                if root_idx is None or root_idx < 0:
                    self._log(f"未找到分类 [{target_category}] 的 level=0 节点")
                    return
                switcher = page.locator('.detail-left .arco-tree-node[data-level="0"] .arco-tree-node-switcher').nth(
                    root_idx
                )
                if await switcher.count() > 0:
                    await switcher.click()
                    self._log(f"已点击分类 [{target_category}] 的展开箭头")
                    await asyncio.sleep(1.0)
                    scoped = await self._scoped_tree_nodes(page, target_category)
                    origins = [n["text"] for n in scoped if n.get("level") == "1" and n.get("text")]
                    self._log(f"分类 [{target_category}] 展开后有 {len(origins)} 个 level=1 节点")
            except Exception as e:
                self._log(f"展开产地节点失败: {e}")

        except Exception as e:
            self._log(f"展开产地节点失败: {e}")

    async def _extract_tree_products(self, page) -> list[dict]:
        """读取树节点，按 data-level 顺序恢复'产地 -> SKU叶子节点'关系"""
        try:
            await page.wait_for_selector(".detail-left .arco-tree-node", timeout=10000)
        except asyncio.CancelledError:
            raise
        except Exception as _exc:
            if self._is_interrupted(_exc):
                self._log_interrupted("提取树产品", _exc)
                return []
            # 树没渲染出来是页面常态差异，记 debug 而不是 ERROR 堆栈
            logger.debug("等待树节点超时: %s", _exc)
            self._log("警告: 等待树节点超时")

        if self._is_interrupted():
            # wait_for_selector 超时后不应再对可能已失效的 page 做 evaluate
            self._log_interrupted("提取树产品")
            return []

        nodes = await page.evaluate(
            """
            () => {
              const list = Array.from(document.querySelectorAll('.detail-left .arco-tree .arco-tree-node'));
              return list.map((node) => {
                const level = Number(node.getAttribute('data-level') || '-1');
                const sku = node.getAttribute('packagecode') || '';
                const textEl = node.querySelector('.arco-tree-node-title-text div');
                const text = textEl ? textEl.textContent || '' : '';
                return { level, sku, text: text.replace(/\\s+/g, '').trim() };
              });
            }
            """
        )

        self._log(f"提取到 {len(nodes)} 个节点")

        products: list[dict] = []
        current_category = ""
        current_origin = ""

        for node in nodes:
            level = node.get("level", -1)
            text = self._clean_text(node.get("text", ""))
            sku = (node.get("sku") or "").strip()

            if level == 0:
                current_category = text
            elif level == 1:
                current_origin = text
            elif level == 2 and sku:
                if self.product_category and current_category != self.product_category:
                    continue
                feeding_mode, product_name = self._split_feeding_product(text)
                products.append(
                    {
                        "sku_code": sku,
                        "data_source": "牧集数据",
                        "product_category": self.CATEGORY_FULL_MAP.get(current_category, current_category) or "",
                        "origin": current_origin or "",
                        "feeding_mode": feeding_mode,
                        "product_name": product_name,
                    }
                )

        unique = {}
        for item in products:
            unique[item["sku_code"]] = item

        return list(unique.values())

    async def _extract_current_table_prices(self, page, sku_code: str) -> list[dict]:
        rows = await page.evaluate(
            """
            () => {
              const trs = Array.from(document.querySelectorAll('.market-table tbody tr'));
              return trs.map((tr) => {
                const tds = Array.from(tr.querySelectorAll('td'));
                if (tds.length < 5) return null;

                const getBold = (idx) => {
                  const el = tds[idx]?.querySelector('.bold');
                  return (el?.textContent || '').trim();
                };

                const factoryCode = getBold(0);
                const dateText = getBold(1);
                const priceType = getBold(2);
                const spotPrice = getBold(3);

                const wrap = tds[4].querySelector('.increase-price-wrap');
                const spans = wrap ? Array.from(wrap.querySelectorAll('span')) : [];
                const changeValue = spans.length > 0 ? (spans[0].textContent || '').trim() : '';
                const ratioEl = wrap ? wrap.querySelector('.adRatio') : null;
                const changeRatio = ratioEl ? (ratioEl.textContent || '').trim() : '';

                let compareDate = '';
                for (const s of spans) {
                  const txt = (s.textContent || '').trim();
                  if (txt.startsWith('较')) {
                    compareDate = txt.replace('较', '').trim();
                  }
                }

                return {
                  factory_code: factoryCode,
                  date_text: dateText,
                  price_type: priceType,
                  spot_price_text: spotPrice,
                  change_value_text: changeValue,
                  change_ratio_text: changeRatio,
                  compare_date_text: compareDate,
                };
              }).filter(Boolean);
            }
            """
        )

        prices: list[dict] = []
        for row in rows:
            prices.append(
                {
                    "sku_code": sku_code,
                    "factory_code": row.get("factory_code", "").strip(),
                    "date": self._normalize_mmdd(row.get("date_text", "")),
                    "supply_type": "现货",
                    "price_type": row.get("price_type", "").strip(),
                    "price": self._to_float(row.get("spot_price_text", "")),
                    "change_value": self._to_float(row.get("change_value_text", "")),
                    "change_ratio": self._to_float(row.get("change_ratio_text", "")),
                    "compare_date": self._normalize_mmdd(row.get("compare_date_text", "")),
                    "currency_type": "CNY",
                }
            )

        return prices

    async def _crawl_prices_by_products(self, page, products: list[dict]) -> list[dict]:
        """按产地分组爬取价格。"""
        all_prices: list[dict] = []

        by_origin: dict[str, list[dict]] = {}
        for product in products:
            origin = product.get("origin") or ""
            by_origin.setdefault(origin, []).append(product)

        origins = list(by_origin.keys())
        self._log(f"价格爬取：{len(origins)} 个产地，产品分布: {[(k, len(v)) for k, v in by_origin.items()]}")

        # 已请求停止 / 页面已失效时直接返回，避免对着死页面反复 evaluate
        if self._is_interrupted():
            self._log_interrupted("价格抓取")
            return all_prices

        # 只遍历当前分类子树下的产地，避免上一个分类仍展开导致产地索引错配
        full_category = products[0].get("product_category", "") if products else ""
        reverse_map = {v: k for k, v in self.CATEGORY_FULL_MAP.items()}
        target_category = reverse_map.get(full_category) or self.product_category or ""

        # 虚拟滚动下旧实现的两处缺陷（合并按钮后价格覆盖率骤降的根因）：
        # 1) 产地节点下标取自循环前的快照，SKU 点击使树滚动、节点被回收重建后
        #    domIndex 失效，后续产地点击错位 → 渲染窗口里是别的产地的子节点；
        # 2) 白名单取自单次 DOM 快照，而产地叶子默认折叠，快照里根本没有完整 SKU 集。
        # 改为：产地顺序从全树滚动收集而来（滚过根节点后窗口无 level-0，归属跨步追踪），
        # 每次点击前按 level+text 实时定位；白名单在点击展开该产地后即时读取其叶子。
        full_nodes = await self._collect_full_scoped_nodes(page, target_category)
        origin_names = [n["text"] for n in full_nodes if n.get("level") == "1" and n.get("text")]
        origin_top = {n["text"]: n.get("scroll_top") for n in full_nodes if n.get("level") == "1" and n.get("text")}
        if origin_names:
            self._log(f"全树收集完成：{len(full_nodes)} 个节点 / {len(origin_names)} 个产地")

        if not origin_names:
            # 兜底：全树滚动收集失败（页面异常/树不可滚动）时退回单次快照
            scoped = await self._scoped_tree_nodes(page, target_category)
            origin_names = [n["text"] for n in scoped if n.get("level") == "1" and n.get("text")]
            self._log(f"全树收集为空，退回单次快照：{len(origin_names)} 个产地")

        self._log(f"产地顺序: {origin_names}")

        await page.evaluate(_TREE_SCROLL_TO_FN, 0)
        await asyncio.sleep(1.0)

        processed_skus: set = set()
        total_idx = 0
        for origin_idx, origin_name in enumerate(origin_names):
            if self.stop_flag:
                self._log("收到停止信号，提前结束价格抓取")
                break

            origin_products = by_origin.get(origin_name, [])
            if not origin_products:
                continue

            self._log(f"切换产地 [{origin_idx}]: {origin_name}...")
            origin_skus, located = await self._expand_origin_and_read_skus(
                page, target_category, origin_name, origin_top.get(origin_name)
            )
            if not located:
                self._log(f"  未定位到产地节点 [{origin_name}]，跳过")
                continue
            await asyncio.sleep(jitter(0.5, 0.2))
            self._log(f"  {origin_name} 子树内 {len(origin_skus)} 个 SKU")

            for product in origin_products:
                if self.stop_flag:
                    self._log("收到停止信号，提前结束SKU价格抓取")
                    break
                sku_code = product["sku_code"]
                if sku_code in processed_skus:
                    continue
                if sku_code not in origin_skus:
                    self._log(f"  SKU={sku_code} 不在产地 [{origin_name}] 子树中，跳过")
                    continue

                # 虚拟滚动下目标节点可能不在渲染窗口：先滚到它再点击
                if not await self._ensure_sku_node_visible(page, sku_code):
                    self._log(f"  SKU={sku_code} 滚动后仍未渲染，跳过")
                    continue

                total_idx += 1
                processed_skus.add(sku_code)

                async def _click_and_parse(sku):
                    selector = f".detail-left .arco-tree-node[packagecode='{sku}'] .arco-tree-node-title"
                    await human_click(page, selector, timeout=5000)
                    await asyncio.sleep(jitter(0.8, 0.3))
                    return await self._extract_current_table_prices(page, sku)

                try:
                    prices = await self._retry(
                        lambda sku=sku_code: _click_and_parse(sku),
                        tries=3,
                        action_name=f"SKU[{sku_code}]点击解析",
                    )
                    all_prices.extend(prices)
                    self._log(f"[{total_idx}/{len(products)}] SKU={sku_code} 抓取价格 {len(prices)} 条")
                    # SKU 间随机等待，模拟正常用户浏览节奏（2~6 秒）
                    await asyncio.sleep(jitter(4.0, 2.0))
                except Exception as e:
                    if self._is_interrupted(e):
                        self._log_interrupted("SKU价格", e)
                        return all_prices
                    self._log(f"SKU={sku_code} 抓取失败，已跳过: {e}")

        return all_prices
