import logging

logger = logging.getLogger(__name__)

"""
海关总署 CIFER 企业查询爬虫

数据来源: https://ciferquery.singlewindow.cn/
产品类别: 支持多类别爬取，默认 0101-牛肉产品
          可配置: 0101-牛肉产品, 0102-猪肉产品, 0103-羊肉产品, 18-水产品

字段说明（与目标网站原生字段一致）:
  序号 / 国家（地区）/ 产品类别 / 在华注册编号 /
  所在国家（地区）注册编号 / 企业名称 / 生产场所地址 /
  注册日期 / 注册有效期 / 状态

存储方式:
  - enterprise_name  → 企业名称
  - country          → 国家（地区）
  - product_category → 产品类别
  - register_no      → 在华注册编号（用于去重）
  - product_types    → JSON 字符串，含完整的扩展字段：
                       {seq_no, china_reg_no, local_reg_no, address,
                        register_date, valid_until}
  - status           → 状态
  - source           → '海关总署CIFER查询'

注意: 此爬虫不使用 Scrapy reactor,而是直接使用 Playwright 独立运行
"""

import json
import logging
import re
import time
from datetime import datetime

logger = logging.getLogger(__name__)

# ── CIFER 产品类别常量 ──────────────────────────────────────
CIFER_CATEGORIES = {
    "0101": "牛肉产品",
    "0102": "猪肉产品",
    "0103": "羊肉产品",
    "18": "水产品",
}

# 类别中文名映射（用于下拉匹配，CIFER 网站可能用简称）
# 网站实际选项格式: "0101-.牛肉产品", "0102-.猪肉产品", "0103-.羊肉产品", "18-水产品"
CIFER_CATEGORY_NAMES = {
    "0101": ["牛肉", "牛肉产品", "0101-牛肉产品", "0101-.牛肉产品"],
    "0102": ["猪肉", "猪肉产品", "0102-猪肉产品", "0102-.猪肉产品"],
    "0103": ["羊肉", "羊肉产品", "0103-羊肉产品", "0103-.羊肉产品"],
    "18": ["水产", "水产品", "18-水产品"],
}

# 默认爬取的类别（保持向后兼容）
DEFAULT_CATEGORIES = ["0101"]


class CiferQuerySpider:
    """CIFER 企业查询爬虫 - 使用 Playwright 浏览器自动化，支持多产品类别"""

    name = "cifer_query"
    source = "海关总署CIFER查询"
    category = "企业监听"

    TARGET_URL = "https://ciferquery.singlewindow.cn/"

    # 爬取配置
    HEADLESS = True  # 是否无头模式
    PAGE_INTERVAL = 2  # 翻页间隔（秒）
    TIMEOUT = 60  # 元素加载超时（秒）
    MAX_PAGES = None  # 全量爬取无上限（按实际总页数爬完为止）；测试时可传 max_pages=5
    PAGE_SIZE = 10  # CIFER 网站每页条数
    BATCH_COMMIT_SIZE = 1000  # 每累积多少条数据触发一次批量写入（防止超时丢失）

    def __init__(
        self,
        max_pages: int | None = None,
        progress_callback=None,
        categories: list[str] | None = None,
        category_commit_callback=None,
    ):
        """初始化爬虫

        Args:
            max_pages: 最大爬取页数,默认使用 self.MAX_PAGES
            progress_callback: 进度回调函数 (current_page, total_pages, status)
            categories: 要爬取的产品类别代码列表，如 ["0101", "0102", "0103", "18"]
                        默认 ["0101"]（仅牛肉产品，向后兼容）
            category_commit_callback: 批量写入回调，签名 (cat_code, cat_data_list, is_final)
                                      每 BATCH_COMMIT_SIZE 条或整个类别爬完后触发，
                                      避免超时丢失已爬取数据
        """
        self.max_pages = max_pages if max_pages is not None else self.MAX_PAGES
        self.all_data: list[dict] = []
        self.progress_callback = progress_callback
        self.categories = categories if categories else DEFAULT_CATEGORIES
        self.category_commit_callback = category_commit_callback
        # 过滤无效类别码
        self.categories = [c for c in self.categories if c in CIFER_CATEGORIES]
        if not self.categories:
            self.categories = DEFAULT_CATEGORIES
        # 记录每个类别的爬取状态
        self._category_results: dict[str, str] = {}  # cat_code -> "ok" | "skip" | "fail"
        # 各类别已提交的数据量（用于按批次写入）
        self._category_committed: dict[str, int] = {}  # cat_code -> committed_count

    def crawl(self) -> list[dict]:
        """执行爬取并返回数据（支持多产品类别）

        遍历 self.categories 中每个类别，逐一设置并爬取，最终合并去重。

        Returns:
            包含所有爬取数据的字典列表
        """
        try:
            import os as _os

            _os.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.error("[CIFER] 未安装 playwright，请先执行: pip install playwright && playwright install chromium")
            return []

        category_names = [CIFER_CATEGORIES.get(c, c) for c in self.categories]
        logger.info(f"[CIFER] 开始爬取 {self.TARGET_URL}")
        logger.info(f"[CIFER] 配置: headless={self.HEADLESS}, max_pages={self.max_pages}, categories={category_names}")

        self.all_data = []

        try:
            if self.progress_callback:
                self.progress_callback(0, 0, "initializing")

            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=self.HEADLESS,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                    ],
                )

                context = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/122.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1920, "height": 1080},
                    locale="zh-CN",
                )

                page = context.new_page()

                # 绕过自动化检测
                page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

                # ── Step 1: 打开页面 ──────────────────────────────────
                logger.info(f"[CIFER] 打开页面: {self.TARGET_URL}")
                if self.progress_callback:
                    self.progress_callback(0, 0, "opening")
                page.goto(self.TARGET_URL, timeout=self.TIMEOUT * 1000 * 3)
                page.wait_for_load_state("networkidle", timeout=self.TIMEOUT * 1000)
                time.sleep(3)
                logger.info(f"[CIFER] 页面标题: {page.title()}")

                # ── Step 2: 等待产品类别输入框 ────────────────────────
                if self.progress_callback:
                    self.progress_callback(0, 0, "configuring")
                try:
                    page.wait_for_selector(
                        "input#registerTypeName, input[placeholder*='产品类别']",
                        timeout=15000,
                    )
                    logger.info("[CIFER] 找到产品类别输入框")
                except Exception as _exc:
                    logger.warning("[CIFER] 产品类别输入框未找到，尝试继续")
                time.sleep(2)

                # ── Step 3: 遍历每个产品类别逐一爬取 ──────────────────
                total_categories = len(self.categories)
                for cat_idx, cat_code in enumerate(self.categories):
                    cat_label = CIFER_CATEGORIES.get(cat_code, cat_code)
                    logger.info(f"[CIFER] ===== 类别 [{cat_idx + 1}/{total_categories}]: {cat_label} =====")

                    # 3a. 如果不是第一个类别，先点击「重置」清空之前筛选
                    if cat_idx > 0:
                        self._click_reset(page)
                        time.sleep(1.5)

                    # 3b. 设置产品类别（模拟真实下拉选择）
                    if not self._set_category(page, cat_code, cat_label):
                        logger.warning(f"[CIFER] 类别 {cat_label} 设置失败，跳过")
                        self._category_results[cat_code] = "skip"
                        continue
                    time.sleep(1.5)

                    # 3c. 点击「查询」按钮
                    self._click_search(page)
                    time.sleep(8)

                    # 3d. 等待表格加载
                    if self.progress_callback:
                        self.progress_callback(0, 0, "loading_data")
                    if not self._wait_for_table(page, timeout=30):
                        logger.warning(f"[CIFER] 类别 {cat_label} 表格加载失败，跳过")
                        self._category_results[cat_code] = "fail"
                        # 截图调试
                        try:
                            page.screenshot(path=f"cifer_debug_{cat_code}.png")
                        except Exception as _exc:
                            logger.exception("Suppressed error in cifer_query")
                            pass
                        continue

                    # 3e. 获取总页数
                    pagination = self._get_pagination_info(page)
                    total_pages = pagination.get("total_pages", 0) or self.max_pages or 9999
                    total_count = pagination.get("total", 0)
                    logger.info(f"[CIFER] {cat_label}: 共 {total_count} 条记录,预计 {total_pages} 页")

                    # 3f. 逐页提取数据
                    page_num = 1
                    consecutive_empty = 0
                    # 记录本类别已写入数据库的起始索引（在 all_data 中的偏移）
                    cat_start_idx = len(self.all_data)
                    self._category_committed[cat_code] = 0  # 本类别已提交条数

                    if self.progress_callback:
                        self.progress_callback(0, total_pages, "running")

                    while page_num <= min(total_pages, self.max_pages) if self.max_pages else page_num <= total_pages:
                        logger.info(f"[CIFER] {cat_label} 第 {page_num}/{total_pages} 页...")

                        if not self._wait_for_table(page, timeout=15):
                            consecutive_empty += 1
                            if consecutive_empty >= 3:
                                logger.warning(f"[CIFER] {cat_label} 连续 3 页加载失败,停止")
                                break
                            time.sleep(2)
                        else:
                            page_data = self._extract_table_data(page)
                            if page_data:
                                consecutive_empty = 0
                                logger.info(f"[CIFER] {cat_label} 第 {page_num} 页: {len(page_data)} 条")
                                self.all_data.extend(page_data)

                                # ── 每累积 BATCH_COMMIT_SIZE 条批量写入一次 ──
                                cat_total_so_far = len(self.all_data) - cat_start_idx
                                committed = self._category_committed.get(cat_code, 0)
                                if (
                                    cat_total_so_far - committed >= self.BATCH_COMMIT_SIZE
                                    and self.category_commit_callback
                                ):
                                    # 取本次新增的批次数据
                                    batch_raw = self.all_data[cat_start_idx + committed :]
                                    batch_fmt = self._format_category_data(batch_raw, cat_code)
                                    try:
                                        self.category_commit_callback(cat_code, batch_fmt, is_final=False)
                                        self._category_committed[cat_code] = cat_total_so_far
                                        logger.info(
                                            f"[CIFER] {cat_label} 批量写入 {len(batch_fmt)} 条"
                                            f"（累计已提交 {cat_total_so_far} 条）"
                                        )
                                    except Exception as cb_err:
                                        logger.error(f"[CIFER] {cat_label} 批量写入失败: {cb_err}")
                            else:
                                logger.warning(f"[CIFER] {cat_label} 第 {page_num} 页无数据")
                                consecutive_empty += 1
                                if consecutive_empty >= 3:
                                    break

                        if page_num >= total_pages:
                            break
                        if not self._click_next_page(page):
                            logger.info(f"[CIFER] {cat_label} 已到最后一页或无法翻页")
                            break

                        page_num += 1
                        time.sleep(self.PAGE_INTERVAL)

                        if self.progress_callback:
                            self.progress_callback(page_num, total_pages, "running")

                    logger.info(f"[CIFER] {cat_label} 爬取完成，当前累计 {len(self.all_data)} 条")

                    # ── 最终提交：将本类别剩余未提交的数据写入数据库 ──
                    cat_total_final = len(self.all_data) - cat_start_idx
                    committed = self._category_committed.get(cat_code, 0)
                    if cat_total_final > committed and self.category_commit_callback:
                        remaining_raw = self.all_data[cat_start_idx + committed :]
                        remaining_fmt = self._format_category_data(remaining_raw, cat_code)
                        try:
                            self.category_commit_callback(cat_code, remaining_fmt, is_final=True)
                            self._category_committed[cat_code] = cat_total_final
                            logger.info(f"[CIFER] {cat_label} 最终写入剩余 {len(remaining_fmt)} 条")
                        except Exception as cb_err:
                            logger.error(f"[CIFER] {cat_label} 最终写入失败: {cb_err}")

                    if cat_total_final > 0:
                        self._category_results[cat_code] = "ok"
                    else:
                        if cat_code not in self._category_results:
                            self._category_results[cat_code] = "ok"

                    # 类别之间稍作等待
                    if cat_idx < total_categories - 1:
                        time.sleep(2)

        except Exception as e:
            logger.error(f"[CIFER] 爬取异常: {e}", exc_info=True)
            return []

        finally:
            # 确保浏览器资源一定被释放，避免子进程卡死
            try:
                if "browser" in dir() and browser:
                    browser.close()
                    logger.info("[CIFER] 浏览器已关闭")
            except Exception as close_err:
                logger.warning(f"[CIFER] 关闭浏览器时出错（可忽略）: {close_err}")
            try:
                if "context" in dir() and context:
                    context.close()
            except Exception as _exc:
                logger.exception("Suppressed error in cifer_query")
                pass

        # ── Step 4: 去重 & 格式化数据 ────────────────────────────────
        logger.info(f"[CIFER] 原始数据 {len(self.all_data)} 条,开始去重...")
        formatted_data = self._format_data()

        logger.info(f"[CIFER] 最终数据: {len(formatted_data)} 条, 类别结果: {self._category_results}")
        return formatted_data

    def _format_category_data(self, rows: list[dict], cat_code: str) -> list[dict]:
        """为单个类别格式化数据（增量提交用）

        Args:
            rows: 该类别的原始爬取数据
            cat_code: 类别代码

        Returns:
            格式化后的数据列表
        """
        unique: dict[str, dict] = {}
        for row in rows:
            country = row.get("country", "").strip()
            product_category = row.get("product_category", "").strip()
            register_no = row.get("register_no", "").strip()
            org_no = row.get("org_no", "").strip()
            enterprise_name = row.get("enterprise_name", "").strip()
            address = row.get("address", "").strip()
            register_date = row.get("register_date", "").strip()
            dedup_key = (
                f"{country}:{product_category}:{register_no}:{org_no}:{enterprise_name}:{address}:{register_date}"
            )
            if dedup_key.replace(":", "").strip() and dedup_key not in unique:
                unique[dedup_key] = row

        # 获取带代码的完整类别名
        full_category_name = CIFER_CATEGORIES.get(cat_code, cat_code)
        crawl_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted = []
        for idx, row in enumerate(unique.values(), start=1):
            formatted.append(
                {
                    "source": self.source,
                    "enterprise_name": row.get("enterprise_name", ""),
                    "country": row.get("country", ""),
                    "region": "",
                    "product_category": full_category_name,  # 强制保存带代码的完整格式
                    "product_types": json.dumps(
                        {
                            "seq_no": idx,
                            "china_reg_no": row.get("register_no", ""),
                            "local_reg_no": row.get("org_no", ""),
                            "address": row.get("address", ""),
                            "register_date": row.get("register_date", ""),
                            "valid_until": row.get("valid_until", ""),
                        },
                        ensure_ascii=False,
                    ),
                    "status": row.get("status", ""),
                    "register_no": row.get("register_no", ""),
                    "note": "",
                    "url": self.TARGET_URL,
                    "publish_time": row.get("register_date", ""),
                    "crawl_time": crawl_time,
                }
            )
        return formatted

    def _format_data(self) -> list[dict]:
        """格式化和去重数据"""
        # 去重：7 字段全部一致才视为重复
        # 国家（地区）+ 产品类别 + 在华注册编号 + 所在国家（地区）注册编号
        # + 企业名称 + 生产场所地址 + 注册日期
        unique: dict[str, dict] = {}
        for row in self.all_data:
            country = row.get("country", "").strip()
            product_category = row.get("product_category", "").strip()
            register_no = row.get("register_no", "").strip()
            org_no = row.get("org_no", "").strip()
            enterprise_name = row.get("enterprise_name", "").strip()
            address = row.get("address", "").strip()
            register_date = row.get("register_date", "").strip()
            # 7 字段组合去重，任一核心字段为空则跳过
            dedup_key = (
                f"{country}:{product_category}:{register_no}:{org_no}:{enterprise_name}:{address}:{register_date}"
            )
            if dedup_key.replace(":", "").strip() and dedup_key not in unique:
                unique[dedup_key] = row

        all_list = list(unique.values())
        logger.info(f"[CIFER] 去重后数据: {len(all_list)} 条")

        crawl_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted = []
        for idx, row in enumerate(all_list, start=1):
            # 根据原始提取值匹配到正确的带代码完整名称
            raw_category = row.get("product_category", "").strip()
            final_category = raw_category
            # 尝试匹配类别代码
            for code, full_name in CIFER_CATEGORIES.items():
                if code in raw_category or full_name in raw_category:
                    final_category = full_name
                    break

            formatted.append(
                {
                    "source": self.source,
                    "enterprise_name": row.get("enterprise_name", ""),
                    "country": row.get("country", ""),
                    "region": "",
                    "product_category": final_category,  # 使用带代码的完整名称
                    # 扩展字段打包为 JSON,存入 product_types
                    "product_types": json.dumps(
                        {
                            "seq_no": idx,
                            "china_reg_no": row.get("register_no", ""),
                            "local_reg_no": row.get("org_no", ""),
                            "address": row.get("address", ""),
                            "register_date": row.get("register_date", ""),
                            "valid_until": row.get("valid_until", ""),
                        },
                        ensure_ascii=False,
                    ),
                    "status": row.get("status", ""),
                    "register_no": row.get("register_no", ""),  # 在华注册编号,用于去重
                    "note": "",  # 备注字段,暂时为空
                    "url": self.TARGET_URL,
                    "publish_time": row.get("register_date", ""),
                    "crawl_time": crawl_time,
                }
            )

        return formatted

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    def _set_category(self, page, cat_code: str, cat_label: str) -> bool:
        """设置产品类别筛选——模拟真实用户下拉选择操作

        CIFER 网站的产品类别选择器是自定义下拉组件（非原生 input），
        直接 input.value 赋值无法触发框架响应式更新，导致查询仍用默认值。

        本方法按优先级尝试三种策略：
        1. 原生 <select> -> page.select_option()
        2. 自定义下拉组件 -> 点击展开 -> 选择目标选项
        3. 兜底 JS 注入 -> 通过 Vue/React 实例修改内部状态

        Returns:
            True 表示类别设置成功，False 表示失败
        """
        logger.info(f"[CIFER] 设置产品类别: {cat_label} (code={cat_code})")

        # -- 策略1: 原生 <select> 元素 --
        try:
            select_el = page.query_selector(
                "select[id*='registerType'], select[name*='registerType'], "
                "select[id*='category'], select[name*='category']"
            )
            if select_el:
                page.select_option(select_el, value=cat_code)
                logger.info(f"[CIFER] 通过原生 <select> 设置类别成功: {cat_code}")
                self._verify_category(page, cat_code, cat_label)
                return True
        except Exception as e:
            logger.debug(f"[CIFER] 原生 select 设置失败: {e}")

        # -- 策略2: 自定义下拉组件（点击 -> 等待展开 -> 选择选项）--
        try:
            # 2a. 找到产品类别的输入框/触发器并点击打开下拉面板
            trigger_selectors = [
                "input#registerTypeName",
                "input[placeholder*='产品类别']",
                "input[placeholder*='类别']",
                "input[id*='registerType']",
                "input[name*='registerType']",
                ".el-select .el-input__inner",  # Element UI
                ".ant-select-selector",  # Ant Design
                ".el-select .el-input",  # Element UI variant
                "[class*='category'] input",
                "[class*='select'] input[readonly]",  # 只读的 select trigger
            ]

            clicked_trigger = False
            for sel in trigger_selectors:
                try:
                    el = page.query_selector(sel)
                    if el and el.is_visible():
                        el.click()
                        clicked_trigger = True
                        logger.info(f"[CIFER] 点击下拉触发器成功: {sel}")
                        break
                except Exception as _exc:
                    logger.exception("Suppressed error in cifer_query")
                    continue

            if not clicked_trigger:
                logger.warning("[CIFER] 未找到可点击的下拉触发器")

            # 2b. 等待下拉面板展开
            time.sleep(1.0)

            # 2c. 在下拉面板中查找并点击目标选项
            # 构建包含中文名别名的匹配列表
            cat_names = CIFER_CATEGORY_NAMES.get(cat_code, [cat_label])
            option_selectors = []
            for name in cat_names:
                option_selectors.extend(
                    [
                        f"li:has-text('{name}')",
                        f".el-select-dropdown__item:has-text('{name}')",
                        f".ant-select-item:has-text('{name}')",
                        f".dropdown-item:has-text('{name}')",
                        f"div[role='option']:has-text('{name}')",
                        f"span:has-text('{name}')",
                    ]
                )
            # 也用 code 和完整 label 匹配
            option_selectors.extend(
                [
                    f"li[data-value='{cat_code}']",
                    f"li[data-key*='{cat_code}']",
                    f"li:has-text('{cat_code}')",
                    f"li:has-text('{cat_label}')",
                    f".el-select-dropdown__item:has-text('{cat_code}')",
                    f".el-select-dropdown__item:has-text('{cat_label}')",
                    f"div[role='option']:has-text('{cat_code}')",
                    f"div[role='option']:has-text('{cat_label}')",
                ]
            )

            option_clicked = False
            for opt_sel in option_selectors:
                try:
                    opt = page.query_selector(opt_sel)
                    if opt and opt.is_visible():
                        opt.click()
                        option_clicked = True
                        logger.info(f"[CIFER] 选择下拉选项成功: {opt_sel}")
                        break
                except Exception as _exc:
                    logger.exception("Suppressed error in cifer_query")
                    continue

            if option_clicked:
                time.sleep(0.5)
                self._verify_category(page, cat_code, cat_label)
                return True

            # 2d. 如果精确匹配失败，尝试模糊匹配（选项文本包含类别关键词）
            if not option_clicked:
                # 提取下拉面板中所有可见选项
                visible_options = page.evaluate("""
                    () => {
                        const items = document.querySelectorAll(
                            '.el-select-dropdown__item, .ant-select-item, ' +
                            'li[role="option"], div[role="option"], ' +
                            '.dropdown-item, .select2-results__option, ' +
                            'ul.dropdown-menu li'
                        );
                        return Array.from(items)
                            .filter(el => el.offsetParent !== null)
                            .map(el => ({
                                text: el.textContent?.trim().substring(0, 50) || '',
                                value: el.getAttribute('data-value') || el.getAttribute('value') || '',
                                tag: el.tagName
                            }));
                    }
                """)
                logger.info(f"[CIFER] 下拉面板可见选项: {visible_options}")

                # 尝试匹配包含类别代码或名称的选项
                for opt_info in visible_options:
                    opt_text = opt_info.get("text", "")
                    opt_value = opt_info.get("value", "")
                    if cat_code in opt_text or cat_code == opt_value or cat_label in opt_text:
                        try:
                            # 先关闭下拉面板再重新打开（避免索引错位）
                            page.keyboard.press("Escape")
                            time.sleep(0.3)
                            for sel in trigger_selectors:
                                try:
                                    el = page.query_selector(sel)
                                    if el and el.is_visible():
                                        el.click()
                                        break
                                except Exception as _exc:
                                    logger.exception("Suppressed error in cifer_query")
                                    continue
                            time.sleep(0.5)
                            target = page.query_selector(
                                f".el-select-dropdown__item:has-text('{opt_text}'), li:has-text('{opt_text}')"
                            )
                            if target and target.is_visible():
                                target.click()
                                option_clicked = True
                                logger.info(f"[CIFER] 通过模糊匹配选择选项成功: {opt_text}")
                                break
                        except Exception as e:
                            logger.debug(f"[CIFER] 模糊匹配点击失败: {e}")

                if option_clicked:
                    time.sleep(0.5)
                    self._verify_category(page, cat_code, cat_label)
                    return True

            logger.warning("[CIFER] 自定义下拉组件选择失败，尝试 JS 兜底")

        except Exception as e:
            logger.warning(f"[CIFER] 自定义下拉组件操作异常: {e}")

        # -- 策略3: JS 兜底——通过 Vue/React 实例修改内部状态 --
        try:
            result = page.evaluate(f"""
                () => {{
                    // 方法1: 找到 Vue 组件实例并修改数据
                    const allEls = document.querySelectorAll(
                        '[data-v-], [class*="el-"], [id*="registerType"], [id*="category"]'
                    );
                    for (const el of allEls) {{
                        // Vue 2: __vue__
                        const vueInst = el.__vue__ || el.__vue_app__;
                        if (vueInst) {{
                            if (vueInst.registerType !== undefined) {{
                                vueInst.registerType = '{cat_code}';
                            }}
                            if (vueInst.registerTypeName !== undefined) {{
                                vueInst.registerTypeName = '{cat_label}';
                            }}
                            // Vue 3: 通过 $data
                            if (vueInst.$data) {{
                                if ('registerType' in vueInst.$data) vueInst.$data.registerType = '{cat_code}';
                                if ('registerTypeName' in vueInst.$data) vueInst.$data.registerTypeName = '{cat_label}';
                            }}
                        }}
                    }}

                    // 方法2: 用原生 setter 设置值并触发事件链
                    const inputs = document.querySelectorAll(
                        'input[id*="registerType"], input[name*="registerType"], ' +
                        'select[id*="registerType"], select[name*="registerType"]'
                    );
                    for (const inp of inputs) {{
                        const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                            window.HTMLInputElement.prototype, 'value'
                        )?.set;
                        const nativeSelectValueSetter = Object.getOwnPropertyDescriptor(
                            window.HTMLSelectElement.prototype, 'value'
                        )?.set;

                        const setter = inp.tagName === 'SELECT' ? nativeSelectValueSetter : nativeInputValueSetter;
                        if (setter) {{
                            setter.call(inp, '{cat_code}');
                        }} else {{
                            inp.value = '{cat_code}';
                        }}
                        inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}

                    // 方法3: 设置 registerTypeName 显示文本
                    const nameInputs = document.querySelectorAll(
                        'input[id*="registerTypeName"], input[name*="registerTypeName"]'
                    );
                    for (const inp of nameInputs) {{
                        const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                            window.HTMLInputElement.prototype, 'value'
                        )?.set;
                        if (nativeInputValueSetter) {{
                            nativeInputValueSetter.call(inp, '{cat_label}');
                        }} else {{
                            inp.value = '{cat_label}';
                        }}
                        inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}

                    // 读取当前值验证
                    const currentValues = [];
                    document.querySelectorAll('input, select').forEach(el => {{
                        const id = el.id || el.name || '';
                        if (id.includes('registerType') || id.includes('category')) {{
                            currentValues.push({{ id, value: el.value }});
                        }}
                    }});
                    return currentValues;
                }}
            """)
            logger.info(f"[CIFER] JS 兜底设置完成, 当前字段值: {result}")
            self._verify_category(page, cat_code, cat_label)
            return True

        except Exception as e:
            logger.error(f"[CIFER] JS 兜底设置失败: {e}")
            return False

    def _verify_category(self, page, cat_code: str, cat_label: str):
        """验证产品类别是否设置成功，记录日志和截图"""
        try:
            # 读取当前选中值
            current = page.evaluate("""
                () => {
                    const results = [];
                    document.querySelectorAll('input, select').forEach(el => {
                        const id = el.id || '';
                        const name = el.name || '';
                        if (id.includes('registerType') || name.includes('registerType') ||
                            id.includes('category') || name.includes('category')) {
                            results.push({ id: id || name, value: el.value, type: el.type });
                        }
                    });
                    // 检查 Element UI 组件的显示文本
                    const elInputs = document.querySelectorAll('.el-input__inner, .el-select .el-input input');
                    elInputs.forEach(el => {
                        results.push({ id: 'el-input', value: el.value, placeholder: el.placeholder });
                    });
                    return results;
                }
            """)
            logger.info(f"[CIFER] 类别设置后验证 - 当前值: {current}")

            # 截图保存（便于调试）
            try:
                page.screenshot(path=f"cifer_category_{cat_code}.png")
                logger.info(f"[CIFER] 已保存类别设置截图: cifer_category_{cat_code}.png")
            except Exception as _exc:
                logger.exception("Suppressed error in cifer_query")
                pass

        except Exception as e:
            logger.debug(f"[CIFER] 验证类别设置失败（不影响主流程）: {e}")

    def _click_reset(self, page):
        """点击「重置」按钮清空之前的筛选条件"""
        logger.info("[CIFER] 点击重置按钮...")
        try:
            clicked = page.evaluate("""
                () => {
                    const buttons = document.querySelectorAll('button, input[type="button"], a');
                    for (const btn of buttons) {
                        const text = btn.textContent?.trim() || '';
                        const onclick = btn.getAttribute('onclick') || '';
                        if (text === '重置' || text.includes('Reset') || text.includes('重置') ||
                            onclick.includes('reset') || onclick.includes('重置')) {
                            btn.click();
                            return true;
                        }
                    }
                    return false;
                }
            """)
            if clicked:
                logger.info("[CIFER] 重置按钮已点击")
                time.sleep(1)
            else:
                logger.warning("[CIFER] 未找到重置按钮，尝试手动清空")
                page.evaluate("""
                    () => {
                        const inputs = document.querySelectorAll(
                            'input[id*="registerType"], input[name*="registerType"], ' +
                            'input[id*="registerTypeName"], input[name*="registerTypeName"]'
                        );
                        for (const inp of inputs) {
                            inp.focus();
                            inp.value = '';
                            inp.dispatchEvent(new Event('input', { bubbles: true }));
                            inp.dispatchEvent(new Event('change', { bubbles: true }));
                        }
                    }
                """)
        except Exception as e:
            logger.warning(f"[CIFER] 重置操作失败: {e}")

    def _click_search(self, page):
        """点击查询按钮"""
        logger.info("[CIFER] 点击查询按钮...")

        # 先打印页面上所有按钮,方便调试
        buttons_info = page.evaluate("""
            () => {
                const buttons = Array.from(document.querySelectorAll('button, input[type="button"], input[type="submit"]'));
                return buttons.slice(0, 10).map(btn => ({
                    text: btn.textContent?.trim().substring(0, 30) || '',
                    type: btn.type || '',
                    class: btn.className?.substring(0, 40) || '',
                    onclick: btn.getAttribute('onclick')?.substring(0, 40) || '',
                    id: btn.id || ''
                }));
            }
        """)
        logger.info(f"[CIFER] 页面上的按钮: {buttons_info}")

        # 尝试多种选择器点击查询按钮
        clicked = page.evaluate("""
            () => {
                // 方法1: 通过 onclick="chaxun()" 精确匹配
                const chaxunBtn = document.querySelector('button[onclick="chaxun()"]');
                if (chaxunBtn) {
                    console.log('方法1: 通过 onclick="chaxun()" 找到按钮');
                    chaxunBtn.click();
                    return true;
                }

                // 方法2: 通过 onclick 属性包含 chaxun
                const onclickBtn = document.querySelector('button[onclick*="chaxun"]');
                if (onclickBtn) {
                    console.log('方法2: 通过 onclick*="chaxun" 找到按钮');
                    onclickBtn.click();
                    return true;
                }

                // 方法3: 通过 id="chaxun" 的 span 的父按钮
                const chaxunSpan = document.querySelector('span[id="chaxun"]');
                if (chaxunSpan) {
                    const btn = chaxunSpan.closest('button');
                    if (btn) {
                        console.log('方法3: 通过 span#chaxun 的父按钮');
                        btn.click();
                        return true;
                    }
                }

                // 方法4: 通过 class="btn btn-primary"
                const primaryBtn = document.querySelector('button.btn.btn-primary');
                if (primaryBtn) {
                    console.log('方法4: 通过 class="btn btn-primary" 找到按钮');
                    primaryBtn.click();
                    return true;
                }

                // 方法5: 遍历所有按钮找包含"查询"的
                const buttons = document.querySelectorAll('button');
                for (const btn of buttons) {
                    const text = btn.textContent?.trim() || '';
                    if (text.includes('查询') || text.includes('Search') || text.includes('Query')) {
                        console.log('方法5: 通过文本找到按钮:', text);
                        btn.click();
                        return true;
                    }
                }

                // 方法6: 通过 class="btn-primary"
                const primaryBtn2 = document.querySelector('.btn-primary');
                if (primaryBtn2) {
                    console.log('方法6: 通过 class="btn-primary" 找到按钮');
                    primaryBtn2.click();
                    return true;
                }

                return false;
            }
        """)

        if clicked:
            logger.info("[CIFER] 查询按钮点击成功")
        else:
            logger.warning("[CIFER] 未找到查询按钮,尝试手动触发查询")
            page.evaluate("""
                () => {
                    // 尝试直接调用 chaxun() 函数
                    if (typeof chaxun === 'function') {
                        console.log('直接调用 chaxun() 函数');
                        chaxun();
                    }
                    // 尝试提交表单
                    const forms = document.querySelectorAll('form');
                    for (const form of forms) {
                        form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
                    }
                }
            """)

    def _wait_for_table(self, page, timeout: int = 30) -> bool:
        """等待表格 Ajax 加载完成（检测 loading 消失 + 行数稳定）"""
        try:
            # 1. 先确保表格结构存在
            page.wait_for_selector("table tbody tr", timeout=timeout * 1000)

            # 2. 等待 Ajax loading 指示器消失（如果有）
            try:
                page.wait_for_selector(".loading, .spinner, .fa-spinner", state="hidden", timeout=5000)
            except Exception as _exc:
                logger.exception("Suppressed error in cifer_query")
                pass  # 没有 loading 指示器也继续

            # 3. 额外等待数据稳定（防止 Ajax 还没完成就提取）
            time.sleep(2)

            # 4. 验证表格确实有了有效数据行（至少1行且有非空文本）
            has_data = page.evaluate("""
                () => {
                    const rows = document.querySelectorAll('table tbody tr');
                    for (const row of rows) {
                        const cells = row.querySelectorAll('td');
                        if (cells.length >= 3 && cells[1]?.textContent?.trim()) {
                            return true;
                        }
                    }
                    return false;
                }
            """)
            if not has_data:
                logger.warning("[CIFER] 表格结构存在但无有效数据，可能 Ajax 未加载完成")
                return False
            return True
        except Exception as e:
            logger.warning(f"[CIFER] 表格等待超时: {e}")
            return False

    def _get_pagination_info(self, page) -> dict:
        """获取分页信息(总数/总页数/当前页)"""
        info = {"total": 0, "current": 1, "total_pages": 0}
        try:
            # 尝试获取分页信息
            pagination_text = page.evaluate("""
                () => {
                    // 尝试多种分页信息选择器
                    const selectors = [
                        '.pagination-info',
                        '.fixed-table-pagination .pagination-info',
                        '.page-info',
                        '[class*="page-info"]'
                    ];

                    for (const selector of selectors) {
                        const el = document.querySelector(selector);
                        if (el && el.textContent) {
                            return el.textContent.trim();
                        }
                    }
                    return '';
                }
            """)

            logger.info(f"[CIFER] 分页文本: {pagination_text}")

            # 解析"共 X 条记录"或"总共 X 条"
            match = re.search(r"共[总共\s]*(\d+)\s*条", pagination_text)
            if not match:
                match = re.search(r"(\d+)\s*条[记录\s]*", pagination_text)

            if match:
                info["total"] = int(match.group(1))
                info["total_pages"] = (info["total"] + 9) // 10  # 每页10条

            # 获取当前页
            active_page = page.evaluate("""
                () => {
                    const el = document.querySelector(
                        '.pagination li.active a, .pagination li.active span, ' +
                        '.page-item.active a, .page-item.active span'
                    );
                    return el ? el.textContent.trim() : '1';
                }
            """)
            info["current"] = int(active_page) if str(active_page).isdigit() else 1

        except Exception as e:
            logger.warning(f"[CIFER] 获取分页信息失败: {e}")
        return info

    def _extract_table_data(self, page) -> list[dict]:
        """从当前页面提取表格数据"""
        try:
            # 先打印表格结构,方便调试
            table_info = page.evaluate("""
                () => {
                    const tables = document.querySelectorAll('table');
                    const info = [];
                    tables.forEach((table, idx) => {
                        const rows = table.querySelectorAll('tbody tr');
                        const firstRow = rows[0];
                        const cellCount = firstRow ? firstRow.querySelectorAll('td, th').length : 0;
                        info.push({
                            index: idx,
                            rowCount: rows.length,
                            cellCount: cellCount
                        });
                    });
                    return info;
                }
            """)
            logger.debug(f"[CIFER] 表格信息: {table_info}")

            # 提取数据
            data = page.evaluate("""
                () => {
                    const result = [];
                    // 尝试多个表格选择器
                    const tables = document.querySelectorAll('table');

                    for (const table of tables) {
                        let rows = table.querySelectorAll('tbody tr[data-index]');
                        if (rows.length === 0) {
                            rows = table.querySelectorAll('tbody tr');
                        }

                        // 跳过没有足够行的表格
                        if (rows.length < 2) continue;

                        rows.forEach(row => {
                            if (row.querySelector('.loading')) return;

                            const cells = row.querySelectorAll('td');
                            if (cells.length >= 8) {
                                result.push({
                                    seq_no:           cells[0]?.textContent?.trim() || '',
                                    country:          cells[1]?.textContent?.trim() || '',
                                    product_category: cells[2]?.textContent?.trim() || '',
                                    register_no:      cells[3]?.textContent?.trim() || '',
                                    org_no:           cells[4]?.textContent?.trim() || '',
                                    enterprise_name:  cells[5]?.textContent?.trim() || '',
                                    address:          cells[6]?.textContent?.trim() || '',
                                    register_date:    cells[7]?.textContent?.trim() || '',
                                    valid_until:      cells[8]?.textContent?.trim() || '',
                                    status:           cells[9]?.textContent?.trim() || '',
                                });
                            }
                        });

                        // 只处理第一个有效表格
                        if (result.length > 0) break;
                    }
                    return result;
                }
            """)

            logger.debug(f"[CIFER] 提取到 {len(data)} 条数据")
            return data or []

        except Exception as e:
            logger.warning(f"[CIFER] 提取表格数据失败: {e}")
            return []

    def _click_next_page(self, page) -> bool:
        """点击下一页按钮,返回是否成功"""
        try:
            clicked = page.evaluate("""
                () => {
                    // 方法1: 查找固定表格分页
                    const pagination = document.querySelector('.fixed-table-pagination, .pagination');
                    if (pagination) {
                        const links = pagination.querySelectorAll('a, button');
                        for (const link of links) {
                            const text = link.textContent.trim();
                            if (
                                text === '>' || text === '›' ||
                                text.includes('下一页') ||
                                text.includes('Next') ||
                                text.includes('next')
                            ) {
                                const li = link.parentElement;
                                if (li && !li.classList.contains('disabled') &&
                                    !link.classList.contains('disabled')) {
                                    console.log('点击下一页:', text);
                                    link.click();
                                    return true;
                                }
                            }
                        }
                    }

                    // 方法2: 查找 Bootstrap 风格分页
                    const nextBtn = document.querySelector('li.next a, li.next button, .page-item.next a');
                    if (nextBtn) {
                        const li = nextBtn.parentElement;
                        if (li && !li.classList.contains('disabled')) {
                            console.log('点击 Bootstrap 下一页');
                            nextBtn.click();
                            return true;
                        }
                    }

                    return false;
                }
            """)

            if clicked:
                # 点击后等待 Ajax 数据加载完成（CIFER 翻页触发后端查询，需充足等待）
                time.sleep(3)
                return True
            else:
                logger.debug("[CIFER] 未找到可点击的下一页按钮")

        except Exception as e:
            logger.warning(f"[CIFER] 点击下一页失败: {e}")
        return False


def run_crawler(max_pages: int = 5, categories: list[str] | None = None) -> list[dict]:
    """运行爬虫的便捷函数

    Args:
        max_pages: 最大爬取页数,默认 5 页用于测试
        categories: 产品类别代码列表，如 ["0101", "0102"]，默认 ["0101"]

    Returns:
        爬取到的数据列表
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

    spider = CiferQuerySpider(max_pages=max_pages, categories=categories)
    return spider.crawl()


if __name__ == "__main__":
    # 测试运行,只爬 3 页，爬取牛肉+猪肉
    data = run_crawler(max_pages=3, categories=["0101", "0102"])
    logger.info("\n=== 爬取完成 ===")
    logger.info(f"共 {len(data)} 条数据")
    for i, item in enumerate(data[:5], start=1):
        logger.info(f"\n{i}. {item['enterprise_name']}")
        logger.info(f"   国家: {item['country']}")
        logger.info(f"   编号: {item['register_no']}")
        logger.info(f"   类别: {item['product_category']}")
