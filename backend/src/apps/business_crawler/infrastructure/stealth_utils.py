"""
共享反爬工具模块
为 Playwright 浏览器上下文提供反检测能力：
- 随机 UA 池（真实 Chrome/Mozilla UA）
- 随机等待时间（带抖动）
- 类人鼠标移动轨迹（Bezier 曲线）
- 浏览器指纹随机化（viewport / timezone / locale / platform）
- 反检测 init_script（屏蔽自动化特征）
"""

import asyncio
import os
import random

# Playwright 自带的 node.exe 不支持 --use-system-ca，系统级 NODE_OPTIONS 会导致启动崩溃
os.environ.pop("NODE_OPTIONS", None)

# ── UA 池 ────────────────────────────────────────────────────────────────────
# 覆盖 Windows / macOS 多版本 Chrome，数据来源于 2025-01~2026-03 真实访问日志
_CHROME_UA_POOL: list[str] = [
    # Windows 11 + Chrome 122~126
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    # Windows 10
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    # macOS Sonoma 14 + Chrome
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    # macOS Monterey 12
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 12_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/604.1",
    # Linux (较少见，保留1个)
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

# Viewport 池（模拟不同设备）
_VIEWPORT_POOL: list[dict] = [
    {"width": 1920, "height": 1080},
    {"width": 1536, "height": 864},
    {"width": 1440, "height": 900},
    {"width": 1366, "height": 768},
    {"width": 1280, "height": 720},
    {"width": 1600, "height": 900},
]

# Timezone 池（亚太区常见）
_TIMEZONE_POOL: list[str] = [
    "Asia/Shanghai",
    "Asia/Chongqing",
    "Asia/Hong_Kong",
    "Asia/Singapore",
    "Asia/Tokyo",
]

# Locale 池
_LOCALE_POOL: list[str] = [
    "zh-CN",
    "zh-Hans-CN",
    "zh-SG",
    "en-US",
    "zh-HK",
]

# Platform 池
_PLATFORM_POOL: list[str] = [
    "Win32",
    "MacIntel",
    "Linux x86_64",
]


def random_ua() -> str:
    """随机选一个 UA"""
    return random.choice(_CHROME_UA_POOL)


def random_viewport() -> dict:
    """随机选一个 viewport"""
    return random.choice(_VIEWPORT_POOL)


def random_timezone() -> str:
    return random.choice(_TIMEZONE_POOL)


def random_locale() -> str:
    return random.choice(_LOCALE_POOL)


def random_platform() -> str:
    return random.choice(_PLATFORM_POOL)


def jitter(base: float, delta: float) -> float:
    """在 base ± delta 范围内均匀随机（毫秒转秒用 /1000）"""
    return base + random.uniform(-delta, delta)


# ── Bezier 鼠标轨迹 ─────────────────────────────────────────────────────────
def _cubic_bezier(p0: tuple, p1: tuple, p2: tuple, p3: tuple, t: float) -> tuple:
    """三阶贝塞尔曲线插值"""
    t2 = t * t
    t2 * t
    cx = p0[0] + t * (
        3 * (p1[0] - p0[0]) + t * (3 * (p0[0] - 2 * p1[0] + p2[0]) + t * (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]))
    )
    cy = p0[1] + t * (
        3 * (p1[1] - p0[1]) + t * (3 * (p0[1] - 2 * p1[1] + p2[1]) + t * (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]))
    )
    return (cx, cy)


async def human_mouse_move(page, target_x: float, target_y: float, steps: int = 16) -> None:
    """
    用贝塞尔曲线模拟人类鼠标移动轨迹。
    随机起点绕弯到达目标点，避免直线移动被识别为机器人。
    """
    # Playwright page.mouse 没有 position 属性，从随机起点开始
    viewport = page.viewport_size or {"width": 1920, "height": 1080}
    start_x = random.uniform(viewport["width"] * 0.05, viewport["width"] * 0.95)
    start_y = random.uniform(viewport["height"] * 0.05, viewport["height"] * 0.95)

    # 随机控制点偏移（使轨迹有弧度）
    dx, dy = target_x - start_x, target_y - start_y
    cp1 = (
        start_x + dx * random.uniform(0.15, 0.40),
        start_y + dy * random.uniform(-0.35, 0.35),
    )
    cp2 = (
        start_x + dx * random.uniform(0.60, 0.85),
        target_y + dy * random.uniform(-0.25, 0.25),
    )

    # 从起点开始沿贝塞尔曲线移动到目标
    total_steps = steps + random.randint(-2, 4)
    for i in range(total_steps):
        t = i / max(total_steps - 1, 1)
        x, y = _cubic_bezier((start_x, start_y), cp1, cp2, (target_x, target_y), t)
        await page.mouse.move(int(x), int(y))
        await asyncio.sleep(random.uniform(0.008, 0.022))

    # 确保精确到达
    await page.mouse.move(int(target_x), int(target_y))


async def human_click(page, selector: str, timeout: float = 8000) -> None:
    """
    先 human_mouse_move 移动到元素中心，再点击。
    比 page.click() 更难被检测为自动化行为。
    """
    locator = page.locator(selector)
    await locator.scroll_into_view_if_needed()
    await asyncio.sleep(random.uniform(0.05, 0.15))  # 滚动后稍作停顿

    box = await locator.bounding_box()
    if not box:
        raise RuntimeError(f"元素不可见，无法点击: {selector}")

    cx = box["x"] + box["width"] / 2 + random.uniform(-box["width"] * 0.2, box["width"] * 0.2)
    cy = box["y"] + box["height"] / 2 + random.uniform(-box["height"] * 0.2, box["height"] * 0.2)

    await human_mouse_move(page, cx, cy)
    await asyncio.sleep(random.uniform(0.05, 0.18))  # 点击前犹豫一下
    await page.mouse.click(int(cx), int(cy))


# ── 浏览器初始化辅助 ────────────────────────────────────────────────────────
def build_stealth_context_opts(
    ua: str | None = None,
    viewport: dict | None = None,
    timezone: str | None = None,
    locale: str | None = None,
    extra_headers: dict | None = None,
) -> dict:
    """
    返回一个完整的 Playwright new_context() 配置字典，
    包含指纹随机化和反检测 header。
    注意：platform 参数 Playwright 不支持，通过 UA 字符串隐式携带即可。

    如果调用方传了参数就用传参值，否则在函数入口随机选取并保持整个配置一致。
    """
    # 在入口处随机选取指纹参数，保证整个上下文配置一致（不会每个字段各随机一次导致指纹矛盾）
    if viewport is None:
        viewport = random_viewport()
    if ua is None:
        ua = random_ua()
    if timezone is None:
        timezone = random_timezone()
    if locale is None:
        locale = random_locale()

    return {
        "viewport": viewport,
        "user_agent": ua,
        "timezone_id": timezone,
        "locale": locale,
        # extra_http_headers 已移除，因为会导致牧集 API 请求失败
    }


# ── 注入脚本：屏蔽自动化特征 ────────────────────────────────────────────────
STEALTH_INIT_SCRIPT: str = """
() => {
  // 1. 屏蔽 navigator.webdriver
  Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined,
    configurable: true,
  });

  // 2. 屏蔽 Chrome 自动化相关属性
  if (window.chrome && window.chrome.runtime) {
    try {
      Object.defineProperty(window.chrome.runtime, 'connect', {
        value: () => ({ on: () => ({ on: () => ({}) }), sendMessage: () => ({}) }),
      });
    } catch(e) {}
  }

  // 3. 伪造 permissions API（绕过 geolocation / notification 权限检测）
  const originalQuery = window.navigator.permissions.query;
  window.navigator.permissions.query = (parameters) => (
    parameters.name === 'notifications' || parameters.name === 'geolocation'
      ? Promise.resolve({ state: Notification.permission === 'granted' ? 'granted' : 'denied', onchange: null })
      : originalQuery(parameters)
  );

  // 4. 屏蔽 navigator.plugins（返回真实 Chrome 插件列表特征）
  Object.defineProperty(navigator, 'plugins', {
    get: () => [
      { name: 'Chrome PDF Plugin', description: 'Portable Document Format', filename: 'internal-pdf-viewer' },
      { name: 'Chrome PDF Viewer', description: '', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai' },
      { name: 'Native Client', description: '', filename: 'internal-nacl-plugin' },
    ],
    configurable: true,
  });

  // 5. 伪造 languages
  Object.defineProperty(navigator, 'languages', {
    get: () => ['zh-CN', 'zh', 'en-US', 'en'],
    configurable: true,
  });

  // 6. 屏蔽 automation 检测变量（部分反爬 JS 会检查这些）
  window._Selenium_IDE_Recorder = undefined;
  window.cdc_ = undefined;
  window.$cdc_ = undefined;
  window.$chrome_asyncScript = undefined;

  // 7. 移除 automation iframe（Playwright 会注入一个 __playwright_automation__ iframe）
  try {
    const iframe = document.querySelector('iframe[name="__playwright_automation__"]');
    if (iframe) iframe.remove();
  } catch(e) {}

  // 8. Canvas 指纹干扰（轻量噪声注入）
  const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
  HTMLCanvasElement.prototype.toDataURL = function() {
    try {
      const ctx = this.getContext('2d', {willReadFrequently: true});
      if (ctx) {
        const imgData = ctx.getImageData(0, 0, 3, 3);
        for (let i = 0; i < imgData.data.length; i += 12) {
          imgData.data[i] = imgData.data[i] ^ 1;
        }
        ctx.putImageData(imgData, 0, 0);
      }
    } catch(e) {}
    return origToDataURL.apply(this, arguments);
  };
  const origToBlob = HTMLCanvasElement.prototype.toBlob;
  HTMLCanvasElement.prototype.toBlob = function() {
    try {
      const ctx = this.getContext('2d', {willReadFrequently: true});
      if (ctx) {
        const imgData = ctx.getImageData(0, 0, 3, 3);
        for (let i = 0; i < imgData.data.length; i += 12) {
          imgData.data[i] = imgData.data[i] ^ 1;
        }
        ctx.putImageData(imgData, 0, 0);
      }
    } catch(e) {}
    return origToBlob.apply(this, arguments);
  };

  // 9. 覆盖 navigator.hardwareConcurrency（真实机器常见值）
  const hwValues = [4, 8, 12, 16];
  Object.defineProperty(navigator, 'hardwareConcurrency', {
    get: () => hwValues[Math.floor(Math.random() * hwValues.length)],
    configurable: true,
  });

  // 10. 覆盖 navigator.deviceMemory（与 hardwareConcurrency 匹配）
  Object.defineProperty(navigator, 'deviceMemory', {
    get: () => [4, 8][Math.floor(Math.random() * 2)],
    configurable: true,
  });

  // 11. 保持 screen.availWidth/availHeight 与 window.outerWidth/outerHeight 一致
  const _outerW = window.outerWidth || screen.width;
  const _outerH = window.outerHeight || screen.height;
  Object.defineProperty(screen, 'availWidth', {
    get: () => _outerW,
    configurable: true,
  });
  Object.defineProperty(screen, 'availHeight', {
    get: () => _outerH - 40,
    configurable: true,
  });
}
"""


def build_stealth_launch_args() -> list:
    """
    返回传递给 chromium.launch(args=) 的增强参数列表。
    在原有反检测参数基础上增加更多隐蔽参数。
    """
    return [
        "--disable-blink-features=AutomationControlled",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        # 禁用提示栏（"Chrome 正受自动测试软件控制"）
        "--disable-blink-features=AutomationControlled2",
        # 禁用浏览器更新检查（避免网络请求触发检测）
        "--check-for-update-only",
        "--disable-background-networking",
        # 禁用预测性网络操作（降低资源请求特征）
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
        # WebGL 相关：伪造真实 GPU 信息（防止 WebGL 指纹检测为 Headless）
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        # 禁用图片编码器版本提示
        "--disable-features=TranslateUI",
        # 保持最小化指纹面
        "--disable-ipc-flooding-protection",
        "--disable-client-side-phishing-detection",
        "--disable-default-apps",
        "--no-first-run",
        # 禁用自动化相关的事件监听器（降低 Playwright 特征）
        "--disable-automation",
    ]


# ── 登录场景的 stealth 上下文初始化 ──────────────────────────────────────────
# 2026-10-19 修复断链：crawler 域的 services.py（DOM 监听扫码 / 扫码浏览器）
# 经 business_crawler_facade 引用此符号，此前 facade 无映射、函数也不存在，
# import 即 AttributeError，前端「扫码登录」主路径全瘫。薄封装
# build_stealth_context_opts + STEALTH_INIT_SCRIPT，与 mooket_crawler 的
# 既有初始化模式（new_context(**opts) + add_init_script）保持一致。


async def init_stealth_browser_context(browser):
    """用 stealth 配置创建浏览器上下文（async 版，配 async_playwright）。"""
    context = await browser.new_context(**build_stealth_context_opts())
    await context.add_init_script(STEALTH_INIT_SCRIPT)
    return context


def init_stealth_browser_context_sync(browser):
    """用 stealth 配置创建浏览器上下文（sync 版，配 sync_playwright）。"""
    context = browser.new_context(**build_stealth_context_opts())
    context.add_init_script(STEALTH_INIT_SCRIPT)
    return context
