"""
共享反爬模块 — 为所有 HTTP requests 爬虫提供统一的反反爬能力。

核心策略:
  1. UA 池轮换: 多版本微信小程序 UA 随机切换
  2. 设备指纹随机化: X-Device-Id 每次 Session 重新生成
  3. 对数正态延迟: 模拟人类浏览间隔（不是 uniform）
  4. 账号池轮换: 多账号轮流使用，降低单号频率
  5. 请求级熔断: 429/403 触发冷却期递增
  6. 任务级请求预算: 单次爬取总请求数硬上限（防风控）

使用方式:
    from backend.src.apps.business_crawler.anti_crawl import AntiCrawlSession, DelayScheduler, AccountPool

    # 启动一次爬取前设置总预算（牛小号+酷快共享）
    RequestBudget.configure(total_budget=140)

    session = AntiCrawlSession(wechat_app_id="wx4b773f859b1e84ad")
    session.login(account_pool.next())
    resp = session.get(url, params={...})   # 自动检查预算
"""

import logging
import random
import threading
import time
import uuid
from dataclasses import dataclass, field

import requests

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)


# 预算耗尽哨兵 — 调用方可 `is _BUDGET_EXHAUSTED` 区分"网络失败"和"预算耗尽"
_BUDGET_EXHAUSTED: requests.Response | None = None  # 特殊值，调用方应判 is


# 真实实现：返回自定义对象
class _BudgetExhaustedSentinel:
    """特殊哨兵 — 表示请求未发出是因为预算耗尽"""

    status_code = -1
    text = ""
    content = b""

    def json(self):
        return {"code": -1, "message": "request budget exhausted", "data": None}


_BUDGET_EXHAUSTED = _BudgetExhaustedSentinel()


# ============================================================
# 任务级请求预算 — 多个爬虫共享同一份总预算
# ============================================================


class _BudgetExceeded(Exception):
    """请求预算耗尽 — 调用方应停止爬取"""


class RequestBudget:
    """单次爬取任务的请求预算管理器。

    设计动机: 风控按"单次任务总请求数"判定行为，单独看每个爬虫都合理
    但两个爬虫加起来可能超标 → 用共享预算类统一管理。

    用法:
        # 启动任务时
        RequestBudget.configure(total_budget=140)

        # 每次请求
        if not RequestBudget.try_acquire():
            raise _BudgetExceeded()

        # 任务结束
        RequestBudget.reset()
    """

    _lock = threading.Lock()
    _total: int = 0  # 本次任务总预算
    _used: int = 0  # 已使用

    @classmethod
    def configure(cls, total_budget: int) -> None:
        """设置本次任务总预算（单次任务开始时调用一次）"""
        with cls._lock:
            cls._total = total_budget
            cls._used = 0

    @classmethod
    def try_acquire(cls, cost: int = 1) -> bool:
        """尝试占用 N 个请求额度。False = 已超额。"""
        with cls._lock:
            if cls._used + cost > cls._total:
                return False
            cls._used += cost
            return True

    @classmethod
    def used(cls) -> int:
        with cls._lock:
            return cls._used

    @classmethod
    def total(cls) -> int:
        with cls._lock:
            return cls._total

    @classmethod
    def remaining(cls) -> int:
        with cls._lock:
            return max(0, cls._total - cls._used)

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._total = 0
            cls._used = 0


# ============================================================
# UA 池 — 多版本微信小程序 UA
# ============================================================

_UA_POOL = [
    # Chrome 132 + 微信 7.0.20 (原始默认)
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
        "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI MiniProgramEnv/Windows "
        "WindowsWechat/WMPF WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf2541a1d) XWEB/19899"
    ),
    # Chrome 122 + 微信 8.0.16
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 "
        "MicroMessenger/8.0.16.2040(0x28001153) NetType/WIFI MiniProgramEnv/Windows "
        "WindowsWechat/WMPF WindowsWechat(0x6309081F) XWEB/21623"
    ),
    # Chrome 115 + 微信 8.0.42
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36 "
        "MicroMessenger/8.0.42.2480(0x28002A51) NetType/WIFI MiniProgramEnv/Windows "
        "WindowsWechat/WMPF WindowsWechat(0x63090E19) XWEB/22345"
    ),
    # Chrome 126 + 微信 8.0.50
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 "
        "MicroMessenger/8.0.50.2700(0x28003251) NetType/WIFI MiniProgramEnv/Windows "
        "WindowsWechat/WMPF WindowsWechat(0x6309120D) XWEB/23789"
    ),
    # Chrome 128 + 微信 8.0.54
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 "
        "MicroMessenger/8.0.54.2800(0x28003651) NetType/WIFI MiniProgramEnv/Windows "
        "WindowsWechat/WMPF WindowsWechat(0x6309140F) XWEB/24901"
    ),
]


def random_ua() -> str:
    """随机选取一个 UA"""
    return random.choice(_UA_POOL)


def random_device_id() -> str:
    """生成随机微信小程序设备指纹"""
    return f"MP_{random.randint(10000000000, 99999999999)}_{uuid.uuid4().hex[:8]}"


# ============================================================
# 延迟调度器 — 对数正态分布代替 uniform
# ============================================================


@dataclass
class DelayScheduler:
    """智能延迟调度器，模拟人类浏览间隔。

    特征:
      - 中位数约 1.5s（大部分请求间隔在此附近）
      - 偶尔 5-15s 长停顿（模拟"看内容"时间）
      - 每 N 页额外休息（防翻页模式识别）
      - 冷却期递增（连续触发限流后加倍）

    Usage:
        sched = DelayScheduler()
        sched.wait()           # 基础页间延迟
        sched.wait_page(5)     # 第5页 → 可能触发额外停顿
        sched.wait_cooldown()  # 429 触发冷却
    """

    # 基础延迟: 中位数 1.5s, 大部分在 0.5-4s
    base_median: float = 1.5
    base_sigma: float = 0.7
    # 长停顿概率 / 范围
    long_pause_prob: float = 0.12
    long_pause_min: float = 4.0
    long_pause_max: float = 14.0
    # 翻页额外停顿
    page_break_interval: int = 8
    page_break_min: float = 3.0
    page_break_max: float = 9.0
    # 冷却期
    cooldown_base: float = 5.0
    cooldown_multiplier: float = 1.0  # 连续触发时递增
    cooldown_max: float = 120.0

    def _lognormal(self, median: float, sigma: float) -> float:
        """对数正态分布延迟"""
        import math as _math

        mu = _math.log(median)
        return _math.exp(mu + sigma * random.gauss(0, 1))

    def wait(self, label: str = "") -> float:
        """基础页间延迟"""
        delay = self._lognormal(self.base_median, self.base_sigma)

        # 随机长停顿
        if random.random() < self.long_pause_prob:
            extra = random.uniform(self.long_pause_min, self.long_pause_max)
            delay += extra

        delay = min(delay, 30.0)  # 硬上限 30s
        time.sleep(delay)
        return delay

    def wait_page(self, page_num: int) -> float:
        """翻页延迟 — 第 N 页可能触发额外停顿"""
        delay = self.wait()
        if page_num > 0 and page_num % self.page_break_interval == 0:
            extra = random.uniform(self.page_break_min, self.page_break_max)
            time.sleep(extra)
            delay += extra
        return delay

    def wait_cooldown(self) -> float:
        """429/限流冷却 — 递增冷却时间"""
        delay = min(self.cooldown_base * self.cooldown_multiplier, self.cooldown_max)
        # 加 ±20% 抖动
        delay *= random.uniform(0.8, 1.2)
        self.cooldown_multiplier = min(self.cooldown_multiplier * 1.5, 8.0)
        time.sleep(delay)
        return delay

    def reset_cooldown(self):
        """成功请求后重置冷却倍数"""
        self.cooldown_multiplier = 1.0


# ============================================================
# 账号池 — 多账号轮换 + 自动封禁标记
# ============================================================


@dataclass
class AccountPool:
    """账号池管理器。

    凭据通过环境变量注入，禁止在代码中硬编码：
      - ANTI_CRAWL_PHONE_1 / ANTI_CRAWL_PASSWORD_1
      - ANTI_CRAWL_PHONE_2 / ANTI_CRAWL_PASSWORD_2

    Usage:
        import os
        accounts = []
        for i in (1, 2):
            phone = os.environ.get(f"ANTI_CRAWL_PHONE_{i}", "")
            password = os.environ.get(f"ANTI_CRAWL_PASSWORD_{i}", "")
            if phone and password:
                accounts.append({"phone": phone, "password": password})
        pool = AccountPool(accounts)
        for acc in pool.cycle():
            if login(acc):
                break
            pool.mark_banned(acc)
    """

    accounts: list[dict[str, str]]
    _cursor: int = 0
    _banned: set[int] = field(default_factory=set)
    _cooldown_until: dict[int, float] = field(default_factory=dict)

    @property
    def active(self) -> list[dict[str, str]]:
        """未被封禁的账号"""
        return [a for i, a in enumerate(self.accounts) if i not in self._banned]

    @property
    def active_count(self) -> int:
        return len(self.active)

    def next(self) -> dict[str, str] | None:
        """轮询获取下一个可用账号"""
        if self.active_count == 0:
            return None
        for _ in range(len(self.accounts)):
            self._cursor = (self._cursor + 1) % len(self.accounts)
            if self._cursor not in self._banned:
                now = time.time()
                if now >= self._cooldown_until.get(self._cursor, 0):
                    return self.accounts[self._cursor]
        return None

    def mark_banned(self, account: dict[str, str]):
        """标记账号被封禁"""
        for i, a in enumerate(self.accounts):
            if a == account:
                self._banned.add(i)
                return

    def mark_cooldown(self, account: dict[str, str], seconds: float = 300):
        """标记账号进入冷却（临时限流），seconds 秒后恢复"""
        for i, a in enumerate(self.accounts):
            if a == account:
                self._cooldown_until[i] = time.time() + seconds
                return

    def add(self, phone: str, password: str):
        """添加新账号"""
        self.accounts.append({"phone": phone, "password": password})


# ============================================================
# AntiCrawlSession — requests.Session 包装器
# ============================================================


@dataclass
class AntiCrawlSession:
    """带反爬机制的 requests.Session 包装器。

    自动处理:
      - 随机 UA / 设备指纹
      - 重试 + 指数退避
      - 429 冷却 + UA 轮换
      - 401/403 永久放弃

    Usage:
        s = AntiCrawlSession(wechat_app_id="wx4b773f859b1e84ad")
        s.set_host("mini.cokuai.com")
        resp = s.request("POST", "/app/bussiness/offer/page", json={...})
    """

    wechat_app_id: str
    host: str = ""
    max_retries: int = 3
    base_timeout: int = 20
    cooldown_sched: DelayScheduler = field(default_factory=DelayScheduler)
    _session: requests.Session = field(default_factory=requests.Session)
    # 名称用于日志追踪（不强制唯一）
    name: str = ""

    def __post_init__(self):
        self._refresh_headers()

    def _refresh_headers(self):
        """刷新随机请求头"""
        self._session.headers.update(
            {
                "Host": self.host,
                "Connection": "keep-alive",
                "User-Agent": random_ua(),
                "X-Device-Id": random_device_id(),
                "xweb_xhr": "1",
                "Content-Type": "application/json",
                "Accept": "*/*",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Sec-Fetch-Site": "cross-site",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Dest": "empty",
                "Referer": f"https://servicewechat.com/{self.wechat_app_id}/15/page-frame.html",
            }
        )

    def set_host(self, host: str):
        self.host = host
        self._session.headers["Host"] = host

    def set_extra_headers(self, headers: dict[str, str]):
        """注入额外请求头（如 X-Tenant-Token, Authorization）"""
        self._session.headers.update(headers)

    def set_auth_token(self, token: str):
        """设置 Bearer Token 认证"""
        self._session.headers["Authorization"] = token

    def request(
        self,
        method: str,
        path_or_url: str,
        *,
        timeout: int | None = None,
        _skip_budget: bool = False,
        **kwargs,
    ) -> requests.Response | None:
        """发送请求，带重试 + 反爬处理 + 预算检查。

        自动处理:
          - 任务级预算检查（失败返回 None）
          - 网络异常 → 指数退避重试
          - 429 → 冷却后换 UA 重试
          - 401/403/423 → 立即返回（不消耗更多预算）
          - 5xx → 退避重试

        Returns:
            requests.Response 对象，或 None（永久失败/预算耗尽）

        Args:
            _skip_budget: 内部用 — 标记本次调用不消耗预算（如 login）
        """
        url = path_or_url if path_or_url.startswith("http") else f"https://{self.host}{path_or_url}"
        url = guard_url(url)  # SSRF 守卫
        _timeout = timeout or self.base_timeout

        # === 预算检查（login 不计入） ===
        if not _skip_budget and RequestBudget.total() > 0 and not RequestBudget.try_acquire():
            logger.warning(
                "[%s] 请求预算已耗尽 (used=%d/%d)，停止爬取",
                self.name or self.host,
                RequestBudget.used(),
                RequestBudget.total(),
            )
            return _BUDGET_EXHAUSTED

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self._session.request(method, url, timeout=_timeout, **kwargs)
            except (requests.Timeout, requests.ConnectionError, requests.RequestException):
                if attempt < self.max_retries:
                    time.sleep(2**attempt)
                continue

            # === 限流 ===
            if resp.status_code == 429:
                self.cooldown_sched.wait_cooldown()
                self._refresh_headers()  # 换 UA
                continue

            # === 永久拒绝 ===
            if resp.status_code in (401, 403, 423):
                return resp  # 返回给调用方处理（可能换号重登）

            # === 服务端错误 ===
            if resp.status_code >= 500:
                if attempt < self.max_retries:
                    time.sleep(2**attempt)
                continue

            # === 成功 ===
            if resp.status_code == 200:
                self.cooldown_sched.reset_cooldown()
                return resp

            # === 其他 ===
            if attempt < self.max_retries:
                time.sleep(2**attempt)
            continue

        return None

    def get(self, path_or_url: str, **kwargs) -> requests.Response | None:
        return self.request("GET", path_or_url, **kwargs)

    def post(self, path_or_url: str, **kwargs) -> requests.Response | None:
        return self.request("POST", path_or_url, **kwargs)

    def login_guest(
        self,
        base_url: str,
        phone: str,
        password: str,
        login_path: str = "/app/user/login/password",
    ) -> tuple[bool, str]:
        """游客登录，返回 (成功, token或错误消息)。

        自动检测封禁、API错误码。
        """
        url = f"{base_url}{login_path}"
        payload = {"phone": phone, "password": password}
        try:
            resp = self._session.post(url, json=payload, timeout=15)
        except Exception as e:
            return False, f"登录请求失败: {e}"

        data = {}
        try:
            data = resp.json()
        except Exception:
            logger.exception("Unexpected error in anti_crawl")

            pass

        if resp.status_code != 200:
            api_code = data.get("code") if isinstance(data, dict) else None
            api_msg = data.get("message", "") if isinstance(data, dict) else ""
            if api_code == 500 and "封禁" in str(api_msg):
                return False, f"账号 {phone} 已被封禁: {api_msg}"
            return False, f"登录 HTTP {resp.status_code}: {api_msg or data}"

        if isinstance(data, dict):
            api_code = data.get("code")
            api_msg = data.get("message", "")
            if api_code == 500 and "封禁" in str(api_msg):
                return False, f"账号 {phone} 已被封禁: {api_msg}"
            if api_code and str(api_code) != "200":
                return False, f"登录API返回 code={api_code}: {api_msg}"

        token = (data.get("data") or {}).get("token") if isinstance(data, dict) else None
        if not token:
            import json

            return False, f"未找到 token: {json.dumps(data, ensure_ascii=False)[:300]}"

        self.set_auth_token(token)
        return True, token
