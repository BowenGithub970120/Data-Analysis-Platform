"""和正式脚本完全相同的 sys.path 设置，调试为什么 batch 报 ret=200003"""

import sys
from pathlib import Path

# 和正式脚本一模一样的 sys.path 设置
_PROJECT_ROOT = Path(__file__).resolve().parent.parent  # Data-analysis/
_BACKEND_DIR = _PROJECT_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import base64

import requests
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

print("sys.path:", [p for p in sys.path[:5]])

config = get_wechat_config()
print("configured:", config["configured"])

# 解密 - 和脚本中 decrypt_wechat_value 相同逻辑
svc = ExchangeService()


def decrypt_wechat_value(encrypted_b64):
    if not encrypted_b64:
        return ""
    try:
        return svc.decrypt_value(base64.b64decode(encrypted_b64))
    except Exception as e:
        print("解密异常:", e)
        return str(encrypted_b64)


cookie = decrypt_wechat_value(config.get("cookie", ""))
token = decrypt_wechat_value(config.get("token", ""))

print()
print("解密后 Token:", token[:100], "| 长度:", len(token))
print("解密后 Cookie 前200:", cookie[:200])
print("Cookie 总长度:", len(cookie))

# 测试 API - 和 batch_crawl_accounts 中一样
print()
print("=== 调用微信 API searchbiz ===")
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}
url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
params = {
    "action": "search_biz",
    "begin": "0",
    "count": "5",
    "query": "Cokuai666",
    "token": token,
    "lang": "zh_CN",
    "f": "json",
    "ajax": "1",
}
resp = requests.get(url, params=params, headers=headers, timeout=15)
print("HTTP", resp.status_code)
print("JSON:")
import json

try:
    data = resp.json()
    print(json.dumps(data, ensure_ascii=False, indent=2))
except Exception:
    print(resp.text[:500])
