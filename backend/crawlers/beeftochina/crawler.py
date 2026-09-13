"""
必孚爬虫核心 - Selenium 交互抓取
"""

import contextlib
import json
import logging
import os
import re
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

try:
    from chinese_calendar import is_workday

    _HAS_CHINESE_CALENDAR = True
except ImportError:
    _HAS_CHINESE_CALENDAR = False

try:
    from selenium import webdriver
    from selenium.common.exceptions import TimeoutException
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    _HAS_SELENIUM = True
except ImportError:  # pragma: no cover
    _HAS_SELENIUM = False

    # 提供占位类型，避免运行时 NameError
    class webdriver:  # type: ignore[no-redef]
        class Chrome:
            pass

    class Options:  # type: ignore[no-redef]
        pass

    class By:  # type: ignore[no-redef]
        CSS_SELECTOR = "css selector"

    class EC:  # type: ignore[no-redef]
        @staticmethod
        def presence_of_element_located(*args, **kwargs):
            pass

    class WebDriverWait:  # type: ignore[no-redef]
        pass

    class TimeoutException(Exception):  # type: ignore[no-redef]
        pass


logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)

# 必孚(www.beeftochina.com.cn)在本机被 DNS 劫持：本地解析器返回错误 IP(如 1.194.31.46)，
# 该节点对 TLS ClientHello 直接回 fatal alert internal_error，导致 Chrome 报
# ERR_SSL_PROTOCOL_ERROR。这里用 Chrome 的 host-resolver 规则强制解析到正确的阿里云 CDN
# 节点（可用 114.114.114.114 / 223.5.5.5 查询）。若 CDN 更换节点，改下面的默认值，或用
# 环境变量 BEEFTOCHINA_RESOLVE_IP 覆盖即可，无需改代码。
_BEEFTOCHINA_DEFAULT_IP = "140.249.145.113"


def _beeftochina_resolve_rules() -> str:
    """返回 Chrome --host-resolver-rules 的值；未配置 IP 时返回空串。"""
    ip = os.environ.get("BEEFTOCHINA_RESOLVE_IP", _BEEFTOCHINA_DEFAULT_IP).strip()
    if not ip:
        return ""
    return f"MAP www.beeftochina.com.cn {ip}"


class HumanLike:
    """模拟人类操作：随机延迟"""

    def __init__(self):
        import random as _random

        self._rng = _random.Random()

    def jitter(self, base: float, pct: float = 0.30) -> float:
        """在 base * (1±pct) 范围内返回随机秒数"""
        return base * (1.0 + self._rng.uniform(-pct, pct))

    def sleep(self, base: float, pct: float = 0.30):
        """带随机抖动的 sleep"""
        time.sleep(self.jitter(base, pct))


class BeefToChinaCrawler:
    LOGIN_URL = "https://www.beeftochina.com.cn/cn/login"
    DATA_URL = "https://www.beeftochina.com.cn/cn/BTCPrice"
    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    def __init__(
        self,
        db_path: str,
        username: str = os.getenv("BEEF_TO_CHINA_USERNAME", ""),
        password: str = os.getenv("BEEF_TO_CHINA_PASSWORD", ""),
        use_proxy: bool = False,
        proxy_address: str = "",
        page_timeout: int = 30,
        implicit_wait: int = 10,
        log_callback: Callable[[str], None] | None = None,
    ):
        self.db_path = db_path
        self.username = username
        self.password = password
        self.use_proxy = use_proxy
        self.proxy_address = proxy_address
        self.page_timeout = max(10, min(page_timeout, 120))
        self.implicit_wait = max(0, min(implicit_wait, 60))
        self.log_callback = log_callback
        self.stop_flag = False
        self.human = HumanLike()
        self._driver = None
        # cookie_file 固定指向爬虫模块目录（与 update_cookies.py 同目录）
        # Comment restored (encoding fix)
        _CRAWLER_DIR = os.path.dirname(os.path.abspath(__file__))
        self.cookie_file = os.path.join(_CRAWLER_DIR, "beeftochina_cookies.json")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _log(self, msg: str):
        logger.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    def _init_db(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")

        # 兼容统一数据库结构
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL UNIQUE,
                data_source TEXT NOT NULL,
                product_category TEXT,
                origin TEXT NOT NULL,
                feeding_mode TEXT,
                product_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL,
                factory_code TEXT,
                date TEXT NOT NULL,
                supply_type TEXT,
                price_type TEXT,
                price REAL,
                change_value REAL,
                change_ratio REAL,
                compare_date TEXT,
                currency_type TEXT DEFAULT 'CNY',
                grade TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_sku_code ON prices(sku_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_supply_type ON prices(supply_type)")
        conn.commit()
        self._migrate_prices_unique_index(conn)
        conn.close()

    def _migrate_prices_unique_index(self, conn: sqlite3.Connection) -> None:
        """为必孚 prices 数据建立部分唯一索引，从源头杜绝重复插入（幂等迁移）。

        prices 表被多个爬虫（必孚/牧集/牛小号/微信小程序等）共用，
        因此唯一索引必须是部分索引（PARTIAL），只约束必孚数据
        （sku_code 以 'BTC_' 开头，见 _save_records 中的 sku 生成规则）。

        注意：SQLite 无法对已存在重复数据的表直接创建唯一索引，
        必须先按与 _dedup_db 相同的业务键清理存量重复，再建索引。
        """
        try:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?",
                ("uq_prices_btc_dedup",),
            ).fetchone()
            if exists:
                return
            conn.execute("PRAGMA journal_mode=WAL")
            # 1) 先清理必孚存量重复（关键列 IS NOT NULL，避免 NULL 分组误删）
            cur = conn.cursor()
            cur.execute("""
                DELETE FROM prices
                WHERE substr(sku_code, 1, 4) = 'BTC_'
                  AND sku_code IS NOT NULL
                  AND factory_code IS NOT NULL
                  AND date IS NOT NULL
                  AND supply_type IS NOT NULL
                  AND price IS NOT NULL
                  AND grade IS NOT NULL
                  AND currency_type IS NOT NULL
                  AND rowid NOT IN (
                      SELECT MIN(rowid) FROM prices
                      WHERE substr(sku_code, 1, 4) = 'BTC_'
                        AND sku_code IS NOT NULL
                        AND factory_code IS NOT NULL
                        AND date IS NOT NULL
                        AND supply_type IS NOT NULL
                        AND price IS NOT NULL
                        AND grade IS NOT NULL
                        AND currency_type IS NOT NULL
                      GROUP BY sku_code, factory_code, date, supply_type, price, grade, currency_type
                  )
            """)
            if cur.rowcount:
                logger.info("迁移：清理必孚历史重复数据 %d 条", cur.rowcount)
            # 2) 创建部分唯一索引（与 _dedup_db / _dedupe_records 的业务键一致）
            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS uq_prices_btc_dedup
                ON prices(sku_code, factory_code, date, supply_type, price, grade, currency_type)
                WHERE substr(sku_code, 1, 4) = 'BTC_'
            """)
            conn.commit()
            logger.info("迁移：已为必孚 prices 数据创建唯一索引 uq_prices_btc_dedup")
        except Exception:
            logger.exception("迁移：创建 prices 唯一索引失败（不影响爬虫运行，由 _dedup_db 兜底）")
            conn.rollback()

    def _dedup_db(self, start_date: str | None = None, end_date: str | None = None) -> int:
        """按业务键清理必孚 prices 重复数据，保留 rowid 最小的那条。

        仅处理必孚数据（sku_code 以 'BTC_' 开头），不影响其他爬虫共用的行；
        传入 start_date/end_date 时只清理该日期范围内的重复（含两端），
        不传时清理全部必孚历史数据。关键列为 NULL 的行不参与分组，避免误删。
        """
        if not os.path.exists(self.db_path):
            return 0
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            cur = conn.cursor()
            if start_date is not None and end_date is not None:
                cur.execute(
                    """
                    DELETE FROM prices
                    WHERE substr(sku_code, 1, 4) = 'BTC_'
                      AND sku_code IS NOT NULL
                      AND factory_code IS NOT NULL
                      AND date IS NOT NULL
                      AND supply_type IS NOT NULL
                      AND price IS NOT NULL
                      AND grade IS NOT NULL
                      AND currency_type IS NOT NULL
                      AND date >= ?
                      AND date <= ?
                      AND rowid NOT IN (
                          SELECT MIN(rowid) FROM prices
                          WHERE substr(sku_code, 1, 4) = 'BTC_'
                            AND sku_code IS NOT NULL
                            AND factory_code IS NOT NULL
                            AND date IS NOT NULL
                            AND supply_type IS NOT NULL
                            AND price IS NOT NULL
                            AND grade IS NOT NULL
                            AND currency_type IS NOT NULL
                            AND date >= ?
                            AND date <= ?
                          GROUP BY sku_code, factory_code, date, supply_type, price, grade, currency_type
                      )
                    """,
                    (start_date, end_date, start_date, end_date),
                )
            else:
                cur.execute(
                    """
                    DELETE FROM prices
                    WHERE substr(sku_code, 1, 4) = 'BTC_'
                      AND sku_code IS NOT NULL
                      AND factory_code IS NOT NULL
                      AND date IS NOT NULL
                      AND supply_type IS NOT NULL
                      AND price IS NOT NULL
                      AND grade IS NOT NULL
                      AND currency_type IS NOT NULL
                      AND rowid NOT IN (
                          SELECT MIN(rowid) FROM prices
                          WHERE substr(sku_code, 1, 4) = 'BTC_'
                            AND sku_code IS NOT NULL
                            AND factory_code IS NOT NULL
                            AND date IS NOT NULL
                            AND supply_type IS NOT NULL
                            AND price IS NOT NULL
                            AND grade IS NOT NULL
                            AND currency_type IS NOT NULL
                          GROUP BY sku_code, factory_code, date, supply_type, price, grade, currency_type
                      )
                    """
                )
            removed = cur.rowcount
            conn.commit()
            return removed
        finally:
            conn.close()

    def _save_records(self, records: list[dict]) -> int:
        if not records:
            return 0
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        cur = conn.cursor()
        inserted = 0

        import hashlib

        # 批量累积 product/prices 参数
        product_params = []
        price_params = []
        now_iso = datetime.now().isoformat()

        for d in records:
            try:
                # 关键列做 NULL 兜底，保证与唯一索引/去重键的语义一致
                supply_type = d.get("供货类型") or "-"
                origin = d.get("产地") or "-"
                part = d.get("部位") or "-"
                factory_code = d.get("厂号") or "-"
                price = d.get("价格") or 0.0
                grade = d.get("等级") or "-"
                updated_at = d.get("更新时间") or "-"
                feeding_mode = d.get("饲养方式") or "-"
                currency_type = d.get("货币类型") or "CNY"

                # 生成虚拟 SKU
                raw_str = f"必孚数据|{origin}|{part}|{feeding_mode}"
                sku_code = "BTC_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

                product_params.append((sku_code, origin, feeding_mode, part, now_iso, now_iso))

                price_params.append(
                    (sku_code, factory_code, updated_at, supply_type, price, grade, currency_type, now_iso)
                )
            except Exception:
                logger.exception("Unexpected error in crawler")

        if product_params:
            cur.executemany(
                """
                INSERT OR IGNORE INTO products (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at)
                VALUES (?, '必孚数据', '牛产品', ?, ?, ?, ?, ?)
            """,
                product_params,
            )

        if price_params:
            # OR IGNORE 配合 uq_prices_btc_dedup 部分唯一索引，从源头跳过重复行；
            # 即使索引尚未建立（迁移失败），也不会抛错，由 _dedup_db 兜底清理。
            cur.executemany(
                """
                INSERT OR IGNORE INTO prices
                (sku_code, factory_code, date, supply_type, price, grade, currency_type, created_at)
                VALUES (?,?,?,?,?,?,?,?)
            """,
                price_params,
            )
            inserted = cur.rowcount

        conn.commit()
        conn.close()
        return inserted

    def get_stats(self) -> dict:
        if not os.path.exists(self.db_path):
            return {"total": 0, "today": 0, "last_update": None}
        try:
            conn = sqlite3.connect(self.db_path, timeout=30)
            total = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '必孚数据'"
            ).fetchone()[0]
            today = datetime.now().strftime("%Y-%m-%d")
            today_c = conn.execute(
                "SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '必孚数据' AND p.date=?",
                (today,),
            ).fetchone()[0]
            last = conn.execute(
                "SELECT MAX(date) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source = '必孚数据'"
            ).fetchone()[0]
            conn.close()
            return {"total": total, "today": today_c, "last_update": last}
        except Exception as e:
            logger.error(f"必孚统计失败: {e}")
            return {"total": 0, "today": 0, "last_update": None}

    def _normalize_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", (text or "")).strip()

    def _normalize_price(self, text: str) -> float | None:
        val = (text or "").strip().replace(",", "")
        if not val:
            return None
        match = re.search(r"-?\d+(?:\.\d+)?", val)
        if match:
            return float(match.group(0))
        return None

    def _dedupe_records(self, records: list[dict]) -> list[dict]:
        seen = set()
        result = []
        for r in records:
            key = (
                r.get("供货类型", "-"),
                r.get("更新时间", "-"),
                r.get("产地", "-"),
                r.get("部位", "-"),
                r.get("厂号", "-"),
                r.get("等级", "-"),
                r.get("价格", 0),
                r.get("饲养方式", "-"),
                r.get("货币类型", "CNY"),
            )
            if key in seen:
                continue
            seen.add(key)
            result.append(r)
        return result

    def _create_driver(self):
        options = Options()
        # Comment restored (encoding fix)
        # options.add_argument('--headless=new')
        # Comment restored (encoding fix)
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--disable-web-security")
        options.add_argument("--allow-running-insecure-content")
        # Comment restored (encoding fix)
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument(f"--user-agent={self.USER_AGENT}")
        options.add_argument("--window-size=1920,1080")
        if self.use_proxy and self.proxy_address:
            options.add_argument(f"--proxy-server={self.proxy_address.split('@')[-1]}")
        else:
            # 国内站点默认不走代理：本机环境存在全局 HTTPS_PROXY（如 127.0.0.1:17891 外网代理，
            # 供 Mexico 等使用），Chrome 会继承该代理，导致访问国内站点时 TLS 握手失败
            # (ERR_SSL_PROTOCOL_ERROR)。显式强制直连，覆盖系统/环境代理设置。
            options.add_argument("--no-proxy-server")

        # 修正本地 DNS 劫持：无论是否走代理，都强制把 www.beeftochina.com.cn 解析到正确 CDN 节点
        _resolve_rules = _beeftochina_resolve_rules()
        if _resolve_rules:
            options.add_argument(f"--host-resolver-rules={_resolve_rules}")

        # Comment restored (encoding fix)
        _chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        from pathlib import Path as _Path

        for _cp in _chrome_paths:
            if _Path(_cp).exists():
                options.binary_location = _cp
                logger.info(f"[BeefToChina] 使用 Chrome: {_cp}")
                break
        else:
            logger.warning("Operation completed.")  # encoding fix

        # 使用本地缓存的最新 chromedriver，跳过 SeleniumManager 自动下载（避免网络问题）
        driver = self._create_driver_with_cached_chromedriver(options)

        # Comment restored (encoding fix)
        driver.set_page_load_timeout(self.page_timeout)
        driver.set_script_timeout(max(30, self.page_timeout // 2))
        driver.implicitly_wait(self.implicit_wait)
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                    Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
                    window.chrome = { runtime: {} };
                """
            },
        )
        return driver

    def _detect_chrome_major_version(self, chrome_path):
        """探测本机 Chrome 主版本号（如 151）。多策略回退，失败返回 None。

        策略1：读取 Windows 注册表 BLBeacon/version（最快、不会因已有 Chrome 实例而卡死）。
        策略2：执行 chrome.exe --version（带 10s 超时 + CREATE_NO_WINDOW，避免卡死）。
        """
        import re

        # 策略1：Windows 注册表（最稳，无需启动进程）
        try:
            import winreg

            reg_paths = [
                r"SOFTWARE\Google\Chrome\BLBeacon",
                r"SOFTWARE\WOW6432Node\Google\Chrome\BLBeacon",
            ]
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for rp in reg_paths:
                    try:
                        with winreg.OpenKey(hive, rp) as key:
                            raw = winreg.QueryValueEx(key, "version")[0]
                            major = int(str(raw).split(".")[0])
                            if major > 0:
                                return major
                    except OSError:
                        continue
        except Exception:
            pass

        # 策略2：chrome.exe --version（带超时，避免已有实例导致卡死）
        if chrome_path and os.path.exists(chrome_path):
            try:
                proc = subprocess.run(
                    [chrome_path, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=0x08000000,  # CREATE_NO_WINDOW
                )
                out = proc.stdout or proc.stderr or ""
                m = re.search(r"(\d+)\.\d+\.\d+\.\d+", out)
                if m:
                    return int(m.group(1))
            except Exception:
                pass

        return None

    def _create_driver_with_cached_chromedriver(self, options):
        """按 Chrome 主版本匹配本地缓存的 chromedriver；缓存未命中则回退 SeleniumManager。

        为兼顾"离线/稳定"与"匹配浏览器版本"两个目标：
        1) 优先在 ~/.cache/selenium/chromedriver/win64/ 中选取主版本号与 Chrome 一致的缓存，
           这样日常运行无需联网下载；
        2) 缓存未命中（例如 Chrome 升级到 151 而缓存仍是 149）时，回退到 Selenium 4.6+
           内置的 Selenium Manager，由其自动下载并缓存与浏览器匹配的 chromedriver。
        下载后的 chromedriver 也会被缓存到上述目录，后续运行可继续走缓存路径，
        从而避免每次都触发网络下载（缓解 GFW 导致 SeleniumManager 卡死的问题）。
        """
        import re
        from pathlib import Path as _Path

        from selenium.webdriver.chrome.service import Service

        # 1) 探测 Chrome 主版本号（options.binary_location 已在 _create_driver 中确定）
        chrome_major = self._detect_chrome_major_version(getattr(options, "binary_location", None))

        # 2) 收集缓存中可用的 chromedriver 版本
        cache_dir = _Path.home() / ".cache/selenium/chromedriver/win64"
        versions = []
        if cache_dir.exists():
            for d in cache_dir.iterdir():
                if d.is_dir():
                    exe = d / "chromedriver.exe"
                    if exe.exists():
                        m = re.match(r"(\d+)\.(\d+)\.(\d+)\.(\d+)", d.name)
                        if m:
                            versions.append((tuple(map(int, m.groups())), str(exe)))

        # 3) 优先选择主版本匹配且最新的缓存 chromedriver
        selected = None
        if chrome_major is not None:
            versions.sort(key=lambda x: x[0], reverse=True)
            for ver, path in versions:
                if ver[0] == chrome_major:
                    selected = path
                    logger.info(
                        f"[BeefToChina] 命中缓存 chromedriver "
                        f"{ver[0]}.{ver[1]}.{ver[2]}.{ver[3]} (Chrome 主版本 {chrome_major})"
                    )
                    break

        # 4) 缓存未命中 -> 回退 SeleniumManager 自动下载匹配版本
        if selected is None:
            if chrome_major is not None:
                logger.warning(
                    f"[BeefToChina] 缓存中无匹配 Chrome {chrome_major} 的 chromedriver，"
                    f"回退 SeleniumManager 自动下载"
                )
            else:
                logger.warning("[BeefToChina] 无法探测 Chrome 版本，回退 SeleniumManager")
            # Selenium 4.6+ 内置 Selenium Manager 会按浏览器版本自动解析并下载匹配 chromedriver，
            # 下载后也会缓存到上述目录，后续运行可继续走缓存路径。
            return webdriver.Chrome(options=options)

        service = Service(executable_path=selected)
        logger.info(f"[BeefToChina] ChromeDriver: {selected}")
        return webdriver.Chrome(service=service, options=options)

    def _save_cookies(self, driver):
        cookies = driver.get_cookies()

        # 提取 localStorage
        try:
            local_storage = driver.execute_script("""
                let data = {};
                for (let i = 0; i < localStorage.length; i++) {
                    let key = localStorage.key(i);
                    data[key] = localStorage.getItem(key);
                }
                return data;
            """)
        except Exception as e:
            logger.error(f"提取 localStorage 失败: {e}")
            local_storage = {}

        # 提取 sessionStorage
        try:
            session_storage = driver.execute_script("""
                let data = {};
                for (let i = 0; i < sessionStorage.length; i++) {
                    let key = sessionStorage.key(i);
                    data[key] = sessionStorage.getItem(key);
                }
                return data;
            """)
        except Exception as e:
            logger.error(f"提取 sessionStorage 失败: {e}")
            session_storage = {}

        auth_data = {
            "cookies": cookies,
            "localStorage": local_storage,
            "sessionStorage": session_storage,
            "captured_at": datetime.now().isoformat(),
            "username": self.username,
        }

        with open(self.cookie_file, "w", encoding="utf-8") as f:
            json.dump(auth_data, f, ensure_ascii=False, indent=2)

        self._log("Cookie saved successfully")

    def _load_cookies(self, driver) -> bool:
        self._log("Operation completed.")  # encoding fix
        if not os.path.exists(self.cookie_file):
            self._log("Operation completed.")  # encoding fix
            return False
        try:
            self._log("读取Cookie文件...")
            with open(self.cookie_file, encoding="utf-8") as f:
                auth_data = json.load(f)
            self._log("Operation completed.")  # encoding fix

            # 新格式：支持 cookies + localStorage（update_cookies.py 生成的格式）
            if isinstance(auth_data, dict):
                local_storage = auth_data.get("localStorage", {})
                cookies = auth_data.get("cookies", [])
                token = local_storage.get("btcfrontendlocaltoken", "")

                if not token and not cookies:
                    self._log("Operation completed.")  # encoding fix
                    return False

                # Comment restored (encoding fix)
                self._log("正在访问登录页以建立域上下文...")
                driver.get(self.LOGIN_URL)
                self.human.sleep(2)

                # 第二步：注入 Cookies（如有）
                if cookies:
                    for c in cookies:
                        cookie = dict(c)
                        if "expiry" in cookie:
                            cookie["expiry"] = int(float(cookie["expiry"]))
                        with contextlib.suppress(Exception):
                            driver.add_cookie(cookie)
                    self._log("Operation completed.")  # encoding fix

                # Comment restored (encoding fix)
                if local_storage:
                    for key, value in local_storage.items():
                        try:
                            driver.execute_script("localStorage.setItem(arguments[0], arguments[1]);", key, value)
                        except Exception as e:
                            self._log(f"  设置 localStorage[{key}] 失败: {e}")
                    self._log("Operation completed.")  # encoding fix

                if token:
                    self._log("Operation completed.")  # encoding fix

                # Comment restored (encoding fix)
                self._log("Operation completed.")  # encoding fix
                driver.get(self.DATA_URL)
                self.human.sleep(3)

                # Comment restored (encoding fix)
                current_url = driver.current_url
                self._log(f"[LOAD-COOKIE] 当前URL: {current_url}")
                if "/BTCInfo" in current_url:
                    self._log("Operation completed.")  # encoding fix
                    driver.get(self.DATA_URL)
                    self.human.sleep(3)
                    current_url = driver.current_url
                    self._log(f"[LOAD-COOKIE] 重新导航后URL: {current_url}")

                # Comment restored (encoding fix)
                if "login" not in current_url.lower():
                    self._log(f"[OK] 认证有效，当前页: {current_url}")
                    return True
                else:
                    self._log("Operation completed.")  # encoding fix
                    return False
            else:
                # Comment restored (encoding fix)
                driver.get(self.LOGIN_URL)
                self.human.sleep(1)
                for c in auth_data:
                    cookie = dict(c)
                    if "expiry" in cookie:
                        cookie["expiry"] = int(float(cookie["expiry"]))
                    with contextlib.suppress(Exception):
                        driver.add_cookie(cookie)
                driver.get(self.DATA_URL)
                self.human.sleep(2)
                self._log("Operation completed.")  # encoding fix
                return "login" not in driver.current_url.lower()
        except Exception as e:
            logger.error(f"加载认证数据失败: {e}")
            return False

    def _wait(self, driver, timeout: int = 15):
        return WebDriverWait(driver, timeout)

    def _check_logged_in(self, driver) -> bool:
        try:
            current_url = driver.current_url.lower()
            if "login" in current_url:
                self._log("Operation completed.")  # encoding fix
                return False

            try:
                login_inputs = driver.find_elements(By.CSS_SELECTOR, 'input[placeholder="输入您的账号"]')
                if login_inputs and len(login_inputs) > 0:
                    self._log("Operation completed.")  # encoding fix
                    return False
            except Exception as _exc:
                logger.debug("Suppressed error in crawler")
                pass

            # Comment restored (encoding fix)
            try:
                token = driver.execute_script("return localStorage.getItem('btcfrontendlocaltoken');")
                if not token:
                    self._log("Operation completed.")  # encoding fix
                    return False
            except Exception as _exc:
                logger.debug("Suppressed error in crawler")
                pass

            return True
        except Exception:
            logger.exception("Unexpected error in crawler")

            self._log("Operation completed.")  # encoding fix
            return False

    def _login(self, driver) -> bool:
        self._log("Operation completed.")  # encoding fix
        self._log(f"登录页URL: {self.LOGIN_URL}")
        try:
            self._log("Operation completed.")  # encoding fix
            driver.get(self.LOGIN_URL)
            self._log("Operation completed.")  # encoding fix
            self.human.sleep(3)
            self._log("查找登录表单元素...")

            # 兼容历史/新版登录页 placeholder 差异（"账号" / "用户名"）
            username_selectors = [
                'input[placeholder="输入您的用户名"]',  # 2026-07 当前版本
                'input[placeholder="输入您的账号"]',  # 旧版本
            ]
            password_selectors = [
                'input[placeholder="输入您的密码"]',  # 当前/旧版本通用
            ]

            def _find_input(selector_list, timeout_each=8):
                last_err = None
                for sel in selector_list:
                    try:
                        el = self._wait(driver, timeout_each).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, sel))
                        )
                        if el:
                            self._log(f"[OK] 命中选择器: {sel}")
                            return el
                    except Exception as e:
                        last_err = e
                        continue
                raise last_err or TimeoutException(f"未找到 input: {selector_list}")

            u = _find_input(username_selectors)
            self._log("[OK] 找到用户名输入框")

            p = _find_input(password_selectors)
            self._log("Operation completed.")  # encoding fix

            # 登录按钮：先按 class 找，找不到时按文本 "登录" 兜底
            btn = None
            try:
                btn = self._wait(driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "div.login-five div.hand"))
                )
                self._log("[OK] 找到登录按钮 (div.login-five div.hand)")
            except Exception:
                logger.exception("Unexpected error in crawler")

                self._log("登录按钮主选择器未命中，按文本回退查找...")
                btn = self._wait(driver, 10).until(
                    EC.element_to_be_clickable(
                        (
                            By.XPATH,
                            "//div[contains(@class,'login-five')]//div[normalize-space(text())='登录' and contains(@class,'hand')]",
                        )
                    )
                )
                self._log("[OK] 找到登录按钮 (xpath fallback)")

            # 输入账号密码
            u.clear()
            u.send_keys(self.username)
            self.human.sleep(0.5)

            p.clear()
            p.send_keys(self.password)
            self.human.sleep(1)

            self._log("点击登录按钮...")
            driver.execute_script("arguments[0].click();", btn)
            self._log("等待登录响应...")
            self.human.sleep(5)

            if "login" not in driver.current_url.lower():
                self._log("[OK] 登录成功")
                return True

            self._log("[FAIL] 登录失败：页面未跳转")
            self._log(f"当前URL: {driver.current_url}")
            return False
        except Exception as e:
            self._log(f"[FAIL] 登录过程出错: {e}")
            import traceback

            self._log(f"异常堆栈: {traceback.format_exc()}")
            return False

    def _read_caption_month(self, driver):
        text = (
            driver.execute_script("""
            var caption = document.querySelector('.b-calendar-grid-caption');
            if (caption) {
                return (caption.textContent || caption.innerText || '').trim();
            }
            return '';
        """)
            or ""
        )
        if text:
            parts = text.replace("年", "-").replace("月", "").split("-")
            if len(parts) >= 2:
                return int(parts[0]), int(parts[1])
        return 0, 0

    def _find_nav_buttons(self, driver):
        btns = driver.find_elements(By.CSS_SELECTOR, ".dropdown-menu.show .b-calendar-nav button")
        return btns if btns else driver.find_elements(By.CSS_SELECTOR, ".b-calendar-nav button")

    def _read_page_date(self, driver, fallback: str = "") -> str:
        """读取页面日期"""
        try:
            label = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker label")
            m = re.search(r"(\d{4})[^\d]+(\d{1,2})[^\d]+(\d{1,2})", label.text)
            if m:
                return f"{int(m.group(1))}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        except Exception as e:
            self._log(f"[READ-DATE] 读取页面日期失败: {e}")
        return fallback

    def _set_date(self, driver, date_str: str) -> bool:
        """
        # encoding fix:         设置日期? ?择器为指定日期
        DOM 结构：div.b-form-datepicker > button（日历图标） + label（显示文字） + div.dropdown-menu
        # encoding fix:         方法：点??button 打? 日历，点??data-date 单元格内??span
        """
        try:
            self._log("Operation completed.")  # encoding fix

            # Comment restored (encoding fix)
            current_url = driver.current_url
            self._log(f"[SET-DATE] 当前URL: {current_url}")
            if "/BTCInfo" in current_url:
                self._log("Operation completed.")  # encoding fix
                driver.get(self.DATA_URL)
                self.human.sleep(3.0)
                current_url = driver.current_url
                self._log(f"[SET-DATE] 重新导航后URL: {current_url}")

            # Comment restored (encoding fix)
            try:
                date_picker = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker")
                date_label = date_picker.find_element(By.CSS_SELECTOR, "label")
                current_date_text = date_label.text
                self._log(f"[SET-DATE] 当前日期: {current_date_text}")
            except Exception:
                logger.exception("Unexpected error in crawler")

                self._log("Operation completed.")  # encoding fix
                return False

            dt = datetime.strptime(date_str, "%Y-%m-%d")
            date_chinese1 = f"{dt.year}年{dt.month}月{dt.day}日"
            date_chinese2 = f"{dt.year}年{dt.month:02d}月{dt.day:02d}日"
            date_chinese3 = f"{dt.year}年{dt.month}月{dt.day:02d}日"

            if (
                date_chinese1 in current_date_text
                or date_chinese2 in current_date_text
                or date_chinese3 in current_date_text
            ):
                self._log("Operation completed.")  # encoding fix
                return True
            else:
                self._log("Operation completed.")  # encoding fix

            # Comment restored (encoding fix)
            try:
                cal_btn = date_picker.find_element(By.CSS_SELECTOR, "button")
                btn_id = cal_btn.get_attribute("id")
                self._log(f"[SET-DATE] 点击日历图标按钮 (id={btn_id})...")
                driver.execute_script("arguments[0].click();", cal_btn)
                self.human.sleep(1.0)
            except Exception as e:
                self._log(f"[SET-DATE] 点击日历按钮失败: {e}")
                return False

            # 步骤3: 等待日历下拉菜单出现
            dropdown_opened = False
            try:
                WebDriverWait(driver, 8).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div.dropdown-menu.show"))
                )
                self._log("Operation completed.")  # encoding fix
                dropdown_opened = True
            except Exception as _exc:
                logger.debug("Suppressed error in crawler")
                dropdown_status = driver.execute_script("""
                    var dropdown = document.querySelector('div.dropdown-menu');
                    return dropdown ? (dropdown.classList.contains('show') ? 'opened' : 'closed') : 'not-found';
                """)
                self._log("Operation completed.")  # encoding fix

                if dropdown_status in ["not-found", "closed"]:
                    self._log("[SET-DATE] 尝试用JS重重点击日历按钮...")
                    try:
                        btn_reloaded = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker button")
                        driver.execute_script("arguments[0].click();", btn_reloaded)
                        self.human.sleep(2.0)
                        dropdown_status_after = driver.execute_script("""
                            var dropdown = document.querySelector('div.dropdown-menu');
                            return dropdown ? (dropdown.classList.contains('show') ? 'opened' : 'closed') : 'not-found';
                        """)
                        self._log("Operation completed.")  # encoding fix
                        if dropdown_status_after == "opened":
                            dropdown_opened = True
                    except Exception as e2:
                        self._log(f"[SET-DATE] JS重试点击失败: {e2}")

            if not dropdown_opened:
                self._log("[SET-DATE] 日历未打开，需刷新页面")
                driver.execute_script("document.body.click();")
                return False  # 返回False让_run_sync处理页面刷新+重试

            self.human.sleep(0.5)

            # Comment restored (encoding fix)
            try:
                target_dt = datetime.strptime(date_str, "%Y-%m-%d")
                target_y = target_dt.year
                target_m = target_dt.month

                # Comment restored (encoding fix)
                current_y, current_m = self._read_caption_month(driver)
                if current_y:
                    self._log(f"[SET-DATE] 日历当前视图: {current_y}-{current_m:02d}, 目标: {target_y}-{target_m:02d}")
                else:
                    self._log("[SET-DATE] [WARN] 无法读取日历当前视图月份，将尝试双向搜索")

                # Comment restored (encoding fix)
                go_forward = True
                if (
                    current_y
                    and current_m
                    and (target_y < current_y or (target_y == current_y and target_m < current_m))
                ):
                    go_forward = False

                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                self._log("Operation completed.")  # encoding fix
                year_flip_limit = 24
                for _ in range(year_flip_limit):
                    if current_y == target_y:
                        self._log(f"[SET-DATE] Phase 1 完成: 已到达目标年 {target_y}")
                        break

                    # Comment restored (encoding fix)
                    nav_buttons = self._find_nav_buttons(driver)

                    clicked = False
                    if go_forward:
                        for btn in nav_buttons:
                            title = (btn.get_attribute("title") or "").lower()
                            if "year" in title and "next" in title:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_y += 1
                                self._log(f"[SET-DATE] Phase 1: 翻到下一年 → {current_y}")
                                break
                    else:
                        for btn in nav_buttons:
                            title = (btn.get_attribute("title") or "").lower()
                            if "year" in title and "prev" in title:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_y -= 1
                                self._log("Operation completed.")  # encoding fix
                                break

                    if not clicked:
                        self._log("[SET-DATE] [WARN] Phase 1: 找不到年导航按钮")
                        break

                    self.human.sleep(0.5)

                    # 重新读取当前视图年月
                    current_y, current_m = self._read_caption_month(driver)
                else:
                    if current_y != target_y:
                        self._log("Operation completed.")  # encoding fix
                        driver.execute_script("document.body.click();")
                        return False

                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                self._log("Operation completed.")  # encoding fix
                month_flip_limit = 24
                for _ in range(month_flip_limit):
                    if current_m == target_m:
                        self._log(f"[SET-DATE] Phase 2 完成: 已到达目标月 {target_m}")
                        break

                    # Comment restored (encoding fix)
                    nav_buttons = self._find_nav_buttons(driver)

                    # Phase 2 独立判断翻月方向（不依赖 Phase 1 的 go_forward）
                    go_forward_month = target_m > current_m

                    clicked = False
                    if go_forward_month:
                        for btn in nav_buttons:
                            title = (btn.get_attribute("title") or "").lower()
                            if "month" in title and "next" in title:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_m += 1
                                if current_m > 12:
                                    current_m = 1
                                    current_y += 1
                                self._log(f"[SET-DATE] Phase 2: 翻到下个月 → {current_y}-{current_m:02d}")
                                break
                    else:
                        for btn in nav_buttons:
                            title = (btn.get_attribute("title") or "").lower()
                            if "month" in title and "prev" in title:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_m -= 1
                                if current_m < 1:
                                    current_m = 12
                                    current_y -= 1
                                self._log(f"[SET-DATE] Phase 2: 翻到上个月 → {current_y}-{current_m:02d}")
                                break

                    if not clicked:
                        self._log("[SET-DATE] [WARN] Phase 2: 找不到月导航按钮")
                        break

                    self.human.sleep(0.5)

                    # 重新读取当前视图年月
                    current_y, current_m = self._read_caption_month(driver)
                else:
                    if current_m != target_m:
                        self._log("Operation completed.")  # encoding fix
                        driver.execute_script("document.body.click();")
                        return False

                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                # Comment restored (encoding fix)
                self._log("Operation completed.")  # encoding fix
                # 点击目标日期单元格（使用JavaScript点击，避免冒泡触发路由跳转）
                target_cell = driver.find_element(By.CSS_SELECTOR, f'[data-date="{date_str}"]')
                self._log("Operation completed.")  # encoding fix
                self._log(f"[SET-DATE] 点击前的URL: {driver.current_url}")

                # 点击前记录URL用于验证
                url_before_click = driver.current_url

                # 临时缩短page_load_timeout，防止点击触发的页面导航永久卡死WebDriver
                _saved_page_timeout = self.page_timeout
                driver.set_page_load_timeout(5)
                self._log("[SET-DATE] page_load_timeout临时缩短为5s")

                _click_ok = False
                try:
                    span = target_cell.find_element(By.TAG_NAME, "span")
                    if "disabled" in (span.get_attribute("class") or "").lower():
                        self._log("Operation completed.")  # encoding fix
                        driver.execute_script("document.body.click();")
                        return False  # finally 会执行，timeout 会被恢复
                    driver.execute_script("arguments[0].click();", span)
                    _click_ok = True
                    self._log("[SET-DATE] 已点击日期单元格(JavaScript)")
                except TimeoutException:
                    self._log("[SET-DATE] 点击触发了页面导航超时(5s)，页面可能已切换")
                    _click_ok = True  # 点击本身可能已生效，只是页面加载慢
                except Exception as _exc:
                    logger.debug("Suppressed error in crawler")
                    try:
                        driver.execute_script("arguments[0].click();", target_cell)
                        _click_ok = True
                    except TimeoutException:
                        self._log("[SET-DATE] target_cell直接点击也触发页面导航超时")
                        _click_ok = True
                    except Exception:
                        logger.exception("Unexpected error in crawler")

                        pass
                    self._log(f"[SET-DATE] 已点击日期单元格(JavaScript), click_ok={_click_ok}")
                finally:
                    # 无论成功失败都恢复原始 timeout（修复 disabled 路径 timeout 泄漏）
                    try:
                        driver.set_page_load_timeout(_saved_page_timeout)
                        self._log(f"[SET-DATE] page_load_timeout恢复为{_saved_page_timeout}s")
                    except Exception:
                        logger.exception("Unexpected error in crawler")

                        pass

                self.human.sleep(1.5)

                # 如果页面URL变了(点击触发了导航)，重新导航回数据页
                try:
                    current_url_after = driver.current_url
                    if current_url_after != url_before_click and "/BTCPrice" not in current_url_after:
                        self._log(f"[SET-DATE] 页面已跳转至 {current_url_after}，重新导航回数据页...")
                        driver.get(self.DATA_URL)
                        self.human.sleep(3.0)
                        self._log(f"[SET-DATE] 已重新导航回 {self.DATA_URL}")
                        return False  # 日期设置可能未生效，返回False让外层重试
                except Exception as e:
                    self._log(f"[SET-DATE] 检查URL失败: {e}")

                # 点击后验证URL是否变化
                self._log("[SET-DEBUG] step-1: getting url_after...")
                try:
                    url_after = driver.current_url
                    self._log(f"[SET-DEBUG] step-1 ok: url={url_after}")
                except Exception as e:
                    self._log(f"[SET-DEBUG] step-1 FAIL: {e}")
                    url_after = ""

                self._log("[SET-DEBUG] step-2: getting ready_state...")
                try:
                    ready_state = driver.execute_script("return document.readyState;")
                    self._log(f"[SET-DEBUG] step-2 ok: ready={ready_state}")
                except Exception as e:
                    self._log(f"[SET-DEBUG] step-2 FAIL: {e}")
                    ready_state = "unknown"

                self._log(f"[SET-DEBUG] before={url_before_click}, after={url_after}, ready={ready_state}")

                # 读取日期文本验证
                new_date_text = ""
                try:
                    picker_new = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker")
                    new_date_text = picker_new.text
                    self._log(f"[SET-DATE] date-text-after={new_date_text}")
                except Exception as e:
                    self._log(f"[SET-DATE] read-date-text-failed: {e}")

                if date_chinese1 in new_date_text or date_chinese2 in new_date_text or date_chinese3 in new_date_text:
                    self._log(f"[SET-DATE] OK date={date_str} (text-match)")
                    driver.execute_script("document.body.click();")
                    return True
                elif not new_date_text and ready_state == "complete":
                    self._log(f"[SET-DATE] OK date={date_str} (click-trust)")
                    driver.execute_script("document.body.click();")
                    return True
                else:
                    self._log(
                        f"[SET-DATE] date-unmatched: expect {date_chinese1}/{date_chinese2}/{date_chinese3}, got {new_date_text}"
                    )

            except Exception as e:
                self._log(f"[SET-DATE] click-date-error: {e}")

            # 点击页面其他地方关闭下拉菜单
            try:
                driver.execute_script("document.body.click();")
            except Exception:
                logger.exception("Unexpected error in crawler")

                pass
            self.human.sleep(0.5)

            self._log("Operation completed.")  # encoding fix
            return False

        except Exception:
            logger.exception("Unexpected error in crawler")

            self._log("Operation completed.")  # encoding fix
            return False

    def _click_tab(self, driver, name: str) -> bool:
        tabs = driver.find_elements(By.CSS_SELECTOR, "span.hand")
        self._log(f"    [DEBUG-TAB] 找到 {len(tabs)} 个span.hand")
        for i, t in enumerate(tabs):
            txt = self._normalize_text(t.text)
            self._log(f'      [DEBUG-TAB-{i}] 文本="{txt}"')
            if txt == name:
                driver.execute_script("arguments[0].click();", t)
                # 等待数据表格重新渲染（最大15秒，历史数据加载慢）
                try:
                    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.table-item")))
                    self.human.sleep(0.5)  # 额外缓冲，确保数据完全渲染
                except Exception:
                    self._log(f"[WARN] Tab {name} 切换后数据表格未出现（15s超时）")
                self._log(f"Tab {name} 切换完成")
                return True
        self._log("Operation completed.")  # encoding fix
        return False

    def _click_feeding(self, driver, feeding: str) -> bool:
        # Comment restored (encoding fix)
        # Comment restored (encoding fix)
        tabs = driver.find_elements(By.CSS_SELECTOR, "ul li")
        self._log(f"    [DEBUG-FEEDING] 找到 {len(tabs)} 个ul li")
        matched = []
        for i, t in enumerate(tabs):
            try:
                # Comment restored (encoding fix)
                li_text = self._normalize_text(t.text)
                if li_text == feeding:
                    # Comment restored (encoding fix)
                    matched.append(t)
                    self._log("Operation completed.")  # encoding fix
                    continue
                # Comment restored (encoding fix)
                div = t.find_element(By.TAG_NAME, "div")
                txt = self._normalize_text(div.text)
                # Comment restored (encoding fix)
                self._log(f'      [DEBUG-FEEDING-{i}] 文本="{txt}"')
                if txt == feeding:
                    matched.append(t)
            except Exception as _exc:
                logger.debug("Suppressed error in crawler")
                continue
        if not matched:
            self._log("Operation completed.")  # encoding fix
            return False
        driver.execute_script("arguments[0].click();", matched[0])
        # 等待数据表格重新渲染（最大15秒），而非固定sleep(3)
        try:
            WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.table-item")))
            self.human.sleep(0.5)  # 额外缓冲
        except Exception:
            self._log(f"[WARN] 饲养方式 {feeding} 切换后数据表格未出现（15s超时）")
        self._log(f"饲养方式 {feeding} 切换完成")
        return True

    def _extract_row_meta(self, item) -> dict[str, str]:
        spans = item.find_elements(By.XPATH, "./span")
        texts = [self._normalize_text(span.text) for span in spans]
        return {
            "country": texts[0] if len(texts) > 0 else "",
            "part": texts[1] if len(texts) > 1 else "",
            "grade": texts[3] if len(texts) > 3 else "",
        }

    def _extract_direct_price_records(
        self, item, date: str, feeding: str, country: str, part: str, grade: str = ""
    ) -> list[dict]:
        records = []
        try:
            rmb = item.find_element(By.CSS_SELECTOR, "span.rmb")
        except Exception as _exc:
            logger.debug("Suppressed error in crawler")
            return records

        for ps in rmb.find_elements(By.TAG_NAME, "span"):
            price = self._normalize_price(ps.text)
            if price is None:
                continue
            # Comment restored (encoding fix)
            records.append(
                {
                    "供货类型": "现货",
                    "更新时间": date,
                    "产地": country,
                    "部位": part,
                    "厂号": "-",
                    "价格": price * 1000,
                    "等级": grade or "-",
                    "饲养方式": feeding,
                    "货币类型": "CNY",
                }
            )
        return records

    def _extract_default_detail_records(
        self, plant_no_container, date: str, feeding: str, country: str, part: str, grade: str = ""
    ) -> list[dict]:
        detail_records = []
        rows = plant_no_container.find_elements(
            By.CSS_SELECTOR, ":scope > div > div.table-plant, :scope > div.table-plant"
        )
        for row in rows:
            if not row.is_displayed():
                continue
            spans = row.find_elements(By.XPATH, "./span")
            span_texts = [self._normalize_text(s.text) for s in spans]
            plant_no = span_texts[0] if span_texts else "-"
            price = None
            try:
                rmb = row.find_element(By.CSS_SELECTOR, "span.rmb")
                price = self._normalize_price(rmb.text)
            except Exception as _exc:
                logger.debug("Suppressed error in crawler")
                pass
            if price is None:
                for text in span_texts:
                    price = self._normalize_price(text)
                    if price is not None:
                        break
            if price is None:
                continue
            # Comment restored (encoding fix)
            detail_records.append(
                {
                    "供货类型": "现货",
                    "更新时间": date,
                    "产地": country,
                    "部位": part,
                    "厂号": plant_no if re.match(r"^[A-Za-z]", plant_no or "") else "-",
                    "价格": price * 1000,
                    "等级": grade or "-",
                    "饲养方式": feeding,
                    "货币类型": "CNY",
                }
            )
        return detail_records

    def _get_spot_main_items(self, driver) -> list[Any]:
        return driver.find_elements(By.CSS_SELECTOR, "div.table-box div.table-item")

    def _scrape_spot(self, driver, date: str, feeding: str) -> list[dict]:
        records = []

        # 等待确保DOM完全加载
        self.human.sleep(2)

        # Comment restored (encoding fix)
        if feeding == "草饲":
            self._log("Operation completed.")  # encoding fix
            items = self._get_spot_main_items(driver)
            self._log("Operation completed.")  # encoding fix

            for idx in range(len(items)):
                if self.stop_flag:
                    break

                # 每次迭代都重新获取元素，避免 stale reference
                try:
                    all_items = self._get_spot_main_items(driver)
                    if idx >= len(all_items):
                        break
                    item = all_items[idx]
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 获取主行元素失败: {e}")
                    continue

                meta = self._extract_row_meta(item)
                country = meta["country"]
                part = meta["part"]
                grade = meta.get("grade", "")

                # Comment restored (encoding fix)
                self._log(f"    [DEBUG-LOOP-{idx}] 当前部位: {country}-{part}-{grade}")

                if not country or not part:
                    continue

                # 提取直出价格（备用）
                try:
                    direct_records = self._extract_direct_price_records(item, date, feeding, country, part, grade)
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 提取直出价格失败: {e}")
                    direct_records = []

                # Comment restored (encoding fix)
                dropdown_button = None
                try:  # noqa: SIM105
                    # Comment restored (encoding fix)
                    dropdown_button = item.find_element(By.CSS_SELECTOR, "img.hand[style*='margin-left: 20px']")
                except Exception as _exc:
                    logger.debug("Suppressed error in crawler")
                    pass

                if dropdown_button:
                    try:
                        # Comment restored (encoding fix)
                        driver.execute_script(
                            "arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});",
                            dropdown_button,
                        )
                        self.human.sleep(0.3)

                        # Comment restored (encoding fix)
                        driver.execute_script("arguments[0].click();", dropdown_button)
                        self._log("Operation completed.")  # encoding fix

                        # Comment restored (encoding fix)
                        plant_no_container = None
                        try:
                            plant_no_container = WebDriverWait(driver, 10).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "div.plant-no"))
                            )
                            self._log("Operation completed.")  # encoding fix
                        except Exception as e:
                            self._log(f"Error during processing: {e}")

                        if not plant_no_container:
                            # Comment restored (encoding fix)
                            try:
                                all_plant_nos = driver.find_elements(By.CSS_SELECTOR, "div.plant-no")
                                self._log(f"    [DEBUG-LOOP-{idx}] 兜底查找: 找到 {len(all_plant_nos)} 个plant-no容器")
                                for pn in all_plant_nos:
                                    if pn.is_displayed():
                                        plant_no_container = pn
                                        self._log(f"    [DEBUG-LOOP-{idx}] 兜底找到显示的plant-no容器")
                                        break
                            except Exception:
                                logger.exception("Unexpected error in crawler")

                                self._log("Operation completed.")  # encoding fix

                        if plant_no_container:
                            self._log(f"    [DEBUG-LOOP-{idx}] [OK] 找到plant-no容器")
                        else:
                            self._log(f"    [DEBUG-LOOP-{idx}] [WARN] 未找到plant-no容器，将使用直出价格")

                        if plant_no_container:
                            dropdown_records = self._extract_default_detail_records(
                                plant_no_container, date, feeding, country, part, grade
                            )
                            if dropdown_records:
                                chosen_records = dropdown_records
                                self._log("Selected dropdown records")
                                # 记录厂号列表
                                plant_nos = [r["厂号"] for r in dropdown_records]
                                self._log(
                                    f"    [DEBUG-LOOP-{idx}] 厂号列表: {plant_nos[:5]}..."
                                    if len(plant_nos) > 5
                                    else f"    [DEBUG-LOOP-{idx}] 厂号列表: {plant_nos}"
                                )
                            else:
                                chosen_records = direct_records
                                self._log("Operation completed.")  # encoding fix
                        else:
                            chosen_records = direct_records
                            self._log("Operation completed.")  # encoding fix
                    except Exception:
                        logger.exception("Unexpected error in crawler")

                        self._log("Operation completed.")  # encoding fix
                        chosen_records = direct_records
                else:
                    # 无下拉按钮，直接使用直出价格
                    chosen_records = direct_records
                    self._log(f"    [DEBUG-LOOP-{idx}] 无下拉按钮，使用直出价格")

                records.extend(chosen_records)

                # Comment restored (encoding fix)
                self.human.sleep(0.3)
        else:
            # Comment restored (encoding fix)
            self._log("Operation completed.")  # encoding fix
            items = self._get_spot_main_items(driver)
            self._log("Operation completed.")  # encoding fix

            for idx in range(len(items)):
                if self.stop_flag:
                    break

                # 每次迭代都重新获取元素，避免 stale reference
                try:
                    all_items = self._get_spot_main_items(driver)
                    if idx >= len(all_items):
                        break
                    item = all_items[idx]
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 获取主行元素失败: {e}")
                    continue

                meta = self._extract_row_meta(item)
                country = meta["country"]
                part = meta["part"]
                grade = meta.get("grade", "")

                if not country or not part:
                    continue

                # Comment restored (encoding fix)
                try:
                    direct_records = self._extract_direct_price_records(item, date, feeding, country, part, grade)
                    records.extend(direct_records)
                    self._log("Operation completed.")  # encoding fix
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 提取直出价格失败: {e}")

                # Comment restored (encoding fix)
                self.human.sleep(0.3)

        # Comment restored (encoding fix)
        try:
            new_items = self._get_spot_main_items(driver)
            if len(new_items) == 0:
                self._log(f"  [现货-{feeding}] 页面已重新加载，停止处理")
        except Exception as _exc:
            logger.debug("Suppressed error in crawler")
            pass

        self._log("Operation completed.")  # encoding fix
        return self._dedupe_records(records)

    def _scrape_futures(self, driver, date: str) -> list[dict]:
        records = []
        items = driver.find_elements(By.CSS_SELECTOR, "div.table-item")
        for item in items:
            if self.stop_flag:
                break
            try:
                meta = self._extract_row_meta(item)
                country = meta["country"]
                part = meta["part"]
                if not country or not part:
                    continue

                prices = []
                try:
                    rmb = item.find_element(By.CSS_SELECTOR, "span.rmb")
                    for ps in rmb.find_elements(By.TAG_NAME, "span"):
                        price = self._normalize_price(ps.text)
                        if price is not None:
                            prices.append(price)
                except Exception as _exc:
                    logger.debug("Suppressed error in crawler")
                    spans = item.find_elements(By.TAG_NAME, "span")
                    for sp in spans[2:]:
                        price = self._normalize_price(sp.text)
                        if price is not None:
                            prices.append(price)

                for price in prices:
                    records.append(
                        {
                            "供货类型": "期货",
                            "更新时间": date,
                            "产地": country,
                            "部位": part,
                            "厂号": "-",
                            "价格": price,
                            "等级": "-",
                            "饲养方式": "-",
                            "货币类型": "USD",
                        }
                    )
                    # Comment restored (encoding fix)
            except Exception as e:
                self._log(f"  [期货][异常] {e}")
                continue
        return self._dedupe_records(records)

    def run(self, start_date: str = None, end_date: str = None) -> dict:
        self.stop_flag = False
        return self._run_sync(start_date, end_date)

    def _ensure_logged_in(self, driver) -> bool:
        """检查登录态，如果丢失则重新注入cookie恢复。

        在 driver.get(DATA_URL) 之后调用，防止页面刷新导致登录态丢失。
        """
        try:
            current_url = driver.current_url
            if "login" not in current_url.lower():
                return True  # 登录态还在
            self._log(f"[AUTH] 登录态丢失(URL={current_url})，重新注入cookie...")
            # 重新注入cookie和localStorage
            if os.path.exists(self.cookie_file):
                with open(self.cookie_file, encoding="utf-8") as f:
                    auth_data = json.load(f)
                if isinstance(auth_data, dict):
                    cookies = auth_data.get("cookies", [])
                    local_storage = auth_data.get("localStorage", {})
                    # 先导航到登录页建立域上下文
                    driver.get(self.LOGIN_URL)
                    self.human.sleep(1)
                    if cookies:
                        for c in cookies:
                            cookie = dict(c)
                            if "expiry" in cookie:
                                cookie["expiry"] = int(float(cookie["expiry"]))
                            with contextlib.suppress(Exception):
                                driver.add_cookie(cookie)
                    if local_storage:
                        for key, value in local_storage.items():
                            with contextlib.suppress(Exception):
                                driver.execute_script("localStorage.setItem(arguments[0], arguments[1]);", key, value)
                    # 重新导航到数据页
                    driver.get(self.DATA_URL)
                    self.human.sleep(3)
                    if "login" not in driver.current_url.lower():
                        self._log("[AUTH] Cookie重新注入成功")
                        # 等待数据页表格渲染（避免后续操作遇到未就绪DOM）
                        try:
                            WebDriverWait(driver, 15).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "div.table-item"))
                            )
                            self._log("[AUTH] 数据表格已就绪")
                        except Exception:
                            self._log("[AUTH] 数据表格渲染超时（15s），继续尝试")
                        return True
            self._log("[AUTH] Cookie重新注入失败")
            return False
        except Exception as e:
            self._log(f"[AUTH] 登录态检查异常: {e}")
            return False

    def _run_sync(self, start_date: str = None, end_date: str = None) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        if not end_date:
            end_date = today
        if not start_date:
            start_date = today

        dates = self._date_range(start_date, end_date)
        self._log(
            f"必孚爬虫启动 | 日期: {start_date} ~ {end_date}，共 {len(dates)} 天，page_timeout={self.page_timeout}s，implicit_wait={self.implicit_wait}s"
        )

        driver = None
        try:
            self._log("正在创建ChromeDriver...")
            driver = self._create_driver()
            self._log("[OK] ChromeDriver创建成功")
            self._driver = driver

            # Comment restored (encoding fix)
            self._log("尝试加载已保存的认证数据...")
            auth_ok = self._load_cookies(driver)

            if not auth_ok:
                # Comment restored (encoding fix)
                self._log("Operation completed.")  # encoding fix
                if not self._login(driver):
                    self._log("Operation completed.")  # encoding fix
                    return self.get_stats()
                # Comment restored (encoding fix)
                self._log("保存认证数据...")
                self._save_cookies(driver)
                self._log("Operation completed.")  # encoding fix
                # 导航到数据页
                self._log("导航到数据页...")
                driver.get(self.DATA_URL)
                self._log("Operation completed.")  # encoding fix
                self.human.sleep(3)
                if not self._ensure_logged_in(driver):
                    self._log("[FAIL] 登录态丢失且无法恢复，终止爬取")
                    return self.get_stats()
            else:
                # Comment restored (encoding fix)
                self._log("[OK] 认证有效，等待数据页加载...")
                self.human.sleep(2)
                if not self._ensure_logged_in(driver):
                    self._log("[FAIL] Cookie认证失效且无法恢复，终止爬取")
                    return self.get_stats()

            # 确保数据页表格已渲染（历史数据可能加载较慢）
            try:
                WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.table-item")))
                self._log("[OK] 数据表格已渲染，开始爬取")
            except Exception:
                self._log("[WARN] 数据表格渲染超时（15s），尝试继续")

            all_records: list[dict] = []
            for date in dates:
                if self.stop_flag:
                    self._log("爬虫收到停止信号")
                    break

                day_records: list[dict] = []  # 当天爬到的记录

                try:
                    self._log(f"爬取日期: {date}")

                    date_ok = self._set_date(driver, date)
                    if not date_ok:
                        # _set_date失败通常是因为页面DOM状态异常（tab切换累积）
                        # 刷新页面重建所有组件，然后重试同一天
                        self._log(f"日期设置失败，刷新页面重试 {date}...")
                        try:
                            driver.get(self.DATA_URL)
                            self.human.sleep(3.0)
                            if not self._ensure_logged_in(driver):
                                self._log("[FAIL] 登录态丢失且无法恢复，终止爬取")
                                return self.get_stats()
                            date_ok = self._set_date(driver, date)
                        except Exception as refresh_err:
                            self._log(f"刷新页面异常: {refresh_err}")
                            date_ok = False
                        if not date_ok:
                            self._log(f"刷新后日期设置仍失败，跳过 {date}")
                            continue

                    # 现货-草饲
                    # 现货-草饲：先确保登录态，再切换tab和饲养方式
                    if not self._ensure_logged_in(driver):
                        self._log("[FAIL] 登录态丢失，终止爬取")
                        return self.get_stats()
                    self._click_tab(driver, "现货")
                    self._click_feeding(driver, "草饲")
                    spot_date = self._read_page_date(driver, date)
                    if spot_date != date:
                        self._log(f"现货-草饲页面日期={spot_date}不匹配，尝试重新设置日期")
                        self._set_date(driver, date)
                        spot_date = self._read_page_date(driver, date)
                    if spot_date == date:
                        self._log(f"  现货-草饲 页面日期: {spot_date}")
                        records = self._scrape_spot(driver, spot_date, "草饲")
                        day_records.extend(records)
                    else:
                        self._log(f"现货-草饲日期不匹配({spot_date}!={date})，跳过")

                    # 现货-谷饲（带刷新重试）
                    grain_fed_ok = self._click_feeding(driver, "谷饲")
                    if not grain_fed_ok:
                        self._log(f"[WARN] 谷饲tab切换失败，刷新页面重试 (date={date})")
                        try:
                            driver.get(self.DATA_URL)
                            self.human.sleep(3.0)
                            if self._ensure_logged_in(driver):
                                self._click_tab(driver, "现货")
                                self._set_date(driver, date)
                                grain_fed_ok = self._click_feeding(driver, "谷饲")
                                if grain_fed_ok:
                                    self._log("  刷新后谷饲tab切换成功")
                                else:
                                    self._log(f"[WARN] 刷新后谷饲tab仍失败，跳过谷饲 (date={date})")
                        except Exception as refresh_err:
                            self._log(f"谷饲刷新异常: {refresh_err}，跳过谷饲")

                    if grain_fed_ok:
                        feeding_date = self._read_page_date(driver, date)
                        if feeding_date != date:
                            adjusted = self._set_date(driver, date)
                            if adjusted:
                                feeding_date = self._read_page_date(driver, date)
                        if feeding_date == date:
                            self._log(f"  现货-谷饲 页面日期: {feeding_date}")
                            records = self._scrape_spot(driver, feeding_date, "谷饲")
                            day_records.extend(records)
                        else:
                            self._log(f"谷饲数据获取失败，跳过 (date={date})")

                    # 期货（带重试，最多3次）
                    future_date = ""
                    for attempt in range(3):
                        if not self._ensure_logged_in(driver):
                            self._log("[FAIL] 登录态丢失，终止爬取")
                            return self.get_stats()
                        self._click_tab(driver, "期货")
                        future_date = self._read_page_date(driver, date)
                        if future_date == date:
                            break
                        self._set_date(driver, date)
                        future_date = self._read_page_date(driver, date)
                        if future_date == date:
                            break
                        self._log(f"期货第{attempt + 1}次尝试失败，日期={future_date}")
                        self.human.sleep(1)
                    if future_date == date:
                        self._log(f"  期货 页面日期: {future_date}")
                        records = self._scrape_futures(driver, future_date)
                        day_records.extend(records)
                    else:
                        self._log(f"期货数据获取失败，跳过 (date={date})")

                    # 切回现货-草饲（为下一天准备，带保护防止连锁崩溃）
                    try:
                        self._click_tab(driver, "现货")
                        self._click_feeding(driver, "草饲")
                    except Exception as reset_err:
                        self._log(f"[WARN] 切回现货-草饲失败: {reset_err}，刷新页面恢复")
                        driver.get(self.DATA_URL)
                        # 等待页面完全加载后再继续
                        try:
                            WebDriverWait(driver, 15).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "div.table-item"))
                            )
                            self.human.sleep(1.0)
                            # 确保登录态还在
                            if self._ensure_logged_in(driver):
                                self._log("  页面恢复成功，登录态正常")
                            else:
                                self._log("[FAIL] 页面恢复后登录态丢失，终止爬取")
                                return self.get_stats()
                        except Exception:
                            self._log("[WARN] 刷新后页面加载超时，尝试继续下一天")

                except Exception as e:
                    self._log(f"[ERROR] 日期 {date} 爬取异常: {e}")
                    logger.exception(f"爬取日期 {date} 异常")
                    # 尝试恢复driver状态，避免后续日期全部崩溃
                    try:
                        driver.get(self.DATA_URL)
                        self.human.sleep(3.0)
                        if self._ensure_logged_in(driver):
                            self._log("  异常后页面恢复成功，继续下一天")
                        else:
                            self._log("[FAIL] 异常后登录态丢失，尝试重新登录...")
                            if self._login(driver):
                                self._save_cookies(driver)
                                driver.get(self.DATA_URL)
                                self.human.sleep(3.0)
                                self._log("  重新登录成功")
                            else:
                                self._log("[FAIL] 重新登录失败，终止爬取")
                                return self.get_stats()
                    except Exception as recover_err:
                        self._log(f"[FATAL] 异常恢复失败: {recover_err}，终止爬取")
                        return self.get_stats()

                # 每天增量保存（即使异常也保存当天已爬到的数据）
                if day_records:
                    all_records.extend(day_records)
                    saved = self._save_records(self._dedupe_records(day_records))
                    self._log(f"  当天保存 {saved} 条记录")

            # 最终保存（处理可能剩余的记录）
            if all_records:
                self._save_records(self._dedupe_records(all_records))
            self._log("所有日期爬取完成")
            # 只清理本次爬取日期范围内的必孚重复数据（与当天是否抓到数据无关，始终执行）
            dup_removed = self._dedup_db(start_date=start_date, end_date=end_date)
            self._log(
                f"必孚数据去重完成（范围 {start_date} ~ {end_date}，仅限必孚数据源），删除 {dup_removed} 条重复记录"
            )
            return self.get_stats()
        finally:
            self._driver = None
            with contextlib.suppress(Exception):
                driver.quit()

    @staticmethod
    def _date_range(start: str, end: str) -> list[str]:
        s = datetime.strptime(start, "%Y-%m-%d")
        e = datetime.strptime(end, "%Y-%m-%d")
        dates = []
        cur = s
        while cur <= e:
            if _HAS_CHINESE_CALENDAR:
                # 用 chinese_calendar 判断工作日（自动处理法定节假日+调休）
                if is_workday(cur.date()):
                    dates.append(cur.strftime("%Y-%m-%d"))
            else:
                # 回退：仅跳过周末
                if cur.weekday() < 5:
                    dates.append(cur.strftime("%Y-%m-%d"))
            cur += timedelta(days=1)
        return dates

    def stop(self):
        self.stop_flag = True
        self._log("收到停止请求")
        if self._driver:
            with contextlib.suppress(Exception):
                self._driver.quit()
            self._driver = None
