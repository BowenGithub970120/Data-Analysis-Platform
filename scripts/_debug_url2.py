import requests

original = "http://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492552&idx=1&sn=0ea2e718f3bcec9c151c9bf1aefc9672&chksm=c21b95f1f56c1ce7a6d60cbe356979c78f4fdeb925d9226a395d5468fc087ae2feceac0e545d#rd"

# 只保留biz+mid+sn+chksm
clean = original.replace("http://", "https://").replace("#rd", "")
# 只保留关键参数
simple = "https://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492552&idx=1&sn=0ea2e718f3bcec9c151c9bf1aefc9672&chksm=c21b95f1f56c1ce7a6d60cbe356979c78f4fdeb925d9226a395d5468fc087ae2feceac0e545d"
# 只保留biz+mid+sn (无chksm)
nosum = "https://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492552&idx=1&sn=0ea2e718f3bcec9c151c9bf1aefc9672"

test_urls = [
    ("original", original),
    ("https_clean", clean),
    ("https_full", simple),
    ("https_nosum", nosum),
]

for name, url in test_urls:
    try:
        r = requests.get(
            url,
            timeout=30,
            allow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15A372 MicroMessenger/8.0.0",
            },
        )
        print(f"[{name}] status={r.status_code}, final={r.url[:80]}, len={len(r.text)}")
        if r.status_code == 200 and len(r.text) > 100:
            print(f"  前200字符: {r.text[:200]}")
    except Exception as e:
        print(f"[{name}] 错误: {e}")
    print()
