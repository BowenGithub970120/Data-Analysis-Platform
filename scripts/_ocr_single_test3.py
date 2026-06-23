import sys
from pathlib import Path

OCR_LIB_DIR = Path(r"C:/Users/Scarcity/Desktop/Data-analysis/scripts/ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))

import easyocr

img_path = Path(
    r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\xinxue_images\2026\2026-06-18_001_6月18日鑫雪进口畜禽肉类产品报价表_img_01.png"
)

print(f"文件存在: {img_path.exists()}")
print(f"文件大小: {img_path.stat().st_size} bytes")

with open(img_path, "rb") as f:
    header = f.read(10)
print(f"文件头: {list(header)}")

png_sig = [137, 80, 78, 71]
jpg_sig = [255, 216, 255]
if list(header[:4]) == png_sig:
    print("格式: PNG")
elif list(header[:3]) == jpg_sig:
    print("格式: JPG")

reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
result = reader.readtext(str(img_path), detail=2, paragraph=False)

print(f"\n识别结果 ({len(result)} 条):")
print("=" * 100)
for bbox, text, conf in result:
    x1, y1 = bbox[0]
    x2, y2 = bbox[2]
    print(f"Y={y1:.0f}-{y2:.0f}  X={x1:.0f}-{x2:.0f}  |  {text}")
