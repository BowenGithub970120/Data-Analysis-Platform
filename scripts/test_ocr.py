import sys
from pathlib import Path

import requests

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis\scripts")
from xinxue_image_ocr_v6 import ocr_image

img_url = "https://mmbiz.qpic.cn/mmbiz_png/1BQn4oA5o85FcAxDVnVhUHCE6TCE4tb8yOVZSdTzy79JQf3R"

tmp_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
tmp_dir.mkdir(parents=True, exist_ok=True)

session = requests.Session()
ir = session.get(img_url, timeout=30)
print(f"Image download status: {ir.status_code}, size: {len(ir.content)} bytes")

fpath = tmp_dir / "test_img.png"
with open(fpath, "wb") as f:
    f.write(ir.content)

print(f"Saved to {fpath}")
print(f"File size: {fpath.stat().st_size} bytes")

print("\nRunning OCR...")
items = ocr_image(fpath)
print(f"OCR returned {len(items)} items")

print("\nFirst 30 items:")
for i, item in enumerate(items[:30]):
    print(f"  [{i}] text='{item['text']}', box={item['bbox']}")

print("\nAll text joined:")
full = " ".join(it["text"] for it in items)
print(full[:500])
