"""调试：对比有无 FERNET_KEY 环境变量的差异"""

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import base64
import os

# 先检查当前环境有没有 FERNET_KEY
print("当前 FERNET_KEY:", os.environ.get("FERNET_KEY", "(未设置)"))
print("当前 EXCHANGE_ENCRYPTION_KEY:", os.environ.get("EXCHANGE_ENCRYPTION_KEY", "(未设置)"))

import requests
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
print("configured:", config["configured"])

# 1) 不带 FERNET_KEY - 解密会失败，返回原始字符串
svc = ExchangeService()
try:
    cookie_bad = svc.decrypt_value(base64.b64decode(config["cookie"]))
    token_bad = svc.decrypt_value(base64.b64decode(config["token"]))
    print()
    print("【没有 FERNET_KEY】解密后:")
    print("  token:", token_bad[:50])
    print("  cookie 前100:", cookie_bad[:100])
except Exception as e:
    print("解密失败 (无FERNET_KEY):", e)

# 2) 现在设置 FERNET_KEY
os.environ["FERNET_KEY"] = "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q="
print()
print("【设置 FERNET_KEY 后】重新创建 ExchangeService...")
svc2 = ExchangeService()
cookie_good = svc2.decrypt_value(base64.b64decode(config["cookie"]))
token_good = svc2.decrypt_value(base64.b64decode(config["token"]))
print("  token:", token_good)
print("  cookie 前100:", cookie_good[:100])

# 3) 用正确解密的值调用 API
print()
print("=== 用正确解密后的值调用微信 API ===")
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie_good,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}
params = {
    "action": "search_biz",
    "begin": "0",
    "count": "5",
    "query": "Cokuai666",
    "token": token_good,
    "lang": "zh_CN",
    "f": "json",
    "ajax": "1",
}
resp = requests.get("https://mp.weixin.qq.com/cgi-bin/searchbiz", params=params, headers=headers, timeout=15)
import json

print("HTTP", resp.status_code)
print(json.dumps(resp.json(), ensure_ascii=False, indent=2))
