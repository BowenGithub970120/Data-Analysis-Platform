#!/usr/bin/env python3
"""
牛小号 牛肉报盘爬虫
===================================
目标网站: https://mini.cokuai.com/#/
爬取模式: 游客模式（手机号 18800000000 / 密码 123456）
厂号清洗: 按产地对照 CIFER 注册表规范化，自动提取品牌，多厂号拆行
"""

import logging

logger = logging.getLogger(__name__)


import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# 共享反爬模块
from backend.src.apps.business_crawler.anti_crawl import (
    _BUDGET_EXHAUSTED,
    AccountPool,
    AntiCrawlSession,
    DelayScheduler,
    RequestBudget,
)
from backend.src.shared.core.masking import mask_phone

# 牛小号: 单次任务对每个子分类最多翻 2 页（40 条）— 远低于"全量"，符合风控预期
MAX_PAGES_PER_SUBCAT = 2
# 牛小号: 单次任务总请求数硬上限（= 子分类数 × MAX_PAGES_PER_SUBCAT + 1 个分类接口）
# 默认 24 个子分类 × 2 页 + 1 = 49 次。配合 RequestBudget 共享 140 总预算绰绰有余。
MAX_NIUXIAOHAO_REQUESTS = 60

# ============================================================
# 配置
# ============================================================
BASE_URL = "https://mini.cokuai.com/api"
WECHAT_APP_ID = "wx4b773f859b1e84ad"

from backend.src.shared.core.config import settings

# 项目根目录（backend/crawlers/niuxiaohao/ → backend/crawlers/ → backend/ → 项目根）
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = settings.DB_DIR_APP
LOG_DIR = Path(__file__).resolve().parent / "logs"
CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoints"

# market_prices.db 数据库路径
DB_PATH = DATA_DIR / "market_prices.db"
# wechat_oa.db 数据库路径（comment含"匹配标准厂号失败"的条目）
WECHAT_OA_DB = DATA_DIR / "wechat_oa.db"

# 账号池（游客账号列表 — 按需添加/禁用）
# 凭据从环境变量读取，禁止硬编码到源码
_NIUXIAOHAO_PHONE = os.environ.get("NIUXIAOHAO_PHONE", "")
_NIUXIAOHAO_PASSWORD = os.environ.get("NIUXIAOHAO_PASSWORD", "")

if not _NIUXIAOHAO_PHONE or not _NIUXIAOHAO_PASSWORD:
    logger.warning("环境变量 NIUXIAOHAO_PHONE 或 NIUXIAOHAO_PASSWORD 未设置，牛小号爬虫将无可用账号")

_ACCOUNT_POOL = AccountPool(
    [
        {"phone": _NIUXIAOHAO_PHONE, "password": _NIUXIAOHAO_PASSWORD},
    ]
    if _NIUXIAOHAO_PHONE and _NIUXIAOHAO_PASSWORD
    else []
)

PAGE_SIZE = 20

# 数据源标识（写入 products.data_source + prices 关联）
DATA_SOURCE = "niuxiaohao"

# 反爬延迟调度器（对数正态分布，中位数 ~1.5s）
_delay_sched = DelayScheduler()

logger = logging.getLogger(__name__)


# ============================================================
# CIFER 注册表加载
# ============================================================
_cifer_registry = None
_cifer_by_country = None


def _load_cifer():
    global _cifer_registry, _cifer_by_country
    if _cifer_registry is not None:
        return
    path = Path(__file__).parent / "cifer_registry.json"
    if path.exists():
        _cifer_registry = json.loads(path.read_text(encoding="utf-8"))
    else:
        _cifer_registry = {}
    _cifer_by_country = {}
    for c, codes in _cifer_registry.items():
        _cifer_by_country[c] = {code.upper() for code in codes}
    # 补充常见简称映射 + 产地名纠错
    _COUNTRY_ALIASES = {
        "玻利维亚": ["波斯尼亚"],  # CIFER中08-01-...格式属于玻利维亚，数据中常误标为波斯尼亚
    }
    for canonical, aliases in _COUNTRY_ALIASES.items():
        codes = _cifer_by_country.get(canonical, set())
        for alias in aliases:
            if alias not in _cifer_by_country:
                _cifer_by_country[alias] = codes


def _norm_by_cifer(code: str, country: str) -> str | None:
    """
    按产地对照 CIFER 注册表规范化厂号。
    匹配成功返回 CIFER 规范写法，否则返回 None（该厂号应被丢弃）。
    支持：精确匹配 → 子串包含匹配 → 常见前缀补齐。
    """
    if not _cifer_by_country or not code:
        return None
    upper = code.upper().strip()
    if not upper or upper == "0":
        return None
    cset = _cifer_by_country.get(country, set())
    # 1. 精确匹配
    if upper in cset:
        return upper
    # 2. 子串包含匹配：原始厂号是 CIFER 号的前缀/后缀，且邻接字符为字母
    #    "135" 是 "SPM135" 的后缀（SPM+数字）→ 匹配
    #    "01" 不是 "SIF1001" 的后缀（邻接是数字0）→ 不匹配
    for c in cset:
        cu = c.upper()
        if cu.startswith(upper):
            after = cu[len(upper) :]
            if after and after[0].isalpha():
                return c
        if cu.endswith(upper):
            before = cu[: -len(upper)]
            if before and before[-1].isalpha():
                return c
    # 3. 纯数字 → 尝试常见前缀（同产地优先）
    if upper.isdigit():
        for pf in _COUNTRY_PREFIXES.get(country, []):
            cand = f"{pf}{upper}"
            if cand in cset:
                return cand
        return None


_COUNTRY_PREFIXES = {
    "巴西": ["SIF"],
    "新西兰": ["ME", "S", "MS", "PH", "SPM", "FPH", "FLC", "DSP", "CC", "L", "GNF", "CRA", "AFM", "FOODPRO"],
}


# 厂号清洗常量
CLEAN_REMOVE_COUNTRIES = [
    "巴西",
    "阿根廷",
    "乌拉圭",
    "澳大利亚",
    "澳洲",
    "新西兰",
    "加拿大",
    "美国",
    "玻利维亚",
    "哥伦比亚",
    "哥斯达黎加",
    "智利",
    "俄罗斯",
    "巴拉圭",
    "墨西哥",
    "JBS",
    "jbs",
    "Jbs",
    "mf",
    "Mf",
    "MF",
]
CLEAN_REMOVE_PARTS = [
    "去筋膜",
    "带膜",
    "去膜",
    "全牛",
    "牛前",
    "牛后",
    "牛腱",
    "牛腩",
    "牛霖",
    "牛骨类",
    "牛副",
    "牛碎肉",
    "牛心管",
    "牛尾",
    "圣农到厂",
    "唐山天环市场/天津金福林市场",
]
CLEAN_REMOVE_SUFFIXES = ["厂"]
BRAND_KEYWORDS = [
    "安格斯120天",
    "安格斯",
    "优选",
    "星牌23",
    "星牌",
    "白箱",
    "黑箱",
]


def parse_factory_and_brand(raw: str, country: str) -> tuple[list[str], str]:
    """从原始厂号字段分离厂号列表和品牌。返回 (factory_codes, brand)"""
    if not raw or raw in ("-", "--", "", "0", "无"):
        return [], "-"
    s = raw.strip()
    # 1. 去括号内容 → 提取品牌备注
    bracket = ""
    m = re.search(r"[\(（](.*?)[\)）]", s)
    if m:
        bracket = m.group(1)
    s = re.sub(r"[\(（].*?[\)）]", "", s)
    # 2. 去国家名
    for c in CLEAN_REMOVE_COUNTRIES:
        s = s.replace(c, "")
    # 3. 去部位名
    for p in CLEAN_REMOVE_PARTS:
        s = s.replace(p, "")
    # 4. 去 "厂" 后缀
    for sf in CLEAN_REMOVE_SUFFIXES:
        if s.endswith(sf):
            s = s[: -len(sf)]
    # 5. 先检查完整字符串（拆分前）是否直接匹配 CIFER
    full_norm = _norm_by_cifer(s, country)
    if full_norm is not None:
        return [full_norm], "-"
    # 6. 统一分隔符 → /
    s = s.replace("，", "/").replace(",", "/").replace("、", "/")
    s = re.sub(r"\s+", "/", s)
    s = re.sub(r"-+", "/", s)
    s = re.sub(r"/+", "/", s).strip("/")
    # 7. 提取品牌关键词
    brands_found = []
    for bw in BRAND_KEYWORDS:
        if bw in s:
            brands_found.append(bw)
            s = s.replace(bw, "")
    s = re.sub(r"/+", "/", s).strip("/")
    # 8. 按 / 拆分 token
    tokens = [t.strip(" /-.") for t in s.split("/") if t.strip(" /-.")]
    factory_codes = []
    extra_brands = []
    for token in tokens:
        # 纯中文 → 品牌
        if re.match(r"^[\u4e00-\u9fff]+$", token):
            if token not in CLEAN_REMOVE_PARTS:
                extra_brands.append(token)
            continue
        # YP、B、B/CB 等纯大写品牌模式
        if re.match(r"^[A-Z]+(/[A-Z]+)?$", token):
            extra_brands.append(token)
            continue
        # 含字母或数字 → 可能是厂号（去掉残留中文）
        if re.search(r"[a-zA-Z0-9]", token):
            token = re.sub(r"[\u4e00-\u9fff]+", "", token).strip(" /-.")
            if token and token != "0":
                norm = _norm_by_cifer(token, country)
                if norm is not None:
                    factory_codes.append(norm)
        else:
            if token:
                extra_brands.append(token)
    # 合并品牌
    all_brands = brands_found + extra_brands
    if bracket and bracket not in all_brands:
        all_brands.append(bracket)
    brand = "/".join(all_brands) if all_brands else "-"
    return factory_codes, brand


# ============================================================
# 爬虫核心
# ============================================================
class NiuxiaohaoCrawler:
    def __init__(self, log_callback=None, max_records: int = 0, start_date: str = "", end_date: str = ""):
        self._anti_sess = AntiCrawlSession(wechat_app_id=WECHAT_APP_ID, name="niuxiaohao")
        self._anti_sess.set_host("mini.cokuai.com")
        self._delay_sched = DelayScheduler()
        self.token = None
        self.categories = {}
        self.log_callback = log_callback
        self.stop_flag = False
        self.max_records = max_records or 0
        self.start_date = start_date
        self.end_date = end_date
        self._current_account: dict | None = None
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        # 如果调用方没设置全局预算，单独跑时使用本爬虫默认预算
        if RequestBudget.total() == 0:
            RequestBudget.configure(total_budget=MAX_NIUXIAOHAO_REQUESTS)
        _load_cifer()
        self._init_db()

    def _random_delay(self):
        self._delay_sched.wait()

    def _page_delay(self, page_num: int = 1):
        self._delay_sched.wait_page(page_num)

    # ---- 认证 ----
    def login_as_guest(self) -> bool:
        """使用账号池轮换登录，自动跳过错号"""
        max_attempts = max(_ACCOUNT_POOL.active_count, 1)
        for attempt in range(max_attempts):
            acc = _ACCOUNT_POOL.next()
            if acc is None:
                logger.info("[FATAL] 账号池无可用账号")
                return False
            logger.info(f"  尝试账号: {mask_phone(acc['phone'])} (第 {attempt + 1}/{max_attempts} 次)")
            ok, result = self._anti_sess.login_guest(BASE_URL, acc["phone"], acc["password"])
            if ok:
                self.token = result  # token
                self._current_account = acc
                logger.info(f"[OK] 游客登录成功 ({mask_phone(acc['phone'])})")
                return True
            # 判断是封禁还是其他错误
            if "封禁" in str(result):
                _ACCOUNT_POOL.mark_banned(acc)
                logger.info(f"  账号 {mask_phone(acc['phone'])} 已封禁，标记跳过")
            else:
                logger.warning(f"  登录失败: {result}")
        return False

    # ---- API 请求 ----
    def _api_request(self, method: str, path: str, **kwargs) -> dict | list | None:
        """代理到 AntiCrawlSession，自动处理重试/限流/UA轮换"""
        url = f"{BASE_URL}{path}"
        resp = self._anti_sess.request(method, url, **kwargs)
        if resp is None:
            return None
        # 预算耗尽哨兵
        if resp is _BUDGET_EXHAUSTED:
            logger.info("  [BUDGET] 请求预算已耗尽，提前返回")
            return None
        if resp.status_code in (401, 403, 423):
            code_or_status = resp.status_code
            logger.info(f"  {code_or_status} 未授权/被拒绝")
            if resp.status_code == 401:
                # Token 过期 → 尝试换号重登
                if self._current_account:
                    _ACCOUNT_POOL.mark_cooldown(self._current_account, 600)
                if self.login_as_guest():
                    # 用新 token 重试一次（同样受预算约束）
                    resp2 = self._anti_sess.request(method, url, **kwargs)
                    if resp2 and resp2 is not _BUDGET_EXHAUSTED and resp2.status_code == 200:
                        try:
                            return resp2.json()
                        except Exception:
                            logger.exception("Unexpected error in crawler")

                            return None
            return None
        if resp.status_code != 200:
            return None
        try:
            return resp.json()
        except json.JSONDecodeError:
            return None

    # ---- 分类 ----
    def fetch_categories(self) -> dict:
        raw = self._api_request("GET", "/app/bussiness/category/secondary")
        if raw is None:
            return {}
        data = raw.get("data") if isinstance(raw, dict) else raw
        if isinstance(data, dict):
            self.categories = data
        elif isinstance(data, list):
            self.categories = {"全部": data}
        return self.categories

    # ---- 报盘列表 ----
    def fetch_offers(self, page: int = 1, size: int = 20, category: str = "", full_spec: str = "") -> dict | None:
        payload = {"page": page, "size": size}
        if category:
            payload["category"] = category
        if full_spec:
            payload["fullSpec"] = full_spec
        return self._api_request("POST", "/app/bussiness/offer/page", json=payload)

    def fetch_all_offers(self, max_records: int = 0) -> list[dict]:
        all_subcats = []
        for primary, subcats in self.categories.items():
            for sub in subcats:
                all_subcats.append(sub)
        if not all_subcats:
            return self._fetch_offers_paginated(category="", max_records=max_records)
        logger.info(f"  共 {len(self.categories)} 个一级分类，{len(all_subcats)} 个子分类")

        checkpoint_file = CHECKPOINT_DIR / "checkpoint.json"
        seen_ids = set()
        all_items = []
        start_idx = 0
        if checkpoint_file.exists():
            try:
                ck = json.loads(checkpoint_file.read_text(encoding="utf-8"))
                seen_ids = set(ck.get("ids", []))
                all_items = ck.get("items", [])
                start_idx = ck.get("idx", 0)
                logger.info(f"  从断点恢复: 已有 {len(all_items)} 条，从第 {start_idx + 1} 个分类继续")
            except Exception as e:
                logger.warning(f"  断点加载失败: {e}")

        # 预算提示（单爬虫已配 MAX_NIUXIAOHAO_REQUESTS 时不影响此打印）
        if RequestBudget.total() > 0:
            logger.info(f"  任务总预算: {RequestBudget.total()}（本次任务）")

        for i in range(start_idx, len(all_subcats)):
            if self.stop_flag:
                logger.info("[INFO] 收到停止信号，中断爬取...")
                break
            if max_records > 0 and len(all_items) >= max_records:
                logger.info(f"  [INFO] 已达到最大记录数 {max_records}，停止遍历子分类")
                all_items = all_items[:max_records]
                break
            # === 任务级预算检查 ===
            if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                logger.info(f"  [BUDGET] 请求预算已耗尽 ({RequestBudget.used()}/{RequestBudget.total()})，停止遍历")
                break
            subcat = all_subcats[i]
            cat_items = self._fetch_offers_paginated(
                category=subcat,
                max_records=max_records,
                max_pages=MAX_PAGES_PER_SUBCAT,  # 单分类最多 2 页
                quiet=True,
            )
            new_count = 0
            for item in cat_items:
                item_id = item.get("id")
                if item_id and item_id not in seen_ids:
                    seen_ids.add(item_id)
                    all_items.append(item)
                    new_count += 1
            total_sofar = len(all_items)
            eta = ""
            if i > 0 and total_sofar > 0:
                avg = total_sofar / (i - start_idx + 1)
                eta = f" | 预估总量 ~{int(avg * len(all_subcats))}"
            used = RequestBudget.used()
            total = RequestBudget.total()
            budget_tag = f" | 预算 {used}/{total}" if total > 0 else ""
            logger.info(
                f"  [{i + 1}/{len(all_subcats)}] {subcat}: +{new_count} 新 → 累计 {len(all_items)}{eta}{budget_tag}"
            )
            checkpoint_file.write_text(
                json.dumps({"ids": list(seen_ids), "items": all_items, "idx": i + 1}, ensure_ascii=False),
                encoding="utf-8",
            )
            if i < len(all_subcats) - 1:
                # 仅在还有预算时延迟（避免最后一分类白白等）
                if RequestBudget.total() == 0 or RequestBudget.remaining() > 0:
                    self._random_delay()

        if checkpoint_file.exists():
            checkpoint_file.unlink()
        logger.info(f"[OK] 遍历 {len(all_subcats)} 个子分类，共获取 {len(all_items)} 条（去重后）")
        return all_items

    def _fetch_offers_paginated(
        self,
        category: str = "",
        max_records: int = 0,
        max_pages: int = 0,  # 0 = 不限制（兼容旧调用）
        quiet: bool = False,
    ) -> list[dict]:
        items = []
        page = 1
        while True:
            # === 任务级预算耗尽（防御：fetch_offers 已检查过，此处作为兜底） ===
            if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                break
            # === 单分类翻页上限（防风控） ===
            if max_pages > 0 and page > max_pages:
                if not quiet:
                    logger.info(f"  [LIMIT] 子分类 {category} 已达 max_pages={max_pages}")
                break
            data = self.fetch_offers(page=page, size=PAGE_SIZE, category=category)
            if data is None:
                break
            # 预算耗尽哨兵（fetch_offers 返回 None 时已退出，这里一般走不到）
            if isinstance(data, dict) and data.get("code") == -1 and "budget" in str(data.get("message", "")).lower():
                break
            inner = data.get("data") or data
            page_items = []
            pagination = {}
            if isinstance(inner, list):
                page_items = inner
            elif isinstance(inner, dict):
                page_items = inner.get("list") or []
                pagination = inner.get("pagination") or {}
            if not page_items:
                break
            items.extend(page_items)
            # 条数限制（0 = 不限制）
            if max_records > 0 and len(items) >= max_records:
                items = items[:max_records]
                break
            total = pagination.get("total") or inner.get("total", 0)
            ps = pagination.get("size", PAGE_SIZE)
            total_pages = (total + ps - 1) // ps if total else 0
            if page >= total_pages:
                break
            if page < total_pages:
                self._page_delay(page)
            page += 1
        return items

    # ---- 数据解析 ----
    @staticmethod
    def parse_offer(item: dict) -> list[dict]:
        """解析单条API记录，多厂号时拆分为多行。

        小程序API字段映射:
          createTime(毫秒戳) → 日期 | category → 产品名称 | factoryNumber → 厂号
          country → 产地 | price(元/公斤) → 价格(元/吨, ×1000)
          city → 仓库 | amount → 数量 | comment → 路由决策
        """

        def _s(val, default=""):
            if val is None or val == "":
                return default
            return str(val).strip()

        factory_raw = _s(item.get("factoryNumber"))
        country = _s(item.get("country"), "-")
        city = _s(item.get("city"), "-") or "-"
        category = _s(item.get("category")) or "-"
        amount = _s(item.get("amount")) or "-"
        comment = _s(item.get("comment")) or ""
        price_raw = _s(item.get("price")) or "-"
        create_time = _s(item.get("createTime"))

        # 分离厂号 & 品牌
        factory_codes, brand = parse_factory_and_brand(factory_raw, country)

        # 饲养方式（默认草饲，从 category 前缀提取）
        feeding_method = "草饲"
        clean_category = category
        if category.startswith("草饲"):
            feeding_method = "草饲"
            clean_category = category[2:].lstrip()
        elif category.startswith("谷饲"):
            feeding_method = "谷饲"
            clean_category = category[2:].lstrip()

        # 价格：元/公斤 → 元/吨 (×1000)
        price_final = "-"
        if price_raw and price_raw != "-":
            try:
                p = float(price_raw)
                if p == 0:
                    price_final = "0"  # 外部过滤
                else:
                    price_final = str(round(p * 1000, 2))
            except ValueError:
                price_final = price_raw

        # 日期：毫秒级Unix时间戳 → yyyy-mm-dd
        date_str = "-"
        if create_time:
            try:
                ts = int(create_time)
                if ts > 1e12:
                    ts = ts / 1000
                date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
            except (ValueError, OSError):
                date_str = create_time

        # 生成行：每个厂号一行
        rows = []
        if not factory_codes:
            if country and country != "中国":
                rows.append(
                    {
                        "日期": date_str,
                        "厂号": "-",
                        "等级": brand,
                        "产品名称": clean_category or "-",
                        "产品分类": "牛产品",
                        "饲养方式": feeding_method,
                        "产地": country,
                        "仓库": city or "-",
                        "价格": price_final,
                        "供货类型": "现货",
                        "数量": amount,
                        "comment": comment,
                    }
                )
            return rows
        for code in factory_codes:
            fn = f"\t{code}" if code else "\t-"
            rows.append(
                {
                    "日期": date_str,
                    "厂号": fn,
                    "等级": brand,
                    "产品名称": clean_category or "-",
                    "产品分类": "牛产品",
                    "饲养方式": feeding_method,
                    "产地": country or "-",
                    "仓库": city or "-",
                    "价格": price_final,
                    "供货类型": "现货",
                    "数量": amount,
                    "comment": comment,
                }
            )
        return rows

    @staticmethod
    def _classify_product(category: str) -> str:
        """按 category 分类：羊→羊产品, 猪→猪产品, 其他→牛产品"""
        if "羊" in category:
            return "羊产品"
        if "猪" in category:
            return "猪产品"
        return "牛产品"

    @staticmethod
    def _route_by_comment(row: dict, raw_item: dict | None = None) -> str:
        """按 comment 路由决策。

        返回目标DB标识:
          - 'drop'        → 丢弃
          - 'wechat_oa'   → 写入 wechat_oa.db（comment含"匹配标准厂号失败"）
          - 'market_price'→ 写入 market_prices.db（正常 + 非登记部位）
        """
        comment = row.get("comment", "")
        price_str = row.get("价格", "-")

        # 优先级1: price == 0 → 丢弃
        if price_str in ("0", "0.0", "0.00"):
            return "drop"
        try:
            if float(price_str) == 0:
                return "drop"
        except (ValueError, TypeError):
            pass

        # 优先级2: comment 含"匹配标准厂号失败" → wechat_oa
        if "匹配标准厂号失败" in comment:
            return "wechat_oa"

        # 优先级3: comment 含"非登记部位"（且不含"匹配标准厂号失败"）
        #   → 从 raw_item.category 提取饲养方式（草饲/谷饲），去掉前缀后写入 market_prices
        if "非登记部位" in comment and raw_item:
            cat = str(raw_item.get("category", "")).strip()
            if "草饲" in cat:
                row["饲养方式"] = "草饲"
            elif "谷饲" in cat:
                row["饲养方式"] = "谷饲"
            return "market_price"

        # 默认: 写入 market_prices.db
        return "market_price"

    def _filter_by_date_range(self, offers: list[dict]) -> list[dict]:
        """按日期范围过滤报盘（基于 createTime 毫秒时间戳字段）。

        当 start_date/end_date 配置时：
        - createTime 无法解析 → 丢弃（无法确定是否在范围内）
        - createTime 超出范围 → 丢弃
        - 否则保留
        """
        if not self.start_date and not self.end_date:
            return offers  # 无需过滤
        filtered = []
        dropped_unparseable = 0
        for item in offers:
            create_time = item.get("createTime")
            if not create_time:
                dropped_unparseable += 1
                continue
            try:
                ts = int(create_time)
                if ts > 1e12:
                    ts = ts / 1000
                dt = datetime.fromtimestamp(ts)
                date_str = dt.strftime("%Y-%m-%d")
            except (ValueError, OSError):
                dropped_unparseable += 1
                continue
            if self.start_date and date_str < self.start_date:
                continue
            if self.end_date and date_str > self.end_date:
                continue
            filtered.append(item)
        if dropped_unparseable:
            logger.info(f"  日期过滤: 丢弃 {dropped_unparseable} 条无法解析日期的记录")
        return filtered

    def process_offers(self, offers: list[dict]) -> tuple[list[dict], list[dict]]:
        """解析全部报盘，按comment路由分流。

        Returns: (market_prices_rows, wechat_oa_rows)
        """
        market_rows = []
        wechat_rows = []
        sk_drop = 0  # 丢弃（price==0）
        sk_fn = 0  # 厂号为空/0（仅 market_price 检查）
        sk_country = 0  # 产地为空（仅 market_price 检查）

        for item in offers:
            if self.stop_flag:
                logger.info("[INFO] 收到停止信号，中断解析...")
                break
            try:
                rows = self.parse_offer(item)
                for row in rows:
                    route = self._route_by_comment(row, item)

                    if route == "drop":
                        sk_drop += 1
                        continue

                    # 产品分类
                    row["产品分类"] = self._classify_product(row.get("产品名称", ""))

                    if route == "wechat_oa":
                        wechat_rows.append(row)
                        continue

                    # route == "market_price" → 现有过滤逻辑
                    fn = (row.get("厂号", "") or "").lstrip("\t")
                    if not fn or fn in ("-", "0"):
                        sk_fn += 1
                        continue
                    if not row.get("产地") or row["产地"] == "-":
                        sk_country += 1
                        continue

                    market_rows.append(row)
            except Exception as e:
                logger.warning(f"  [WARN] 解析失败: {e}")

        if sk_drop:
            logger.info(f"  已丢弃 {sk_drop} 条 (price=0)")
        if sk_fn:
            logger.info(f"  已过滤 {sk_fn} 条厂号为空/0")
        if sk_country:
            logger.info(f"  已过滤 {sk_country} 条产地为空")
        if wechat_rows:
            logger.warning(f"  已路由 {len(wechat_rows)} 条 → wechat_oa (匹配标准厂号失败)")

        return market_rows, wechat_rows

    # ---- 数据库操作 ----
    @staticmethod
    def _log(msg: str):
        logger.info(msg)
        logger.info(msg)

    def _init_db(self):
        """确保 market_prices.db 中的 products 和 prices 表存在（幂等）"""
        conn = sqlite3.connect(str(DB_PATH), timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        # products 表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL UNIQUE,
                data_source TEXT NOT NULL,
                product_category TEXT,
                origin TEXT,
                feeding_mode TEXT,
                product_name TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        # 兼容已存在表：补充缺失列
        existing_cols = [r[1] for r in conn.execute("PRAGMA table_info(products)").fetchall()]
        for col, col_type, default in [
            ("product_category", "TEXT", None),
            ("data_source", "TEXT", "''"),
        ]:
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE products ADD COLUMN {col} {col_type}")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_products_data_source ON products(data_source)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(product_category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_products_origin ON products(origin)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku_code)")

        # prices 表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL,
                factory_code TEXT,
                date TEXT,
                supply_type TEXT,
                price_type TEXT,
                price REAL,
                currency_type TEXT DEFAULT 'CNY',
                grade TEXT,
                spec TEXT,
                warehouse TEXT,
                quantity TEXT,
                created_at TEXT
            )
        """)
        existing_price_cols = [r[1] for r in conn.execute("PRAGMA table_info(prices)").fetchall()]
        for col, col_type in [
            ("spec", "VARCHAR(100)"),
            ("warehouse", "VARCHAR(100)"),
            ("quantity", "VARCHAR(50)"),
        ]:
            if col not in existing_price_cols:
                conn.execute(f"ALTER TABLE prices ADD COLUMN {col} {col_type}")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_sku_code ON prices(sku_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_factory_code ON prices(factory_code)")
        conn.commit()
        conn.close()

        # 确保 wechat_oa_prices 表存在
        self._ensure_wechat_oa_table()

    @staticmethod
    def _ensure_wechat_oa_table():
        """确保 wechat_oa.db 中 wechat_oa_prices 表存在（幂等）"""
        conn = sqlite3.connect(str(WECHAT_OA_DB), timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS wechat_oa_prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_miniapp TEXT NOT NULL DEFAULT '',
                product_name TEXT NOT NULL DEFAULT '',
                product_category TEXT NOT NULL DEFAULT '',
                origin TEXT NOT NULL DEFAULT '',
                part TEXT NOT NULL DEFAULT '',
                price REAL NOT NULL DEFAULT 0,
                price_min REAL NOT NULL DEFAULT 0,
                price_max REAL NOT NULL DEFAULT 0,
                price_unit TEXT NOT NULL DEFAULT '',
                price_type TEXT NOT NULL DEFAULT '',
                quantity TEXT NOT NULL DEFAULT '',
                quantity_unit TEXT NOT NULL DEFAULT '',
                published_date TEXT NOT NULL DEFAULT '',
                article_url TEXT NOT NULL DEFAULT '',
                article_title TEXT NOT NULL DEFAULT '',
                raw_data TEXT NOT NULL DEFAULT '',
                feeding_mode TEXT NOT NULL DEFAULT '',
                spec TEXT NOT NULL DEFAULT '',
                warehouse TEXT NOT NULL DEFAULT '',
                brand TEXT NOT NULL DEFAULT '',
                remark TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                currency TEXT NOT NULL DEFAULT 'RMB'
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_date ON wechat_oa_prices(published_date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_source ON wechat_oa_prices(source_miniapp)")
        conn.commit()
        conn.close()

    @staticmethod
    def _generate_sku(origin: str, product_name: str, feeding_mode: str) -> str:
        """根据产品特征生成唯一 SKU 码"""
        raw = f"{DATA_SOURCE}:{origin}:{product_name}:{feeding_mode}"
        h = hashlib.md5(raw.encode()).hexdigest()[:12].upper()
        return f"NIUXIAOHAO_{h}"

    @staticmethod
    def _now() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _upsert_product(self, conn: sqlite3.Connection, row: dict) -> str:
        """插入或更新产品记录，返回 sku_code"""
        origin = row.get("产地", "-")
        product_name = row.get("产品名称", "-")
        feeding_mode = row.get("饲养方式", "-")
        product_category = row.get("产品分类", "-")
        sku_code = self._generate_sku(origin, product_name, feeding_mode)
        now = self._now()

        conn.execute(
            """
            INSERT INTO products (
                sku_code, data_source, product_category, origin,
                feeding_mode, product_name, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(sku_code) DO NOTHING
        """,
            (sku_code, DATA_SOURCE, product_category, origin, feeding_mode, product_name, now, now),
        )
        return sku_code

    def _insert_price(self, conn: sqlite3.Connection, sku_code: str, row: dict) -> bool:
        """插入价格记录（去重：同 sku+厂号+日期+价格类型+价格 不重复插入）"""
        factory_code = (row.get("厂号", "") or "").lstrip("\t")
        date_str = row.get("日期", "-")
        supply_type = row.get("供货类型", "现货")
        grade = row.get("等级", "-")
        warehouse = row.get("仓库", "-")
        price_raw = row.get("价格", "-")
        now = self._now()

        # 价格转换
        try:
            price_val = float(price_raw)
        except (ValueError, TypeError):
            price_val = None

        if price_val is None:
            return False

        # 去重检查（sku + 厂号 + 日期 + 价格类型 + 仓库 + 等级 + 价格，完全一致才跳过）
        existing = conn.execute(
            """SELECT id FROM prices
               WHERE sku_code=? AND factory_code=? AND date=?
                 AND price_type=? AND warehouse=? AND grade=?
                 AND ABS(price - ?) < 0.01""",
            (sku_code, factory_code, date_str, "报盘价", warehouse, grade, price_val),
        ).fetchone()
        if existing:
            return False

        conn.execute(
            """
            INSERT INTO prices (
                sku_code, factory_code, date, supply_type,
                price_type, price, currency_type, grade, warehouse, quantity, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                sku_code,
                factory_code,
                date_str,
                supply_type,
                "报盘价",
                price_val,
                "CNY",
                grade,
                warehouse,
                row.get("数量", "-"),
                now,
            ),
        )
        return True

    def save_to_db(self, parsed: list[dict]) -> dict:
        """将解析后的数据写入 market_prices.db，返回统计信息"""
        conn = sqlite3.connect(str(DB_PATH), timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        product_count = 0
        price_count = 0
        try:
            for row in parsed:
                if self.stop_flag:
                    break
                sku_code = self._upsert_product(conn, row)
                if self._insert_price(conn, sku_code, row):
                    price_count += 1
                product_count += 1  # 每个 row 都对应一个产品（即使价格去重）
            conn.commit()
            # 去重：删除完全重复的价格（同 sku+厂号+日期+价格类型+仓库+等级+价格 保留第一条）
            removed = conn.execute("""
                DELETE FROM prices WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM prices
                    GROUP BY sku_code, factory_code, date,
                             COALESCE(price_type,''),
                             COALESCE(warehouse,''),
                             COALESCE(grade,''),
                             COALESCE(ABS(price),0)
                )
            """).rowcount
        finally:
            conn.close()

        return {"products": product_count, "prices": price_count, "duplicates_removed": removed}

    def _save_to_wechat_oa(self, rows: list[dict]) -> int:
        """将 comment 路由到 wechat_oa 的条目写入 wechat_oa.db（INSERT ON CONFLICT DO NOTHING 去重）"""
        if not rows:
            return 0
        conn = sqlite3.connect(str(WECHAT_OA_DB), timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        inserted = 0
        now = self._now()
        try:
            for row in rows:
                if self.stop_flag:
                    break
                price = row.get("价格", "0")
                try:
                    price_val = float(price)
                except (ValueError, TypeError):
                    price_val = 0

                if price_val == 0:
                    continue

                # 映射: row → wechat_oa_prices 列
                product_name = row.get("产品名称", "-")
                origin = row.get("产地", "-")
                fn = (row.get("厂号", "") or "").lstrip("\t")
                brand = row.get("等级", "-")
                warehouse = row.get("仓库", "-")
                quantity = row.get("数量", "-")
                date_str = row.get("日期", "-")
                feeding_mode = row.get("饲养方式", "草饲")
                product_category = row.get("产品分类", "牛产品")
                comment = row.get("comment", "")

                # 去重：同 source + part + product_name + price + date
                existing = conn.execute(
                    """SELECT id FROM wechat_oa_prices
                       WHERE source_miniapp=? AND part=? AND product_name=?
                         AND ABS(price - ?) < 0.01 AND published_date=?""",
                    (DATA_SOURCE, fn, product_name, price_val, date_str),
                ).fetchone()
                if existing:
                    continue

                conn.execute(
                    """INSERT INTO wechat_oa_prices (
                        source_miniapp, product_name, product_category, origin, part,
                        price, price_min, price_max, price_unit, price_type,
                        quantity, quantity_unit, published_date, article_url, article_title,
                        raw_data, feeding_mode, spec, warehouse, brand, remark, created_at, currency
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        DATA_SOURCE,  # source_miniapp
                        product_name,
                        product_category,
                        origin,
                        fn,  # part
                        price_val,  # price
                        price_val,  # price_min
                        price_val,  # price_max
                        "元/吨",  # price_unit
                        "报盘价",  # price_type
                        quantity,
                        "",  # quantity_unit
                        date_str,  # published_date
                        "",  # article_url
                        "",  # article_title
                        json.dumps(row, ensure_ascii=False),  # raw_data: 完整解析行
                        feeding_mode,
                        "",  # spec
                        warehouse,
                        brand,
                        comment,  # remark
                        now,  # created_at
                        "CNY",  # currency
                    ),
                )
                inserted += 1
            conn.commit()
        finally:
            conn.close()
        self._ensure_wechat_oa_table()  # 确保下次可用
        return inserted

    def run(self) -> dict:
        logger.info("=" * 60)
        logger.info("牛小号 牛肉报盘爬虫 (小程序API)")
        logger.info(f"启动: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"数据来源: {DATA_SOURCE}")
        logger.info("=" * 60)
        if self.stop_flag:
            logger.info("[INFO] 启动前收到停止信号，取消运行")
            return {"success": True, "total": 0, "stopped": True}
        logger.info("[1/4] 游客登录...")
        sys.stdout.flush()
        if not self.login_as_guest():
            msg = "[FATAL] 无法登录"
            logger.info(msg)
            sys.stdout.flush()
            return {"success": False, "error": msg}
        logger.info("[2/4] 获取分类...")
        sys.stdout.flush()
        self.fetch_categories()
        logger.info(f"  分类数: {len(self.categories)}")
        sys.stdout.flush()
        logger.info(f"[3/4] 获取报盘 (max_records={self.max_records or '不限制'})...")
        sys.stdout.flush()
        offers = self.fetch_all_offers(max_records=self.max_records)
        if not offers:
            msg = "[WARN] 无数据"
            logger.info(msg)
            sys.stdout.flush()
            return {"success": True, "total": 0}

        # 日期范围过滤
        if self.start_date or self.end_date:
            before_count = len(offers)
            offers = self._filter_by_date_range(offers)
            logger.info(f"  日期过滤: {before_count} → {len(offers)} 条")
            sys.stdout.flush()

        # 最终 max_records 截断（日期过滤后，确保输出数量精确受控）
        if self.max_records > 0 and len(offers) > self.max_records:
            logger.info(f"  max_records 截断: {len(offers)} → {self.max_records} 条")
            offers = offers[: self.max_records]
            sys.stdout.flush()

        logger.info("[4/4] 解析入库...")
        sys.stdout.flush()
        market_rows, wechat_rows = self.process_offers(offers)
        logger.info(f"  解析: {len(market_rows)} 条 → market_prices | {len(wechat_rows)} 条 → wechat_oa")

        # 写入 market_prices.db
        result = self.save_to_db(market_rows)
        logger.info(f"  market_prices: {result['prices']} 条价格 | 去重移除 {result['duplicates_removed']} 条")

        # 写入 wechat_oa.db
        oa_count = self._save_to_wechat_oa(wechat_rows)
        if oa_count:
            logger.warning(f"  wechat_oa: {oa_count} 条 (匹配标准厂号失败)")

        total = len(market_rows) + len(wechat_rows)
        logger.info("\n" + "=" * 60)
        logger.info(f"完成！总计 {total} 条 (market_prices: {result['prices']} | wechat_oa: {oa_count})")
        logger.info("=" * 60)
        return {"success": True, "total": total, "market_prices": result["prices"], "wechat_oa": oa_count, **result}


def main():
    crawler = NiuxiaohaoCrawler()
    try:
        result = crawler.run()
        if not result.get("success"):
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("\n[INFO] 用户中断")
    except Exception as e:
        logger.info(f"\n[FATAL] {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
