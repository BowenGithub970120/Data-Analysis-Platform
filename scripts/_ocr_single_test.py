import sys
from pathlib import Path

OCR_LIB_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))
EASYOCR_MODEL_DIR = OCR_LIB_DIR / "easyocr_models"

import easyocr

reader = easyocr.Reader(["ch_sim", "en"], gpu=False, model_storage_directory=str(EASYOCR_MODEL_DIR))

img_path = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\xinxue_images\2026\2026-06-18_001_6月18日鑫雪进口畜禽肉类产品报价表_img_01.png"
print(f"OCR识别: {img_path}")
print("=" * 100)

result = reader.readtext(img_path, detail=2, paragraph=False)

for bbox, text, conf in result:
    x1, y1 = bbox[0]
    x2, y2 = bbox[2]
    print(f"Y={y1:.0f}-{y2:.0f}  X={x1:.0f}-{x2:.0f}  | {text}")

print("=" * 100)
print(f"共识别 {len(result)} 个文本片段")
