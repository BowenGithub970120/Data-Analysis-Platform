"""
爬虫配置管理模块
负责读写 config.json，提供默认配置
"""

import json
import logging
import os
from typing import Any

# 优先从 .env 文件加载环境变量（python-dotenv 可选）
try:
    from dotenv import load_dotenv as _load_dotenv

    _env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
    if os.path.exists(_env_file):
        _load_dotenv(_env_file)
except ImportError:
    pass

logger = logging.getLogger(__name__)

_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(_DIR, "config.json")

# 数据库路径（与现有项目保持一致）
# _DIR = backend/crawlers/，上溯2层到项目根目录
_ROOT = os.path.dirname(os.path.dirname(_DIR))
DB_DIR = os.getenv("DATABASE_DIR", os.path.join(_ROOT, "database", "data"))

ROUJIAOSUO_DB = os.path.join(DB_DIR, "roujiaosuo_products.db")
MARKET_PRICES_DB = os.path.join(DB_DIR, "market_prices.db")
WECHAT_MINIAPP_DB = os.path.join(DB_DIR, "wechat_miniapp.db")
WECHAT_OA_DB = os.path.join(DB_DIR, "wechat_oa.db")

DEFAULT_CONFIG: dict[str, Any] = {
    "roujiaosuo": {
        "enabled": False,
        "schedule": ["09:00", "12:00", "15:00", "18:00"],
        "max_pages": 50,
        "catid": [],
        "proxy": {"enabled": False, "address": ""},
        "concurrent": False,
        "workers": 5,
        "timeout": 30,
    },
    "beeftochina": {
        "enabled": False,
        "schedule": ["09:00", "12:00", "15:00", "18:00"],
        "start_date": "",
        "end_date": "",
        # 凭据从环境变量读取，禁止在此硬编码
        "username": os.getenv("BTC_USERNAME", ""),
        "password": os.getenv("BTC_PASSWORD", ""),
        "proxy": {"enabled": False, "address": ""},
        "use_proxy_for_crawling": False,
        "page_timeout": 30,
        "implicit_wait": 10,
    },
    "mooket": {
        "enabled": False,
        "schedule": ["09:00", "12:00", "15:00", "18:00"],
        "proxy": {"enabled": False, "address": ""},
        "concurrency": 1,
        "timeout": 30,
    },
    "mooket_macro": {
        "enabled": False,
        "schedule": ["09:30", "12:30", "15:30", "18:30"],
        "keyword": "",
        "limit": 0,
        "page_size": 20,
        "category": [1, 2, 3, 4, 5, 6, 7, 8],
    },
    "niuxiaohao": {
        "enabled": False,
        "schedule": ["09:00", "12:00", "15:00", "18:00"],
        "max_pages": 200,
        "start_date": "",
        "end_date": "",
    },
    "wechat_price": {
        "enabled": False,
        "schedule": ["09:30", "14:00", "18:00"],
        "accounts": [
            "国际冷链",
            "临鋆国际",
            "鑫雪进出口",
            "中仓国际",
            "天津宝润德",
            "上海一骥",
            "牛小号",
            "食心食意刘舸ge",
            "福瑞牛供应链",
            "冻师傅牧和-徐帅",
            "冻师傅-查理",
            "蔡金素牧和牛羊肉",
            "乔东强-牧伦食心食意18538070277",
        ],
        "keywords": [
            "期货",
            "现货",
            "报盘",
            "报价",
            "价格表",
            "价格单",
            "报价单",
            "成交价",
            "参考价",
            "指导价",
            "市场价",
            "出厂价",
            "批发价",
            "调价",
            "涨价",
            "跌价",
            "降价",
            "今日价",
            "最新价",
            "行情价",
        ],
        "max_articles": 5000,
    },
    "wechat_miniapp": {
        "enabled": False,
        "schedule": ["09:00", "12:00", "15:00", "18:00"],
        "crawl_interval": 60,
        "max_pages": 10,
        "page_size": 50,
        "category": "",
        "miniapps": {
            "cokuai": {
                "enabled": True,
                "name": "酷快",
                "api_url": "https://admin.cokuai.com/api/minipro/list",
                "auth_config": {
                    "tenant_id": "cokuai",
                    "token": "",
                },
                "headers": {},
            },
            "abagui": {
                "enabled": True,
                "name": "阿巴圭",
                "api_url": "https://api.abagui.com/apiV1/busGoods/lists",
                "max_pages": 5,
                "incremental": True,
                "auth_config": {},
                "headers": {},
            },
        },
    },
    "translation": {
        "engine": "baidu",
        "baidu_app_id": "",
        "baidu_secret": "",
        "tencent_secret_id": "",
        "tencent_secret_key": "",
    },
    "cattle_global": {
        "enabled": False,
        "sources": {
            "cicfi": {"schedule": "weekly", "day": "thursday", "time": "09:00", "enabled": True},
            "scfi": {"schedule": "weekly", "day": "friday", "time": "15:30", "enabled": True},
            "ccfi": {"schedule": "weekly", "day": "friday", "time": "15:35", "enabled": True},
            "bdi": {"schedule": "daily", "time": "09:00", "enabled": True},
            "bdti": {"schedule": "daily", "time": "09:05", "enabled": True},
        },
    },
}


def load_config() -> dict[str, Any]:
    """加载配置文件，不存在则返回默认配置。

    安全说明：
    - config.json 中如残留明文凭据，合并后会被环境变量强制覆盖。
    - BTC_USERNAME / BTC_PASSWORD 必须通过 .env 文件配置，
      禁止直接写入 config.json 提交至版本控制。
    """
    if not os.path.exists(CONFIG_FILE):
        return _deep_copy(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        # 深度合并，确保新增字段有默认值
        merged = _deep_merge(DEFAULT_CONFIG, data)
        # 安全加固：环境变量中的凭据强制覆盖文件中可能残留的明文值
        _env_username = os.getenv("BTC_USERNAME", "")
        _env_password = os.getenv("BTC_PASSWORD", "")
        if _env_username:
            merged["beeftochina"]["username"] = _env_username
        if _env_password:
            merged["beeftochina"]["password"] = _env_password
        return merged
    except Exception as e:
        logger.error(f"加载爬虫配置失败: {e}，使用默认配置")
        return _deep_copy(DEFAULT_CONFIG)


def save_config(config: dict[str, Any]) -> bool:
    """持久化配置到 config.json。

    安全加固：保存前自动清除敏感凭据字段，
    凭据通过环境变量管理，不写入磁盘文件。
    """
    try:
        import copy

        safe_config = copy.deepcopy(config)
        # 从保存内容中移除敏感字段，防止明文写入磁盘
        if "beeftochina" in safe_config:
            safe_config["beeftochina"].pop("username", None)
            safe_config["beeftochina"].pop("password", None)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(safe_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"保存爬虫配置失败: {e}")
        return False


def _deep_copy(obj):
    import copy

    return copy.deepcopy(obj)


def _deep_merge(base: dict, override: dict) -> dict:
    """递归合并 override 到 base，base 的键作为默认值保底"""
    result = _deep_copy(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result
