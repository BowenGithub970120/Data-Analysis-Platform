"""
鑫雪进出口图片价格识别脚本 V2
==============================
按图片实际表格结构，用列坐标对齐重建表格。

图片表格结构：
  第1行：标题（如"2026年5月28日 进口牛产品现货报盘: 欢迎议价"）
  第2行：表头（分类 | 厂号/品牌 | 品名 | 报价(元/kg) | 所在地）
  第3行起：数据行

输出列：产品名称 | 类别 | 厂号 | 品名 | 报价 | 港口 | 日期
"""

import re
import sys
from datetime import datetime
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


def ocr_image_with_positions(img_path):
    """OCR识别图片，返回带坐标的结果"""
    reader = get_ocr_reader()
    results = reader.readtext(str(img_path), detail=1)
    parsed = []
    for bbox, text, conf in results:
        if conf < 0.15 or not text.strip():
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


# ── 表头识别与列定位 ──

HEADER_KEYWORDS = {
    "分类": ["分类"],
    "厂号": ["厂号", "号/品牌", "品牌"],
    "品名": ["品名"],
    "报价": ["议价", "价格", "(元", "元/k", "元/8", "元/6", "(兀"],
    "所在地": ["所在地", "港口"],
    "到港日期": ["到港日期", "到港"],
}


def find_header_row(rows):
    """找到表头行，返回表头列的X坐标映射（合并多行表头）"""
    main_idx = None
    for i, row in enumerate(rows):
        row_text = " ".join(item["text"] for item in row)
        # 主表头行必须包含"品名"和至少一个其他关键词
        if "品名" in row_text and any(kw in row_text for kw in ["分类", "厂号", "议价", "价格", "所在地"]):
            main_idx = i
            break

    if main_idx is None:
        return None, None

    # 从主表头行及前后各2行中收集所有列关键词的X坐标
    col_positions = {}
    scan_range = range(max(0, main_idx - 2), min(len(rows), main_idx + 3))

    for ri in scan_range:
        for item in rows[ri]:
            text = item["text"]
            for col_name, keywords in HEADER_KEYWORDS.items():
                if any(kw in text for kw in keywords):
                    if col_name not in col_positions:
                        col_positions[col_name] = item["cx"]

    return main_idx, col_positions


def find_title_info(rows):
    """从标题行提取产品类型、日期、现货/期货"""
    product_type = ""
    quote_type = "现货"
    pub_date = ""

    for row in rows[:5]:  # 只看前5行
        row_text = " ".join(item["text"] for item in row)

        # 产品类型
        if "牛产品" in row_text or "牛类" in row_text:
            product_type = "牛产品"
        elif "猪产品" in row_text or "猪类" in row_text:
            product_type = "猪产品"
        elif "鸡产品" in row_text or "鸡类" in row_text:
            product_type = "鸡产品"

        # 报价方式
        if "期货" in row_text:
            quote_type = "期货"

        # 日期
        date_match = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", row_text)
        if date_match:
            pub_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

    return product_type, quote_type, pub_date


def assign_to_columns(row_items, col_positions):
    """根据X坐标将行内文本分配到对应列"""
    if not col_positions:
        return {}

    # 按X坐标排序的列名
    sorted_cols = sorted(col_positions.items(), key=lambda x: x[1])
    col_names = [c[0] for c in sorted_cols]

    result = {name: "" for name in col_names}

    for item in row_items:
        text = item["text"].strip().rstrip("|").strip()
        if not text:
            continue

        # 找最近的列
        min_dist = float("inf")
        best_col = None
        for col_name, col_x in col_positions.items():
            dist = abs(item["cx"] - col_x)
            if dist < min_dist:
                min_dist = dist
                best_col = col_name

        if best_col and min_dist < 200:  # 最大距离阈值
            if result[best_col]:
                result[best_col] += " " + text
            else:
                result[best_col] = text

    return result


# ── 分类跟踪 ──

CATEGORY_KEYWORDS = ["排类", "脚手", "脚类", "头类", "肘类", "翅类", "腿类", "骨类", "其他", "牛类", "猪类", "鸡类"]

# 分类关键词到产品名称的映射
CATEGORY_TO_PRODUCT = {"牛类": "牛产品", "猪类": "猪产品", "鸡类": "鸡产品"}


def detect_category(row_data, prev_category=""):
    """检测分类行，返回当前分类"""
    # 如果"分类"列有内容，更新分类
    if row_data.get("分类"):
        cat = row_data["分类"].replace("^", "").replace("~", "").replace("_", "").strip()
        for kw in CATEGORY_KEYWORDS:
            if kw in cat:
                return kw
        # 可能是分类关键词直接出现在品名列
        for kw in CATEGORY_KEYWORDS:
            if kw in row_data.get("品名", ""):
                return kw
    # 品名中也可能包含分类
    if row_data.get("品名"):
        for kw in CATEGORY_KEYWORDS:
            if kw in row_data["品名"]:
                return kw
    return prev_category


# ── 数据行解析 ──


def is_data_row(row_data, quote_type):
    """判断是否为有效数据行"""
    # 必须有品名或厂号
    product = row_data.get("品名", "").strip()
    factory = row_data.get("厂号", "").strip()
    price_text = row_data.get("报价", "").strip()

    if not product and not factory:
        return False

    # 排除表头残留关键词
    header_words = {"分类", "厂号", "品名", "议价", "价格", "所在地", "到港日期", "品牌"}
    if product in header_words or factory in header_words:
        return False

    # 有价格时，验证价格合理性
    if price_text:
        cleaned = re.sub(r"[元/kg兀~\-—]", "", price_text)
        try:
            val = float(cleaned)
            if val < 0.5 or val > 9999:
                return False
        except Exception:
            pass  # 价格无法解析也保留（可能是"议价"等文字）

    # 现货"议价"也算有效数据行
    return True


def clean_field(text):
    """清理字段中的OCR噪声"""
    if not text:
        return ""
    text = text.replace("^", "").replace("~", "").replace("_", "")
    text = re.sub(r"^\|\s*", "", text)
    text = re.sub(r"\s*\|$", "", text)
    return text.strip()


def parse_data_row(row_data, product_type, category, pub_date, quote_type):
    """解析数据行，返回结构化记录"""
    factory = clean_field(row_data.get("厂号", ""))
    product = clean_field(row_data.get("品名", ""))
    price = clean_field(row_data.get("报价", ""))
    location = clean_field(row_data.get("所在地", ""))
    arrival = clean_field(row_data.get("到港日期", ""))

    # 清理价格
    price = re.sub(r"[元/kg兀]", "", price).strip()

    # 清理厂号（去掉非数字/斜杠字符）
    factory = re.sub(r"[^\d/]", "", factory)

    # 推断产品名称：如果product_type为空（期货），从分类关键词推断
    final_product = product_type
    if not final_product and category in CATEGORY_TO_PRODUCT:
        final_product = CATEGORY_TO_PRODUCT[category]
    # 期货行如果分类也为空，从品名推断
    if not final_product:
        if any(kw in product for kw in ["牛", "龟排", "针扒", "小米龙", "牛霖", "牛腩", "耳朵"]):
            final_product = "牛产品"
        elif any(kw in product for kw in ["猪", "肋排", "猪头"]):
            final_product = "猪产品"
        elif any(kw in product for kw in ["鸡", "翅", "爪", "脚"]):
            final_product = "鸡产品"

    # 港口/到港日期
    if quote_type == "期货":
        port = arrival  # 期货显示到港日期
    else:
        port = location  # 现货显示港口

    return {
        "产品名称": final_product,
        "类别": category,
        "厂号": factory,
        "品名": product,
        "报价": price,
        "港口": port,
        "日期": pub_date,
        "报价方式": quote_type,
    }


# ── 格式化Excel输出 ──


def save_formatted_excel(df, out_path):
    """按用户要求格式保存Excel：第一行产品名称，第二行表头，第三行起数据"""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = Workbook()
    ws = wb.active
    ws.title = "价格数据"

    # 样式定义
    title_font = Font(name="微软雅黑", size=14, bold=True, color="FFFFFF")
    title_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(name="微软雅黑", size=10, bold=True)
    header_fill = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
    data_font = Font(name="微软雅黑", size=10)
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"), top=Side(style="thin"), bottom=Side(style="thin")
    )
    center_align = Alignment(horizontal="center", vertical="center")
    left_align = Alignment(horizontal="left", vertical="center")

    # 输出列（不含产品名称，产品名称在合并行标题中）
    data_cols = ["类别", "厂号", "品名", "报价", "港口", "日期", "报价方式"]
    col_widths = {"类别": 8, "厂号": 12, "品名": 16, "报价": 10, "港口": 12, "日期": 12, "报价方式": 8}

    row_idx = 1

    # 按产品名称+报价方式分组
    for (product_name, quote_type), group in df.groupby(["产品名称", "报价方式"], sort=False):
        # 第一行：产品名称（合并单元格）
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=len(data_cols))
        cell = ws.cell(row=row_idx, column=1, value=f"{product_name}（{quote_type}）")
        cell.font = title_font
        cell.fill = title_fill
        cell.alignment = center_align
        for c in range(1, len(data_cols) + 1):
            ws.cell(row=row_idx, column=c).border = thin_border
            ws.cell(row=row_idx, column=c).fill = title_fill
        row_idx += 1

        # 第二行：表头
        for ci, col_name in enumerate(data_cols, 1):
            cell = ws.cell(row=row_idx, column=ci, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = thin_border
        row_idx += 1

        # 第三行起：数据
        for _, data_row in group.iterrows():
            for ci, col_name in enumerate(data_cols, 1):
                val = data_row.get(col_name, "")
                cell = ws.cell(row=row_idx, column=ci, value=val if val else "")
                cell.font = data_font
                cell.alignment = left_align if col_name == "品名" else center_align
                cell.border = thin_border
            row_idx += 1

        # 空行分隔
        row_idx += 1

    # 设置列宽
    for ci, col_name in enumerate(data_cols, 1):
        ws.column_dimensions[ws.cell(row=2, column=ci).column_letter].width = col_widths.get(col_name, 10)

    wb.save(str(out_path))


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
    ct_match = re.search(r"var\s+ct\s*=\s*'(\d+)'", r.text)
    article_date = datetime.fromtimestamp(int(ct_match.group(1))).strftime("%Y-%m-%d") if ct_match else ""

    print(f"  标题: {title}")
    print(f"  日期: {article_date}")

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
        ocr_items = ocr_image_with_positions(fpath)
        if not ocr_items:
            continue

        full_text = " ".join(it["text"] for it in ocr_items)

        # 跳过联系方式图片
        if "扫一扫" in full_text or "加我为朋友" in full_text:
            continue

        # 聚类成行
        rows = cluster_into_rows(ocr_items, y_tolerance=12)

        # 提取标题信息
        product_type, quote_type, img_date = find_title_info(rows)
        if not img_date:
            img_date = article_date
        if not product_type:
            # 尝试从全文判断
            if "牛" in full_text and "猪" not in full_text:
                product_type = "牛产品"
            elif "猪" in full_text and "牛" not in full_text:
                product_type = "猪产品"
            elif "鸡" in full_text:
                product_type = "鸡产品"
            # 期货图片可能同时有牛和猪，先设为空，后续按分类推断
            if not product_type and quote_type == "期货":
                product_type = ""  # 按行内分类关键词动态推断
        # 期货图片即使标题含"鸡"，也可能是混合期货，按分类推断更准确
        if quote_type == "期货" and ("牛类" in full_text or "猪类" in full_text):
            product_type = ""  # 混合期货，按行推断

        # 找表头行
        header_idx, col_positions = find_header_row(rows)

        if not col_positions:
            print(f"    img_{i + 1}: 未找到表头，跳过")
            continue

        # 表头区域结束行：主表头行后2行（多行表头如"议价"/"(元/kg)"等）
        header_end = header_idx + 2

        print(f"    img_{i + 1}: {product_type}({quote_type}), 列: {list(col_positions.keys())}")

        # 解析数据行
        current_category = ""
        img_records = []

        for j, row in enumerate(rows):
            if j <= header_end:
                continue  # 跳过标题和表头区域

            # 将行内文本分配到列
            row_data = assign_to_columns(row, col_positions)

            # 检测分类
            current_category = detect_category(row_data, current_category)

            # 判断是否为数据行
            if not is_data_row(row_data, quote_type):
                continue

            record = parse_data_row(row_data, product_type, current_category, img_date, quote_type)
            img_records.append(record)

        all_records.extend(img_records)
        print(f"      -> {len(img_records)} 条数据")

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
        df = df[["产品名称", "类别", "厂号", "品名", "报价", "港口", "日期", "报价方式"]]
        print(f"\n\n=== 总计: {len(df)} 条 ===")

        # 按产品名称分组统计
        for pt in df["产品名称"].unique():
            sub = df[df["产品名称"] == pt]
            print(f"\n--- {pt} ({len(sub)} 条) ---")
            print(sub.head(15).to_string(index=False))

        # 保存为格式化Excel：第一行产品名称，第二行表头，第三行起数据
        out_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试.xlsx")
        save_formatted_excel(df, out_path)
        print(f"\n已保存: {out_path}")
