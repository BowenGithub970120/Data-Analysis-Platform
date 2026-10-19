"""
牧集爬虫 - 认证模块
- 认证数据保存/加载（JSON 文件持久化）
- localStorage + cookies 注入到 Playwright 页面
- 登录后认证数据捕获
- 登录状态检测（is_login_page / has_market_content / confirm_logged_in）
- 登录流程（ensure_logged_in）
"""

import asyncio
import contextlib
import json
import logging
from datetime import datetime
from pathlib import Path

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    is_interruption_error,
)
from backend.src.shared.common.db_path import get_db_path

logger = logging.getLogger(__name__)

# 认证文件存储在 data/crawler/ 目录（与 DB 同目录，便于持久化）
_AUTH_FILE: Path = Path(get_db_path("mooket_auth.json"))

# 已知 token 键名（站点历史键名，见 mooket_macro_data.py 的双键读取：
# 2026-04 抓包实测为 MUJI_ERP_access_token，早期/部分接口为 MUJI_access_token）
_KNOWN_TOKEN_KEYS = (
    "MUJI_access_token",
    "MUJI_ERP_access_token",
    "access_token",
    "Mooket_access_token",
    "token",
)


def _has_usable_credentials(auth_data: dict) -> bool:
    """最小完整集校验：localStorage 有任一已知 token 键且非空，或 cookies 非空。

    2026-10-19 新增：网站改为自动退出登录后，暴露出多条登录路径会写入
    {"localStorage": {"token": ...}} 之类的残格式（无 cookies、无站点用户
    信息键），注入后服务端不认，却把此前有效的认证文件静默覆盖，导致
    「重新登录后注入仍然失败」的死循环。此处作为统一出口的守门员。
    """
    local_storage = auth_data.get("localStorage") or {}
    if any(local_storage.get(key) for key in _KNOWN_TOKEN_KEYS):
        return True
    return bool(auth_data.get("cookies"))


class MooketReloginRequired(Exception):
    """牧集站点要求重新登录"""


def save_auth(auth_data: dict) -> bool:
    """保存登录认证数据（localStorage + cookies）到本地 JSON 文件。

    统一出口（2026-10-19 收敛）：所有登录路径（CLI 脚本、扫码轮询、DOM
    监听、手动浏览器、session 登录、capture_auth_after_login）都必须经由
    此函数落盘，schema 统一为 cookies/localStorage/sessionStorage/
    captured_at/phone/method。

    最小完整集校验：无已知 token 键且无 cookies 时视为残格式，拒绝覆盖
    已有文件（保住上次的有效认证），并返回 False 让调用方把状态标记为
    失败而非 completed。

    Returns:
        True=已保存；False=校验未过或写盘失败（旧文件未被触动）。
    """
    try:
        if not _has_usable_credentials(auth_data):
            logger.warning(
                "认证数据不完整（无已知 token 键且无 cookies），拒绝覆盖已有认证文件；"
                f"localStorage keys={list((auth_data.get('localStorage') or {}).keys())}"
            )
            return False
        _AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
        _AUTH_FILE.write_text(json.dumps(auth_data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"认证数据已保存: {_AUTH_FILE}")
        return True
    except Exception as e:
        logger.warning(f"保存认证数据失败: {e}")
        return False


def load_auth() -> dict | None:
    """加载本地认证数据，不存在则返回 None"""
    if not _AUTH_FILE.exists():
        return None
    try:
        return json.loads(_AUTH_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        logger.info(f"读取认证数据失败: {e}")
        return None


def get_auth_file_path() -> Path:
    return _AUTH_FILE


async def inject_auth(page, context, log_fn) -> bool:
    """
    将保存的 localStorage + cookies 注入到当前页面/上下文。
    注入成功返回 True，无认证数据返回 False。
    """
    auth = load_auth()
    if not auth:
        return False
    try:
        cookies = auth.get("cookies") or []
        if cookies:
            await context.add_cookies(cookies)

        main_domain = "https://web.mooket.com"
        await page.goto(main_domain, wait_until="domcontentloaded", timeout=10000)
        await page.wait_for_timeout(500)

        if cookies:
            try:
                formatted_cookies = []
                for c in cookies:
                    formatted_cookies.append(
                        {
                            "name": c.get("name", ""),
                            "value": c.get("value", ""),
                            "domain": c.get("domain", ".mooket.com"),
                            "path": c.get("path", "/"),
                        }
                    )
                await page.context.add_cookies(formatted_cookies)
                log_fn(f"已注入 {len(formatted_cookies)} 个 cookies")
            except Exception as e:
                log_fn(f"注入 cookies 失败: {e}")

        local_storage = auth.get("localStorage") or {}
        inject_data = dict(local_storage)
        if local_storage:
            if "MUJI_access_token" in inject_data:
                token_val = inject_data["MUJI_access_token"]
                inject_data["access_token"] = token_val
                log_fn(f"注入 access_token: {str(token_val)[:30]}...")

            await page.evaluate(
                """(items) => {
                    for (const [key, value] of Object.entries(items)) {
                        try { localStorage.setItem(key, value); } catch(e) {}
                    }
                }""",
                inject_data,
            )
            log_fn(f"已在 {main_domain} 注入 localStorage: {list(inject_data.keys())}")

        session_storage = auth.get("sessionStorage") or {}
        if session_storage:
            await page.evaluate(
                """(items) => {
                    for (const [key, value] of Object.entries(items)) {
                        try { sessionStorage.setItem(key, value); } catch(e) {}
                    }
                }""",
                session_storage,
            )

        log_fn(
            f"已注入认证数据: cookies={len(cookies)}, "
            f"localStorage={len(inject_data)}, "
            f"sessionStorage={len(session_storage)}"
        )

        # 注入后轻量探测（2026-10-19）：网站改为自动退出登录后，旧认证
        # 注入后访问根域会被重定向到 /login。不探测会把「注入了一份死
        # 认证」伪装成注入成功，失效发现时机拖到详情页加载 + confirm
        # 超时之后；此处直接判负，让调用方尽早走重新登录流程。
        try:
            if await is_login_page(page):
                log_fn("注入的认证数据已被服务端拒绝（页面被重定向到登录页），需要重新登录")
                return False
        except Exception as e:
            # 探测失败不阻断注入结果（页面瞬态错误不该判死刑）
            logger.debug("注入后登录态探测失败（忽略）: %s", e)
        return True
    except Exception as e:
        log_fn(f"注入认证数据失败: {e}")
        return False


async def capture_auth_after_login(page, context, log_fn) -> dict:
    """登录成功后提取并保存认证数据"""
    try:
        local_storage = await page.evaluate(
            """() => {
                const data = {};
                for (let i = 0; i < localStorage.length; i++) {
                    const key = localStorage.key(i);
                    data[key] = localStorage.getItem(key);
                }
                return data;
            }"""
        )
        session_storage = await page.evaluate(
            """() => {
                const data = {};
                for (let i = 0; i < sessionStorage.length; i++) {
                    const key = sessionStorage.key(i);
                    data[key] = sessionStorage.getItem(key);
                }
                return data;
            }"""
        )

        storage_state = await context.storage_state()
        for origin_item in storage_state.get("origins", []):
            origin = origin_item.get("origin", "")
            if origin.startswith("https://web.mooket.com"):
                for item in origin_item.get("localStorage", []):
                    key = item.get("name")
                    if key is not None:
                        local_storage[key] = item.get("value")

        http_cookies = storage_state.get("cookies", [])
        auth_data = {
            "cookies": http_cookies,
            "localStorage": local_storage,
            "sessionStorage": session_storage,
            "captured_at": datetime.now().isoformat(),
        }
        save_auth(auth_data)
        return auth_data
    except Exception as e:
        log_fn(f"提取认证数据失败: {e}")
        return {}


async def is_login_page(page) -> bool:
    """检测是否在登录页面"""
    url = page.url.lower()
    if "/login" in url or "/account" in url or "/signin" in url:
        return True

    login_hints = [
        ".login",
        ".login-form",
        'input[type="tel"]',
        'input[placeholder*="手机号"]',
        'input[placeholder*="验证码"]',
        'button:has-text("登录")',
        'button:has-text("获取验证码")',
    ]
    for sel in login_hints:
        try:
            if await page.locator(sel).count() > 0:
                return True
        except asyncio.CancelledError:
            raise
        except Exception as _exc:
            # 浏览器/页面被关掉（用户停止、超时清理）时无需再遍历剩余选择器，
            # 直接判定「不是登录页」，由上层按中断处理；其余情况也不打堆栈。
            if is_interruption_error(_exc):
                logger.debug("检测登录页时页面已失效 [%s]: %s", sel, _exc)
                return False
            logger.debug("检测登录页选择器失败 [%s]: %s", sel, _exc)
            continue
    return False


async def has_market_content(page) -> bool:
    """检查页面是否有行情内容（树节点）"""
    selectors = [
        '.detail-left .arco-tree-node[data-level="2"]',
        ".detail-left .arco-tree-node[packagecode]",
        '.detail-left .arco-tree-node[data-level="1"]',
    ]
    for sel in selectors:
        try:
            if await page.locator(sel).count() > 0:
                return True
        except asyncio.CancelledError:
            raise
        except Exception as _exc:
            logger.debug("检测行情内容选择器失败 [%s]: %s", sel, _exc)
            continue
    return False


async def confirm_logged_in(page) -> bool:
    """确认已登录：不在登录页 + 有行情内容"""
    if await is_login_page(page):
        return False
    if await has_market_content(page):
        return True

    with contextlib.suppress(Exception):
        await page.wait_for_load_state("networkidle", timeout=3000)
    import asyncio

    from backend.src.apps.business_crawler.infrastructure.stealth_utils import jitter

    await asyncio.sleep(jitter(1.5, 0.5))

    if await is_login_page(page):
        return False
    return await has_market_content(page)


async def ensure_logged_in(page, context, log_fn, phone="", sms_code="", request_sms=False) -> None:
    """
    检查登录状态。如已登录直接返回。如需登录，则执行登录流程并保存 auth 数据。
    """
    from backend.src.apps.business_crawler.infrastructure.stealth_utils import human_click, jitter

    need_login = await is_login_page(page)

    if not need_login:
        if not await confirm_logged_in(page):
            log_fn(
                "注入的认证数据未通过服务端校验（页面既无登录框也无行情内容）——"
                "多为网站已自动退出登录/认证过期，请重新登录"
            )
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
        return

    if request_sms:
        if not phone:
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
        try:
            phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]').first
            if await phone_input.count() > 0:
                await phone_input.fill(phone)

            clicked = False
            for selector in [
                'button:has-text("获取验证码")',
                'button:has-text("发送验证码")',
                '.arco-btn:has-text("获取验证码")',
                '.arco-btn:has-text("发送验证码")',
                "text=获取验证码",
                "text=发送验证码",
            ]:
                btn = page.locator(selector).first
                if await btn.count() > 0:
                    await human_click(page, selector)
                    clicked = True
                    break

            await asyncio.sleep(jitter(0.8, 0.3))
            if clicked:
                log_fn("已触发牧集验证码发送，请在前端输入验证码后提交")
            else:
                log_fn('未找到"获取验证码"按钮，可能页面结构已变化')
        except Exception as e:
            log_fn(f"触发验证码发送失败: {e}")
        raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

    if not (phone and sms_code):
        raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

    try:
        phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]').first
        if await phone_input.count() > 0:
            await phone_input.fill(phone)

        code_input = page.locator('input[placeholder*="验证码"], input[name*="code"]').first
        if await code_input.count() > 0:
            await code_input.fill(sms_code)

        login_btn = page.locator('button:has-text("登录"), .arco-btn:has-text("登录")').first
        if await login_btn.count() > 0:
            await human_click(page, 'button:has-text("登录"), .arco-btn:has-text("登录")')
            await asyncio.sleep(jitter(2.0, 0.5))
    except Exception as e:
        log_fn(f"自动登录尝试失败: {e}")

    if not await confirm_logged_in(page):
        raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

    log_fn("登录成功，正在保存认证数据...")
    if context:
        await capture_auth_after_login(page, context, log_fn)
