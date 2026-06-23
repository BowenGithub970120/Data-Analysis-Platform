"""调试：打印OCR表头行的列坐标和数据行分配结果"""

import sys
from pathlib import Path

OCR_LIB_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))
EASYOCR_MODEL_DIR = OCR_LIB_DIR / "easyocr_models"

import easyocr

reader = easyocr.Reader(
    ["ch_sim", "en"],
    gpu=False,
    model_storage_directory=str(EASYOCR_MODEL_DIR),
    user_network_directory=str(EASYOCR_MODEL_DIR),
)

# 测试第一篇文章的第一张图（牛产品现货）
img_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_test_ocr\article_1\img_1.png")
results = reader.readtext(str(img_path), detail=1)

parsed = []
for bbox, text, conf in results:
    if conf < 0.15 or not text.strip():
        continue
    cx = sum(p[0] for p in bbox) / 4
    cy = sum(p[1] for p in bbox) / 4
    parsed.append({"text": text.strip(), "cx": cx, "cy": cy, "conf": conf})

# 按Y聚类
sorted_items = sorted(parsed, key=lambda x: x["cy"])
rows = []
current_row = [sorted_items[0]]
for item in sorted_items[1:]:
    avg_y = sum(it["cy"] for it in current_row) / len(current_row)
    if abs(item["cy"] - avg_y) < 15:
        current_row.append(item)
    else:
        current_row.sort(key=lambda x: x["cx"])
        rows.append(current_row)
        current_row = [item]
if current_row:
    current_row.sort(key=lambda x: x["cx"])
    rows.append(current_row)

# 打印前10行
for i, row in enumerate(rows[:10]):
    texts = [(item["text"], f"x={item['cx']:.0f}") for item in row]
    print(f"Row {i}: {texts}")
