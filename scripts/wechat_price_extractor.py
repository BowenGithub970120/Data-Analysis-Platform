"""
公众号报价数据提取脚本
====================
从公众号报价爬虫输出的Excel中读取鑫雪进出口、国际冷链的文章链接，
抓取文章HTML内容，下载图片并用OCR识别，提取结构化价格数据。

依赖：
- pytesseract + Tesseract-OCR (系统安装)
- 或 easyocr / ddddocr (Python库)

如无OCR引擎，图片将保存到 output/_images/ 目录供手动查看。
"""

import os
import random
import re
import time
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
import requests
from bs4 import BeautifulSoup

# ── 配置 ──────────────────────────────────────────────────
INPUT_EXCEL = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\公众号报价爬虫_20260617_225332.xlsx"
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_DIR = OUTPUT_DIR / "_images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

# User-Agent 池 (移动端UA可绕过反爬)
UA_POOL = [
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-S24) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36",
]

# ── OCR 引擎检测 ──────────────────────────────────────────
OCR_ENGINE = None
OCR_READER = None


def init_ocr():
    global OCR_ENGINE, OCR_READER
    # Try pytesseract
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        OCR_ENGINE = "tesseract"
        print("  OCR引擎: Tesseract")
        return True
    except Exception:
        pass

    # Try easyocr
    try:
        import easyocr

        OCR_READER = easyocr.Reader(["ch_sim", "en"], gpu=False)
        OCR_ENGINE = "easyocr"
        print("  OCR引擎: EasyOCR")
        return True
    except Exception:
        pass

    # Try ddddocr
    try:
        import ddddocr

        OCR_READER = ddddocr.DdddOcr(show_ad=False)
        OCR_ENGINE = "ddddocr"
        print("  OCR引擎: ddddocr")
        return True
    except Exception:
        pass

    print("  [WARN] 无OCR引擎，图片将保存到 output/_images/")
    return False


def ocr_image(img_path):
    """OCR识别图片，返回文本行列表"""
    if OCR_ENGINE == "tesseract":
        import pytesseract
        from PIL import Image

        try:
            text = pytesseract.image_to_string(Image.open(img_path), lang="chi_sim+eng")
            return [l.strip() for l in text.split("\n") if l.strip()]
        except Exception:
            return []
    elif OCR_ENGINE == "easyocr":
        try:
            results = OCR_READER.readtext(str(img_path), detail=0)
            return results
        except Exception:
            return []
    elif OCR_ENGINE == "ddddocr":
        try:
            with open(img_path, "rb") as f:
                img_bytes = f.read()
            text = OCR_READER.classification(img_bytes)
            return [l.strip() for l in text.split("\n") if l.strip()]
        except Exception:
            return []
    return []


# ── 价格数据解析 ──────────────────────────────────────────


def parse_price_table(text_lines, source_name, article_title, pub_date):
    """
    从OCR识别出的文本行中提取结构化价格数据。
    返回 list of dict
    """
    results = []
    full_text = "\n".join(text_lines)

    is_futures = "期货" in full_text or "远期" in full_text
    is_spot = "现货" in full_text or "现价" in full_text

    data_date = pub_date

    for line in text_lines:
        line = line.strip()
        if not line or len(line) < 3:
            continue

        # 跳过表头/分隔行
        if any(
            kw in line
            for kw in [
                "品名",
                "产地",
                "价格",
                "报价",
                "名称",
                "规格",
                "序号",
                "编号",
                "备注",
                "单位",
                "手机",
                "电话",
                "微信",
                "联系人",
            ]
        ):
            continue
        if re.match(r"^[-=—_·•●○]+$", line):
            continue

        fields = _parse_line(line)
        if fields:
            fields["数据源"] = source_name
            fields["数据日期"] = data_date
            if is_futures:
                fields["报价方式"] = "期货"
            elif is_spot:
                fields["报价方式"] = "现货"
            results.append(fields)

    return results


def _parse_line(line):
    """解析单行文本"""
    result = {}

    # 提取价格
    price_patterns = [
        r"([\d,]+\.?\d*)\s*(?:元|￥|¥|CNY|RMB)\s*[/／]\s*(?:吨|kg|公斤|千克|件|箱)",
        r"(\$|USD|美元|美金)\s*([\d,]+\.?\d*)\s*[/／]\s*(?:吨|kg|公斤|千克)",
        r"([\d,]+\.?\d*)\s*[/／]\s*(?:吨|kg|公斤|千克)",
        r"([\d,]+\.?\d*)\s*(?:元|￥|¥|CNY|RMB)",
        r"(\$|USD|美元|美金)\s*([\d,]+\.?\d*)",
    ]
    for pat in price_patterns:
        m = re.search(pat, line)
        if m:
            price = "".join(m.groups()) if len(m.groups()) > 1 else m.group(1)
            result["价格"] = price
            break

    # 提取产地
    origins = [
        "巴西",
        "阿根廷",
        "乌拉圭",
        "澳大利亚",
        "新西兰",
        "美国",
        "加拿大",
        "智利",
        "巴拉圭",
        "玻利维亚",
        "哥斯达黎加",
        "墨西哥",
        "印度",
        "俄罗斯",
        "白俄罗斯",
        "乌克兰",
        "西班牙",
        "荷兰",
        "法国",
        "德国",
        "意大利",
        "丹麦",
        "爱尔兰",
        "英国",
        "波兰",
        "塞尔维亚",
        "日本",
        "韩国",
        "泰国",
        "越南",
        "蒙古",
        "哈萨克斯坦",
        "南非",
        "纳米比亚",
    ]
    for o in origins:
        if o in line:
            result["产地"] = o
            break

    # 提取厂号
    factory_pattern = r"\b(\d{2,4}[A-Za-z]*)\b"
    factories = re.findall(factory_pattern, line)
    if factories:
        # 过滤掉日期和价格中的数字
        valid_factories = [f for f in factories if not (f.isdigit() and len(f) == 4 and 1900 < int(f) < 2100)]
        if valid_factories:
            result["厂号"] = valid_factories[0]

    # 提取部位名称
    cuts = [
        "牛腩",
        "牛腱",
        "牛霖",
        "牛前",
        "牛后",
        "牛柳",
        "西冷",
        "眼肉",
        "上脑",
        "板腱",
        "嫩肩",
        "大米龙",
        "小米龙",
        "臀肉",
        "针扒",
        "脍扒",
        "尾龙扒",
        "龟腱",
        "牛林",
        "保乐肩",
        "辣椒条",
        "胸肉",
        "腹肉",
        "肋条",
        "牛尾",
        "牛舌",
        "牛肚",
        "牛百叶",
        "牛心",
        "牛肝",
        "牛筋",
        "牛碎肉",
        "前后腱",
        "金钱腱",
        "牛腱子",
        "腱子",
        "腱子心",
        "牛前腱",
        "牛后腱",
        "去盖针扒",
        "去盖脍扒",
        "带盖针扒",
        "带盖脍扒",
        "前腱",
        "后腱",
        "前胸",
        "后胸",
        "前腿",
        "后腿",
        "肋排",
        "脊骨",
        "龙骨",
        "胫骨",
        "扇骨",
        "尾骨",
        "月牙骨",
        "猪蹄",
        "猪手",
        "猪脚",
        "猪耳",
        "猪头",
        "猪肚",
        "猪心",
        "猪肝",
        "猪腰",
        "五花",
        "五花肉",
        "前腿肉",
        "后腿肉",
        "梅花肉",
        "里脊",
        "大排",
        "小排",
        "鸡胸",
        "鸡腿",
        "鸡翅",
        "鸡爪",
        "鸡胗",
        "鸡心",
        "鸡肝",
        "鸡架",
        "全鸡",
        "鸡翅中",
        "鸡翅根",
        "鸡全腿",
        "琵琶腿",
        "去骨鸡腿",
        "羊排",
        "羊腿",
        "羊腩",
        "羊颈",
        "羊肩",
        "羊鞍",
        "羊脊",
        "七肋",
        "六肋",
        "八肋",
        "法排",
        "法式羊排",
        "带骨羊腿",
        "去骨羊腿",
        "碎肉",
        "牛肉碎",
        "猪肉碎",
        "鸡肉碎",
        "羊肉碎",
        "牛脂肪",
        "牛油",
        "猪油",
        "鸡油",
        "羊油",
        "带骨",
        "去骨",
        "切片",
        "切块",
        "切丁",
        "切丝",
        "切条",
        "整牛",
        "整猪",
        "整鸡",
        "整羊",
        "胴体",
        "二分体",
        "四分体",
        "六分体",
    ]
    for c in cuts:
        if c in line:
            result["部位名称"] = c
            break

    # 提取品名
    if "部位名称" not in result:
        products = [
            "带骨牛肉",
            "去骨牛肉",
            "冷冻牛肉",
            "冰鲜牛肉",
            "牛肉",
            "猪肉",
            "鸡肉",
            "羊肉",
            "带骨猪肉",
            "去骨猪肉",
            "冷冻猪肉",
            "冰鲜猪肉",
            "冷冻鸡",
            "冰鲜鸡",
            "鸡产品",
            "猪产品",
            "牛产品",
            "羊产品",
            "鸡爪",
            "鸡翅",
            "鸡腿",
            "鸡胸",
            "鸡胗",
            "猪蹄",
            "五花肉",
            "肋排",
            "猪头",
            "猪耳",
            "牛腩",
            "牛腱",
            "牛尾",
            "牛舌",
            "牛肚",
            "进口牛肉",
            "进口猪肉",
            "进口鸡肉",
            "进口羊肉",
        ]
        for p in products:
            if p in line:
                result["品名"] = p
                break

    # 如果没有任何字段被提取，保留原始文本
    if not result:
        result["原始文本"] = line
    elif "部位名称" not in result and "品名" not in result:
        remaining = line
        if "价格" in result and result["价格"] in remaining:
            remaining = remaining.replace(result["价格"], "")
        if "产地" in result and result["产地"] in remaining:
            remaining = remaining.replace(result["产地"], "")
        if "厂号" in result and result["厂号"] in remaining:
            remaining = remaining.replace(result["厂号"], "")
        remaining = remaining.strip()
        if remaining and len(remaining) > 1:
            result["品名"] = remaining

    return result


# ── 文章抓取 ──────────────────────────────────────────────


def get_session():
    """创建带随机移动端UA的session"""
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": random.choice(UA_POOL),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Cache-Control": "max-age=0",
            "Referer": "https://weixin.qq.com/",
        }
    )
    return s


def fetch_article_html(url, session):
    """抓取微信公众号文章HTML，带重试和反爬处理"""
    # 确保使用HTTPS
    url = url.replace("http://", "https://")

    max_retries = 2
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                time.sleep(random.uniform(2.0, 5.0))

            r = session.get(url, timeout=20, allow_redirects=True)
            if r.status_code != 200:
                continue

            soup = BeautifulSoup(r.text, "html.parser")
            js = soup.find(id="js_content")
            if js and len(js.get_text(strip=True)) > 10:
                return r.text

            if "环境异常" in r.text:
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(3.0, 8.0))
                continue

            if attempt < max_retries - 1:
                time.sleep(random.uniform(2.0, 5.0))
        except Exception:
            if attempt < max_retries - 1:
                time.sleep(random.uniform(2.0, 5.0))
            continue
    return None


def extract_text_content(html):
    """从HTML中提取文本内容"""
    soup = BeautifulSoup(html, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        return ""
    return js.get_text(separator="\n", strip=True)


def parse_text_prices(text, source_name, article_title, pub_date):
    """从文本中提取价格数据（适用于国际冷链等文本型文章）"""
    results = []
    lines = text.split("\n")
    orig_lines = [l.strip() for l in lines if l.strip()]

    # 预处理：合并被分割的文本
    # "全国猪肉平均价格" + "：" + "14.75元/公斤" -> "全国猪肉平均价格：14.75元/公斤"
    merged = []
    i = 0
    while i < len(orig_lines):
        line = orig_lines[i]
        # 如果当前行是单独的冒号/标点，和上一行合并
        if merged and line in ["：", ":", "，", ","]:
            merged[-1] = merged[-1] + line
            i += 1
            continue
        # 和下一行合并（如果下一行是价格）
        if i + 1 < len(orig_lines):
            next_line = orig_lines[i + 1]
            if re.match(r"^[\d,.]+(?:元|￥|¥|USD|美元|美金)", next_line) or re.match(r"^[：:][\d,.]+", next_line):
                merged.append(line + next_line)
                i += 2
                continue
        merged.append(line)
        i += 1

    # 重新合并为完整文本
    full_text = "\n".join(merged)

    is_futures = "期货" in full_text
    is_spot = "现货" in full_text or "批发" in full_text

    # 提取产品类型
    product_type = ""
    if "牛肉" in full_text:
        product_type = "牛肉"
    elif "猪肉" in full_text:
        product_type = "猪肉"
    elif "鸡肉" in full_text:
        product_type = "鸡肉"
    elif "羊肉" in full_text:
        product_type = "羊肉"

    # 提取整体日期
    date_match = re.search(r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)", full_text)
    article_date = date_match.group(1) if date_match else pub_date

    # 提取产地信息
    origins = [
        "巴西",
        "阿根廷",
        "乌拉圭",
        "澳大利亚",
        "新西兰",
        "美国",
        "加拿大",
        "智利",
        "巴拉圭",
        "西班牙",
        "荷兰",
        "法国",
        "德国",
        "意大利",
        "丹麦",
        "爱尔兰",
        "英国",
        "波兰",
        "俄罗斯",
        "白俄罗斯",
        "乌克兰",
        "印度",
        "日本",
        "韩国",
        "泰国",
        "越南",
        "蒙古",
        "哈萨克斯坦",
        "南非",
    ]
    found_origins = {}
    for o in origins:
        for line in merged:
            if o in line:
                found_origins[o] = line
                break

    # 提取价格行（合并后的行）
    for line in merged:
        # 匹配价格
        price_match = re.search(r"([\d,.]+)\s*(?:元|￥|¥|USD|美元|美金)\s*(?:[/／]\s*(?:吨|kg|公斤|千克|斤))?", line)
        if not price_match:
            continue

        price = price_match.group(1)

        record = {
            "数据源": source_name,
            "数据日期": article_date,
            "价格": price,
            "原始文本": line[:200],
        }

        if product_type:
            record["品名"] = product_type

        if is_futures:
            record["报价方式"] = "期货"
        elif is_spot:
            record["报价方式"] = "现货"

        # 提取产地
        for o in origins:
            if o in line:
                record["产地"] = o
                break

        # 提取部位
        cuts = [
            "牛腩",
            "牛腱",
            "牛霖",
            "牛前",
            "牛后",
            "牛柳",
            "西冷",
            "眼肉",
            "上脑",
            "板腱",
            "大米龙",
            "小米龙",
            "臀肉",
            "针扒",
            "脍扒",
            "尾龙扒",
            "龟腱",
            "牛林",
            "保乐肩",
            "胸肉",
            "腹肉",
            "肋条",
            "牛尾",
            "牛舌",
            "牛肚",
            "牛百叶",
            "牛心",
            "牛肝",
            "牛筋",
            "碎肉",
            "牛腱子",
            "腱子",
            "金钱腱",
            "五花",
            "五花肉",
            "前腿肉",
            "后腿肉",
            "梅花肉",
            "里脊",
            "大排",
            "小排",
            "肋排",
            "猪蹄",
            "猪手",
            "猪脚",
            "猪耳",
            "猪头",
            "猪肚",
            "猪心",
            "猪肝",
            "猪腰",
            "鸡胸",
            "鸡腿",
            "鸡翅",
            "鸡爪",
            "鸡胗",
            "鸡心",
            "鸡肝",
            "鸡架",
            "全鸡",
            "鸡翅中",
            "鸡翅根",
            "鸡全腿",
            "琵琶腿",
            "羊排",
            "羊腿",
            "羊腩",
            "羊颈",
            "羊肩",
            "法排",
            "法式羊排",
            "前腱",
            "后腱",
            "前后腱",
            "前胸",
            "后胸",
            "前腿",
            "后腿",
        ]
        for c in cuts:
            if c in line:
                record["部位名称"] = c
                break

        results.append(record)

    return results


def extract_images(html):
    """从HTML中提取数据图片URL列表"""
    soup = BeautifulSoup(html, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        return []
    imgs = js.find_all("img")
    urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src:
            urls.append(src)
    return urls


def download_image(url, save_path, session):
    """下载图片"""
    try:
        r = session.get(url, timeout=30, headers={"Referer": "https://weixin.qq.com/"})
        if r.status_code == 200:
            with open(save_path, "wb") as f:
                f.write(r.content)
            return True
    except Exception:
        pass
    return False


# ── 主流程 ─────────────────────────────────────────────────


def main():
    print("=" * 70)
    print("公众号报价数据提取")
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # 读取Excel
    print("\n[1/5] 读取文章列表...")
    wb = openpyxl.load_workbook(INPUT_EXCEL)
    ws = wb["命中文章"]
    rows = list(ws.iter_rows(values_only=True))

    targets = ["鑫雪进出口", "国际冷链"]
    articles = []
    for r in rows[1:]:
        if r[0] in targets:
            articles.append(
                {
                    "公众号": r[0],
                    "gh_id": r[1],
                    "发布日期": str(r[2] or ""),
                    "文章标题": r[3],
                    "摘要": r[4],
                    "文章链接": r[5],
                }
            )

    print(f"  共 {len(articles)} 篇文章")
    print(f"  鑫雪进出口: {sum(1 for a in articles if a['公众号'] == '鑫雪进出口')} 篇")
    print(f"  国际冷链: {sum(1 for a in articles if a['公众号'] == '国际冷链')} 篇")

    # 初始化OCR
    print("\n[2/5] 初始化OCR引擎...")
    has_ocr = init_ocr()

    # 处理文章
    print("\n[3/5] 开始处理文章...")
    all_data = []
    img_count = 0
    processed_count = 0
    failed_count = 0

    # 创建session池
    session = get_session()

    for i, art in enumerate(articles):
        url = art["文章链接"]
        name = art["公众号"]
        title = art["文章标题"]
        pub_date = art["发布日期"]

        if (i + 1) % 50 == 0:
            print(f"  进度: {i + 1}/{len(articles)} (成功:{processed_count}, 失败:{failed_count}, 图片:{img_count})")
            # 每50个请求换一个session
            session = get_session()

        html = fetch_article_html(url, session)
        if not html:
            failed_count += 1
            continue

        processed_count += 1

        # 1. 提取文本内容并解析价格
        text_content = extract_text_content(html)
        if text_content:
            text_prices = parse_text_prices(text_content, name, title, pub_date)
            if text_prices:
                all_data.extend(text_prices)

        # 2. 提取图片并OCR
        img_urls = extract_images(html)

        # 过滤掉GIF/二维码等非数据图片
        data_img_urls = []
        for u in img_urls:
            if "wx_fmt=gif" in u.lower():
                continue
            if "qr_code" in u.lower():
                continue
            data_img_urls.append(u)

        if has_ocr and data_img_urls:
            article_text_lines = []
            for j, img_url in enumerate(data_img_urls):
                img_filename = IMAGE_DIR / f"_temp_{i:04d}_{j:02d}.png"
                if download_image(img_url, img_filename, session):
                    img_count += 1
                    ocr_lines = ocr_image(img_filename)
                    if ocr_lines:
                        article_text_lines.extend(ocr_lines)
                        if i < 3 and j < 3:
                            print(f"    [{str(title)[:30]}] img{j}: {str(ocr_lines[:3])[:120]}")
                    try:
                        os.remove(img_filename)
                    except Exception:
                        pass

            if article_text_lines:
                parsed = parse_price_table(article_text_lines, name, title, pub_date)
                all_data.extend(parsed)

        # 随机延迟
        time.sleep(random.uniform(0.3, 0.8))

    print(
        f"\n  处理完成: {processed_count} 篇文章有数据, {failed_count} 篇失败, {img_count} 张图片, {len(all_data)} 条数据"
    )

    # 输出Excel
    print("\n[4/5] 保存结果...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = OUTPUT_DIR / f"公众号价格数据提取_{timestamp}.xlsx"

    columns = [
        "数据源",
        "品名",
        "部位名称",
        "产地",
        "厂号",
        "价格",
        "货物地点",
        "报价方式",
        "数据日期",
        "备注",
        "原始文本",
    ]
    if all_data:
        df = pd.DataFrame(all_data)
        for c in columns:
            if c not in df.columns:
                df[c] = ""
        df = df[columns]
    else:
        df = pd.DataFrame(columns=columns)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="价格数据", index=False)

        stats = []
        for name in targets:
            count = sum(1 for a in all_data if a.get("数据源") == name)
            stats.append({"公众号": name, "数据条数": count})
        if not has_ocr:
            stats.append({"公众号": "图片已保存", "数据条数": f"{img_count} 张"})
        pd.DataFrame(stats).to_excel(writer, sheet_name="统计", index=False)

    print(f"  已保存至: {output_path}")

    if not has_ocr and img_count > 0:
        print(f"  图片保存至: {IMAGE_DIR}")
        print(f"  共 {img_count} 张图片，请安装OCR引擎后重新运行")
        print("  推荐: pip install pytesseract && 安装Tesseract-OCR")

    print("\n[5/5] 完成!")
    if all_data:
        print(f"  总计: {len(all_data)} 条价格数据")
        for s in stats:
            if s["公众号"] in targets:
                print(f"  {s['公众号']}: {s['数据条数']} 条")


if __name__ == "__main__":
    main()
