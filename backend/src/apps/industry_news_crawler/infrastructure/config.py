"""
全局配置文件
-------
共享配置项优先使用 backend.src.shared.core.config.settings，爬虫特有配置保持本地。
"""

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# 延迟导入：兼容 Scrapy 子进程（PYTHONPATH 可能不含项目根）
# 主进程（Flask/FastAPI）中正常导入；子进程中降级为 None，由 _cfg() 走 os.environ 兜底
_central = None


def _get_central():
    """延迟导入中央配置，兼容 Scrapy 子进程"""
    global _central
    if _central is not None:
        return _central
    try:
        from backend.src.shared.core.config import settings as _s  # noqa: E402

        _central = _s
        return _s
    except (ImportError, ModuleNotFoundError):
        logger.warning("backend.src.shared.core.config 不可用（可能运行在 Scrapy 子进程），使用 os.environ 降级模式")
        return None


# 加载 .env 文件，按优先级覆盖：backend/.env → backend/.env.local → 项目根/.env.local
# 项目根目录的 .env.local 包含百度翻译密钥等全局配置
try:  # 单一路径锚点（迁入 backend/src/apps 后 __file__ 推算已失效）
    from backend.src.shared.core.paths import ENV_FILES as _env_files
except (ImportError, ModuleNotFoundError):  # Scrapy 子进程降级
    _env_dir = Path(__file__).resolve().parents[3]  # backend/
    _env_files = [
        _env_dir / ".env",
        _env_dir / ".env.local",
        _env_dir.parent / ".env.local",
    ]
for _env_path in _env_files:
    if _env_path.exists():
        try:
            from dotenv import load_dotenv

            load_dotenv(_env_path, override=True)
            logger.debug(f"已加载环境变量文件: {_env_path}")
        except ImportError:
            # python-dotenv 未安装，忽略
            pass

# industry_news_crawler 包所在目录（backend/src/apps/industry_news_crawler）
_CRAWLER_DIR = os.path.dirname(os.path.abspath(__file__))
# 项目根目录（Data-analysis）—— 单一路径锚点，避免 __file__ 层级推算
try:
    from backend.src.shared.core.paths import PROJECT_ROOT as _ANCHOR_ROOT

    BASE_DIR = str(_ANCHOR_ROOT)
except (ImportError, ModuleNotFoundError):  # Scrapy 子进程降级
    BASE_DIR = str(Path(__file__).resolve().parents[4])


# 数据库路径：中央配置优先，子进程降级到 BASE_DIR 本地路径
def _get_db_path() -> str:
    central = _get_central()
    if central and hasattr(central, "DB_DIR_CRAWLER"):
        return str(central.DB_DIR_CRAWLER / "industry_news.db")
    # Scrapy 子进程 fallback：使用 BASE_DIR（项目根 Data-analysis/）下的默认路径
    return os.path.join(BASE_DIR, "data", "crawler", "industry_news.db")


DB_PATH = _get_db_path()

# Flask 配置（可通过环境变量覆盖：INDUSTRY_NEWS_HOST / INDUSTRY_NEWS_PORT）
# INDUSTRY_NEWS_CRAWLER_PORT 已在 settings 中定义，此处兼容旧代码路径
FLASK_HOST = os.getenv("INDUSTRY_NEWS_HOST", "127.0.0.1")
FLASK_PORT = int(os.getenv("INDUSTRY_NEWS_PORT", "5000"))
DEBUG = False

# 爬虫配置
CRAWL_TIMEOUT = 15  # 请求超时（秒）
CRAWL_RETRY = 3  # 失败重试次数
CRAWL_MIN_DELAY = 1.0  # 请求最小间隔（秒）
CRAWL_MAX_DELAY = 3.0  # 请求最大间隔（秒）

# 定时任务默认配置
SCHEDULER_ENABLED = True
SCHEDULER_INTERVAL_HOURS = 6  # 默认每6小时爬取一次

# User-Agent 轮换池（覆盖多平台/多版本，保持与主流浏览器版本同步）
USER_AGENTS = [
    # Windows Chrome 130~134
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    # Mac Chrome
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    # Mac Safari
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Safari/605.1.15",
    # Windows Firefox
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0",
    # Windows Edge
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 Edg/132.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36 Edg/134.0.0.0",
    # Linux Chrome
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
    # 移动端 Android Chrome
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.6943.98 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Mobile Safari/537.36",
    # 移动端 iOS Safari
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Mobile/15E148 Safari/604.1",
]

# 与 UA 配套的 Sec-Ch-Ua 客户端提示头（与 UA 轮换池顺序对应，桌面 Chrome/Edge 使用，Firefox/Safari 不发送）
# 格式：UA索引 -> (sec-ch-ua, sec-ch-ua-platform, is_mobile)
# 在 BaseSpider._get_headers() 中按 UA 类型自动选取
_UA_HINTS = {
    # Windows Chrome 130~134
    0: ('"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"', '"Windows"', False),
    1: ('"Chromium";v="131", "Google Chrome";v="131", "Not?A_Brand";v="99"', '"Windows"', False),
    2: ('"Chromium";v="132", "Google Chrome";v="132", "Not?A_Brand";v="99"', '"Windows"', False),
    3: ('"Chromium";v="133", "Google Chrome";v="133", "Not?A_Brand";v="99"', '"Windows"', False),
    4: ('"Chromium";v="134", "Google Chrome";v="134", "Not?A_Brand";v="99"', '"Windows"', False),
    # Mac Chrome
    5: ('"Chromium";v="132", "Google Chrome";v="132", "Not?A_Brand";v="99"', '"macOS"', False),
    6: ('"Chromium";v="134", "Google Chrome";v="134", "Not?A_Brand";v="99"', '"macOS"', False),
    # Mac Safari (不发 sec-ch-ua)
    7: None,
    8: None,
    # Firefox (不发 sec-ch-ua)
    9: None,
    10: None,
    # Edge
    11: ('"Chromium";v="132", "Microsoft Edge";v="132", "Not?A_Brand";v="99"', '"Windows"', False),
    12: ('"Chromium";v="134", "Microsoft Edge";v="134", "Not?A_Brand";v="99"', '"Windows"', False),
    # Linux Chrome
    13: ('"Chromium";v="132", "Google Chrome";v="132", "Not?A_Brand";v="99"', '"Linux"', False),
    # Android Chrome
    14: ('"Chromium";v="133", "Google Chrome";v="133", "Not?A_Brand";v="99"', '"Android"', True),
    15: ('"Chromium";v="134", "Google Chrome";v="134", "Not?A_Brand";v="99"', '"Android"', True),
    # iOS Safari (不发 sec-ch-ua)
    16: None,
}

# 前端静态文件目录（爬虫服务不托管前端，保留变量供兼容使用）
FRONTEND_DIST = os.path.join(BASE_DIR, "frontend", "dist")

# ─────────────────────────────────────────────
# 翻译配置（用于 USDA FAS 等英文来源的自动翻译）
# ─────────────────────────────────────────────
# 配置优先级（由高到低）：
#   1. 环境变量（.env 文件中的 BAIDU_APP_ID / BAIDU_SECRET / TENCENT_SECRET_ID 等）
#   2. 前端保存的 config.json（crawlers/config.json → translation 段）
#   3. 空值 → 翻译降级为 [EN] 原文
# 方式一：百度翻译 API（推荐，每月免费 5 万字符）
#   注册地址：https://fanyi-api.baidu.com/
# 方式二：腾讯翻译 API（可选，每月免费 500 万字符）
#   注册地址：https://cloud.tencent.com/product/tmt


def _load_translation_from_json():
    """从 backend/crawlers/config.json 读取翻译配置（前端可编辑）"""
    try:
        import json

        cfg_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "crawlers",
            "config.json",
        )
        if os.path.exists(cfg_path):
            with open(cfg_path, encoding="utf-8") as f:
                return json.load(f).get("translation", {})
    except Exception as _exc:
        logger.exception("Suppressed error in config")
        pass
    return {}


_json_trans = _load_translation_from_json()


# ─── 翻译配置：中央 settings 优先，env 兜底 ───
def _cfg(key: str, fallback: str = "") -> str:
    """读取配置：中央 settings > os.environ > 兜底值"""
    central = _get_central()
    if central and hasattr(central, key):
        val = getattr(central, key, "")
        if val:
            return val
    return os.getenv(key, fallback)


BAIDU_TRANSLATE_APP_ID = _cfg("BAIDU_APP_ID") or _json_trans.get("baidu_app_id", "")
BAIDU_TRANSLATE_SECRET = _cfg("BAIDU_SECRET") or _json_trans.get("baidu_secret", "")

TENCENT_TRANSLATE_SECRET_ID = _cfg("TENCENT_SECRET_ID") or _json_trans.get("tencent_secret_id", "")
TENCENT_TRANSLATE_SECRET_KEY = _cfg("TENCENT_SECRET_KEY") or _json_trans.get("tencent_secret_key", "")
TENCENT_TRANSLATE_REGION = "ap-guangzhou"

TRANSLATE_ENGINE = _cfg("TRANSLATE_ENGINE") or _json_trans.get("engine", "baidu")

# ─────────────────────────────────────────────
# AI 内容分类配置（云端免费 API，用于关键词过滤后的精准判断）
# ─────────────────────────────────────────────
# 支持引擎：gemini / groq / siliconflow
# 优先级：按配置的引擎顺序尝试，失败则降级到下一个
#
# Gemini Flash（推荐）：每天免费 1500 次，多语言强
#   申请地址：https://aistudio.google.com/
#   在 .env 中配置：GEMINI_API_KEY=your_key
#
# Groq（速度最快）：每天免费 14400 次
#   申请地址：https://console.groq.com/
#   在 .env 中配置：GROQ_API_KEY=your_key
#
# SiliconFlow（国内直连，中文最强）：注册送免费额度
#   申请地址：https://cloud.siliconflow.cn/
#   在 .env 中配置：SILICONFLOW_API_KEY=your_key

# ─── AI 分类配置：中央 settings 优先，env 兜底 ───
AI_CLASSIFIER_ENGINE = _cfg("AI_CLASSIFIER_ENGINE") or "gemini"
AI_CLASSIFIER_ENABLED = str(_cfg("AI_CLASSIFIER_ENABLED") or "false").lower() == "true"
GEMINI_API_KEY = _cfg("GEMINI_API_KEY")
GROQ_API_KEY = _cfg("GROQ_API_KEY")
SILICONFLOW_API_KEY = _cfg("SILICONFLOW_API_KEY")

# ─────────────────────────────────────────────
# 加密配置
# ─────────────────────────────────────────────
# 加密密钥（用于敏感数据加密存储，如微信 Cookie）
# [WARN] 重要：在 .env 文件中配置 ENCRYPTION_KEY（32字符随机字符串）
# 示例：ENCRYPTION_KEY=your-32-char-encryption-key-here
# [WARN] ENCRYPTION_KEY 应在 .env 中配置，此处兼容旧代码
ENCRYPTION_KEY = _cfg("ENCRYPTION_KEY")
