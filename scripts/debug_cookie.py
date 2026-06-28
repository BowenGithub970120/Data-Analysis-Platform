import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "backend"))
os.environ.setdefault("FERNET_KEY", "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q=")

import base64

from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
print("config cookie 类型:", type(config["cookie"]))
print("config cookie 前50字节:", str(config["cookie"])[:50])
print("config token 类型:", type(config["token"]))
print("config token:", config["token"])

svc = ExchangeService()

# Cookie 解密
enc_cookie = config["cookie"]
print()
print("--- Cookie 解密 ---")
try:
    if isinstance(enc_cookie, bytes):
        try:
            c1 = svc.decrypt_value(enc_cookie)
            print("直接 bytes 解密成功, 长度:", len(c1))
        except Exception as e:
            print("直接 bytes 解密失败:", e)
        try:
            c2 = svc.decrypt_value(base64.b64decode(enc_cookie))
            print("bytes->base64 解密成功, 长度:", len(c2))
        except Exception as e:
            print("bytes->base64 解密失败:", e)
    else:
        try:
            c3 = svc.decrypt_value(base64.b64decode(enc_cookie))
            print("str->b64 解密成功, 长度:", len(c3))
        except Exception as e:
            print("str->b64 解密失败:", e)
except Exception as e:
    print("解密过程异常:", e)

# Token 解密
print()
print("--- Token 解密 ---")
enc_token = config["token"]
try:
    if isinstance(enc_token, bytes):
        t1 = svc.decrypt_value(enc_token)
        print("直接 bytes 解密:", t1)
    else:
        t2 = svc.decrypt_value(base64.b64decode(enc_token))
        print("str->b64 解密:", t2)
except Exception as e:
    print("token 解密异常:", e)

# 最后，直接运行脚本中的 decrypt_wechat_value
print()
print("--- 使用脚本 decrypt_wechat_value ---")


def decrypt_wechat_value(encrypted_b64):
    if not encrypted_b64:
        return ""
    try:
        return svc.decrypt_value(base64.b64decode(encrypted_b64))
    except Exception as e:
        print("解密异常:", e)
        return encrypted_b64


cookie = decrypt_wechat_value(config["cookie"])
token = decrypt_wechat_value(config["token"])
print("cookie 长度:", len(cookie))
print("token:", token)

# 直接 API 测试
import requests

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
print()
print("--- 最终 API 调用 ---")
resp = requests.get(url, params=params, headers=headers, timeout=15)
print("HTTP", resp.status_code)
print("JSON:", resp.json())
