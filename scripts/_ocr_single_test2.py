import sys
from pathlib import Path

OCR_LIB_DIR = Path(r"C:/Users/Scarcity/Desktop/Data-analysis/scripts/ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))
EASYOCR_MODEL_DIR = OCR_LIB_DIR / "easyocr_models"


import cv2
import easyocr

# 用 Path 来处理路径
img_path = Path(
    r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\xinxue_images\2026\2026-06-18_001_6月18日鑫雪进口畜禽肉类产品报价表_img_01.png"
)

print(f"文件存在: {img_path.exists()}")
print(f"文件大小: {img_path.stat().st_size} bytes")

# 用 cv2 直接测试
with open(img_path, "rb") as f:
    img_bytes = f.read()
img = cv2.imdecode(img_bytes, cv2.IMREAD_COLOR)
print(f"cv2 解码: {img is not None}")

if img is None:
    # 可能扩展名不对，用文件头检测
    with open(img_path, "rb") as f:
        header = f.read(10)
    print(f"文件头: {header[:10]}")
    # PNG: 89 50 4E 47, JPG: FF D8 FF
    is_png = header[:4] == b"\x89PNG"
    is_jpg = header[:3] == b"\xff\xd8\xff"
    print(f"是PNG: {is_png}")
    print(f"是JPG: {is_jpg}")

reader = easyocr.Reader(["ch_sim", "en"], gpu=False, model_storage_directory=str(EASYOCR_MODEL_DIR))
result = reader.readtext(str(img_path), detail=2, paragraph=False)

print(f"\n识别结果 ({len(result)} 条):")
print("=" * 100)
for bbox, text, conf in result:
    x1, y1 = bbox[0]
    x2, y2 = bbox[2]
    print(f"Y={y1:.0f}-{y2:.0f} | {text}")
