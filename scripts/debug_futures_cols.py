"""
调试：打印期货图片每一行的详细信息
"""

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

# 测试期货图片
img_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_debug_images\article_1\img_04.png")

results = reader.readtext(str(img_path), detail=1)
items = []
for bbox, text, conf in results:
    if conf < 0.10 or not text.strip():
        continue
    cx = sum(p[0] for p in bbox) / 4
    cy = sum(p[1] for p in bbox) / 4
    items.append({"text": text.strip(), "cx": cx, "cy": cy, "conf": conf})

items.sort(key=lambda x: x["cy"])
rows = []
current_row = [items[0]]
for item in items[1:]:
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

print(f"文章1 期货图片 共 {len(rows)} 行\n")
for i, row in enumerate(rows[:20]):
    parts = []
    for it in row:
        parts.append(f"{it['text']}(x={it['cx']:.0f}, conf={it['conf']:.2f})")
    print(f"Row {i:2d} (y={row[0]['cy']:.0f}): {' | '.join(parts)}")

# 找表头关键词
col_keywords = {
    "分类": ["分类"],
    "厂号": ["厂号", "号/品牌", "品牌"],
    "品名": ["品名"],
    "报价": ["议价", "价格", "(元", "元/k", "元/8", "(兀"],
    "到港日期": ["到港日期", "到港"],
    "所在地": ["所在地", "港口"],
}

print("\n\n=== 列关键词检测 ===")
header_idx = None
for i, row in enumerate(rows[:10]):
    row_text = " ".join(it["text"] for it in row)
    if "品名" in row_text:
        header_idx = i
        print(f"主表头行: Row {i}")
        for it in row:
            text = it["text"]
            for col_name, kws in col_keywords.items():
                if any(kw in text for kw in kws):
                    print(f"  {col_name}: '{text}' @ x={it['cx']:.0f}")

# 扫描前后行补全列
if header_idx is not None:
    scan_range = range(max(0, header_idx - 2), min(len(rows), header_idx + 3))
    col_centers = {}
    for ri in scan_range:
        for it in rows[ri]:
            text = it["text"]
            for col_name, kws in col_keywords.items():
                if any(kw in text for kw in kws):
                    if col_name not in col_centers:
                        col_centers[col_name] = it["cx"]
                        print(f"  检测到 {col_name}: '{text}' @ Row {ri}, x={it['cx']:.0f}")

    print(f"\n最终列中心: {col_centers}")
    sorted_cols = sorted(col_centers.items(), key=lambda x: x[1])
    print(f"按X排序: {sorted_cols}")

    # 计算列边界
    print("\n列边界:")
    for i in range(len(sorted_cols)):
        if i == 0:
            left = 0
        else:
            left = (sorted_cols[i - 1][1] + sorted_cols[i][1]) / 2
        if i == len(sorted_cols) - 1:
            right = float("inf")
        else:
            right = (sorted_cols[i][1] + sorted_cols[i + 1][1]) / 2
        print(f"  {sorted_cols[i][0]}: x ∈ [{left:.0f}, {right if right != float('inf') else '∞'})")
