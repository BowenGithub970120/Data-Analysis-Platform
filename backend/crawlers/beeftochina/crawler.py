"""
必孚爬虫核心 - Selenium 交互抓取
"""

import contextlib
import json
import logging
import os
import re
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    _HAS_SELENIUM = True
except ImportError:  # pragma: no cover — selenium 为可选依赖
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


logger = logging.getLogger(__name__)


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
        self._driver = None
        # cookie_file 固定指向爬虫模块目录（与 update_cookies.py 同目录）
        # 避免 db_path 在 database/data/ 时找不到 cookies 文件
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                供货类型 TEXT NOT NULL, 产地 TEXT NOT NULL,
                部位 TEXT NOT NULL, 厂号 TEXT, 价格 REAL,
                等级 TEXT, 更新时间 TEXT NOT NULL,
                饲养方式 TEXT, 货币类型 TEXT NOT NULL,
                UNIQUE(供货类型, 更新时间, 产地, 厂号, 部位, 价格, 饲养方式)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_supply ON prices(供货类型)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_utime  ON prices(更新时间)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_origin ON prices(产地)")
        conn.commit()
        conn.close()

    def _dedup_db(self) -> int:
        """按全部业务列去重，保留 id 最小的那条"""
        if not os.path.exists(self.db_path):
            return 0
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            cur = conn.cursor()
            cur.execute("""
                DELETE FROM prices WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM prices
                    GROUP BY 供货类型, 产地, 部位, 厂号, 价格,
                             等级, 更新时间, 饲养方式, 货币类型
                )
            """)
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
        for d in records:
            try:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO prices
                    (供货类型,产地,部位,厂号,价格,等级,更新时间,饲养方式,货币类型)
                    VALUES (?,?,?,?,?,?,?,?,?)
                """,
                    (
                        d.get("供货类型", "-"),
                        d.get("产地", "-"),
                        d.get("部位", "-"),
                        d.get("厂号", "-"),
                        d.get("价格", 0),
                        d.get("等级", "-"),
                        d.get("更新时间", "-"),
                        d.get("饲养方式", "-"),
                        d.get("货币类型", "CNY"),
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
            except sqlite3.IntegrityError:
                pass
        conn.commit()
        conn.close()
        return inserted

    def get_stats(self) -> dict:
        if not os.path.exists(self.db_path):
            return {"total": 0, "today": 0, "last_update": None}
        try:
            conn = sqlite3.connect(self.db_path, timeout=30)
            total = conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
            today = datetime.now().strftime("%Y-%m-%d")
            today_c = conn.execute("SELECT COUNT(*) FROM prices WHERE 更新时间=?", (today,)).fetchone()[0]
            last = conn.execute("SELECT MAX(更新时间) FROM prices").fetchone()[0]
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
        # 暂时禁用headless模式，因为点击展开功能在headless下不工作
        # options.add_argument('--headless=new')
        # SSL/TLS相关配置，避免证书错误
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--disable-web-security")
        options.add_argument("--allow-running-insecure-content")
        # 反自动化检测
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument(f"--user-agent={self.USER_AGENT}")
        options.add_argument("--window-size=1920,1080")
        if self.use_proxy and self.proxy_address:
            options.add_argument(f"--proxy-server={self.proxy_address.split('@')[-1]}")

        # 显式指定 Chrome 浏览器路径（Selenium 4.x 自动检测在部分 Windows 上会失败）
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
            logger.warning("[BeefToChina] 未找到 Chrome，将使用 Selenium 默认查找")

        driver = webdriver.Chrome(options=options)

        # 增加页面加载超时，避免网络慢时超时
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

        self._log(
            f"已保存认证数据: {len(cookies)} 个 Cookie, {len(local_storage)} 个 localStorage, {len(session_storage)} 个 sessionStorage"
        )

    def _load_cookies(self, driver) -> bool:
        self._log(f"_load_cookies 开始执行，Cookie文件: {self.cookie_file}")
        if not os.path.exists(self.cookie_file):
            self._log("[FAIL] Cookie文件不存在")
            return False
        try:
            self._log("读取Cookie文件...")
            with open(self.cookie_file, encoding="utf-8") as f:
                auth_data = json.load(f)
            self._log(f"[OK] Cookie文件读取成功，数据类型: {type(auth_data).__name__}")

            # 新格式：支持 cookies + localStorage（update_cookies.py 生成的格式）
            if isinstance(auth_data, dict):
                local_storage = auth_data.get("localStorage", {})
                cookies = auth_data.get("cookies", [])
                token = local_storage.get("btcfrontendlocaltoken", "")

                if not token and not cookies:
                    self._log("认证文件中无 Token 和 Cookie，需要重新登录")
                    return False

                # 第一步：访问登录页，建立正确的域上下文
                self._log("正在访问登录页以建立域上下文...")
                driver.get(self.LOGIN_URL)
                time.sleep(2)

                # 第二步：注入 Cookies（如有）
                if cookies:
                    for c in cookies:
                        cookie = dict(c)
                        if "expiry" in cookie:
                            cookie["expiry"] = int(float(cookie["expiry"]))
                        with contextlib.suppress(Exception):
                            driver.add_cookie(cookie)
                    self._log(f"已注入 {len(cookies)} 个 Cookie")

                # 第三步：注入 localStorage（关键：Token 在 localStorage 中）
                if local_storage:
                    for key, value in local_storage.items():
                        try:
                            driver.execute_script("localStorage.setItem(arguments[0], arguments[1]);", key, value)
                        except Exception as e:
                            self._log(f"  设置 localStorage[{key}] 失败: {e}")
                    self._log(f"已注入 {len(local_storage)} 个 localStorage 项")

                if token:
                    self._log(f"Token 已就绪: {token[:8]}...")

                # 第四步：直接访问数据页（让 Vue 应用读取 localStorage 中的 Token）
                self._log("导航到数据页面...")
                driver.get(self.DATA_URL)
                time.sleep(3)

                # 检查是否跳转到了 /BTCInfo，如果是则重新导航回 /BTCPrice
                current_url = driver.current_url
                self._log(f"[LOAD-COOKIE] 当前URL: {current_url}")
                if "/BTCInfo" in current_url:
                    self._log("[LOAD-COOKIE] 检测到页面跳转到 /BTCInfo，重新导航回 /BTCPrice...")
                    driver.get(self.DATA_URL)
                    time.sleep(3)
                    current_url = driver.current_url
                    self._log(f"[LOAD-COOKIE] 重新导航后URL: {current_url}")

                # 第五步：验证是否成功进入数据页
                if "login" not in current_url.lower():
                    self._log(f"[OK] 认证有效，当前页: {current_url}")
                    return True
                else:
                    self._log(f"[FAIL] 认证无效，被重定向至登录页: {current_url}")
                    return False
            else:
                # 旧格式：直接是 Cookie 数组
                driver.get(self.LOGIN_URL)
                time.sleep(1)
                for c in auth_data:
                    cookie = dict(c)
                    if "expiry" in cookie:
                        cookie["expiry"] = int(float(cookie["expiry"]))
                    with contextlib.suppress(Exception):
                        driver.add_cookie(cookie)
                driver.get(self.DATA_URL)
                time.sleep(2)
                self._log(f"已加载 {len(auth_data)} 个 Cookie（旧格式）")
                return "login" not in driver.current_url.lower()
        except Exception as e:
            logger.error(f"加载认证数据失败: {e}")
            return False

    def _wait(self, driver, timeout: int = 15):
        return WebDriverWait(driver, timeout)

    def _check_logged_in(self, driver) -> bool:
        """检查当前是否已登录"""
        try:
            # 检查URL是否包含登录页关键字
            current_url = driver.current_url.lower()
            if "login" in current_url:
                self._log("[WARN] 检测到登录页，当前未登录")
                return False

            # 检查页面是否有登录表单元素
            try:
                login_inputs = driver.find_elements(
                    By.CSS_SELECTOR, 'input[placeholder*="用户名"], input[placeholder*="密码"]'
                )
                if login_inputs and len(login_inputs) > 0:
                    self._log("[WARN] 检测到登录表单，当前未登录")
                    return False
            except Exception as _exc:
                logger.exception("Suppressed error in crawler")
                pass

            # 检查localStorage中是否有token
            try:
                token = driver.execute_script("return localStorage.getItem('btcfrontendlocaltoken');")
                if not token:
                    self._log("[WARN] localStorage中无token，可能已退出登录")
                    return False
            except Exception as _exc:
                logger.exception("Suppressed error in crawler")
                pass

            return True
        except Exception as e:
            self._log(f"检查登录状态时出错: {e}")
            return False

    def _login(self, driver) -> bool:
        self._log("开始登录 BeefToChina...")
        self._log(f"登录页URL: {self.LOGIN_URL}")
        try:
            self._log("正在访问登录页...")
            driver.get(self.LOGIN_URL)
            self._log("等待登录页加载...")
            time.sleep(3)
            self._log("查找登录表单元素...")

            u = self._wait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'input[placeholder="输入您的用户名"]'))
            )
            self._log("[OK] 找到用户名输入框")

            p = self._wait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'input[placeholder="输入您的密码"]'))
            )
            self._log("[OK] 找到密码输入框")

            btn = self._wait(driver, 10).until(EC.element_to_be_clickable((By.CSS_SELECTOR, "div.login-five div.hand")))
            self._log("[OK] 找到登录按钮")

            # 输入账号密码
            u.clear()
            u.send_keys(self.username)
            time.sleep(0.5)

            p.clear()
            p.send_keys(self.password)
            time.sleep(1)

            self._log("点击登录按钮...")
            driver.execute_script("arguments[0].click();", btn)
            self._log("等待登录响应...")
            time.sleep(5)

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
        """读取日历 grid-caption 中的当前视图年月，返回 (year, month)"""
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
            parts = text.replace("年", " ").replace("月", "").split()
            if len(parts) >= 2:
                return int(parts[0]), int(parts[1])
        return 0, 0

    def _find_nav_buttons(self, driver):
        """查找日历导航按钮（优先可见下拉菜单内，兜底全局）"""
        btns = driver.find_elements(By.CSS_SELECTOR, ".dropdown-menu.show .b-calendar-nav button")
        return btns if btns else driver.find_elements(By.CSS_SELECTOR, ".b-calendar-nav button")

    def _read_page_date(self, driver, fallback: str = "") -> str:
        """读取页面日期选择器当前显示的日期，返回 YYYY-MM-DD 格式；失败返回 fallback"""
        try:
            label = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker label")
            text = label.text
            m = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", text)
            if m:
                return f"{int(m.group(1))}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        except Exception as e:
            self._log(f"[READ-DATE] 读取页面日期失败: {e}")
        return fallback

    def _set_date(self, driver, date_str: str) -> bool:
        """
        设置日期选择器为指定日期
        DOM 结构：div.b-form-datepicker > button（日历图标） + label（显示文字） + div.dropdown-menu
        方法：点击 button 打开日历，点击 data-date 单元格内的 span
        """
        try:
            self._log(f"[SET-DATE] 准备切换到日期: {date_str}")

            # 检查当前 URL，如果是在 /BTCInfo 页面，重新导航回 /BTCPrice
            current_url = driver.current_url
            self._log(f"[SET-DATE] 当前URL: {current_url}")
            if "/BTCInfo" in current_url:
                self._log("[SET-DATE] 检测到页面在 /BTCInfo，重新导航回 /BTCPrice...")
                driver.get(self.DATA_URL)
                time.sleep(3.0)
                current_url = driver.current_url
                self._log(f"[SET-DATE] 重新导航后URL: {current_url}")

            # 步骤1: 找 b-form-datepicker 容器，从中读取当前日期文字
            try:
                date_picker = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker")
                date_label = date_picker.find_element(By.CSS_SELECTOR, "label")
                current_date_text = date_label.text
                self._log(f"[SET-DATE] 当前日期: {current_date_text}")
            except Exception as e:
                self._log(f"[SET-DATE] 找不到日期选择器: {e}")
                return False

            dt = datetime.strptime(date_str, "%Y-%m-%d")
            # 支持两种格式：2026年4月7日 和 2026年4月07日
            date_chinese1 = f"{dt.year}年{dt.month}月{dt.day}日"
            date_chinese2 = f"{dt.year}年{dt.month}月{dt.day:02d}日"

            if date_chinese1 in current_date_text or date_chinese2 in current_date_text:
                self._log(f"✓ [SET-DATE] 日期已是 {date_str}，无需切换")
                return True
            else:
                self._log(f"[SET-DATE] 目标日期: {date_str}，需要切换")

            # 步骤2: JS element.click() 点日历按钮 — 原生冒泡给 Bootstrap Vue，且不被遮挡元素拦截
            try:
                cal_btn = date_picker.find_element(By.CSS_SELECTOR, "button")
                btn_id = cal_btn.get_attribute("id")
                self._log(f"[SET-DATE] 点击日历图标按钮 (id={btn_id})...")
                driver.execute_script("arguments[0].click();", cal_btn)
                time.sleep(1.0)
            except Exception as e:
                self._log(f"[SET-DATE] 点击日历按钮失败: {e}")
                return False

            # 步骤3: 等待日历下拉菜单出现
            dropdown_opened = False
            try:
                WebDriverWait(driver, 8).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div.dropdown-menu.show"))
                )
                self._log("[SET-DATE] 日历下拉菜单已打开")
                dropdown_opened = True
            except Exception as _exc:
                logger.exception("Suppressed error in crawler")
                dropdown_status = driver.execute_script("""
                    var dropdown = document.querySelector('div.dropdown-menu');
                    return dropdown ? (dropdown.classList.contains('show') ? 'opened' : 'closed') : 'not-found';
                """)
                self._log(f"[SET-DATE] 等待下拉超时，当前状态: {dropdown_status}")

                if dropdown_status in ["not-found", "closed"]:
                    self._log("[SET-DATE] 尝试用JS重重点击日历按钮...")
                    try:
                        btn_reloaded = driver.find_element(By.CSS_SELECTOR, "div.b-form-datepicker button")
                        driver.execute_script("arguments[0].click();", btn_reloaded)
                        time.sleep(2.0)
                        dropdown_status_after = driver.execute_script("""
                            var dropdown = document.querySelector('div.dropdown-menu');
                            return dropdown ? (dropdown.classList.contains('show') ? 'opened' : 'closed') : 'not-found';
                        """)
                        self._log(f"[SET-DATE] 重试点击后状态: {dropdown_status_after}")
                        if dropdown_status_after == "opened":
                            dropdown_opened = True
                    except Exception as e2:
                        self._log(f"[SET-DATE] JS重试点击失败: {e2}")

            if not dropdown_opened:
                self._log("[SET-DATE] 下拉菜单未能打开，跳过日期切换")
                driver.execute_script("document.body.click();")
                return False

            time.sleep(0.5)

            # 步骤5: 查找并点击目标日期
            try:
                target_dt = datetime.strptime(date_str, "%Y-%m-%d")
                target_y = target_dt.year
                target_m = target_dt.month

                # ── 读取日历当前显示的月份（从标题 caption 读取）──
                current_y, current_m = self._read_caption_month(driver)
                if current_y:
                    self._log(f"[SET-DATE] 日历当前视图: {current_y}-{current_m:02d}, 目标: {target_y}-{target_m:02d}")
                else:
                    self._log("[SET-DATE] [WARN] 无法读取日历当前视图月份，将尝试双向搜索")

                # ── 确定翻页方向 ──
                go_forward = True
                if (
                    current_y
                    and current_m
                    and (target_y < current_y or (target_y == current_y and target_m < current_m))
                ):
                    go_forward = False

                # ═════════════════════════════════════════
                # Phase 1: 逐年翻页（只点年按钮）
                # ═════════════════════════════════════════
                self._log(f"[SET-DATE] Phase 1: 逐年翻页，目标年={target_y}，当前年={current_y}")
                year_flip_limit = 24
                for _ in range(year_flip_limit):
                    if current_y == target_y:
                        self._log(f"[SET-DATE] Phase 1 完成: 已到达目标年 {target_y}")
                        break

                    # 查找年导航按钮
                    nav_buttons = self._find_nav_buttons(driver)

                    clicked = False
                    if go_forward:
                        for btn in nav_buttons:
                            aria_label = (btn.get_attribute("aria-label") or "").lower()
                            if "next year" in aria_label or "下一年" in aria_label:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_y += 1
                                self._log(f"[SET-DATE] Phase 1: 翻到下一年 → {current_y}")
                                break
                    else:
                        for btn in nav_buttons:
                            aria_label = (btn.get_attribute("aria-label") or "").lower()
                            if "previous year" in aria_label or "上一年" in aria_label:
                                driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                current_y -= 1
                                self._log(f"[SET-DATE] Phase 1: 翻到上一年 → {current_y}")
                                break

                    if not clicked:
                        self._log("[SET-DATE] [WARN] Phase 1: 找不到年导航按钮")
                        break

                    time.sleep(0.5)

                    # 重新读取当前视图年月
                    current_y, current_m = self._read_caption_month(driver)
                else:
                    if current_y != target_y:
                        self._log(f"✗ [SET-DATE] Phase 1 失败: 未能到达目标年 {target_y}，当前 {current_y}")
                        driver.execute_script("document.body.click();")
                        return False

                # ═════════════════════════════════════════
                # Phase 2: 逐月翻页（只点月按钮）
                # ═════════════════════════════════════════
                self._log(f"[SET-DATE] Phase 2: 逐月翻页，目标月={target_m}，当前月={current_m}")
                month_flip_limit = 24
                for _ in range(month_flip_limit):
                    if current_m == target_m:
                        self._log(f"[SET-DATE] Phase 2 完成: 已到达目标月 {target_m}")
                        break

                    # 查找月导航按钮
                    nav_buttons = self._find_nav_buttons(driver)

                    clicked = False
                    if go_forward:
                        for btn in nav_buttons:
                            aria_label = (btn.get_attribute("aria-label") or "").lower()
                            if "next month" in aria_label or "下个月" in aria_label:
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
                            aria_label = (btn.get_attribute("aria-label") or "").lower()
                            if "previous month" in aria_label or "上一个月" in aria_label:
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

                    time.sleep(0.5)

                    # 重新读取当前视图年月
                    current_y, current_m = self._read_caption_month(driver)
                else:
                    if current_m != target_m:
                        self._log(f"✗ [SET-DATE] Phase 2 失败: 未能到达目标月 {target_m}，当前 {current_m}")
                        driver.execute_script("document.body.click();")
                        return False

                # ═════════════════════════════════════════
                # Phase 3: 点击目标日期单元格
                # ═════════════════════════════════════════
                self._log(f"[SET-DATE] Phase 3: 查找目标日期单元格 {date_str}")
                # 点击目标日期单元格（使用JavaScript点击，避免冒泡触发路由跳转）
                target_cell = driver.find_element(By.CSS_SELECTOR, f'[data-date="{date_str}"]')
                self._log(f"[SET-DATE] 找到目标日期单元格: {date_str}")
                self._log(f"[SET-DATE] 点击前的URL: {driver.current_url}")

                # 点击前记录URL用于验证
                url_before_click = driver.current_url

                try:
                    # 检查是否disabled
                    span = target_cell.find_element(By.TAG_NAME, "span")
                    if "disabled" in (span.get_attribute("class") or "").lower():
                        self._log("[SET-DATE] [WARN] 目标日期不可选（disabled），可能是周末或非交易日")
                        driver.execute_script("document.body.click();")
                        return False
                    # 使用JavaScript点击，阻止事件冒泡
                    driver.execute_script("arguments[0].click();", span)
                    self._log("[SET-DATE] 已点击日期单元格(JavaScript)")
                except Exception as _exc:
                    # 使用JavaScript点击，阻止事件冒泡
                    logger.exception("Suppressed error in crawler")
                    driver.execute_script("arguments[0].click();", target_cell)
                    self._log("[SET-DATE] 已点击日期单元格(JavaScript)")

                time.sleep(1.5)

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

                # 验证：如果日期文本匹配，或者页面稳定（无文本但readyState=complete），认为成功
                if date_chinese1 in new_date_text or date_chinese2 in new_date_text:
                    self._log(f"[SET-DATE] OK date={date_str} (text-match)")
                    driver.execute_script("document.body.click();")
                    return True
                elif not new_date_text and ready_state == "complete":
                    # 无法读取日期文本，但页面稳定，直接信任点击结果
                    self._log(f"[SET-DATE] OK date={date_str} (click-trust)")
                    driver.execute_script("document.body.click();")
                    return True
                else:
                    self._log(f"[SET-DATE] date-unmatched: expect {date_chinese1}/{date_chinese2}, got {new_date_text}")

            except Exception as e:
                self._log(f"[SET-DATE] click-date-error: {e}")

            # 点击页面其他地方关闭下拉菜单
            driver.execute_script("document.body.click();")
            time.sleep(0.5)

            self._log("✗ [SET-DATE] 日期切换失败")
            return False

        except Exception as e:
            self._log(f"✗ [SET-DATE] 日期切换异常: {e}")
            return False

    def _click_tab(self, driver, name: str) -> bool:
        tabs = driver.find_elements(By.CSS_SELECTOR, "span.hand")
        self._log(f"    [DEBUG-TAB] 找到 {len(tabs)} 个span.hand")
        for i, t in enumerate(tabs):
            txt = self._normalize_text(t.text)
            self._log(f'      [DEBUG-TAB-{i}] 文本="{txt}"')
            if txt == name:
                driver.execute_script("arguments[0].click();", t)
                self._log(f"已点击 Tab: {name}, 等待页面切换 (3秒)...")
                time.sleep(3)  # 增加等待时间,确保页面切换和数据加载
                self._log(f"Tab {name} 切换完成")
                return True
        self._log(f"未找到 Tab: {name}")
        return False

    def _click_feeding(self, driver, feeding: str) -> bool:
        # 使用更精确的选择器，只查找包含"草饲"或"谷饲"文本的 li 元素
        # 兼容多种 data-v 属性
        tabs = driver.find_elements(By.CSS_SELECTOR, "ul li")
        self._log(f"    [DEBUG-FEEDING] 找到 {len(tabs)} 个ul li")
        matched = []
        for i, t in enumerate(tabs):
            try:
                # 先检查 li 元素的文本
                li_text = self._normalize_text(t.text)
                if li_text == feeding:
                    # 找到匹配的饲养方式，不再需要查找子 div
                    matched.append(t)
                    self._log(f'      [DEBUG-FEEDING-{i}] 在 li 元素中直接找到: "{li_text}"')
                    continue
                # 如果 li 文本不匹配，尝试查找子 div
                div = t.find_element(By.TAG_NAME, "div")
                txt = self._normalize_text(div.text)
                # 打印所有Tab的文本
                self._log(f'      [DEBUG-FEEDING-{i}] 文本="{txt}"')
                if txt == feeding:
                    matched.append(t)
            except Exception as _exc:
                logger.exception("Suppressed error in crawler")
                continue
        if not matched:
            self._log(f"未找到饲养方式 Tab: {feeding}")
            return False
        driver.execute_script("arguments[0].click();", matched[0])
        self._log(f"已点击饲养方式 Tab: {feeding}, 等待数据重新加载 (3秒)...")
        time.sleep(3)  # 增加等待时间,确保数据重新加载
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
            logger.exception("Suppressed error in crawler")
            return records

        for ps in rmb.find_elements(By.TAG_NAME, "span"):
            price = self._normalize_price(ps.text)
            if price is None:
                continue
            # 现货价格单位: 公斤 → 吨 (×1000)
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
                logger.exception("Suppressed error in crawler")
                pass
            if price is None:
                for text in span_texts:
                    price = self._normalize_price(text)
                    if price is not None:
                        break
            if price is None:
                continue
            # 现货价格单位: 公斤 → 吨 (×1000)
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
        time.sleep(2)

        # 根据饲养方式选择不同策略
        if feeding == "草饲":
            self._log(f"  [现货-{feeding}] 使用点击展开策略（有厂号）")
            items = self._get_spot_main_items(driver)
            self._log(f"  [现货-{feeding}] 找到 {len(items)} 个主行")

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

                # 记录当前处理的部位
                self._log(f"    [DEBUG-LOOP-{idx}] 当前部位: {country}-{part}-{grade}")

                if not country or not part:
                    continue

                # 提取直出价格（备用）
                try:
                    direct_records = self._extract_direct_price_records(item, date, feeding, country, part, grade)
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 提取直出价格失败: {e}")
                    direct_records = []

                # 草饲：必须点击展开获取厂号
                dropdown_button = None
                try:  # noqa: SIM105
                    # 优先查找 img.hand 元素（更精确）
                    dropdown_button = item.find_element(By.CSS_SELECTOR, "img.hand[style*='margin-left: 20px']")
                except Exception as _exc:
                    logger.exception("Suppressed error in crawler")
                    pass

                if dropdown_button:
                    try:
                        # 滚动到元素可见
                        driver.execute_script(
                            "arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});",
                            dropdown_button,
                        )
                        time.sleep(0.3)

                        # 使用JavaScript点击展开
                        driver.execute_script("arguments[0].click();", dropdown_button)
                        self._log(f"    [DEBUG-LOOP-{idx}] 已点击下拉按钮")

                        # 显式等待 div.plant-no 渲染到DOM（最长10秒）
                        plant_no_container = None
                        try:
                            plant_no_container = WebDriverWait(driver, 10).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, "div.plant-no"))
                            )
                            self._log(f"    [DEBUG-LOOP-{idx}] [OK] WebDriverWait: div.plant-no 已出现")
                        except Exception as e:
                            self._log(
                                f"    [DEBUG-LOOP-{idx}] [WARN] WebDriverWait超时(10s): div.plant-no 未出现 - {e}"
                            )

                        if not plant_no_container:
                            # 兜底：直接查找所有可见的plant-no
                            try:
                                all_plant_nos = driver.find_elements(By.CSS_SELECTOR, "div.plant-no")
                                self._log(f"    [DEBUG-LOOP-{idx}] 兜底查找: 找到 {len(all_plant_nos)} 个plant-no容器")
                                for pn in all_plant_nos:
                                    if pn.is_displayed():
                                        plant_no_container = pn
                                        self._log(f"    [DEBUG-LOOP-{idx}] 兜底找到显示的plant-no容器")
                                        break
                            except Exception as e2:
                                self._log(f"    [DEBUG-LOOP-{idx}] 兜底查找也失败: {e2}")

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
                                self._log(
                                    f"    [DEBUG-LOOP-{idx}] [OK] 提取下拉明细: {len(dropdown_records)}条 (有厂号)"
                                )
                                # 记录厂号列表
                                plant_nos = [r["厂号"] for r in dropdown_records]
                                self._log(
                                    f"    [DEBUG-LOOP-{idx}] 厂号列表: {plant_nos[:5]}..."
                                    if len(plant_nos) > 5
                                    else f"    [DEBUG-LOOP-{idx}] 厂号列表: {plant_nos}"
                                )
                            else:
                                chosen_records = direct_records
                                self._log(f"    [DEBUG-LOOP-{idx}] [WARN] 下拉明细为空，使用直出价格")
                        else:
                            chosen_records = direct_records
                            self._log(f"    [DEBUG-LOOP-{idx}] [WARN] 未找到plant-no容器，使用直出价格")
                    except Exception as e:
                        self._log(f"    [DEBUG-LOOP-{idx}] 点击展开失败: {e}，使用直出价格")
                        chosen_records = direct_records
                else:
                    # 无下拉按钮，直接使用直出价格
                    chosen_records = direct_records
                    self._log(f"    [DEBUG-LOOP-{idx}] 无下拉按钮，使用直出价格")

                records.extend(chosen_records)

                # 处理完当前行后，等待一下让页面稳定
                time.sleep(0.3)
        else:
            # 谷饲：直接查找主行价格，无需点击展开
            self._log(f"  [现货-{feeding}] 使用直接查找策略（无厂号）")
            items = self._get_spot_main_items(driver)
            self._log(f"  [现货-{feeding}] 找到 {len(items)} 个主行")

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

                # 谷饲：直接提取直出价格，无需点击展开
                try:
                    direct_records = self._extract_direct_price_records(item, date, feeding, country, part, grade)
                    records.extend(direct_records)
                    if idx < 3:  # 只记录前3条
                        self._log(f"    [DEBUG-LOOP-{idx}] 提取直出价格: {len(direct_records)}条")
                except Exception as e:
                    self._log(f"    [DEBUG-LOOP-{idx}] 提取直出价格失败: {e}")

                # 处理完当前行后，等待一下让页面稳定
                time.sleep(0.3)

        # 检查页面是否还在
        try:
            new_items = self._get_spot_main_items(driver)
            if len(new_items) == 0:
                self._log(f"  [现货-{feeding}] 页面已重新加载，停止处理")
        except Exception as _exc:
            logger.exception("Suppressed error in crawler")
            pass

        self._log(f"  [现货-{feeding}] 共提取 {len(records)} 条记录")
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
                    logger.exception("Suppressed error in crawler")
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
                    # 注: 期货价格已确认无需 ×1000，源数据单位已为吨，直接使用
            except Exception as e:
                self._log(f"  [期货][异常] {e}")
                continue
        return self._dedupe_records(records)

    def run(self, start_date: str = None, end_date: str = None) -> dict:
        self.stop_flag = False
        return self._run_sync(start_date, end_date)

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

            # 尝试用已保存的认证数据登录（_load_cookies 内部已导航并验证）
            self._log("尝试加载已保存的认证数据...")
            auth_ok = self._load_cookies(driver)

            if not auth_ok:
                # Cookie 无效，执行完整登录流程
                self._log("保存的认证数据无效，开始重新登录...")
                if not self._login(driver):
                    self._log("[FAIL] 登录失败，终止爬虫")
                    return self.get_stats()
                # 登录成功后保存认证数据
                self._log("保存认证数据...")
                self._save_cookies(driver)
                self._log("[OK] 认证数据已保存")
                # 导航到数据页
                self._log("导航到数据页...")
                driver.get(self.DATA_URL)
                self._log("等待数据页加载...")
                time.sleep(3)
            else:
                # 认证有效，等待页面完全加载
                self._log("[OK] 认证有效，等待数据页加载...")
                time.sleep(2)

            all_records: list[dict] = []
            for date in dates:
                if self.stop_flag:
                    self._log("爬虫收到停止信号")
                    break

                self._log(f"爬取日期: {date}")

                # ── Step 1: 切换到目标日期 ──
                date_ok = self._set_date(driver, date)
                if not date_ok:
                    self._log(f"  日期 {date} 在日历中不可选，跳过")
                    continue

                # ── Step 2: 现货-草饲 ──
                self._click_tab(driver, "现货")
                self._click_feeding(driver, "草饲")
                spot_date = self._read_page_date(driver, date)
                if spot_date != date:
                    self._log(f"  现货-草饲 日期不一致({spot_date}≠{date})，尝试调整")
                    self._set_date(driver, date)
                    spot_date = self._read_page_date(driver, date)
                self._log(f"  现货-草饲 页面日期: {spot_date}")
                records = self._scrape_spot(driver, spot_date, "草饲")
                all_records.extend(records)
                self._log(f"  现货-草饲: {len(records)} 条")

                # ── Step 3: 现货-谷饲 ──
                self._click_feeding(driver, "谷饲")
                feeding_date = self._read_page_date(driver, date)
                if feeding_date != date:
                    self._log(f"  现货-谷饲 日期不一致({feeding_date}≠{date})，尝试调整")
                    adjusted = self._set_date(driver, date)
                    if adjusted:
                        feeding_date = self._read_page_date(driver, date)
                    else:
                        feeding_date = ""  # 标记谷饲无目标日期
                if feeding_date == date:
                    self._log(f"  现货-谷饲 页面日期: {feeding_date}")
                    records = self._scrape_spot(driver, feeding_date, "谷饲")
                    all_records.extend(records)
                    self._log(f"  现货-谷饲: {len(records)} 条")
                else:
                    self._log(f"  现货-谷饲 无目标日期 {date}，跳过谷饲")

                # ── Step 4: 期货 ──
                self._click_tab(driver, "期货")
                future_date = self._read_page_date(driver, date)
                if future_date != date:
                    self._log(f"  期货 日期不一致({future_date}≠{date})，尝试调整")
                    self._set_date(driver, date)
                    future_date = self._read_page_date(driver, date)
                self._log(f"  期货 页面日期: {future_date}")
                if future_date == date:
                    records = self._scrape_futures(driver, future_date)
                    all_records.extend(records)
                    self._log(f"  期货: {len(records)} 条")
                else:
                    self._log(f"  期货 无目标日期 {date}，跳过期货")

                # ── 切回现货-草饲，准备下一个日期 ──
                self._click_tab(driver, "现货")
                self._click_feeding(driver, "草饲")

            inserted = self._save_records(self._dedupe_records(all_records))
            self._log(f"必孚爬虫完成 | 本次新增 {inserted} 条")
            dup_removed = self._dedup_db()
            if dup_removed:
                self._log(f"[去重] 清理 {dup_removed} 条重复记录")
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
