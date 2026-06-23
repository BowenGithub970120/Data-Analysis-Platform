"""
鑫雪进出口图片价格识别脚本 V6 - 基于内容解析
=============================================

核心改进：
1. 不依赖固定列边界划分
2. 基于文本内容类型来识别各字段：
   - 厂号：纯数字（含斜杠，如"3000/1110"）
   - 品名：中文字（不含数字、城市名）
   - 价格：带小数点的数字（如"62.30"）
   - 所在地：城市名（上海、天津、南京等）
3. 行内相邻的价格片段自动合并（如"59." + "50" → "59.50"）
4. 品名和所在地前向填充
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


# 城市名列表
CITIES = [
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
    "南沙",
]

# 分类标签（不是数据行）
CATEGORY_LABELS = [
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
    "胸类",
    "件套",
    "分类",
    "厂号",
    "号/品牌",
    "品名",
    "议价",
    "所在地",
    "价格",
    "到港日期",
    "到港",
    "其他",
    "脚杆",
]

# 产品类型关键词（出现在品名中）
# 注意：按长度排序，优先匹配更长的（如"牛前后"优先于"前后"）
BEEF_PRODUCTS = [
    "牛霖",
    "牛腩",
    "牛前",
    "牛前后",
    "前后腱",
    "前腱",
    "后腱",
    "龟排",
    "龟排腱",
    "小米龙",
    "大米龙",
    "去盖针扒",
    "带盖针扒",
    "针扒",
    "脖肉",
    "碎肉",
    "胸肉",
    "后四",
    "前后",
    "牛前后腱",
    "件套",
    "八件套",
    "九件套",
    "牛肋排",
    "肋排",
    "臀腰肉心",
    "冷肋条",
    "西冷肋条",
    "脂肪",
    "上脑",
    "眼肉心",
    "板腱",
    "保乐肩",
    "辣椒肉",
    "肩肉",
    "霖肉",
    "腱子",
    "三筋",
    "牛舌",
    "牛尾",
    "A耳朵",
    "B耳朵",
    "耳朵",
    "C腱",
    "牛腱",
    "冷牛舌",
    "牛颈肉",
    "牛膝圆",
    "牛臀肉",
    "黄瓜条",
    "辣椒条",
    "嫩肩肉",
    "小黄瓜条",
    "大黄瓜条",
    "米龙",
    "针趴",
    "霖",
    "牛小排",
]

PORK_PRODUCTS = [
    "肋排",
    "肋排带小排",
    "小排",
    "大排",
    "猪脚",
    "猪手",
    "猪头",
    "前肘",
    "后肘",
    "猪心",
    "猪腰",
    "背骨",
    "五花肉",
    "五花",
    "梅花肉",
    "腱子",
    "猪颈肉",
    "精肉",
    "里脊",
    "耳片",
    "猪耳",
    "猪尾",
    "猪蹄",
    "筒骨",
    "脊骨",
    "龙骨",
    "前排",
    "后排",
    "肋条",
    "五花腩",
    "猪扒",
    "猪排",
    "去骨五花",
    "带皮五花",
    "带皮五花腩",
    "去皮五花腩",
    "腿肉",
    "后腿",
    "前腿",
    "腿",
]

CHICKEN_PRODUCTS = [
    "鸡脚",
    "A鸡脚",
    "B鸡脚",
    "A脚",
    "B脚",
    "C脚",
    "鸡爪",
    "熟爪",
    "翅中",
    "翅中A",
    "单冻翅中",
    "全翅",
    "统级全翅",
    "鸡尖",
    "翅尖",
    "排翅",
    "中节",
    "中翅",
    "全腿",
    "腿肉",
    "鸡腿",
    "鸡胸",
    "鸡全腿",
    "脚杆",
    "鸡架",
    "鸡骨架",
    "鸡脖",
    "鸡肝",
    "鸡心",
    "鸡胗",
    "凤爪",
    "掌中宝",
    "翅根",
    "翅尖",
    "上腿",
    "下腿",
    "鸡排",
]

ALL_PRODUCT_NAMES = BEEF_PRODUCTS + PORK_PRODUCTS + CHICKEN_PRODUCTS


def ocr_image(img_path):
    """OCR识别图片"""
    reader = get_ocr_reader()
    results = reader.readtext(str(img_path), detail=1)
    parsed = []
    for bbox, text, conf in results:
        if conf < 0.08 or not text.strip():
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


def clean_text(text):
    """清理OCR文本"""
    if not text:
        return ""
    # 常见错误修正
    corrections = {
        "匕海": "上海",
        "夭津": "天津",
        "天律": "天津",
        "上诲": "上海",
        "佛止": "佛山",
        "O0": "00",
        "o0": "00",
        "。": "",
        "·": "",
        "°": "",
        "/厂": "",
        "海/厂": "",
        "酉冷": "西冷",
        "酉冷肋条": "西冷肋条",
        "GUL": "",
        "gul": "",
    }
    for wrong, right in corrections.items():
        if wrong in text:
            text = text.replace(wrong, right)
    text = re.sub(r"[\^`~·•\|\\]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_factory_number(text):
    """判断是否是厂号（纯数字，可能含斜杠或XX/YY格式）"""
    if not text:
        return False
    t = text.strip()
    # 纯数字：2-5位（厂号通常2-5位）
    if re.match(r"^\d{2,5}$", t):
        return True
    # 数字/数字 格式（如3000/1110）
    if re.match(r"^\d+[/]\d+$", t):
        return True
    return False


def is_price_like(text):
    """判断是否像价格（带小数点的数字，或数字片段）"""
    if not text:
        return False
    t = text.strip()
    if re.match(r"^\d+\.\d+$", t):
        return True
    if re.match(r"^\d{1,3}$", t):
        return True
    if re.match(r"^\d+\.$", t):
        return True
    if re.match(r"^\.\d+$", t):
        return True
    return False


def is_city_name(text):
    """判断是否是城市名"""
    if not text:
        return False
    t = text.strip()
    return any(city in t for city in CITIES)


def extract_city(text):
    """从文本中提取城市名（支持"上海/南京"格式）"""
    if not text:
        return ""
    # 检查"上海/南京"这种多城市格式
    multi_match = re.findall(r"[\u4e00-\u9fa5]+(?:/[\u4e00-\u9fa5]+)+", text)
    if multi_match:
        # 验证包含有效城市
        parts = multi_match[0].split("/")
        valid_parts = [p for p in parts if any(c in p for c in CITIES)]
        if valid_parts:
            return "/".join(valid_parts)
    # 单城市
    for city in CITIES:
        if city in text:
            return city
    return ""


def detect_image_type(rows, full_text):
    """检测图片类型"""
    product_type = ""
    quote_type = "现货"
    pub_date = ""

    date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", full_text)
    if date_match:
        pub_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

    for row in rows[:10]:
        row_text = " ".join(it["text"] for it in row)
        if "牛产品" in row_text:
            product_type = "牛产品"
        elif "猪产品" in row_text:
            product_type = "猪产品"
        elif "鸡产品" in row_text:
            product_type = "鸡产品"
        if "期货" in row_text:
            quote_type = "期货"

    # 期货图片标题没有产品类型（混合）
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


def find_header_row(rows):
    """找到表头行的行号（包含"品名"的行）"""
    for i, row in enumerate(rows[:20]):
        row_text = " ".join(it["text"] for it in row)
        if "品名" in row_text:
            return i
    return 0


def split_mixed_text(text):
    """拆分混合文本（如 '1672 | 鸡脚' → ['1672', '鸡脚']）"""
    if not text:
        return []

    # 去除无用分隔符
    t = re.sub(r"[|│|┃]\s*", " ", text)
    t = re.sub(r"[`~!@#$%^&*()_+\-=\[\]\{\}\\\'\";:,.<>?]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()

    # 尝试拆分："数字 中文" 格式
    # 匹配：数字 品名 如 "1672 鸡脚"
    if re.match(r"^(\d+)\s+([\u4e00-\u9fa5A-Za-z].*)$", t):
        m = re.match(r"^(\d+)\s+(.+)$", t)
        parts = [m.group(1), m.group(2).strip()]
        return [p for p in parts if p]

    # 尝试拆分："数字 数字 中文" 如 "32 70 猪手"
    if re.match(r"^(\d+)\s+(\d+)\s+([\u4e00-\u9fa5].*)$", t):
        m = re.match(r"^(\d+)\s+(\d+)\s+(.+)$", t)
        return [m.group(1), m.group(2), m.group(3).strip()]

    # 尝试拆分："中文 数字" 如 "猪手 17.10"
    if re.match(r"^([\u4e00-\u9fa5][\u4e00-\u9fa5A-Za-z]*)\s+(\d.*)$", t):
        m = re.match(r"^([\u4e00-\u9fa5][\u4e00-\u9fa5A-Za-z]*)\s+(.+)$", t)
        return [m.group(1).strip(), m.group(2).strip()]

    # 原样返回
    return [text]


def clean_text_advanced(text):
    """高级文本清洗：去除OCR噪声字符"""
    if not text:
        return ""

    t = text.strip()

    # 去除单个无用字符
    t = re.sub(r"^[│|┃|&|r|R|s|S|~|`|j|J|T|t|>]\s+", "", t)
    t = re.sub(r"\s+[│|┃|&|r|R|s|S|~|`|j|J|T|t]$", "", t)

    # 去除"鑫雪"、"墨雪"等水印
    t = re.sub(r"\s*(鑫雪|墨雪|霈票|鑫雾|鑫)\s*", " ", t)

    # 合并空格
    t = re.sub(r"\s+", " ", t).strip()

    return t


def parse_row_content(row_items):
    """解析一行的所有文本项，返回按X排序的 (text, cx) 列表"""
    items = []
    for item in row_items:
        t = clean_text(item["text"])
        t = clean_text_advanced(t)
        if t and not re.match(r"^[│|&|~|`|j|T|.|>|\-]\s*$", t):
            items.append((t, item["cx"]))

    # 拆分混合文本项（如 "1672 | 鸡脚" → 两个项）
    expanded_items = []
    for text, cx in items:
        parts = split_mixed_text(text)
        if len(parts) == 1 and parts[0] == text:
            # 没有被拆分
            expanded_items.append((text, cx))
        else:
            # 被拆分成多项，给每个部分分配递增的X坐标
            step = 1
            for pi, part in enumerate(parts):
                expanded_items.append((part, cx + pi * step))

    return expanded_items


def merge_price_parts(items):
    """合并相邻的价格片段（如 "59." + "50" → "59.50"）

    参数: items = [(text, cx), ...] 已按X排序
    """
    if len(items) < 2:
        return items

    result = []
    i = 0
    while i < len(items):
        text, cx = items[i]

        # 检查: "数字." + "数字" 如 "59." + "50" → "59.50"
        if re.match(r"^\d+\.$", text) and i + 1 < len(items):
            next_text, next_cx = items[i + 1]
            if re.match(r"^\d{1,3}$", next_text):
                merged = text + next_text
                if re.match(r"^\d+\.\d+$", merged):
                    result.append((merged, (cx + next_cx) / 2))
                    i += 2
                    continue

        # 检查: "数字" + ".数字" 如 "32" + ".70" → "32.70"
        if re.match(r"^\d+$", text) and i + 1 < len(items):
            next_text, next_cx = items[i + 1]
            if re.match(r"^\.\d+$", next_text):
                merged = text + next_text
                if re.match(r"^\d+\.\d+$", merged):
                    result.append((merged, (cx + next_cx) / 2))
                    i += 2
                    continue

        result.append((text, cx))
        i += 1

    return result


def extract_fields(row_items, image_product_type, current_product_name, current_location):
    """从一行文本中提取各字段（严格版）

    参数:
        row_items: [(text, cx), ...] 已按X排序且合并了价格片段
        image_product_type: 图片的产品类型（用于限定品名搜索范围）
        current_product_name: 当前品名（前向填充用）
        current_location: 当前所在地（前向填充用）

    返回:
        (factory, product_name, price, location, is_category_label, updated_product_name, updated_location)
    """
    factory = ""
    product_name = ""
    price = ""
    location = ""

    # 先扫描整行文本
    full_line = " ".join(t for t, _ in row_items)

    # 检查是否是纯分类标签行（如"牛类"、"猪类"、"排类"等）
    pure_labels = ["牛类", "猪类", "鸡类"] + CATEGORY_LABELS
    is_pure_label_row = False
    for label in pure_labels:
        if label in full_line and len(full_line.replace(label, "").strip()) < 5:
            has_other_data = any(
                is_factory_number(t) or is_price_like(t) or is_city_name(t) for t, _ in row_items if t.strip() != label
            )
            if not has_other_data:
                is_pure_label_row = True
                break
    if is_pure_label_row:
        return ("", "", "", "", True, current_product_name, current_location)

    # 根据图片类型限定搜索范围
    if "牛" in (image_product_type or ""):
        search_products = BEEF_PRODUCTS
    elif "猪" in (image_product_type or ""):
        search_products = PORK_PRODUCTS
    elif "鸡" in (image_product_type or ""):
        search_products = CHICKEN_PRODUCTS
    else:
        search_products = ALL_PRODUCT_NAMES

    # 先从整行文本中匹配品名关键词（这是最可靠的品名识别方式）
    # 按长度从长到短排序，优先匹配更完整的品名
    matched_product = ""
    sorted_products = sorted(search_products, key=len, reverse=True)
    for pname in sorted_products:
        if pname in full_line:
            matched_product = pname
            break

    # 也尝试从各独立text中匹配
    if not matched_product:
        for text, cx in row_items:
            for pname in sorted_products:
                if pname in text:
                    matched_product = pname
                    break
            if matched_product:
                break

    product_name = matched_product

    # 提取其他字段
    for text, cx in row_items:
        # 1. 厂号（纯数字2-5位，或"数字/数字"）
        if is_factory_number(text) and not factory:
            # 厂号验证：必须2-5位，不能是"00"、"000"等
            digits = re.findall(r"\d+", text)
            if digits and len(digits[0]) >= 2 and not all(d == "0" for d in digits[0]):
                factory = text
                continue

        # 1b. 处理"439 碎肉"这种厂号+品名混在一起的情况
        if not factory and re.match(r"^\d+\s+[\u4e00-\u9fa5]", text):
            m = re.match(r"^(\d+)", text)
            if m:
                digits = m.group(1)
                if len(digits) >= 2 and not all(d == "0" for d in digits):
                    factory = digits
            continue

        # 2. 价格（优先匹配带小数点的格式）
        if not price:
            if re.match(r"^\d+\.\d+$", text):
                try:
                    val = float(text)
                    if 5.0 <= val <= 300.0:
                        price = f"{val:.2f}"
                        continue
                except Exception:
                    pass
            elif re.match(r"^\d{1,3}$", text) and factory and text != factory:
                # 只有在已找到厂号后才把纯数字当价格（避免把厂号当价格）
                try:
                    val = float(text)
                    if 5.0 <= val <= 100.0:
                        price = f"{val:.0f}"
                        continue
                except Exception:
                    pass

        # 3. 所在地（城市名）
        city = extract_city(text)
        if city and not location:
            location = city
            continue

    # 品名为空时使用前向填充
    if not product_name and current_product_name:
        product_name = current_product_name

    # 所在地为空时使用前向填充
    if not location and current_location:
        location = current_location

    # 品名规范化：根据产品类型添加前缀
    if product_name and image_product_type and "牛" in image_product_type:
        if product_name in ["前后", "前腱", "后腱", "颈肉", "霖", "小排"]:
            product_name = "牛" + product_name
        elif product_name == "胸":
            product_name = "胸肉"

    # 处理"碎肉XXVL"格式
    if product_name == "碎肉" and "VL" in full_line.upper():
        vl_match = re.search(r"(\d+)\s*(?:VL|vl)", full_line)
        if vl_match:
            product_name = f"碎肉{vl_match.group(1)}VL"

    # 去除厂号中的斜杠
    if factory:
        factory = re.sub(r"[^\d/]", "", factory).strip()

    return (factory, product_name, price, location, False, product_name, location)


def process_article(url):
    """处理单篇文章的所有图片"""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
    )

    r = session.get(url, timeout=20)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    title_tag = soup.find("meta", property="og:title")
    title = title_tag.get("content", "") if title_tag else ""
    print(f"  标题: {title}")

    # 从文章标题提取日期（作为图片日期的回退）
    article_date = ""
    date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", title)
    if date_match:
        article_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
    else:
        # 尝试匹配 "6月1日" 格式（2026年默认）
        date_match2 = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", title)
        if date_match2:
            article_date = f"2026-{date_match2.group(1).zfill(2)}-{date_match2.group(2).zfill(2)}"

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
            img_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Referer": url,
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            }
            ir = session.get(img_url, headers=img_headers, timeout=30)
            if ir.status_code != 200 or len(ir.content) < 1000:
                print(f"    img_{i + 1}: 下载失败 status={ir.status_code} size={len(ir.content)}")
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

        full_text = " ".join(clean_text(it["text"]) for it in ocr_items)

        # 跳过联系方式
        if "扫一扫" in full_text or "加我为朋友" in full_text:
            print(f"    img_{i + 1}: 联系方式，跳过")
            continue

        # 聚类成行
        rows = cluster_into_rows(ocr_items, y_tolerance=12)

        # 检测图片类型
        product_type, quote_type, pub_date = detect_image_type(rows, full_text)

        # 找到表头位置
        header_idx = find_header_row(rows)

        type_label = f"{product_type or '混合'}({quote_type})"
        print(f"    img_{i + 1}: {type_label}, 日期: {pub_date}")

        # 解析数据行
        current_product_name = ""  # 品名前向填充
        current_location = ""  # 所在地前向填充
        current_product_type = product_type  # 当前产品类型（期货中切换）
        img_records = []
        debug_count = 0

        for ri in range(header_idx + 1, len(rows)):
            row = rows[ri]
            if not row:
                continue

            # 解析行内容
            row_items = parse_row_content(row)
            if not row_items:
                continue

            # 合并价格片段
            row_items = merge_price_parts(row_items)

            # 提取字段
            factory, prod_name, price, location, is_cat_label, new_name, new_loc = extract_fields(
                row_items, current_product_type, current_product_name, current_location
            )

            # 更新前向填充状态
            if new_name:
                current_product_name = new_name
            if new_loc:
                current_location = new_loc

            if is_cat_label:
                # 期货中的"牛类"/"猪类"/"鸡类"标签行 → 更新产品类型
                full_line = " ".join(t for t, _ in row_items)
                if "牛类" in full_line:
                    current_product_type = "牛产品"
                elif "猪类" in full_line:
                    current_product_type = "猪产品"
                elif "鸡类" in full_line:
                    current_product_type = "鸡产品"
                continue

            # 如果没有明确产品类型，从品名推断
            pt = current_product_type if current_product_type else product_type
            if not pt:
                # 从品名推断
                if any(p in prod_name for p in BEEF_PRODUCTS) or "牛" in prod_name:
                    pt = "牛产品"
                elif any(p in prod_name for p in PORK_PRODUCTS) or "猪" in prod_name:
                    pt = "猪产品"
                elif any(p in prod_name for p in CHICKEN_PRODUCTS) or "鸡" in prod_name:
                    pt = "鸡产品"

            if not pt:
                continue  # 无法确定产品类型

            # 数据校验：必须有厂号和品名，价格或所在地至少一个
            if factory and prod_name and (price or location):
                # 产品大类映射
                if pt == "牛产品":
                    product_large = "冷冻牛肉"
                    category = "牛类"
                elif pt == "猪产品":
                    product_large = "冷冻猪肉"
                    category = "猪类"
                else:
                    product_large = "冷冻鸡肉"
                    category = "鸡类"

                # 日期：优先使用图片日期，回退到文章日期
                record_date = pub_date if pub_date else article_date

                # 价格格式化：纯数字补两位小数
                if price and re.match(r"^\d+$", price):
                    price = f"{int(price)}.00"
                elif price and re.match(r"^\d+\.\d$", price):
                    price = price + "0"

                img_records.append(
                    {
                        "报盘日期": record_date,
                        "产品大类": product_large,
                        "分类": category,
                        "厂号 / 品牌": factory,
                        "品名": prod_name,
                        "议价（元/kg）": price,
                        "所在地": location,
                    }
                )
                debug_count += 1

        print(f"      -> {len(img_records)} 条有效数据")
        all_records.extend(img_records)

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

        for pt in sorted(df["产品大类"].unique()):
            sub = df[df["产品大类"] == pt].head(10)
            print(f"\n--- {pt} ---")
            print(sub.to_string(index=False))

        out_path = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\鑫雪进出口图片价格识别_测试V6.xlsx")
        df.to_excel(out_path, index=False)
        print(f"\n已保存: {out_path}")
    else:
        print("未提取到有效数据")
