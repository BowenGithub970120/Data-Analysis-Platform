"""临时脚本：探测 酷快 API 返回数据结构"""

import json

import requests

url = "https://admin.cokuai.com/api/minipro/list"
headers = {
    "Host": "admin.cokuai.com",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI MiniProgramEnv/Windows WindowsWechat/WMPF WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf2541a1d) XWEB/19899",
    "xweb_xhr": "1",
    "Content-Type": "application/json",
    "X-Tenant-Id": "cokuai",
    "Accept": "*/*",
    "Sec-Fetch-Site": "cross-site",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Dest": "empty",
    "Referer": "https://servicewechat.com/wx4b773f859b1e84ad/12/page-frame.html",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

try:
    resp = requests.get(url, headers=headers, timeout=15)
    print(f"Status: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('Content-Type', '?')}")
    print(f"Length: {len(resp.content)} bytes")

    data = resp.json()
    if isinstance(data, dict):
        print(f"Top keys: {list(data.keys())}")
        for k, v in data.items():
            if isinstance(v, list):
                print(f"  {k}: list[{len(v)}]")
                for i, item in enumerate(v[:2]):
                    print(f"  --- item {i} ---")
                    print(json.dumps(item, ensure_ascii=False, indent=2)[:2500])
            elif isinstance(v, dict):
                print(f"  {k}: dict, keys={list(v.keys())[:15]}")
                print(json.dumps(v, ensure_ascii=False, indent=2)[:1500])
            else:
                print(f"  {k}: {type(v).__name__} = {str(v)[:200]}")
    elif isinstance(data, list):
        print(f"Top-level list[{len(data)}]")
        for i, item in enumerate(data[:2]):
            print(f"--- item {i} ---")
            print(json.dumps(item, ensure_ascii=False, indent=2)[:2500])
    else:
        print(str(data)[:500])

except Exception as e:
    print(f"Error: {e}")
