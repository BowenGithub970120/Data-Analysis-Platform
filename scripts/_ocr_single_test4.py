import sys
from pathlib import Path

OCR_LIB_DIR = Path(r"C:/Users/Scarcity/Desktop/Data-analysis/scripts/ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))

import cv2
import easyocr
import numpy as np

img_path = Path(
    r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\xinxue_images\2026\2026-06-18_001_6月18日鑫雪进口畜禽肉类产品报价表_img_01.png"
)

print(f"文件存在: {img_path.exists()}, 大小: {img_path.stat().st_size} bytes")

# 用 imdecode 方式读取
with open(img_path, "rb") as f:
    data = f.read()
arr = np.frombuffer(data, np.uint8)
img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
print(f"imdecode 读取: {img is not None}")

reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
result = reader.readtext(data, detail=2, paragraph=False)

print(f"\n识别结果 ({len(result)} 条):")
print("=" * 100)
for bbox, text, conf in result:
    x1, y1 = bbox[0]
    x2, y2 = bbox[2]
    print(f"Y={y1:.0f}-{y2:.0f}  |  {text}")
