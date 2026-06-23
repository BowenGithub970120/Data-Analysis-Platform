"""
鑫雪进出口图片价格识别脚本 V5 - 标准化格式
=============================================

输出列：
    报盘日期 | 产品大类 | 分类 | 厂号 / 品牌 | 品名 | 议价（元/kg） | 所在地

核心逻辑：
1. 每篇文章的4张图片：牛产品现货 / 猪产品现货 / 鸡产品现货 / 混合期货
2. 图片表头跨2-3行，需要合并识别各列X坐标
3. 数据行的品名/所在地经常跨行共享，需要前向填充
4. 只保留完整数据行（有厂号+品名+价格或所在地）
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
        parsed.append({"text": text.strip(), "cx": cx, "cy": cy, "w": w, "conf": conf})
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
    # OCR常见错误修正
    corrections = {
        "匕海": "上海",
        "夭津": "天津",
        "天律": "天津",
        "上诲": "上海",
        "佛止": "佛山",
        "江苏": "江苏",
        "兀/kg": "",
        "元/k8": "",
        "元/8": "",
        "元/68": "",
        "(兀": "",
        "(兀/kg": "",
        "鑫雪": "",
        "墨雪": "",
    }
    for wrong, right in corrections.items():
        if wrong in text:
            text = text.replace(wrong, right)
    # 清理特殊字符
    text = re.sub(r"[\^`~·•\\\|]", " ", text)
    text = re.sub(r"^[\s_]+", "", text)
    text = re.sub(r"[\s_]+$", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def detect_image_type(rows, full_text):
    """检测图片类型：产品类型 + 现货/期货 + 日期"""
    product_type = ""
    quote_type = "现货"
    pub_date = ""

    # 找日期
    date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", full_text)
    if date_match:
        pub_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

    # 从标题区域检测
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

    # 期货图片标题没有产品类型，留空（后续按分类标签推断）
    if quote_type == "期货":
        product_type = ""
    elif not product_type:
        if "牛产品" in full_text:
            product_type = "牛产品"
        elif "猪产品" in full_text:
            product_type = "猪产品"
        elif "鸡产品" in full_text:
            product_type = "鸡产品"

    return product_type, quote_type, pub_date


def find_column_positions(rows):
    """从表头区域识别各列的X坐标范围，返回(header_start, col_boundaries)"""
    # 找到包含"品名"的行作为主表头行
    header_start = None
    for i, row in enumerate(rows[:20]):
        row_text = " ".join(it["text"] for it in row)
        if "品名" in row_text:
            header_start = i
            break

    if header_start is None:
        return None, []

    # 从表头区域(±3行)收集所有列关键词及其X坐标
    scan_range = range(max(0, header_start - 3), min(len(rows), header_start + 4))

    col_keywords = {
        "分类": ["分类"],
        "厂号": ["厂号", "号/品牌", "品牌"],
        "品名": ["品名"],
        "议价": ["议价", "价格", "(元", "元/k", "元/8", "元/68", "(兀"],
        "所在地": ["所在地", "港口", "到港日期", "到港"],
    }

    col_centers = {}
    for ri in scan_range:
        for item in rows[ri]:
            text = clean_ocr_text(item["text"])
            if not text:
                continue
            for col_name, kws in col_keywords.items():
                if any(kw in text for kw in kws):
                    if col_name not in col_centers:
                        col_centers[col_name] = []
                    col_centers[col_name].append(item["cx"])

    # 取中位数作为列中心
    col_centers = {name: sorted(xs)[len(xs) // 2] for name, xs in col_centers.items()}

    # 按X排序
    sorted_cols = sorted(col_centers.items(), key=lambda x: x[1])
    col_xs = [c[1] for c in sorted_cols]

    # 计算列边界
    col_boundaries = []  # [(name, left, right)]
    for i in range(len(sorted_cols)):
        if i == 0:
            left = 0
        else:
            left = (col_xs[i - 1] + col_xs[i]) / 2
        if i == len(sorted_cols) - 1:
            right = 9999
        else:
            right = (col_xs[i] + col_xs[i + 1]) / 2
        col_boundaries.append((sorted_cols[i][0], left, right))

    return header_start, col_boundaries


def extract_from_column(row_items, left, right):
    """从指定X范围内提取文本并清理"""
    texts = []
    for item in row_items:
        if left <= item["cx"] < right:
            t = clean_ocr_text(item["text"])
            if t:
                texts.append(t)
    return " ".join(texts)


def parse_factory(text):
    """从文本中提取厂号（只保留数字和斜杠，最多带/）"""
    if not text:
        return ""
    # 提取所有数字段
    matches = re.findall(r"\d+", text)
    if matches:
        if len(matches) == 1:
            return matches[0]
        # 多个数字段可能是类似"1113/1373"的厂号
        cleaned = re.sub(r"[^\d/]", "", text)
        if cleaned:
            return cleaned
    return ""


def parse_price(text):
    """从文本中提取价格（数字，可能带小数点）"""
    if not text:
        return ""
    # 提取所有数字（带小数点）
    matches = re.findall(r"\d+\.?\d*", text)
    if matches:
        # 可能多个数字，取第一个看起来像价格的
        for m in matches:
            try:
                val = float(m)
                # 合理价格范围：5-100
                if 5.0 <= val <= 200.0:
                    return f"{val:.2f}"
            except Exception:
                pass
        return matches[0]
    return ""


def is_factory_only(text):
    """判断文本是否只是纯厂号（只有数字和分隔符）"""
    if not text:
        return False
    cleaned = re.sub(r"[\d/\s|]", "", text)
    return len(cleaned) == 0 and len(text) > 0


def parse_image_data(rows, header_start, col_boundaries, initial_product, quote_type):
    """解析图片的所有数据行，返回标准格式的记录列表

    核心逻辑：
    1. 按X范围提取每列内容
    2. 当前行的厂号+价格+所在地可以单独识别
    3. 品名在前几行可能是显式的，后续行如果只有厂号+价格，继承上一行品名
    4. "牛类"/"猪类"/"鸡类"分类标签用于期货图片的产品类型切换
    """
    # 列边界映射：{列名: (left, right)}
    col_ranges = {}
    for name, left, right in col_boundaries:
        col_ranges[name] = (left, right)

    print(f"    列边界: {[(n, int(l), int(r)) for n, l, r in col_boundaries]}")

    # 前向填充状态
    current_product = initial_product
    current_category = ""  # 牛类/猪类/鸡类（期货图片中切换）
    last_product_name = ""  # 品名前向填充
    last_location = ""  # 所在地前向填充

    records = []
    raw_rows = []  # 调试用

    for ri in range(header_start + 1, len(rows)):
        row = rows[ri]
        if not row:
            continue

        # 按列范围提取
        row_data = {}
        for col_name, (left, right) in col_ranges.items():
            row_data[col_name] = extract_from_column(row, left, right)

        # 提取各字段
        category_col = row_data.get("分类", "").strip()
        factory_col = row_data.get("厂号", "").strip()
        product_col = row_data.get("品名", "").strip()
        price_col = row_data.get("议价", "").strip()
        location_col = row_data.get("所在地", "").strip()

        # 跳过表头残留行
        all_text = f"{category_col} {factory_col} {product_col} {price_col} {location_col}".strip()
        if any(kw in all_text for kw in ["品名", "厂号", "号/品牌", "所在地", "议价", "价格"]):
            if not re.search(r"\d", all_text):  # 完全没有数字才跳过
                continue

        raw_rows.append(
            f'Row {ri}: cat="{category_col}", fac="{factory_col}", prod="{product_col}", price="{price_col}", loc="{location_col}"'
        )

        # 检测产品类型切换标签（期货图片中: 牛类/猪类/鸡类）
        if category_col in ["牛类", "猪类", "鸡类"] and not factory_col and not product_col:
            current_category = category_col
            if category_col == "牛类":
                current_product = "牛产品"
            elif category_col == "猪类":
                current_product = "猪产品"
            elif category_col == "鸡类":
                current_product = "鸡产品"
            continue

        # 检测子分类标签（现货图片中: 排类/脚手/脚类等）— 这些是分组标签，不是数据行
        sub_categories = [
            "排类",
            "脚手",
            "脚类",
            "头类",
            "肘类",
            "翅类",
            "腿类",
            "骨类",
            "其他",
            "爪类",
            "腿类",
            "鑫雪",
            "胸类",
            "件套",
            "牛类",
            "猪类",
            "鸡类",
        ]
        if category_col in sub_categories and not factory_col:
            # 纯分类标签行，后续数据行继承
            continue

        # 如果"分类"列中有厂号（OCR可能把厂号识别到了分类列）
        if not factory_col and is_factory_only(category_col):
            factory_col = category_col
            category_col = ""

        # 提取厂号
        factory = parse_factory(factory_col)
        if not factory and is_factory_only(factory_col):
            factory = factory_col.strip()

        # 提取价格
        price = parse_price(price_col)
        if not price:
            # 价格可能被识别到了其他列（品名列有时会含价格数字）
            price = parse_price(product_col)
        if not price:
            # 所在地列也可能含数字（其实是价格）
            price = parse_price(location_col)

        # 提取品名
        product_name = ""
        if product_col and not is_factory_only(product_col):
            # 品名列可能同时含品名和数字（如"牛霖62.30"）
            # 分离品名和数字
            prod_clean = re.sub(r"\d+\.?\d*", "", product_col).strip()
            prod_clean = re.sub(r"[\s]+", " ", prod_clean).strip()
            if prod_clean and prod_clean not in ["", "(", ")", "/"]:
                product_name = prod_clean
                # 如果品名列中提取到了价格，也使用
                if not price:
                    price = parse_price(product_col)

        # 提取所在地
        location = ""
        if location_col and not re.match(r"^\d+\.?\d*$", location_col):
            location = location_col
            # 清理可能混入的数字
            location = re.sub(r"\s*\d+\.?\d*\s*$", "", location).strip()
        if not location:
            # 检查品名列末尾是否有城市名
            if product_col:
                cities = [
                    "上海",
                    "天津",
                    "南京",
                    "盐田",
                    "番禺",
                    "宁波",
                    "深圳",
                    "广州",
                    "郑州",
                    "佛山",
                    "昆山",
                    "青岛",
                    "河北",
                    "连云港",
                    "北京",
                    "江苏",
                    "福建",
                ]
                for city in cities:
                    if city in product_col:
                        location = city
                        break
            # 还没找到，检查整行
            if not location:
                row_full_text = " ".join(clean_ocr_text(it["text"]) for it in row)
                cities = [
                    "上海",
                    "天津",
                    "南京",
                    "盐田",
                    "番禺",
                    "宁波",
                    "深圳",
                    "广州",
                    "郑州",
                    "佛山",
                    "昆山",
                    "青岛",
                    "河北",
                    "连云港",
                    "北京",
                    "江苏",
                    "福建",
                ]
                for city in cities:
                    if city in row_full_text:
                        location = city
                        break

        # 品名前向填充
        if product_name:
            last_product_name = product_name
        else:
            product_name = last_product_name

        # 所在地前向填充
        if location:
            last_location = location
        else:
            location = last_location

        # 确定最终产品类型
        final_product = current_product
        final_category = current_category
        if not final_category:
            # 从图片类型推断
            if final_product == "牛产品":
                final_category = "牛类"
            elif final_product == "猪产品":
                final_category = "猪类"
            elif final_product == "鸡产品":
                final_category = "鸡类"

        # 产品大类映射
        product_category_map = {
            "牛产品": "冷冻牛肉",
            "猪产品": "冷冻猪肉",
            "鸡产品": "冷冻鸡肉",
        }
        product_large = product_category_map.get(final_product, "")

        # 数据校验：必须有厂号和品名，价格或所在地至少有一个
        if factory and product_name and (price or location):
            # 校验价格合理性
            if price:
                try:
                    val = float(price)
                    if val < 5.0 or val > 200.0:
                        price = ""  # 价格不合理，清空
                except Exception:
                    price = ""

            if not final_product:
                continue  # 无法确定产品类型，跳过

            records.append(
                {
                    "报盘日期": "",
                    "产品大类": product_large,
                    "分类": final_category,
                    "厂号 / 品牌": factory,
                    "品名": product_name,
                    "议价（元/kg）": price,
                    "所在地": location,
                }
            )

    # 打印调试信息（只显示前20行原始解析）
    if len(raw_rows) <= 40:
        for r in raw_rows:
            print(f"      {r}")
    else:
        for r in raw_rows[:15]:
            print(f"      {r}")
        print(f"      ... (共{len(raw_rows)}行，中间省略)")
        for r in raw_rows[-10:]:
            print(f"      {r}")

    return records


# ── 主流程 ──

HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Referer": "https://weixin.qq.com/",
}


def process_article(url):
    """处理单篇文章的所有图片"""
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
            fpath = tmp_dir / f"img_{i + 1:02d}.{fmt}"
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
            print(f"    img_{i + 1}: 联系方式，跳过")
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

        # 显示图片类型
        type_label = f"{product_type or '混合'}({quote_type})"
        print(f"    img_{i + 1}: {type_label}, 日期: {img_date}")

        # 解析数据
        records = parse_image_data(rows, header_start, col_boundaries, product_type, quote_type)

        # 添加日期
        for rec in records:
            rec["报盘日期"] = img_date

        all_records.extend(records)
        print(f"      -> {len(records)} 条有效数据")

    # 清理临时文件
    tmp_dir = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_tmp_imgs")
    for f in tmp_dir.glob("*"):
        f.unlink()

    return all_records


# ── 测试运行 ──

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
        print(f"  本篇合计: {len(records)} 条")

    if all_data:
        df = pd.DataFrame(all_data)
        cols = ["报盘日期", "产品大类", "分类", "厂号 / 品牌", "品名", "议价（元/kg）", "所在地"]
        df = df[[c for c in cols if c in df.columns]]

        print(f"\n\n=== 总计: {len(df)} 条 ===")
        for pt in sorted(df["产品大类"].unique()):
            sub = df[df["产品大类"] == pt]
            print(f"  {pt}: {len(sub)} 条")

        # 显示每种产品的前10条样例
        for pt in sorted(df["产品大类"].unique()):
            sub = df[df["产品大类"] == pt].head(10)
            print(f"\n--- {pt} ---")
            print(sub.to_string(index=False))

        # 保存
        out_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试V5.xlsx")
        df.to_excel(out_path, index=False)
        print(f"\n已保存: {out_path}")
    else:
        print("未提取到有效数据")
