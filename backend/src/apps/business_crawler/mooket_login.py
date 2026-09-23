"""
牧集登录工具脚本
使用方式：
    python backend/crawlers/mooket_login.py --mode sms --phone 13800000000
    python backend/crawlers/mooket_login.py --mode qrcode

功能：
    1. 打开有头浏览器（Chrome）访问牧集
    2. 支持短信验证码登录 / 扫码登录 两种人工接管方式
    3. 自动尝试定位登录入口、切换登录方式
    4. 登录成功后自动保存 localStorage + sessionStorage + cookies 到 mooket_auth.json
    5. 后续爬虫运行时会自动注入，无需再次登录

注意：
    - 短信验证码与扫码过程都需用户手动完成
    - 认证文件保存在 data/crawler/mooket_auth.json
"""

import logging

logger = logging.getLogger(__name__)


import logging

from backend.src.shared.core.masking import mask_phone

logger = logging.getLogger(__name__)


import argparse  # noqa: E402
import asyncio  # noqa: E402
import base64  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

import httpx  # noqa: E402
import qrcode  # noqa: E402

# 确保项目根目录在 sys.path
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import contextlib  # noqa: E402
import os as _os  # noqa: E402

_os.environ.pop("NODE_OPTIONS", None)  # Playwright node.exe 不支持 --use-system-ca

from playwright._impl._errors import TargetClosedError  # noqa: E402

from backend.src.shared.common.db_path import get_db_path  # noqa: E402

AUTH_FILE = Path(get_db_path("mooket_auth.json"))
# 扫码登录状态文件，用于前端检查脚本执行进度
QRCODE_STATUS_FILE = Path(get_db_path("mooket_qrcode_status.json"))
LOGIN_URL = "https://web.mooket.com"
# 精确登录页地址（用户确认）
LOGIN_PAGE = "https://web.mooket.com/login"
MOOKET_API_BASE = "https://gateway.mujidigital.com"
# 正确的扫码登录页面（有扫码功能）
MOOKET_SCAN_URL = "https://web.mooket.com/login?redirect=/marketTrends/index"
DETAILS_URL = (
    "https://web.mooket.com/marketTrends/details?skuCode=B008400502000600&entrance=1&goodsName=test&source=test"
)
# 优先直接访问 /login 页（经用户确认的精确登录地址）
LOGIN_PAGE_CANDIDATES = [
    LOGIN_PAGE,
    LOGIN_URL,
    f"{LOGIN_URL}/#/login",
]


async def _safe_click(page, selectors: list[str], label: str) -> bool:
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() > 0 and await locator.is_visible(timeout=1500):
                await locator.click(timeout=2000)
                logger.info(f"[INFO] 已点击{label}: {selector}")
                await page.wait_for_timeout(1200)
                return True
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            continue
    return False


# ── 扫码登录 API ──────────────────────────────────────────────────────────────────


def _build_qr_base64_sync(text: str) -> str:
    """同步版本：生成二维码图片，返回 base64 data URL"""
    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode()


def start_qrcode_background(uuid: str):
    """
    在后台线程中轮询扫码状态，确认后捕获认证数据。
    由 FastAPI 路由在 qrcode-image 接口被调用时启动。
    不弹出浏览器窗口，纯 API 轮询 + Playwright 无头访问牧集。
    """
    import asyncio  # noqa: E402
    import sys  # noqa: E402
    import threading  # noqa: E402

    def _run():
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(_poll_and_capture(uuid))
            loop.close()
        except Exception as e:
            logger.warning(f"[ERROR] 后台扫码轮询异常: {e}", file=sys.stderr)

    t = threading.Thread(target=_run, daemon=True, name=f"mooket-qr-bg-{uuid[:8]}")
    t.start()


async def _poll_and_capture(uuid: str):
    """轮询扫码状态，confirmed 后用 Playwright 无头访问牧集并捕获认证

    流程：
    1. 每 2 秒轮询 /uac/api/login/qrcode/{uuid}/scanInfo
    2. status=1（已扫码）→ 提示用户在APP内点确认
    3. status=2（已确认）→ 调用 confirm API，然后用 Playwright 访问牧集详情页捕获认证
    4. status=3（过期）→ 退出
    """
    MOOKET_API_BASE = "https://gateway.mujidigital.com"
    DETAILS_URL = (
        "https://web.mooket.com/marketTrends/details?skuCode=B008400502000600&entrance=1&goodsName=test&source=test"
    )
    API_HEADERS = {
        "Content-Type": "application/json",
        "Referer": "https://web.mooket.com/",
        "Origin": "https://web.mooket.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    _update_qrcode_status("waiting", "等待扫码，请用牧集APP扫码", uuid)
    start_time = time.time()
    last_status = -1

    while time.time() - start_time < 300:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/scanInfo",
                    headers=API_HEADERS,
                )
                info = resp.json()
            status = info.get("result", -1)

            if status != last_status:
                messages = {
                    0: "等待扫码...",
                    1: "已扫码，请在牧集APP内点击「确认登录」",
                    2: "登录成功！正在保存认证数据...",
                    3: "二维码已过期，请重新获取",
                }
                msg = messages.get(status, f"未知状态: {status}")
                logger.info(f"[INFO] 扫码状态 {status}: {msg}")
                if status == 1:
                    _update_qrcode_status("scanned", msg, uuid)
                elif status == 2:
                    _update_qrcode_status("confirmed", "登录已确认，正在保存认证数据...", uuid)
                elif status == 3:
                    _update_qrcode_status("timeout", msg, uuid)
                    return
                last_status = status

            if status == 2:
                logger.info("[INFO] [OK] 扫码已确认，开始捕获认证数据...")

                # ── Step 1: 调用 confirm API ──────────────────────────
                confirm_result = {}
                try:
                    async with httpx.AsyncClient(timeout=15) as client:
                        r = await client.post(
                            f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/confirm",
                            json={},
                            headers=API_HEADERS,
                        )
                        confirm_result = r.json()
                        # 脱敏输出：截断 + 替换疑似 token 字段
                        _safe = str(confirm_result)
                        for _k in ("accessToken", "access_token", "token", "MUJI_access_token"):
                            if _k in _safe:
                                _safe = _safe[:200] + "..."
                                break
                        else:
                            _safe = _safe[:200]
                        logger.info(f"[INFO] confirm 响应: {_safe}")
                except Exception as e:
                    logger.warning(f"[WARNING] 调用 confirm API 失败（继续尝试后续策略）: {e}")

                # 从 confirm 结果中提取 token（某些版本直接返回 accessToken）
                direct_token = None
                if confirm_result:
                    result_data = confirm_result.get("result") or confirm_result
                    for k in ("accessToken", "access_token", "token", "MUJI_access_token"):
                        v = result_data.get(k) if isinstance(result_data, dict) else None
                        if v and len(str(v)) > 10:
                            direct_token = str(v)
                            logger.info(f"[TOKEN] [OK] confirm API 直接返回 token ({k}): {direct_token[:8]}****...")
                            break

                # ── Step 2: 用 Playwright 访问牧集详情页捕获 localStorage ──
                try:
                    from playwright.async_api import async_playwright  # noqa: E402

                    async with async_playwright() as pw:
                        browser = await pw.chromium.launch(
                            headless=True,
                            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
                        )
                        ctx = await browser.new_context(
                            viewport={"width": 1280, "height": 800},
                            user_agent=(
                                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/124.0.0.0 Safari/537.36"
                            ),
                        )
                        page = await ctx.new_page()

                        # 先访问登录页（用户确认地址 /login），然后注入 confirm 直接返回的 token
                        logger.info(f"[INFO] Playwright 访问牧集登录页: {LOGIN_PAGE}")
                        with contextlib.suppress(Exception):
                            await page.goto(LOGIN_PAGE, wait_until="domcontentloaded", timeout=20000)
                        await page.wait_for_timeout(1000)

                        # 如果 confirm API 直接给了 token，注入到 localStorage
                        if direct_token:
                            await page.evaluate(
                                f"""() => {{
                                    localStorage.setItem('MUJI_access_token', '{direct_token}');
                                    localStorage.setItem('access_token', '{direct_token}');
                                }}"""
                            )
                            logger.info("[INFO] 已将 confirm token 注入 localStorage")

                        # 跳转到详情页（如果未登录会被重定向到登录页）
                        logger.info("[INFO] 访问牧集详情页...")
                        with contextlib.suppress(Exception):
                            await page.goto(DETAILS_URL, wait_until="networkidle", timeout=30000)
                        await page.wait_for_timeout(3000)

                        current_url = page.url
                        logger.info(f"[INFO] 当前 URL: {current_url}")

                        # 捕获 localStorage
                        ls = await page.evaluate("""() => {
                            const data = {};
                            for (let i = 0; i < localStorage.length; i++) {
                                const key = localStorage.key(i);
                                data[key] = localStorage.getItem(key);
                            }
                            return data;
                        }""")

                        # 捕获 cookies
                        cookies_raw = await ctx.cookies()

                        logger.info(f"[INFO] localStorage keys: {list(ls.keys())}")
                        logger.info(f"[INFO] cookies count: {len(cookies_raw)}")

                        # 检查是否真的登录成功
                        has_token = any(
                            k in ls and ls[k] and ls[k] != '{"type":"undefined"}'
                            for k in ("MUJI_access_token", "access_token", "Mooket_access_token")
                        )
                        "/login" not in current_url and (has_token or len(cookies_raw) > 2)
                        logger.info(f"[INFO] 登录状态检测: has_token={has_token}, url_ok={'/login' not in current_url}")

                        # 构建最终 localStorage（合并 confirm token + Playwright 捕获）
                        final_ls = {}
                        # 合并 Playwright 捕获的（过滤空值）
                        for k, v in ls.items():
                            if v and v != '{"type":"undefined"}':
                                final_ls[k] = v
                        # 确保 MUJI_access_token 和 access_token 都有值
                        if direct_token and "MUJI_access_token" not in final_ls:
                            final_ls["MUJI_access_token"] = direct_token
                        if "MUJI_access_token" in final_ls and "access_token" not in final_ls:
                            final_ls["access_token"] = final_ls["MUJI_access_token"]

                        cookies = [
                            {
                                "name": c["name"],
                                "value": c["value"],
                                "domain": c["domain"],
                                "path": c.get("path", "/"),
                            }
                            for c in cookies_raw
                        ]

                        await browser.close()

                        if final_ls or cookies:
                            final_auth = {
                                "cookies": cookies,
                                "localStorage": final_ls,
                                "sessionStorage": {},
                                "captured_at": datetime.now().isoformat(),
                                "phone": "",
                                "method": "qrcode_api",
                                "uuid": uuid,
                            }
                            AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
                            AUTH_FILE.write_text(
                                json.dumps(final_auth, ensure_ascii=False, indent=2),
                                encoding="utf-8",
                            )
                            print(
                                f"[INFO] [OK] 认证数据已保存: localStorage={list(final_ls.keys())}, cookies={len(cookies)}"
                            )
                            _update_qrcode_status("completed", "登录成功！认证已保存", uuid)
                            return
                        else:
                            logger.info("[WARNING] 未能从 Playwright 捕获到认证数据")

                except Exception as e:
                    logger.warning(f"[WARNING] Playwright 捕获认证异常: {e}")
                    import traceback  # noqa: E402

                    traceback.print_exc()

                # ── Step 3: 兜底 —— 仅保存 confirm 直接返回的 token ──
                if direct_token:
                    final_auth = {
                        "cookies": [],
                        "localStorage": {
                            "MUJI_access_token": direct_token,
                            "access_token": direct_token,
                        },
                        "sessionStorage": {},
                        "captured_at": datetime.now().isoformat(),
                        "phone": "",
                        "method": "qrcode_confirm_api",
                        "uuid": uuid,
                    }
                    AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
                    AUTH_FILE.write_text(
                        json.dumps(final_auth, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    logger.info("[INFO] [OK] 兜底：已用 confirm token 保存认证数据")
                    _update_qrcode_status("completed", "登录成功！认证已保存", uuid)
                    return

                # 所有策略都失败
                logger.warning("[ERROR] 所有认证捕获策略均失败")
                _update_qrcode_status("error", "认证捕获失败，请重试", uuid)
                return

        except Exception as e:
            logger.warning(f"[WARNING] 查询扫码状态失败: {e}")

        await asyncio.sleep(2)

    _update_qrcode_status("timeout", "扫码超时（5分钟），请重新扫码", uuid)


async def _save_auth_from_context(context, phone: str = "") -> dict:
    """从 Playwright context 提取认证数据并保存（无头模式专用）"""
    local_storage = {}
    session_storage = {}
    origins = [LOGIN_URL]

    for origin in origins:
        page = await context.new_page()
        try:
            await page.goto(origin, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(1000)
            storage = await page.evaluate("""() => {
                const localData = {};
                const sessionData = {};
                for (let i = 0; i < localStorage.length; i++) {
                    const key = localStorage.key(i);
                    localData[key] = localStorage.getItem(key);
                }
                for (let i = 0; i < sessionStorage.length; i++) {
                    const key = sessionStorage.key(i);
                    sessionData[key] = sessionStorage.getItem(key);
                }
                return { localData, sessionData };
            }""")
            local_storage.update(storage.get("localData") or {})
            session_storage.update(storage.get("sessionData") or {})
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            pass
        finally:
            await page.close()

    cookies = []
    with contextlib.suppress(Exception):
        cookies = await context.cookies()

    auth_data = {
        "cookies": cookies,
        "localStorage": local_storage,
        "sessionStorage": session_storage,
        "captured_at": datetime.now().isoformat(),
        "phone": phone,
    }

    AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTH_FILE.write_text(json.dumps(auth_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return auth_data


async def _api_qrcode_create() -> dict:
    """创建扫码会话，获取扫码 URL"""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode",
            json={},
            headers={
                "Content-Type": "application/json",
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
            },
        )
        return resp.json()


async def _api_qrcode_status(uuid: str) -> dict:
    """查询扫码状态: 0=未扫码, 1=已扫码待确认, 2=已确认, 3=过期"""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/scanInfo",
            headers={
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
            },
        )
        return resp.json()


async def _api_qrcode_confirm(uuid: str) -> dict:
    """确认扫码登录（扫码后确认以完成登录）"""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/confirm",
            json={},
            headers={
                "Content-Type": "application/json",
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
            },
        )
        return resp.json()


def _generate_qr_base64(text: str) -> str:
    """生成二维码图片，返回 base64 data URL"""
    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode()


def _build_qr_page_html(qr_b64: str, uuid: str) -> str:
    """构建一个独立的二维码展示页面 HTML"""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>牧集扫码登录</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 100vh;
    background: #f5f6fa;
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  }}
  .card {{
    background: #fff;
    border-radius: 16px;
    padding: 40px 48px;
    box-shadow: 0 8px 32px rgba(0,0,0,0.08);
    text-align: center;
    max-width: 420px;
    width: 90%;
  }}
  .logo {{
    font-size: 24px;
    font-weight: bold;
    color: #222;
    margin-bottom: 8px;
  }}
  .logo span {{ color: #1656f0; }}
  h2 {{
    font-size: 20px;
    color: #333;
    margin: 16px 0 6px;
  }}
  .sub {{
    font-size: 14px;
    color: #888;
    margin-bottom: 28px;
    line-height: 1.5;
  }}
  .qr-wrapper {{
    display: inline-block;
    padding: 12px;
    border: 1px solid #eee;
    border-radius: 8px;
    background: #fff;
    margin-bottom: 20px;
  }}
  .qr-wrapper img {{ display: block; width: 200px; height: 200px; }}
  .hint {{
    font-size: 14px;
    color: #555;
    margin: 12px 0;
    line-height: 1.6;
  }}
  .hint strong {{ color: #1656f0; }}
  .uuid {{
    font-size: 11px;
    color: #bbb;
    margin-top: 16px;
    word-break: break-all;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="logo">牧<span>集</span></div>
    <h2>请使用牧集APP扫码登录</h2>
    <div class="sub">打开牧集APP → 点击首页右上角扫一扫<br>扫描下方二维码即可登录</div>
    <div class="qr-wrapper">
      <img src="{qr_b64}" alt="登录二维码" />
    </div>
    <div class="hint">
      二维码有效期 <strong id="countdown">5 分钟</strong><br>
      请在有效期内完成扫码
    </div>
    <div class="uuid">会话ID: {uuid}</div>
  </div>
</body>
</html>"""


def _update_qrcode_status(status: str, message: str = "", uuid: str = ""):
    """更新扫码登录状态文件，供前端检查"""
    QRCODE_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "status": status,  # waiting|scanned|confirmed|timeout|error|completed
        "message": message,
        "uuid": uuid,
        "updated_at": datetime.now().isoformat(),
    }
    try:
        QRCODE_STATUS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning(f"[WARNING] 更新状态文件失败: {e}")


async def _wait_for_qrcode_scan(uuid: str, timeout_seconds: int = 300) -> int:
    """
    轮询扫码状态，返回最终状态码。
    状态: 0=未扫码, 1=已扫码待确认, 2=已确认(登录成功), 3=过期
    """
    _update_qrcode_status("waiting", "等待扫码中...", uuid)
    start_time = time.time()
    last_status = -1
    while time.time() - start_time < timeout_seconds:
        try:
            info = await _api_qrcode_status(uuid)
            status = info.get("result", -1)
            if status != last_status:
                messages = {
                    0: "等待扫码...",
                    1: "已扫码，请在牧集APP中点击「确认登录」",
                    2: "登录成功！",
                    3: "二维码已过期",
                }
                msg = messages.get(status, f"未知状态: {status}")
                logger.info(f"[INFO] 扫码状态: {msg}")
                # 更新状态文件
                if status == 1:
                    _update_qrcode_status("scanned", msg, uuid)
                elif status == 2:
                    _update_qrcode_status("confirmed", msg, uuid)
                elif status == 3:
                    _update_qrcode_status("timeout", msg, uuid)
                last_status = status
            if status == 2:
                return 2
            if status == 3:
                return 3
        except Exception as e:
            logger.warning(f"[WARNING] 查询扫码状态失败: {e}")
        await asyncio.sleep(1)
    return last_status


async def _goto_login_surface(page):
    for url in LOGIN_PAGE_CANDIDATES:
        try:
            logger.info(f"[INFO] 正在访问: {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(1800)
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            continue

        phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"]').first
        if await phone_input.count() > 0:
            logger.info("[INFO] 已定位到登录表单")
            return

        await _safe_click(
            page,
            [
                "text=登录",
                "text=去登录",
                "text=立即登录",
                'button:has-text("登录")',
                'a:has-text("登录")',
                '.arco-btn:has-text("登录")',
                ".login-btn",
                ".header-login",
            ],
            "登录入口",
        )

        phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"]').first
        if await phone_input.count() > 0:
            logger.info("[INFO] 点击登录入口后已出现登录表单")
            return

    logger.info("[WARNING] 未自动定位到登录表单，可能需要手动点击页面右上角「登录」")


async def _switch_to_qrcode_mode(page):
    clicked = await _safe_click(
        page,
        [
            "text=扫码登录",
            "text=二维码登录",
            "text=微信登录",
            'button:has-text("扫码登录")',
            'button:has-text("二维码登录")',
            '.arco-tabs-tab:has-text("扫码登录")',
            '.arco-tabs-tab:has-text("二维码")',
            '.arco-tabs-tab:has-text("微信登录")',
            '[role="tab"]:has-text("扫码登录")',
            '[role="tab"]:has-text("二维码")',
        ],
        "扫码登录入口",
    )
    if clicked:
        logger.info("[INFO] 已尝试切换到扫码登录")
    else:
        logger.info("[WARNING] 未自动切换到扫码登录，请在浏览器中手动切换到扫码登录页")


async def _switch_to_sms_mode(page):
    await _safe_click(
        page,
        [
            "text=验证码登录",
            "text=短信登录",
            'button:has-text("验证码登录")',
            'button:has-text("短信登录")',
            '.arco-tabs-tab:has-text("验证码登录")',
            '.arco-tabs-tab:has-text("短信登录")',
            '[role="tab"]:has-text("验证码登录")',
            '[role="tab"]:has-text("短信登录")',
        ],
        "短信登录入口",
    )


async def _wait_for_login_success(page, timeout_ms: int = 180000) -> bool:
    logger.info("[INFO] 正在等待登录完成并自动识别登录态...")
    start = asyncio.get_event_loop().time()
    deadline = start + timeout_ms / 1000

    while asyncio.get_event_loop().time() < deadline:
        try:
            current_url = page.url
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            current_url = ""

        try:
            if await page.locator(".detail-left .arco-tree").count() > 0:
                logger.info("[INFO] 检测到产品树，判定为已登录")
                return True
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            pass

        try:
            if "/marketTrends/" in current_url and "login" not in current_url:
                table_count = await page.locator(".market-table, .detail-left, .arco-tree-node").count()
                if table_count > 0:
                    logger.info(f"[INFO] 检测到行情页内容，当前 URL: {current_url}")
                    return True
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            pass

        try:
            login_form_count = await page.locator(
                'input[placeholder*="手机号"], input[type="tel"], input[placeholder*="验证码"]'
            ).count()
            if login_form_count == 0 and "login" not in current_url:
                cookie_count = len(await page.context.cookies())
                if cookie_count > 0:
                    logger.info(f"[INFO] 登录表单已消失，且已存在 {cookie_count} 个 cookies，判定为已登录")
                    return True
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            pass

        try:
            await page.wait_for_timeout(1500)
        except TargetClosedError:
            logger.info("[WARNING] 浏览器页面已关闭，停止等待登录")
            return False

    logger.info("[WARNING] 在等待时限内未自动识别到稳定登录态")
    return False


async def _capture_auth_from_context(context, origins: list[str]) -> tuple[dict, dict, list[dict]]:
    storage_state = await context.storage_state()
    local_storage = {}
    session_storage = {}

    for origin_item in storage_state.get("origins", []):
        origin = origin_item.get("origin", "")
        if not any(origin.startswith(target) for target in origins):
            continue
        for item in origin_item.get("localStorage", []):
            key = item.get("name")
            if key is not None:
                local_storage[key] = item.get("value")

    cookies = storage_state.get("cookies", [])

    for origin in origins:
        page = await context.new_page()
        try:
            await page.goto(origin, wait_until="domcontentloaded", timeout=20000)
            with contextlib.suppress(TargetClosedError):
                await page.wait_for_timeout(1000)
            storage = await page.evaluate("""() => {
                const localData = {};
                const sessionData = {};
                for (let i = 0; i < localStorage.length; i++) {
                    const key = localStorage.key(i);
                    localData[key] = localStorage.getItem(key);
                }
                for (let i = 0; i < sessionStorage.length; i++) {
                    const key = sessionStorage.key(i);
                    sessionData[key] = sessionStorage.getItem(key);
                }
                return { localData, sessionData };
            }""")
            local_storage.update(storage.get("localData") or {})
            session_storage.update(storage.get("sessionData") or {})
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_login")
            pass
        finally:
            await page.close()

    return local_storage, session_storage, cookies


async def _save_auth(context, phone: str = "") -> dict:
    origins = [LOGIN_URL]
    local_storage, session_storage, http_cookies = await _capture_auth_from_context(context, origins)

    auth_data = {
        "cookies": http_cookies,
        "localStorage": local_storage,
        "sessionStorage": session_storage,
        "captured_at": datetime.now().isoformat(),
        "phone": phone,
    }

    AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTH_FILE.write_text(json.dumps(auth_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return auth_data


async def manual_login(phone: str = "", mode: str = "sms"):
    logger.info("=" * 60)
    logger.info("牧集手动登录工具")
    logger.info("=" * 60)

    mode = (mode or "sms").strip().lower()
    if mode not in {"sms", "qrcode"}:
        mode = "sms"

    if mode == "sms" and not phone:
        phone = input("请输入手机号: ").strip()
    if mode == "sms" and not phone:
        logger.info("[ERROR] 手机号不能为空")
        return False

    from playwright.async_api import async_playwright  # noqa: E402

    async with async_playwright() as pw:
        logger.info("\n正在启动浏览器...")
        browser = await pw.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()

        logger.info("正在访问牧集登录页并尝试定位登录入口...")
        await _goto_login_surface(page)

        if mode == "sms":
            await _switch_to_sms_mode(page)
            phone_sel = 'input[placeholder*="手机号"], input[type="tel"]'
            phone_input = page.locator(phone_sel).first
            if await phone_input.count() > 0:
                try:
                    await phone_input.fill(phone)
                    logger.info(f"已填入手机号: {mask_phone(phone)}")
                except Exception as _exc:
                    logger.exception("Suppressed error in mooket_login")
                    logger.warning("[WARNING] 已找到手机号输入框，但自动填充失败，请手动填写")
            else:
                logger.info("[WARNING] 未找到手机号输入框，请手动填写")

            sms_btn_sel = [
                'button:has-text("获取验证码")',
                'button:has-text("发送验证码")',
                '.arco-btn:has-text("获取验证码")',
                '.arco-btn:has-text("发送验证码")',
            ]
            if await _safe_click(page, sms_btn_sel, "获取验证码按钮"):
                logger.info('已点击"获取验证码"，请查收手机短信')
            else:
                logger.info('[INFO] 未找到"获取验证码"按钮，请手动点击')

            logger.info("\n" + "=" * 40)
            sms_code = input("请输入收到的验证码（直接回车跳过，使用浏览器手动操作）: ").strip()

            if sms_code:
                code_sel = 'input[placeholder*="验证码"], input[name*="code"]'
                code_input = page.locator(code_sel).first
                if await code_input.count() > 0:
                    try:
                        await code_input.fill(sms_code)
                        logger.info(f"已填入验证码: {sms_code}")
                    except Exception as _exc:
                        logger.exception("Suppressed error in mooket_login")
                        logger.warning("[WARNING] 已找到验证码输入框，但自动填充失败，请手动填写")
                else:
                    logger.info("[WARNING] 未找到验证码输入框，请手动填写")

                login_btn_sel = [
                    'button:has-text("登录")',
                    '.arco-btn:has-text("登录")',
                    "text=登录",
                ]
                if await _safe_click(page, login_btn_sel, "登录按钮"):
                    logger.info("已点击登录按钮，等待登录结果...")
                    await page.wait_for_timeout(3000)
                else:
                    logger.info("[WARNING] 未找到登录按钮，请手动点击")
        else:
            # 扫码登录模式：生成二维码，直接在浏览器中显示，供用户用牧集APP扫码
            logger.info("\n正在创建扫码会话...")
            try:
                qrcode_result = await _api_qrcode_create()
                # API 返回格式: {"code":200,"result":{"uuid":"...","link":"..."}}
                uuid = qrcode_result.get("result", {}).get("uuid", "") or qrcode_result.get("uuid", "")
                link = qrcode_result.get("result", {}).get("link", "") or ""
                if not uuid:
                    raise Exception(f"创建扫码会话失败，未获取到uuid: {qrcode_result}")
                logger.info(f"[INFO] 已获取扫码会话 (uuid={uuid})")
                # 优先使用 API 返回的 link，否则用微信 H5 页面（牧集APP也能扫）
                scan_url = link or f"{MOOKET_SCAN_URL}?uuid={uuid}"
                # 生成二维码 base64 图片
                qr_b64 = _generate_qr_base64(scan_url)
                qr_html = _build_qr_page_html(qr_b64, uuid)
                # 在浏览器中显示二维码页面
                await page.set_content(qr_html, wait_until="domcontentloaded")
                logger.info("[INFO] 二维码已显示在浏览器中")
                logger.info("[INFO] 请使用牧集APP扫码登录（打开牧集APP → 首页右上角扫一扫）")
                logger.info("[INFO] 扫码后请在APP内点「确认登录」")
                logger.info("[INFO] 正在监控扫码状态（轮询中）...")
                _update_qrcode_status("waiting", "等待扫码，请用牧集APP扫码", uuid)
                # 轮询扫码状态
                final_status = await _wait_for_qrcode_scan(uuid, timeout_seconds=300)
                if final_status == 2:
                    logger.info("[INFO] 扫码登录成功！正在确认...")
                    try:
                        confirm_result = await _api_qrcode_confirm(uuid)
                        logger.info(f"[INFO] 确认结果: {confirm_result}")
                    except Exception as e:
                        logger.warning(f"[WARNING] 确认登录失败: {e}")
                    # 登录确认后，访问牧集详情页，触发认证 cookie 写入
                    try:
                        await page.goto(DETAILS_URL, wait_until="networkidle", timeout=30000)
                        await asyncio.sleep(2)
                    except Exception as e:
                        logger.warning(f"[WARNING] 跳转详情页失败: {e}")
                    auto_detected = True
                elif final_status == 3:
                    logger.info("[ERROR] 二维码已过期，请重新运行此脚本")
                    _update_qrcode_status("timeout", "二维码已过期", uuid)
                    await browser.close()
                    return False
                else:
                    logger.info("[WARNING] 扫码超时，请确认是否已完成扫码和确认操作")
                    logger.info("\n请确认浏览器中已成功登录，如已登录请按回车继续保存认证数据。")
                    input("确认登录成功后，按 Enter 继续保存认证数据... ")
                    auto_detected = False
            except Exception as e:
                logger.warning(f"[ERROR] 扫码登录初始化失败: {e}")
                logger.info("[INFO] 将使用备用方式：等待手动确认")
                await _switch_to_qrcode_mode(page)
                logger.info("\n已切换为扫码登录模式。")
                logger.info("如果页面仍未显示扫码区域，请手动点击右上角「登录」或切换到「扫码登录/二维码登录」标签。")
                logger.info("请在打开的浏览器中完成扫码登录。")
                auto_detected = await _wait_for_login_success(page)
                if not auto_detected:
                    logger.info("\n请确认浏览器中已成功登录，如已登录请按回车继续保存认证数据。")
                    input("确认登录成功后，按 Enter 继续保存认证数据... ")

        if not auto_detected:
            logger.info("\n请确认浏览器中已成功登录，如已登录请按回车继续保存认证数据。")
            input("确认登录成功后，按 Enter 继续保存认证数据... ")
        else:
            logger.info("[INFO] 已自动检测到登录成功，准备保存认证数据")

        # 如果不是通过 API 方式直接成功，需要额外跳转
        if not auto_detected:
            try:
                await page.goto(DETAILS_URL, wait_until="domcontentloaded", timeout=20000)
                await page.wait_for_timeout(2000)
            except Exception as _exc:
                logger.exception("Suppressed error in mooket_login")
                pass

        logger.info("\n正在提取认证数据...")
        auth_data = await _save_auth(context, phone=phone)

        local_storage = auth_data.get("localStorage") or {}
        session_storage = auth_data.get("sessionStorage") or {}
        http_cookies = auth_data.get("cookies") or []

        logger.info(f"localStorage keys: {list(local_storage.keys())}")
        logger.info(f"sessionStorage keys: {list(session_storage.keys())}")
        logger.info(f"cookies count: {len(http_cookies)}")
        logger.info(f"\n认证数据已保存到: {AUTH_FILE}")

        tree_count = 0
        with contextlib.suppress(Exception):
            tree_count = await page.locator(".detail-left .arco-tree").count()

        if tree_count > 0:
            logger.info("[OK] 登录验证成功（检测到产品树）")
        elif local_storage or session_storage or http_cookies:
            logger.info("[OK] 已捕获到认证数据，即使当前页未显示产品树，也可用于后续注入登录态")
        else:
            logger.info("[WARNING] 未捕获到有效认证数据，可能登录未真正完成")

        # 更新状态为完成
        _update_qrcode_status("completed", "认证数据已保存", "")

        await browser.close()
        return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="牧集人工登录工具")
    parser.add_argument("--mode", choices=["sms", "qrcode"], default="sms")
    parser.add_argument("--phone", default="")
    args = parser.parse_args()
    asyncio.run(manual_login(args.phone, args.mode))
