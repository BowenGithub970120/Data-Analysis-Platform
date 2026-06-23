import requests

url = "http://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492552&idx=1&sn=0ea2e718f3bcec9c151c9bf1aefc9672&chksm=c21b95f1f56c1ce7a6d60cbe356979c78f4fdeb925d9226a395d5468fc087ae2feceac0e545d#rd"

# 尝试各种headers
headers_list = [
    {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15A372 MicroMessenger/8.0.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    },
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    },
    {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    },
]

for i, h in enumerate(headers_list):
    r = requests.get(url, headers=h, timeout=30, allow_redirects=True)
    print(f"[{i}] status={r.status_code}, final_url={r.url[:80]}, len={len(r.text)}")
    if r.status_code == 200 and len(r.text) > 100:
        print(f"  前500字符: {r.text[:500]}")
    print()
