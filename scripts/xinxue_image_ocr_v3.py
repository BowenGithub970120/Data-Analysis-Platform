"""
鑫雪进出口图片价格识别脚本 V3
================================
按真实图片结构：
- 每张图片标题中有产品类型：牛产品/猪产品/鸡产品
- 现货报盘表格：分类 | 厂号/品牌 | 品名 | 议价(元/kg) | 所在地
- 期货报盘表格：分类 | 厂号/品牌 | 品名 | 价格(元/kg) | 到港日期
- 分类标签是独立行，后续数据行继承分类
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
    """OCR识别图片，返回带坐标的结果"""
    reader = get_ocr_reader()
    results = reader.readtext(str(img_path), detail=1)
    parsed = []
    for bbox, text, conf in results:
        if conf < 0.10 or not text.strip():
            continue
        cx = sum(p[0] for p in bbox) / 4
        cy = sum(p[1] for p in bbox) / 4
        w = max(p[0] for p in bbox) - min(p[0] for p in bbox)
        h = max(p[1] for p in bbox) - min(p[1] for p in bbox)
        parsed.append({"text": text.strip(), "cx": cx, "cy": cy, "w": w, "h": h, "conf": conf})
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
    # 常见OCR错误修正
    corrections = {
        "匕海": "上海",
        "夭津": "天津",
        "天律": "天津",
        "上诲": "上海",
        "佛止": "佛山",
        "昆山": "昆山",
        "番禺": "番禺",
        "河北": "河北",
        "南京": "南京",
        "深圳": "深圳",
        "盐田": "盐田",
        "广州": "广州",
        "宁波": "宁波",
        "郑州": "郑州",
        "河南": "河南",
        "兀/kg": "元/kg",
        "元/k8": "元/kg",
        "元/8": "元/kg",
        "元/68": "元/kg",
        "6月48": "6月4日",
        "6月13日": "6月13日",
    }
    for wrong, right in corrections.items():
        if wrong in text:
            text = text.replace(wrong, right)
    # 清理特殊字符
    text = re.sub(r"[\^`~|·•]", "", text)
    text = re.sub(r"^[\|\s]+", "", text)
    text = re.sub(r"[\|\s]+$", "", text)
    return text.strip()


def detect_image_type(rows):
    """从图片标题行检测产品类型和报价方式"""
    for row in rows[:5]:
        row_text = " ".join(clean_ocr_text(it["text"]) for it in row)

        # 产品类型
        product_type = ""
        if "牛产品" in row_text or "牛类" in row_text:
            product_type = "牛产品"
        elif "猪产品" in row_text or "猪类" in row_text:
            product_type = "猪产品"
        elif "鸡产品" in row_text or "鸡类" in row_text:
            product_type = "鸡产品"

        # 报价方式
        quote_type = "现货"
        if "期货" in row_text:
            quote_type = "期货"

        # 日期
        date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", row_text)
        pub_date = ""
        if date_match:
            pub_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

        if product_type or quote_type != "现货" or pub_date:
            return product_type, quote_type, pub_date

    return "", "现货", ""


def find_column_positions(rows):
    """从表头行找出各列的X坐标范围"""
    header_start = None

    # 找到包含"品名"的行作为主表头行
    for i, row in enumerate(rows):
        row_text = " ".join(it["text"] for it in row)
        if "品名" in row_text:
            header_start = i
            break

    if header_start is None:
        return None, []

    # 扫描主表头行及其前后各2行，收集所有列关键词的X坐标
    scan_range = range(max(0, header_start - 2), min(len(rows), header_start + 3))

    col_keywords = {
        "分类": ["分类"],
        "厂号": ["厂号", "号/品牌", "品牌"],
        "品名": ["品名"],
        "报价": ["议价", "价格", "(元", "元/k", "元/8", "元/68", "(兀", "(兀/kg"],
        "所在地": ["所在地", "港口", "到港", "到港日期"],
    }

    col_centers = {}

    for ri in scan_range:
        for item in rows[ri]:
            text = clean_ocr_text(item["text"])
            for col_name, keywords in col_keywords.items():
                if any(kw in text for kw in keywords):
                    if col_name not in col_centers:
                        col_centers[col_name] = item["cx"]

    if not col_centers:
        return None, []

    # 按X坐标排序，确定列边界
    sorted_cols = sorted(col_centers.items(), key=lambda x: x[1])

    # 计算列边界（相邻列中心点的中点）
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
    """解析图片的所有数据行

    Args:
        rows: OCR聚类后的行列表
        header_start: 表头起始行索引
        col_boundaries: 列边界列表 [(列名, left, right), ...]
        product_type_hint: 从标题推断的产品类型
        quote_type_hint: 从标题推断的报价方式
    """
    records = []
    current_category = ""
    current_product = product_type_hint

    # 列边界字典 {列名: (left, right)
    col_ranges = {name: (left, right) for name, left, right in col_boundaries}

    # 从表头行之后开始处理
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
        location_text = row_data.get("所在地", "").strip()

        # 清理价格文本可能包含"元/kg"等
        price_clean = re.sub(r"[元/kg兀~\-]", "", price_text).strip()

        # 检查这行是否是分类标签行
        if category_text and not factory_text and not product_text and not price_text:
            # 只有分类标签，更新当前分类
            current_category = category_text
            # 期货图片中分类标签可能是"牛类"/"猪类"/"鸡类"
            if "牛类" in category_text:
                current_product = "牛产品"
            elif "猪类" in category_text:
                current_product = "猪产品"
            elif "鸡类" in category_text:
                current_product = "鸡产品"
            continue

        # 更新分类（如果分类列有内容且不是表头残留）
        if category_text and category_text not in ["分类", "号/品牌", "品名", "议价", "价格", "所在地", "到港日期"]:
            current_category = category_text
            # 期货图片中分类标签可能是"牛类"/"猪类"/"鸡类"
            if "牛类" in category_text:
                current_product = "牛产品"
                current_category = ""
            elif "猪类" in category_text:
                current_product = "猪产品"
                current_category = ""
            elif "鸡类" in category_text:
                current_product = "鸡产品"
                current_category = ""

        # 判断是否是数据行：必须至少有厂号或品名
        has_data = (factory_text and factory_text not in ["厂号", "号/品牌", "品牌"]) or (
            product_text and product_text not in ["品名"]
        )

        if not has_data:
            # 检查是否是价格/所在地（可能OCR识别把价格/所在地单独一行）
            if (price_clean and re.match(r"^\d+(\.\d+)?$", price_clean)) or (
                location_text and location_text not in ["所在地", "港口", "到港", "到港日期"]
            ):
                # 单独的价格或所在地也当作数据行的延续
                pass
            else:
                continue

        # 过滤掉明显的表头残留
        if any(kw in (factory_text + product_text) for kw in ["厂号", "号/品牌", "品名", "品牌", "分类"]):
            continue

        # 厂号清理：只保留数字和斜杠
        factory_clean = re.sub(r"[^\d/]", "", factory_text)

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

    tmp_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    all_records = []
    article_date = ""

    for i, img_url in enumerate(img_urls):
        try:
            ir = session.get(img_url, timeout=30)
            if ir.status_code != 200 or len(ir.content) < 1000:
                continue
            fmt = "png" if "wx_fmt=png" in img_url else "jpg"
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
        product_type, quote_type, img_date = detect_image_type(rows)
        if not img_date:
            # 从全文找日期
            date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", full_text)
            if date_match:
                img_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
        if not product_type:
            # 从全文判断产品类型
            if "牛产品" in full_text:
                product_type = "牛产品"
            elif "猪产品" in full_text:
                product_type = "猪产品"
            elif "鸡产品" in full_text:
                product_type = "鸡产品"

        if not article_date and img_date:
            article_date = img_date

        # 找列位置
        header_start, col_boundaries = find_column_positions(rows)
        if not col_boundaries:
            print(f"    img_{i + 1}: 未找到表头，跳过")
            continue

        col_names = [name for name, _, _ in col_boundaries]
        print(f"    img_{i + 1}: {product_type}({quote_type}), 日期: {img_date}, 列: {col_names}")

        # 解析数据
        records = parse_image(rows, header_start, col_boundaries, product_type, quote_type)

        # 添加日期
        for rec in records:
            rec["日期"] = img_date if img_date else article_date

        all_records.extend(records)
        print(f"      -> {len(records)} 条数据")

    # 清理临时文件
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
        # 整理列顺序
        cols = ["产品名称", "类别", "厂号", "品名", "报价", "港口/到港日期", "日期", "报价方式"]
        df = df[[c for c in cols if c in df.columns]]

        print(f"\n\n=== 总计: {len(df)} 条 ===")
        print(f"  牛产品: {len(df[df['产品名称'] == '牛产品'])} 条")
        print(f"  猪产品: {len(df[df['产品名称'] == '猪产品'])} 条")
        print(f"  鸡产品: {len(df[df['产品名称'] == '鸡产品'])} 条")

        # 按产品名称分组显示前10条
        for pt in df["产品名称"].unique():
            sub = df[df["产品名称"] == pt].head(10)
            print(f"\n--- {pt} ({len(sub)} 条) ---")
            print(sub.to_string(index=False))

        # 保存
        out_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试.xlsx")
        df.to_excel(out_path, index=False)
        print(f"\n已保存: {out_path}")
