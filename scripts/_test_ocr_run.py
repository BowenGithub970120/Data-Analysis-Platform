"""OCR识别测试文章的图片"""

import sys
from pathlib import Path

# 添加OCR库路径
ocr_libs = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
if str(ocr_libs) not in sys.path:
    sys.path.insert(0, str(ocr_libs))

import easyocr

print("初始化 EasyOCR...")
reader = easyocr.Reader(
    ["ch_sim", "en"],
    gpu=False,
    model_storage_directory=str(Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs\easyocr_models")),
    user_network_directory=str(Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs\easyocr_models")),
)
print("EasyOCR 就绪")

test_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_test_ocr")

for article_dir in sorted(test_dir.iterdir()):
    if not article_dir.is_dir():
        continue
    print(f"\n{'=' * 60}")
    print(f"{article_dir.name}")

    for img_file in sorted(article_dir.glob("img_*")):
        print(f"\n--- {img_file.name} ---")
        results = reader.readtext(str(img_file), detail=1)

        # 按位置排序（上到下，左到右）
        results.sort(key=lambda x: (x[0][0][1], x[0][0][0]))

        for bbox, text, conf in results:
            if conf > 0.3 and text.strip():
                print(f"  [{conf:.2f}] {text}")
