"""
鑫雪进出口图片价格识别脚本 V4
================================
核心改进：
1. 从所有行（不仅表头）收集列关键词的X坐标，解决OCR文本块合并问题
2. 分类标签独立处理，正确更新分类和产品名称
3. 改进OCR噪声清理
4. 期货图片按"牛类"/"猪类"/"鸡类"分类标签推断产品名称
"""

import re
import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

# OCR 库路径
OCR_LIB_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
if str(OCR_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(OCR_LIB_DIR))
EASYOCR_MODEL_DIR = OCR_LIB_DIR / "easyocr_models"

_ocr_reader = None


def get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr

        _ocr_reader = easyocr.Reader(
            ["ch_sim", "en"],
            gpu=False,
            model_storage_directory=str(EASYOCR_MODEL_DIR),
            user_network_directory=str(EASYOCR_MODEL_DIR),
        )
    return _ocr_reader


def ocr_image(img_path):
    """OCR识别图片"""
    reader = get_ocr_reader()
    results = reader.readtext(str(img_path), detail=1)
    parsed = []
    for bbox, text, conf in results:
        if conf < 0.10 or not text.strip():
            continue
        cx = sum(p[0] for p in bbox) / 4
        cy = sum(p[1] for p in bbox) / 4
        parsed.append({"text": text.strip(), "cx": cx, "cy": cy, "conf": conf})
    return parsed


def cluster_into_rows(ocr_items, y_tolerance=15):
    """按Y坐标聚类成行"""
    if not ocr_items:
        return []
    sorted_items = sorted(ocr_items, key=lambda x: x["cy"])
    rows = []
    current_row = [sorted_items[0]]
    for item in sorted_items[1:]:
        avg_y = sum(it["cy"] for it in current_row) / len(current_row)
        if abs(item["cy"] - avg_y) < y_tolerance:
            current_row.append(item)
        else:
            current_row.sort(key=lambda x: x["cx"])
            rows.append(current_row)
            current_row = [item]
    if current_row:
        current_row.sort(key=lambda x: x["cx"])
        rows.append(current_row)
    return rows


def clean_ocr_text(text):
    """清理OCR识别噪声"""
    if not text:
        return ""
    corrections = {
        "匕海": "上海",
        "夭津": "天津",
        "天律": "天津",
        "上诲": "上海",
        "佛止": "佛山",
        "佛山": "佛山",
        "兀/kg": "",
        "元/k8": "",
        "元/8": "",
        "元/68": "",
        "(兀": "",
        "(兀/kg": "",
        "6月48": "6月4日",
        "鑫雪": "",
        "墨雪": "",
        "。": "",
        "°": "",
    }
    for wrong, right in corrections.items():
        if wrong in text:
            text = text.replace(wrong, right)
    # 清理特殊字符
    text = re.sub(r"[\^`~·•\|\\]", "", text)
    text = re.sub(r"^[\|\s_]+", "", text)
    text = re.sub(r"[\|\s_]+$", "", text)
    return text.strip()


def detect_image_type(rows, full_text):
    """从图片标题检测产品类型、报价方式、日期"""
    product_type = ""
    quote_type = "现货"
    pub_date = ""

    # 找日期
    date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", full_text)
    if date_match:
        pub_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

    # 从标题区域（前10行）检测产品类型和报价方式
    for row in rows[:10]:
        row_text = " ".join(clean_ocr_text(it["text"]) for it in row)
        if "牛产品" in row_text:
            product_type = "牛产品"
        elif "猪产品" in row_text:
            product_type = "猪产品"
        elif "鸡产品" in row_text:
            product_type = "鸡产品"
        if "期货" in row_text:
            quote_type = "期货"

    # 期货图片标题是"进口产品期货报盘"，从全文找产品类型
    # 注意：期货图片可能混合牛/猪/鸡，所以不预先设置product_type，留空让分类标签推断
    if quote_type == "期货":
        product_type = ""  # 混合期货，按分类标签推断
    else:
        # 现货图片，从全文找产品类型
        if "牛产品" in full_text and not product_type:
            product_type = "牛产品"
        elif "猪产品" in full_text and not product_type:
            product_type = "猪产品"
        elif "鸡产品" in full_text and not product_type:
            product_type = "鸡产品"

    return product_type, quote_type, pub_date


# 列关键词定义
COLUMN_KEYWORDS = {
    "分类": ["分类"],
    "厂号": ["厂号", "号/品牌", "品牌"],
    "品名": ["品名"],
    "报价": ["议价", "价格", "(元", "元/k", "元/8", "元/68", "(兀", "(兀/kg"],
    "所在地": ["所在地", "港口"],
    "到港日期": ["到港日期", "到港"],
}

# 分类关键词
CATEGORY_KEYWORDS = [
    "排类",
    "脚手",
    "脚类",
    "头类",
    "肘类",
    "翅类",
    "腿类",
    "骨类",
    "其他",
    "牛类",
    "猪类",
    "鸡类",
    "爪类",
    "鑫雪",
]


def find_column_positions(rows):
    """从所有行中收集列关键词的X坐标，确定各列位置"""
    # 首先找到主表头行（包含"品名"）
    header_start = None
    for i, row in enumerate(rows):
        row_text = " ".join(it["text"] for it in row)
        if "品名" in row_text:
            header_start = i
            break

    if header_start is None:
        return None, []

    # 从表头区域（±3行）和分类标签行中收集所有列关键词的X坐标
    col_x_values = {}  # {列名: [x1, x2, ...]}

    # 1. 扫描表头区域
    header_scan = range(max(0, header_start - 3), min(len(rows), header_start + 4))
    for ri in header_scan:
        for item in rows[ri]:
            text = clean_ocr_text(item["text"])
            if not text:
                continue
            for col_name, kws in COLUMN_KEYWORDS.items():
                if any(kw in text for kw in kws):
                    if col_name not in col_x_values:
                        col_x_values[col_name] = []
                    col_x_values[col_name].append(item["cx"])

    # 2. 扫描数据区域找分类关键词的X位置（用于确定"分类"列的位置）
    for ri in range(header_start + 1, min(header_start + 30, len(rows))):
        for item in rows[ri]:
            text = clean_ocr_text(item["text"])
            if text in CATEGORY_KEYWORDS:
                if "分类" not in col_x_values:
                    col_x_values["分类"] = []
                col_x_values["分类"].append(item["cx"])

    # 用中位数作为列中心
    col_centers = {}
    for col_name, x_values in col_x_values.items():
        if x_values:
            x_values_sorted = sorted(x_values)
            col_centers[col_name] = x_values_sorted[len(x_values_sorted) // 2]

    # 检查是否有"到港日期"（期货）或"所在地"（现货）
    if "到港日期" in col_centers and "所在地" not in col_centers:
        # 期货图片：最后一列是到港日期
        pass
    elif "所在地" in col_centers and "到港日期" not in col_centers:
        # 现货图片：最后一列是所在地
        pass
    elif "到港日期" in col_centers and "所在地" in col_centers:
        # 两个都有，选择X较大的那个
        if col_centers["到港日期"] > col_centers["所在地"]:
            del col_centers["所在地"]
        else:
            del col_centers["到港日期"]

    # 如果"分类"和"厂号"中心太近（<50像素），分开它们
    if "分类" in col_centers and "厂号" in col_centers:
        if abs(col_centers["分类"] - col_centers["厂号"]) < 50:
            # 分类应该更靠左，从分类关键词推断分类列位置
            if "分类" in col_x_values and col_x_values["分类"]:
                cat_xs = sorted(col_x_values["分类"])
                # 分类列中心取较小值（分类标签通常在左边）
                col_centers["分类"] = cat_xs[0]

    # 按X排序，确保列顺序正确
    sorted_cols = sorted(col_centers.items(), key=lambda x: x[1])

    # 计算列边界（相邻列中心的中点）
    col_boundaries = []
    for i in range(len(sorted_cols)):
        if i == 0:
            left = 0
        else:
            left = (sorted_cols[i - 1][1] + sorted_cols[i][1]) / 2
        if i == len(sorted_cols) - 1:
            right = float("inf")
        else:
            right = (sorted_cols[i][1] + sorted_cols[i + 1][1]) / 2
        col_boundaries.append((sorted_cols[i][0], left, right))

    return header_start, col_boundaries


def parse_image(rows, header_start, col_boundaries, product_type_hint, quote_type_hint):
    """解析图片的所有数据行"""
    records = []
    current_category = ""
    current_product = product_type_hint

    # 列边界字典 {列名: (left, right)}
    col_ranges = {name: (left, right) for name, left, right in col_boundaries}

    # 确定最后一列是"所在地"还是"到港日期"
    last_col_name = col_boundaries[-1][0] if col_boundaries else "所在地"

    for ri in range(header_start + 1, len(rows)):
        row = rows[ri]
        if not row:
            continue

        # 将行内文本按X范围分配到列
        row_data = {}
        for item in row:
            text = clean_ocr_text(item["text"])
            if not text:
                continue
            cx = item["cx"]

            # 分配到最合适的列
            for col_name, (left, right) in col_ranges.items():
                if left <= cx < right:
                    if col_name in row_data:
                        row_data[col_name] = row_data[col_name] + " " + text
                    else:
                        row_data[col_name] = text
                    break

        # 提取各列内容
        category_text = row_data.get("分类", "").strip()
        factory_text = row_data.get("厂号", "").strip()
        product_text = row_data.get("品名", "").strip()
        price_text = row_data.get("报价", "").strip()
        location_text = row_data.get(last_col_name, "").strip()

        # 检查这行是否是纯分类标签行
        if category_text and not factory_text and not product_text and not price_text:
            # 只有分类标签
            if category_text in ["牛类", "猪类", "鸡类"]:
                # 期货图片的产品分类标签
                if category_text == "牛类":
                    current_product = "牛产品"
                elif category_text == "猪类":
                    current_product = "猪产品"
                elif category_text == "鸡类":
                    current_product = "鸡产品"
                current_category = ""
            else:
                current_category = category_text
            continue

        # 更新分类（如果分类列有内容且不是表头残留）
        if category_text and category_text not in [
            "分类",
            "厂号",
            "号/品牌",
            "品名",
            "议价",
            "价格",
            "所在地",
            "到港日期",
        ]:
            if category_text in ["牛类", "猪类", "鸡类"]:
                if category_text == "牛类":
                    current_product = "牛产品"
                elif category_text == "猪类":
                    current_product = "猪产品"
                elif category_text == "鸡类":
                    current_product = "鸡产品"
                current_category = ""
            else:
                current_category = category_text

        # 判断是否是有效数据行：必须至少有厂号或品名
        has_factory = bool(factory_text) and factory_text not in ["厂号", "号/品牌", "品牌"]
        has_product = bool(product_text) and product_text not in ["品名"]

        if not has_factory and not has_product:
            # 也可能是只有价格/所在地的行（OCR识别把行拆了），或只有分类
            continue

        # 过滤掉明显的表头残留
        if any(kw in (factory_text + " " + product_text) for kw in ["分类", "厂号", "号/品牌", "品名"]):
            continue

        # 厂号清理
        factory_clean = re.sub(r"[^\d/]", "", factory_text)

        # 清理价格文本
        price_clean = re.sub(r"[元/kg兀~\-]", "", price_text).strip()

        # 如果产品名称为空，从品名推断（期货图片混合产品时有用）
        if not current_product and product_text:
            beef_keywords = ["牛", "霖", "腩", "龟排", "针扒", "米龙", "牛类", "耳朵", "肋排", "碎肉"]
            pork_keywords = ["猪", "头", "肘", "脚", "心", "腰", "五花", "里脊"]
            chicken_keywords = ["鸡", "爪", "翅", "腿", "脚"]
            if any(kw in product_text for kw in beef_keywords):
                inferred_product = "牛产品"
                # 如果是猪/鸡产品的关键词，覆盖
                if any(kw in product_text for kw in pork_keywords):
                    inferred_product = "猪产品"
                if any(kw in product_text for kw in chicken_keywords):
                    inferred_product = "鸡产品"
                current_product = inferred_product

        records.append(
            {
                "产品名称": current_product,
                "类别": current_category,
                "厂号": factory_clean,
                "品名": product_text,
                "报价": price_clean if price_clean else price_text,
                "港口/到港日期": location_text,
                "报价方式": quote_type_hint,
            }
        )

    return records


# ── 主流程 ──

HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Referer": "https://weixin.qq.com/",
}


def process_article(url):
    """处理单篇文章"""
    session = requests.Session()
    session.headers.update(HEADERS_HTTP)

    r = session.get(url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    title_tag = soup.find("meta", property="og:title")
    title = title_tag.get("content", "") if title_tag else ""
    print(f"  标题: {title}")

    js = soup.find(id="js_content")
    if not js:
        return []

    imgs = js.find_all("img")
    img_urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
            img_urls.append(src)

    print(f"  图片: {len(img_urls)} 张")

    all_records = []

    for i, img_url in enumerate(img_urls):
        try:
            ir = session.get(img_url, timeout=30)
            if ir.status_code != 200 or len(ir.content) < 1000:
                continue
            fmt = "png" if "wx_fmt=png" in img_url else "jpg"
            tmp_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
            tmp_dir.mkdir(parents=True, exist_ok=True)
            fpath = tmp_dir / f"img_{i + 1}.{fmt}"
            with open(fpath, "wb") as f:
                f.write(ir.content)
        except Exception:
            continue

        # OCR
        ocr_items = ocr_image(fpath)
        if not ocr_items:
            continue

        full_text = " ".join(clean_ocr_text(it["text"]) for it in ocr_items)

        # 跳过联系方式图片
        if "扫一扫" in full_text or "加我为朋友" in full_text:
            continue

        # 聚类成行
        rows = cluster_into_rows(ocr_items, y_tolerance=12)

        # 检测图片类型
        product_type, quote_type, img_date = detect_image_type(rows, full_text)

        # 找列位置
        header_start, col_boundaries = find_column_positions(rows)
        if not col_boundaries:
            print(f"    img_{i + 1}: 未找到表头，跳过")
            continue

        col_names = [name for name, _, _ in col_boundaries]
        print(f"    img_{i + 1}: {product_type or '混合'}({quote_type}), 日期: {img_date}, 列: {col_names}")

        # 解析数据
        records = parse_image(rows, header_start, col_boundaries, product_type, quote_type)

        # 添加日期
        for rec in records:
            rec["日期"] = img_date

        all_records.extend(records)
        print(f"      -> {len(records)} 条数据")

    # 清理临时文件
    tmp_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
    for f in tmp_dir.glob("*"):
        f.unlink()

    return all_records


# ── 测试 ──

if __name__ == "__main__":
    TEST_URLS = [
        "https://mp.weixin.qq.com/s/YA3Huv44Oo7otLZF2OGXLQ",
        "https://mp.weixin.qq.com/s/-D4BYGHR7wZyrEIBOJxBeQ",
    ]

    print("初始化 EasyOCR...")
    get_ocr_reader()
    print("EasyOCR 就绪\n")

    all_data = []
    for url in TEST_URLS:
        print(f"\n{'=' * 60}")
        print(f"处理: {url}")
        records = process_article(url)
        all_data.extend(records)
        print(f"  本篇: {len(records)} 条")

    if all_data:
        df = pd.DataFrame(all_data)
        cols = ["产品名称", "类别", "厂号", "品名", "报价", "港口/到港日期", "日期", "报价方式"]
        df = df[[c for c in cols if c in df.columns]]

        print(f"\n\n=== 总计: {len(df)} 条 ===")
        for pt in sorted(df["产品名称"].unique()):
            sub = df[df["产品名称"] == pt]
            print(f"  {pt}: {len(sub)} 条")

        # 分组显示各产品前10条
        for pt in sorted(df["产品名称"].unique()):
            sub = df[df["产品名称"] == pt].head(10)
            print(f"\n--- {pt} ({len(sub)} 条) ---")
            print(sub.to_string(index=False))

        # 保存
        out_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试.xlsx")
        df.to_excel(out_path, index=False)
        print(f"\n已保存: {out_path}")
