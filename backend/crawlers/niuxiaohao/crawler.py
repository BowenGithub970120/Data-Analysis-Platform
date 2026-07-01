#!/usr/bin/env python3
"""
牛小号 牛肉报盘爬虫
===================================
目标网站: https://mini.cokuai.com/#/
爬取模式: 游客模式（手机号 18800000000 / 密码 123456）
厂号清洗: 按产地对照 CIFER 注册表规范化，自动提取品牌，多厂号拆行
"""

import hashlib
import json
import logging
import random
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

# ============================================================
# 配置
# ============================================================
BASE_URL = "https://mini.cokuai.com/api"

# 项目根目录（backend/crawlers/niuxiaohao/ → backend/crawlers/ → backend/ → 项目根）
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "database" / "data"
LOG_DIR = Path(__file__).resolve().parent / "logs"
CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoints"

# market_prices.db 数据库路径
DB_PATH = DATA_DIR / "market_prices.db"

GUEST_PHONE = "18800000000"
GUEST_PASSWORD = "123456"

PAGE_SIZE = 20
MIN_DELAY = 0.1
MAX_DELAY = 0.3
MAX_RETRIES = 3

# 数据源标识（写入 products.data_source + prices 关联）
DATA_SOURCE = "niuxiaohao"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15",
]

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
        self.session = requests.Session()
        self._rotate_ua()
        self.token = None
        self.categories = {}
        self.log_callback = log_callback
        self.stop_flag = False
        self.max_records = max_records
        self.start_date = start_date
        self.end_date = end_date
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        _load_cifer()
        self._init_db()

    def _rotate_ua(self):
        ua = random.choice(USER_AGENTS)
        self.session.headers.update(
            {
                "User-Agent": ua,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
                "Content-Type": "application/json",
                "Referer": "https://mini.cokuai.com/",
                "Origin": "https://mini.cokuai.com",
                "Sec-Fetch-Dest": "empty",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Site": "same-origin",
            }
        )

    def _random_delay(self):
        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    # ---- 认证 ----
    def login_as_guest(self) -> bool:
        url = f"{BASE_URL}/app/user/login/password"
        payload = {"phone": GUEST_PHONE, "password": GUEST_PASSWORD}
        try:
            resp = self.session.post(url, json=payload, timeout=15)
            data = resp.json()
        except Exception as e:
            print(f"[ERROR] 登录失败: {e}")
            return False
        if resp.status_code != 200:
            print(f"[ERROR] 登录返回 {resp.status_code}: {data}")
            return False
        token = (data.get("data") or {}).get("token") if isinstance(data, dict) else None
        if not token:
            print(f"[ERROR] 未找到 token: {json.dumps(data, ensure_ascii=False)[:500]}")
            return False
        self.token = token
        self.session.headers["Authorization"] = token
        print("[OK] 游客登录成功")
        return True

    # ---- API 请求 ----
    def _api_request(self, method: str, path: str, **kwargs) -> dict | list | None:
        url = f"{BASE_URL}{path}"
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = self.session.request(method, url, timeout=20, **kwargs)
            except Exception:
                if attempt < MAX_RETRIES:
                    time.sleep(2**attempt)
                continue
            if resp.status_code == 429:
                time.sleep(random.uniform(3, 8))
                self._rotate_ua()
                continue
            if resp.status_code == 401:
                print("  Token 过期，重新登录...")
                if self.login_as_guest():
                    continue
                return None
            if resp.status_code != 200:
                if attempt < MAX_RETRIES:
                    time.sleep(2**attempt)
                    continue
                return None
            try:
                return resp.json()
            except json.JSONDecodeError:
                return None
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
        print(f"  共 {len(self.categories)} 个一级分类，{len(all_subcats)} 个子分类")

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
                print(f"  从断点恢复: 已有 {len(all_items)} 条，从第 {start_idx + 1} 个分类继续")
            except Exception as e:
                print(f"  断点加载失败: {e}")

        for i in range(start_idx, len(all_subcats)):
            if self.stop_flag:
                print("[INFO] 收到停止信号，中断爬取...")
                break
            if max_records > 0 and len(all_items) >= max_records:
                print(f"  [INFO] 已达到最大记录数 {max_records}，停止遍历子分类")
                all_items = all_items[:max_records]
                break
            subcat = all_subcats[i]
            cat_items = self._fetch_offers_paginated(category=subcat, max_records=max_records, quiet=True)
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
            print(f"  [{i + 1}/{len(all_subcats)}] {subcat}: +{new_count} 新 → 累计 {len(all_items)}{eta}")
            checkpoint_file.write_text(
                json.dumps({"ids": list(seen_ids), "items": all_items, "idx": i + 1}, ensure_ascii=False),
                encoding="utf-8",
            )
            if i < len(all_subcats) - 1:
                self._random_delay()

        if checkpoint_file.exists():
            checkpoint_file.unlink()
        print(f"[OK] 遍历 {len(all_subcats)} 个子分类，共获取 {len(all_items)} 条（去重后）")
        return all_items

    def _fetch_offers_paginated(self, category: str = "", max_records: int = 0, quiet: bool = False) -> list[dict]:
        items = []
        page = 1
        while True:
            data = self.fetch_offers(page=page, size=PAGE_SIZE, category=category)
            if data is None:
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
            total = pagination.get("total", 0)
            ps = pagination.get("size", PAGE_SIZE)
            total_pages = (total + ps - 1) // ps if total else 0
            if page >= total_pages:
                break
            if page < total_pages:
                self._random_delay()
            page += 1
        return items

    # ---- 数据解析 ----
    @staticmethod
    def parse_offer(item: dict) -> list[dict]:
        """解析单条API记录，多厂号时拆分为多行"""

        def _s(val, default=""):
            if val is None or val == "":
                return default
            return str(val).strip()

        factory_raw = _s(item.get("factoryNumber"))
        country = _s(item.get("country"), "-")
        city = _s(item.get("city"), "-")
        category = _s(item.get("category")) or "-"
        price_raw = _s(item.get("price")) or "-"
        release_time = _s(item.get("releaseTime"))

        # 分离厂号 & 品牌
        factory_codes, brand = parse_factory_and_brand(factory_raw, country)

        # 饲养方式
        feeding_method = "草饲"
        if category.startswith("草饲"):
            feeding_method = "草饲"
            category = category[2:]
        elif category.startswith("谷饲"):
            feeding_method = "谷饲"
            category = category[2:]

        # 价格
        price_final = "-"
        if price_raw and price_raw != "-":
            try:
                price_final = str(round(float(price_raw) * 1000, 2))
            except ValueError:
                price_final = price_raw

        # 日期
        date_str = "-"
        if release_time:
            try:
                ts = int(release_time)
                if ts > 1e12:
                    ts = ts / 1000
                date_str = datetime.fromtimestamp(ts).strftime("%m月%d日")
            except (ValueError, OSError):
                date_str = release_time

        # 生成行：每个厂号一行（中国且无厂号→丢弃；非中国无厂号→保留，厂号设为 -）
        rows = []
        if not factory_codes:
            if country and country != "中国":
                rows.append(
                    {
                        "日期": date_str,
                        "厂号": "-",
                        "等级": brand,
                        "产品名称": category or "-",
                        "产品分类": "牛产品",
                        "饲养方式": feeding_method,
                        "产地": country,
                        "仓库": city or "-",
                        "价格": price_final,
                        "供货类型": "现货",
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
                    "产品名称": category or "-",
                    "产品分类": "牛产品",
                    "饲养方式": feeding_method,
                    "产地": country or "-",
                    "仓库": city or "-",
                    "价格": price_final,
                    "供货类型": "现货",
                }
            )
        return rows

    def _filter_by_date_range(self, offers: list[dict]) -> list[dict]:
        """按日期范围过滤报盘（基于 releaseTime 字段）"""
        filtered = []
        for item in offers:
            release_time = item.get("releaseTime")
            if release_time:
                try:
                    ts = int(release_time)
                    if ts > 1e12:
                        ts = ts / 1000
                    dt = datetime.fromtimestamp(ts)
                    date_str = dt.strftime("%Y-%m-%d")
                except (ValueError, OSError):
                    # 无法解析日期则保留
                    filtered.append(item)
                    continue
                if self.start_date and date_str < self.start_date:
                    continue
                if self.end_date and date_str > self.end_date:
                    continue
            filtered.append(item)
        return filtered

    def process_offers(self, offers: list[dict]) -> list[dict]:
        """解析全部报盘，过滤无效数据，多厂号拆行"""
        parsed = []
        sk_price = 0
        sk_fn = 0
        sk_country = 0
        for item in offers:
            if self.stop_flag:
                print("[INFO] 收到停止信号，中断解析...")
                break
            try:
                rows = self.parse_offer(item)
                for row in rows:
                    # 过滤价格=0
                    pr = row.get("价格", "")
                    if pr in ("", "-", "0", "0.0", "0.00") or (pr.replace(".", "", 1).isdigit() and float(pr) == 0):
                        sk_price += 1
                        continue
                    # 过滤厂号为空或0
                    fn = (row.get("厂号", "") or "").lstrip("\t")
                    if not fn or fn in ("-", "0"):
                        sk_fn += 1
                        continue
                    # 过滤产地为空
                    if not row.get("产地") or row["产地"] == "-":
                        sk_country += 1
                        continue
                    parsed.append(row)
            except Exception as e:
                print(f"  [WARN] 解析失败: {e}")
        if sk_price:
            print(f"  已过滤 {sk_price} 条价格无效")
        if sk_fn:
            print(f"  已过滤 {sk_fn} 条厂号为空/0")
        if sk_country:
            print(f"  已过滤 {sk_country} 条产地为空")
        return parsed

    # ---- 数据库操作 ----
    @staticmethod
    def _log(msg: str):
        logger.info(msg)
        print(msg)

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
                price_type, price, currency_type, grade, warehouse, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (sku_code, factory_code, date_str, supply_type, "报盘价", price_val, "CNY", grade, warehouse, now),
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

    def run(self) -> dict:
        print("=" * 60)
        print("牛小号 牛肉报盘爬虫 (DB 直写模式)")
        print(f"启动: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"目标库: {DB_PATH}")
        print("=" * 60)
        if self.stop_flag:
            print("[INFO] 启动前收到停止信号，取消运行")
            return {"success": True, "total": 0, "stopped": True}
        print("\n[1/4] 游客登录...")
        if not self.login_as_guest():
            msg = "[FATAL] 无法登录"
            print(msg)
            return {"success": False, "error": msg}
        print("\n[2/4] 获取分类...")
        self.fetch_categories()
        print(f"  分类数: {len(self.categories)}")
        print(f"\n[3/4] 获取报盘 (max_records={self.max_records or '不限制'})...")
        offers = self.fetch_all_offers(max_records=self.max_records)
        if not offers:
            msg = "[WARN] 无数据"
            print(msg)
            return {"success": True, "total": 0}

        # 日期范围过滤
        if self.start_date or self.end_date:
            before_count = len(offers)
            offers = self._filter_by_date_range(offers)
            print(f"  日期过滤: {before_count} → {len(offers)} 条")

        print("\n[4/4] 解析入库...")
        parsed = self.process_offers(offers)
        print(f"  解析后: {len(parsed)} 条有效记录")
        result = self.save_to_db(parsed)
        print(f"  入库: {result['prices']} 条价格 | 去重移除 {result['duplicates_removed']} 条")
        print("\n" + "=" * 60)
        print(f"完成！总计解析 {len(parsed)} 条，入库 {result['prices']} 条")
        print("=" * 60)
        return {"success": True, "total": len(parsed), **result}


def main():
    crawler = NiuxiaohaoCrawler()
    try:
        result = crawler.run()
        if not result.get("success"):
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n[INFO] 用户中断")
    except Exception as e:
        print(f"\n[FATAL] {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
