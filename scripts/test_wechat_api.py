"""测试微信 Cookie/Token 是否有效"""

import sys
from pathlib import Path

# 添加项目路径
_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import base64

import requests
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
print("configured:", config["configured"])

# 解密
encrypted_cookie = config.get("cookie", "")
encrypted_token = config.get("token", "")

svc = ExchangeService()
cookie = svc.decrypt_value(base64.b64decode(encrypted_cookie)) if encrypted_cookie else ""
token = svc.decrypt_value(base64.b64decode(encrypted_token)) if encrypted_token else ""

print("Token:", token[:30] if token else "empty")
print("Cookie preview:", cookie[:100] if cookie else "empty")

# 测试 API
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Cookie": cookie,
    "Referer": "https://mp.weixin.qq.com/",
    "Accept": "application/json, */*",
}

url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
params = {
    "action": "search_biz",
    "begin": "0",
    "count": "1",
    "query": "Cokuai666",
    "token": token,
    "lang": "zh_CN",
    "f": "json",
    "ajax": "1",
}

print("\n测试 API...")
resp = requests.get(url, params=params, headers=headers, timeout=15)
print("HTTP status:", resp.status_code)
data = resp.json()
print("base_resp:", data.get("base_resp", {}))
print("ret:", data.get("base_resp", {}).get("ret"))
print("err_msg:", data.get("base_resp", {}).get("err_msg", ""))
if data.get("list"):
    print("找到公众号:", data["list"][0].get("nickname"), data["list"][0].get("alias"))
