"""Test if admin API can get article content"""

import base64
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from dotenv import load_dotenv

for p in [
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env"),
]:
    if p.exists():
        load_dotenv(p)

sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis/backend")
sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis")
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie_str = svc.decrypt_value(base64.b64decode(config["cookie"]))
token = svc.decrypt_value(base64.b64decode(config["token"]))

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Cookie": cookie_str,
    "Referer": "https://mp.weixin.qq.com/",
}

# Extract __biz and mid from URL
url = "https://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492544&idx=1&sn=848b0dc32803ff13204d797c362777bb"
parsed = urlparse(url)
params = parse_qs(parsed.query)
biz = params.get("__biz", [""])[0]
mid = params.get("mid", [""])[0]
sn = params.get("sn", [""])[0]
idx = params.get("idx", ["1"])[0]

print("biz:", biz)
print("mid:", mid)
print("sn:", sn)
print("idx:", idx)

# Try appmsg edit API
url_api = "https://mp.weixin.qq.com/cgi-bin/appmsg"
params_api = {
    "action": "edit",
    "t": "ajax-response",
    "token": token,
    "lang": "zh_CN",
    "appmsgid": mid,
    "idx": idx,
    "type": "77",
    "isMul": "1",
    "f": "json",
    "ajax": "1",
}

print("\n=== Try appmsg edit API ===")
r = requests.get(url_api, params=params_api, headers=headers, timeout=20)
print("Status:", r.status_code)
data = r.json()
print("base_resp:", data.get("base_resp", {}))
if data.get("base_resp", {}).get("ret") == 0:
    print("SUCCESS!")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:2000])
    # Check for content
    if "content" in data:
        print("Content found!")
        print(data["content"][:500])
    elif "appmsg" in data:
        print("appmsg:", json.dumps(data["appmsg"], ensure_ascii=False)[:500])
    elif "data" in data:
        print("data keys:", data["data"].keys() if isinstance(data["data"], dict) else "not dict")
else:
    print("Failed")

# Try another approach: getmsg via profile_ext
url2 = "https://mp.weixin.qq.com/mp/profile_ext"
params2 = {
    "action": "getmsg",
    "__biz": biz,
    "f": "json",
    "offset": "0",
    "count": "1",
    "token": token,
}
print("\n=== Try profile_ext getmsg ===")
r2 = requests.get(url2, params=params2, headers=headers, timeout=20)
print("Status:", r2.status_code)
try:
    data2 = r2.json()
    print("base_resp:", data2.get("base_resp", {}))
    if data2.get("base_resp", {}).get("ret") == 0:
        print("SUCCESS!")
        print(json.dumps(data2, ensure_ascii=False)[:1000])
    else:
        print("Failed")
except Exception:
    print("Response:", r2.text[:500])
