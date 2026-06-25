"""
公众号报价数据提取脚本 V2
========================
从公众号报价爬虫输出的Excel中读取鑫雪进出口、国际冷链的文章链接，
- 鑫雪进出口：下载图片用EasyOCR识别，解析表格数据
- 国际冷链：解析文本中的价格、汇率等信息
输出结构化Excel。

依赖：EasyOCR (已安装到 ./ocr_libs/)
"""

import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
import requests
from bs4 import BeautifulSoup

# ── 添加OCR库路径 ──────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
OCR_LIB_DIR = SCRIPT_DIR / "ocr_libs"
sys.path.insert(0, str(OCR_LIB_DIR))

# ── 配置 ──────────────────────────────────────────────────
INPUT_EXCEL = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\公众号报价爬虫_20260617_225332.xlsx"
OUTPUT_DIR = SCRIPT_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_DIR = OUTPUT_DIR / "_images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_FILE = OUTPUT_DIR / "_extract_checkpoint.json"
EASYOCR_MODEL_DIR = OCR_LIB_DIR / "easyocr_models"
EASYOCR_MODEL_DIR.mkdir(parents=True, exist_ok=True)

# User-Agent 池
UA_POOL = [
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-S24) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
]

# 本次运行的目标公众号
# TARGETS = ['鑫雪进出口', '国际冷链', '中仓国际', '上海一骥',
#            '食心食意刘舸ge', '冻师傅-查理', '蔡金素牧和牛羊肉',
#            '乔东强-牧伦食心食意18538070277', '天津宝润德', '牛小号']
# TARGETS = ['国际冷链', '冻师傅-查理', '牛小号', '天津宝润德', '上海一骥']
TARGETS = ["鑫雪进出口"]

# 图片型公众号（需要OCR识别图片中的表格）
IMAGE_SOURCES = {"鑫雪进出口", "中仓国际", "上海一骥", "天津宝润德"}

# 文本型公众号（需要文本解析）
TEXT_SOURCES = {"国际冷链", "食心食意刘舸ge", "蔡金素牧和牛羊肉", "乔东强-牧伦食心食意18538070277"}

# 专用文本解析器（格式特殊，需单独处理）
SPECIAL_TEXT_SOURCES = {"冻师傅-查理", "牛小号"}

# 无实质价格数据的公众号（跳过）
SKIP_SOURCES = set()

# ── 部位名称映射 ──────────────────────────────────────────
CUT_NAMES = [
    # 牛肉部位
    "牛霖",
    "牛腩",
    "牛腱",
    "牛前",
    "牛后",
    "牛前后",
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
    "肩峰",
    "碎肉",
    "件套",
    "八件套",
    "牛腩筋",
    "牛前部位肉",
    "牛窝骨",
    "牛羽骨",
    "牛棒骨",
    "牛腿骨",
    "牛连肝肉",
    "牛隔膜",
    "牛全胸",
    "牛肠",
    "牛蹄",
    "牛仔骨",
    "牛肋排",
    # 猪肉部位
    "肋排",
    "脊骨",
    "龙骨",
    "胫骨",
    "扇骨",
    "尾骨",
    "月牙骨",
    "背骨",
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
    "前肘",
    "后肘",
    "前腿",
    "后腿",
    "前腱",
    "后腱",
    # 鸡肉部位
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
    "凤爪",
    "鸡脚",
    "鸡尖",
    # 羊肉部位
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
    "羊宝",
    "羊肚",
    "羊拐筋",
    "羊尾油",
    "羊碎肉",
    "羊脊骨",
    "羊胸骨",
    "羊羽骨",
    "羊胯骨",
    "羊肩胛骨",
    "羊肱骨",
    "羊棒骨",
    "羔羊排",
    "羔羊腿",
    "羔羊胯骨",
    # 骨类/杂类
    "腿骨",
    "脖骨",
    "胸骨",
    "胯骨",
    "肩胛骨",
    "脊骨",
    "肋眼骨",
    "槽骨",
    "腰椎骨",
    "棒骨",
    "月牙骨",
    "髋骨",
    "软骨",
    "关节骨",
    "喉头骨",
    "尾骨",
    "牛脖骨",
    "牛胸骨",
    "牛脊骨",
    "牛胯骨",
    "牛肩胛骨",
    "牛肋眼骨",
    "牛槽骨",
    "牛髋骨",
    "羊腿骨",
    "羊脖骨",
    "羊棒骨",
    "羔羊腿骨",
    "羔羊羽骨",
    "羔羊胸骨",
    # 脂肪/油脂类
    "牛脂肪",
    "羊脂肪",
    "胸口油",
    "板油",
    "碎膘",
    "背膘",
    "脐橙板",
    # 内脏类
    "金钱肚",
    "带金肚",
    "不带金肚",
    "片肚",
    "熟肚",
    "生肚",
    "猪整肚",
    "大肠头",
    # 其他
    "牛碎肉",
    "羊碎肉",
    "羔羊碎肉",
    "碎肉",
    "羊肉卷",
    "牛肉卷",
    "板筋",
    "拐筋",
    "护心肉",
    "牛鼻",
    "猪鼻",
    "猪半鼻",
    "牛面具",
    "猪面具",
    "光板耳片",
    "耳片",
    "耳根",
    "耳朵",
    "口条",
    "喉头",
    "羔羊半排",
    "大羊标排",
    "羔羊精排",
    "PS仔骨",
    "犊牛光排",
    "方切肩",
    "大羊胴体",
    "羊前肩",
    "羊后腿",
    "羊前腱",
    "羊腩",
    "羊里脊",
    "腰肌排",
    "带骨腱子",
    "后腱",
    "前腱",
    "带骨前腱",
    "带骨后腱",
    "牛腱",
    "羊腱",
    "上腿块",
    "鸡上腿",
    "多肉前筒骨",
    "多肉后筒骨",
    "多肉扇子骨",
    "多肉颈骨",
    "多肉背",
    "带肘前段",
    "带皮五花",
    "带皮槽头",
    "窄切肋排",
    "宽切中方",
    "半截前筒骨",
    "双节后筒骨",
    "单节后筒骨",
    "节后筒",
    "前筒骨",
    "后筒骨",
    "前筒",
    "后筒",
    "前脚圈",
    "后脚圈",
    "脚圈",
    "短脚",
    "长脚",
    "短猪",
    "短手",
    "排翅",
    "全翅",
    "翅尖",
    "中节",
    "二节翅",
    "三节翅",
    "全腿",
    "边腿",
    "老鸡边腿",
    "大老鸡边腿",
    "六分体",
    "六切",
    "母牛六切",
    "母牛四分体",
    "黑箱六切",
    "四分体",
    "臀腰肉心",
    "臀腰肉芯",
    "纯臀腰肉芯",
    "臀腰肉",
    "龟排",
    "龟排腱",
    "排腱",
    "统级全翅",
    "统级排翅",
    "统级大爪",
    "统级爪",
    "统级耳片",
    "统级中大爪",
    "单冻翅中",
    "板冻翅中",
    "层冻翅中",
    "隔层翅中",
    "单冻中节",
    "板冻中节",
    "单拣翅中",
    "单拣中节",
    "一号肉",
    "二号肉",
    "三号肉",
    "四号肉",
    "五号肉",
    "真空三号肉",
    "珍宝爪",
    "经济爪",
    "生爪",
    "小爪",
    "大爪",
    "熟爪",
    "珍宝熟爪",
    "手睁",
    "脚睁",
    "二级手睁",
    "脚杆",
    "脚踌",
    "手踌",
    "去耳头",
    "无耳头",
    "无耳半头",
    "带耳头",
    "带耳猪三",
    "号肉",
    "中方",
    "背皮",
    "腹皮",
    "杂皮",
    "膘类",
    "皮类",
    "肥牛",
    "上方肥牛",
    "精选肥牛",
    "谷饲脂肪",
    "谷饲脖肉",
    "谷饲连肝肉",
    "满肉牛脖骨",
    "少肉扇子骨",
    "多肉髋骨",
    "髋骨多肉",
    "骨背条肉",
    "背部肉条",
    "腹部肉块",
    "颈肩肉",
    "小肘子",
    "小蹄髂",
    "猪软骨",
    "鸡膝软骨",
    "鸡小小腿",
    "开边红肠",
    "红肠",
    "条状隔膜",
    "横膈膜",
    "横隔膜",
    "膈膜",
    "隔膜",
    "背排",
    "颈排",
    "排条",
    "肋条",
    "排腿",
    "后驱",
    "前后驱",
    "前段",
    "中段",
    "后段",
    "颈骨",
    "扇骨",
    "扇子",
    "扇子骨",
    "平骨",
    "板骨",
    "板骨多肉",
    "牛肋排",
    "牛排骨",
    "犊牛肋排",
    "光排",
    "精排",
    "半排",
    "标排",
    "仔骨",
    "羔羊排",
    "羊排",
    "羔羊排肉",
    "羔羊胸排",
    "大羊标排",
    "羔羊全排",
    "羔羊蝴蝶排",
    "羔羊肋骨条",
    "羊胸排",
    "羔羊半排",
    "羊躯干肉",
    "羊后腿",
    "羊前腱",
    "羊后腱",
    "羊宝",
    "羊肚",
    "羊肚片",
    "羊拐筋",
    "羊尾油",
    "羊碎肉",
    "羊腰",
    "羊里脊",
    "羊脸肉",
    "羊肩肉",
    "羊鞭",
    "羊板筋",
    "羊小肠",
    "羊净肚",
    "羊胴体",
    "羊腿包",
    "后腿包",
    "去骨绵羊腿包",
    "羊肉卷",
    "羊月牙骨",
    "羊脊骨",
    "羊羽骨",
    "羊胸骨",
    "羊肱骨",
    "羊刀骨",
    "羊腰肌排",
    "羊通脊",
    "羊肾",
    "羊心管",
    "牛背骨",
    "牛羽骨",
    "牛蹄",
    "牛棒骨",
    "牛脖骨",
    "犊牛脖骨",
    "犊牛脊骨",
    "牛脊骨",
    "牛胸骨",
    "牛窝骨",
    "肋眼骨",
    "牛肩胛骨",
    "牛腿骨",
    "牛鞭",
    "牛隔膜",
    "牛肾",
    "牛脸肉",
    "牛心管",
    "牛尾",
    "牛心",
    "牛蹄筋",
    "牛板筋",
    "犊牛板筋",
    "牛杂筋",
    "千层筋",
    "牛肚",
    "牛百叶",
    "百叶盖",
    "金钱肚",
    "牛肚梁",
    "牛碎肉",
    "牛脂肪",
    "牛前",
    "牛后",
    "牛前牛后",
    "牛腩筋",
    "和牛碎肉",
    "谷饲碎肉",
    "安格斯碎肉",
    "草饲碎肉",
    "前后蹄筋",
    "前蹄筋",
    "蹄筋",
    "肋排",
    "牛肋排",
    "肋排边",
    "牛光排",
    "牛仔骨",
    "带骨后胸",
    "带骨前胸",
    "脐橙板",
    "背肋排",
    "犊牛排",
    "牛胸口油",
    "外胸口油",
    "内胸口油",
    "后胸",
    "前胸",
    "双层后胸",
    "单层后胸",
    "裙肉块",
    "一级肉",
    "胸口",
    "排边",
    "牛排边",
    "油边",
    "和牛肉饼",
    "月牙骨",
    "带骨后腱",
    "带骨前腱",
    "前后龟",
    "排腱",
    "板冻腱子",
    "粗修大米龙",
    "去盖针扒",
    "带骨眼肉",
    "眼肉盖",
    "眼肉心",
    "里脊链条",
    "牛腩肋条",
    "西冷短肋条",
    "牛胸部肋条",
    "上脑带脖",
    "上脑心",
    "牛柳",
    "板腱",
    "B级牛西冷",
    "牛上脑",
]

# 产地列表
ORIGINS = [
    "巴西",
    "阿根廷",
    "乌拉圭",
    "澳大利亚",
    "澳洲",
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
    "巴拿马",
    "白俄",
]

# 中国城市列表（用于识别货物地点）
CITIES = [
    "上海",
    "天津",
    "青岛",
    "盐田",
    "广州",
    "深圳",
    "嘉兴",
    "昆山",
    "郑州",
    "河北",
    "北京",
    "南京",
    "苏州",
    "杭州",
    "宁波",
    "厦门",
    "福州",
    "武汉",
    "成都",
    "重庆",
    "西安",
    "大连",
    "沈阳",
    "济南",
    "长沙",
    "合肥",
    "阿北",  # OCR可能把"河北"识别为"阿北"
]


# ── OCR 引擎 ──────────────────────────────────────────────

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
    """OCR识别图片，返回文本行列表"""
    try:
        reader = get_ocr_reader()
        results = reader.readtext(str(img_path), detail=0)
        return results
    except Exception as e:
        print(f"    OCR失败: {e}")
        return []


# ── 网络请求 ──────────────────────────────────────────────


def get_session():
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
    url = url.replace("http://", "https://")
    for attempt in range(2):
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
                time.sleep(random.uniform(3.0, 8.0))
                continue
        except Exception:
            time.sleep(random.uniform(2.0, 5.0))
    return None


def extract_text_content(html):
    soup = BeautifulSoup(html, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        return ""
    return js.get_text(separator="\n", strip=True)


def extract_images(html):
    """提取数据图片URL（排除GIF）"""
    soup = BeautifulSoup(html, "html.parser")
    js = soup.find(id="js_content")
    if not js:
        return []
    imgs = js.find_all("img")
    urls = []
    for img in imgs:
        src = img.get("data-src", img.get("src", ""))
        if src and "mmbiz.qpic.cn" in src and "wx_fmt=gif" not in src.lower():
            urls.append(src)
    return urls


def download_image(url, save_path, session):
    try:
        r = session.get(url, timeout=30, headers={"Referer": "https://weixin.qq.com/"})
        if r.status_code == 200 and len(r.content) > 10000:
            with open(save_path, "wb") as f:
                f.write(r.content)
            return True
    except Exception:
        pass
    return False


# ── 鑫雪进出口：OCR图片解析 ────────────────────────────────


def parse_xinxue_ocr_lines(ocr_lines, source_name, pub_date):
    """
    解析鑫雪进出口OCR结果，提取表格数据。
    表格格式（每格单独一行）：厂号/品牌 | 品名 | 所在地 | 价格(元/kg)
    OCR输出每格单独一行，需按4行为一组解析。
    """
    results = []

    # 提取整体信息
    full_text = " ".join(ocr_lines)

    # 提取日期
    date_match = re.search(r"(\d{4}年\d{1,2}月\d{1,2}日)", full_text)
    data_date = date_match.group(1) if date_match else pub_date

    # 判断报价方式
    is_futures = "期货" in full_text
    is_spot = "现货" in full_text or "现价" in full_text
    quote_type = "期货" if is_futures else ("现货" if is_spot else "")

    # 判断产品类别
    product_category = ""
    if "牛产品" in full_text or "牛类" in full_text:
        product_category = "牛肉"
    elif "猪产品" in full_text or "猪类" in full_text:
        product_category = "猪肉"
    elif "鸡产品" in full_text or "鸡类" in full_text:
        product_category = "鸡肉"
    elif "羊产品" in full_text or "羊类" in full_text:
        product_category = "羊肉"

    # 价格模式: 数字.数字 (如 58.00, 49.50)
    price_pattern = re.compile(r"^(\d{1,3}\.\d{2})$")
    # 厂号模式: 纯数字或数字/数字或数字+字母 (如 421, 1940, 27284, 53097001, 42/2058)
    factory_pattern = re.compile(r"^(\d{2,8}(?:[A-Za-z]|/\d{2,8})?)$")
    # 纯中文品名
    chinese_pattern = re.compile(r"^[\u4e00-\u9fff]+$")
    # 城市名
    city_pattern = re.compile(r"^(" + "|".join(CITIES) + r")$")

    # 分类头关键词（出现在表格中用于分组的单行文字）
    category_headers = ["牛类", "骨类", "排类", "头类", "肘类", "猪类", "鸡类", "羊类", "杂类"]

    # 跳过关键词
    skip_keywords = [
        "分类",
        "厂号",
        "品牌",
        "品名",
        "所在地",
        "欢迎议价",
        "议价",
        "报盘",
        "山东鑫雪",
        "XINXUE",
        "进出口",
        "有限公司",
        "元/kg",
        "元/8",
        "元/k8",
        "元/8g",
        "联系电话",
        "手机",
        "电话",
        "微信",
        "联系人",
        "询价",
        "订货",
        "联系",
        "齐总",
        "进口产品",
        "现货报盘",
        "期货报盘",
        "黩",
        "。",
        "即",
        "~",
        "议价",
    ]

    # 第1步：过滤无关行，只保留候选数据行
    lines = []
    for line in ocr_lines:
        line = line.strip()
        # 清理OCR噪声：去除行首行尾的管道符
        line = line.strip("|")
        if not line or len(line) < 2:
            continue
        if any(kw in line for kw in skip_keywords):
            continue
        # 跳过分类头
        if line in category_headers:
            continue
        # 跳过年月日行
        if re.match(r"^\d{4}年\d{1,2}月\d{1,2}日", line):
            continue
        # 跳过纯符号行
        if re.match(r"^[|·•●○\-_=—·]+$", line):
            continue
        lines.append(line)

    # 第2步：滑动窗口匹配4行一组: 厂号 -> 品名 -> 价格 -> 地点
    i = 0
    while i < len(lines) - 3:
        l0 = lines[i]
        l1 = lines[i + 1]
        l2 = lines[i + 2]
        l3 = lines[i + 3]

        # 匹配模式: 厂号 + 品名(中文) + 价格(XX.XX) + 地点(城市)
        is_factory = bool(factory_pattern.match(l0))
        is_product = bool(chinese_pattern.match(l1)) and len(l1) >= 2
        is_price = bool(price_pattern.match(l2))
        is_city = bool(city_pattern.match(l3)) or (bool(chinese_pattern.match(l3)) and len(l3) <= 3)

        if is_factory and is_product and is_price and is_city:
            factory = l0
            product = l1
            price = l2
            location = l3

            record = {
                "数据源": source_name,
                "数据日期": data_date,
                "报价方式": quote_type,
                "厂号": factory,
                "价格": price,
                "货物地点": location,
                "品名": product_category,
                "部位名称": "",
                "产地": "",
                "备注": "",
                "原始文本": f"{factory} {product} {price} {location}",
            }

            # 从品名中提取部位名称
            for cut in CUT_NAMES:
                if cut in product:
                    record["部位名称"] = cut
                    break

            if not record["部位名称"]:
                record["部位名称"] = product

            results.append(record)
            i += 4  # 跳过已匹配的4行
            continue

        # 尝试合并行匹配（单行格式: "421 牛霖 58.00 上海"）
        combined = l0 + " " + l1 + " " + l2 + " " + l3
        combined_match = re.match(
            r"^(\d{2,8}(?:[A-Za-z]|/\d{2,8})?)\s+"
            r"([\u4e00-\u9fff/]+)\s+"
            r"(\d{1,3}\.\d{2})\s+"
            r"([\u4e00-\u9fff/]+)$",
            combined,
        )
        if combined_match:
            factory = combined_match.group(1)
            product = combined_match.group(2).strip()
            price = combined_match.group(3)
            location = combined_match.group(4).strip()

            record = {
                "数据源": source_name,
                "数据日期": data_date,
                "报价方式": quote_type,
                "厂号": factory,
                "价格": price,
                "货物地点": location,
                "品名": product_category,
                "部位名称": "",
                "产地": "",
                "备注": "",
                "原始文本": combined,
            }

            for cut in CUT_NAMES:
                if cut in product:
                    record["部位名称"] = cut
                    break

            if not record["部位名称"]:
                record["部位名称"] = product

            results.append(record)
            i += 4
            continue

        i += 1

    return results


# ── 中仓国际/上海一骥：3行模式OCR解析 ──────────────────────


def parse_zhongcang_ocr_lines(ocr_lines, source_name, pub_date):
    """
    解析中仓国际/上海一骥的OCR文本。
    格式（3行模式）：
      产地+厂号+品名
      地点+现货
      价格（可选）
    中间穿插分类头：[大米龙]、[牛霖]、(猪产品] 等
    """
    results = []
    full_text = "\n".join(ocr_lines)

    # 清理管道符等OCR噪声
    full_text = full_text.replace(" | ", " ")
    lines = [l.strip() for l in full_text.split("\n") if l.strip()]

    # 分类头
    category_headers = {
        "牛类",
        "骨类",
        "排类",
        "头类",
        "肘类",
        "猪类",
        "鸡类",
        "羊类",
        "杂类",
        "牛霖",
        "大米龙",
        "小米龙",
        "牛前",
        "牛后",
        "牛腩",
        "牛腱",
        "牛副产品",
        "猪产品",
        "羊产品",
        "鸡产品",
        "碎肉",
        "骨类产品",
        "油脂产品",
    }

    # 价格模式
    price_pattern = re.compile(r"^(\d{1,3}\.?\d{0,2})$")

    # 产地+厂号+品名 模式: "西班牙15289前肘", "巴西93大米龙", "巴西2471粗修大米龙"
    product_pattern = re.compile(
        r"^(" + "|".join(sorted(ORIGINS, key=len, reverse=True)) + r")"
        r"\s*(\d{1,8}(?:/\d{1,8})*)\s*"
        r"(.+)$"
    )

    # 地点模式: "上海现货", "上海现货两柜", "夭津现货", "深圳现货", "上海智冷"
    # 保留正则以备后续使用，当前未使用
    re.compile(
        r"^(" + "|".join(sorted(CITIES, key=len, reverse=True)) + r")"
        r"(?:/(" + "|".join(sorted(CITIES, key=len, reverse=True)) + r"))?"
        r"(?:\s*现货.*)?$"
    )

    # 遍历所有行，以价格为锚点向后查找
    i = 0
    while i < len(lines):
        line = lines[i]

        # 跳过分类头
        clean = line.strip("[]()（） ")
        if clean in category_headers:
            i += 1
            continue

        # 跳过标题行
        if any(kw in line for kw in ["报盘", "报价", "联系", "电话", "TEL", "关注", "扫码"]):
            i += 1
            continue

        # 如果是价格行
        if price_pattern.match(line):
            price = line
            loc = ""

            # 向前找地点行
            if i >= 1:
                prev = lines[i - 1]
                # 清洗OCR错误
                prev_clean = prev.replace("夭", "天").replace("滓", "津").replace("厌", "天")
                if any(
                    city in prev_clean
                    for city in [
                        "上海",
                        "天津",
                        "深圳",
                        "广州",
                        "盐田",
                        "青岛",
                        "郑州",
                        "武汉",
                        "成都",
                        "重庆",
                        "北京",
                        "南京",
                        "西安",
                        "大连",
                        "沈阳",
                        "番禺",
                        "南沙",
                        "义乌",
                    ]
                ):
                    loc = prev_clean
                    # 提取地点
                    for city in CITIES:
                        city_clean = city.replace("夭", "天").replace("滓", "津")
                        if city_clean in prev_clean:
                            loc = city_clean
                            break

            # 向前找产品行
            if i >= 2:
                prev2 = lines[i - 2]
                # 跳过分类头
                clean2 = prev2.strip("[]()（） ")
                if clean2 in category_headers:
                    if i >= 3:
                        prev2 = lines[i - 3]
                else:
                    pass  # prev2 is already the product line

                # 解析产品行
                m = product_pattern.match(prev2)
                if m:
                    origin = m.group(1)
                    factory = m.group(2)
                    product = m.group(3).strip()
                else:
                    # 尝试 relaxed match
                    origin = ""
                    factory = ""
                    product = prev2
                    for o in sorted(ORIGINS, key=len, reverse=True):
                        if o in prev2:
                            origin = o
                            product = prev2.replace(o, "").strip()
                            break
                    # 提取厂号
                    fac_match = re.search(r"(\d{2,8}(?:/\d{2,8})*)", product)
                    if fac_match:
                        factory = fac_match.group(1)
                        product = product.replace(fac_match.group(1), "").strip()

                # 提取部位名称
                cut_name = None
                for cut in sorted(CUT_NAMES, key=len, reverse=True):
                    if cut in product:
                        cut_name = cut
                        break
                if not cut_name:
                    cut_name = product

                quote_type = "现货" if ("现货" in prev or "现货" in loc) else ""

                record = {
                    "数据源": source_name,
                    "数据日期": pub_date,
                    "品名": "",
                    "部位名称": cut_name,
                    "产地": origin,
                    "厂号": factory,
                    "价格": price,
                    "货物地点": loc.split("现货")[0].strip() if loc else "",
                    "报价方式": quote_type,
                    "备注": "",
                    "原始文本": f"{prev2} | {loc} | {price}",
                }
                results.append(record)
        i += 1

    return results


# ── 国际冷链：文本解析 ──────────────────────────────────────


def parse_guoji_text(text, source_name, article_title, pub_date):
    """
    解析国际冷链文本中的价格数据。
    格式: 全国猪肉/牛肉平均价格：XX.XX元/公斤
    产地: 猪肉——巴西、猪肉——西班牙 等
    汇率: 美元兑离岸人民币、欧元兑美元 等

    改进：为每个产地创建独立记录
    """
    results = []
    lines = text.split("\n")
    orig_lines = [l.strip() for l in lines if l.strip()]

    # 合并被分割的文本行
    merged = []
    i = 0
    while i < len(orig_lines):
        line = orig_lines[i]
        if merged and (line in ["：", ":", "，", ","] or line.endswith(("：", ":"))):
            merged[-1] = merged[-1] + line
            i += 1
            continue
        if i + 1 < len(orig_lines):
            next_line = orig_lines[i + 1]
            if re.match(r"^[\d,.]+(?:元|￥|¥|USD|美元|美金)", next_line) or re.match(r"^[：:][\d,.]+", next_line):
                merged.append(line + next_line)
                i += 2
                continue
        merged.append(line)
        i += 1

    full_text = "\n".join(merged)

    # 判断产品类型
    product_type = ""
    if "牛肉" in full_text:
        product_type = "牛肉"
    if "猪肉" in full_text:
        product_type = product_type if product_type else "猪肉"
    if "鸡肉" in full_text:
        product_type = "鸡肉"
    if "羊肉" in full_text:
        product_type = "羊肉"
    if not product_type:
        if "牛肉" in article_title:
            product_type = "牛肉"
        elif "猪肉" in article_title:
            product_type = "猪肉"

    # 判断报价方式
    quote_type = ""
    if "期货" in full_text:
        quote_type = "期货"
    if "现货" in full_text or "批发" in full_text:
        quote_type = "现货"

    # 提取日期
    date_match = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", full_text)
    article_date = (
        f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
        if date_match
        else pub_date
    )

    # 提取全国平均价格 - 兼容"平均价\n格："的分割情况
    avg_price_match = re.search(
        r"(?:全国)?(?:猪肉|牛肉|鸡肉|羊肉)?\s*平均价\s*格?\s*[：:]\s*([\d,.]+)\s*元\s*/\s*(?:公斤|kg)", full_text
    )
    if not avg_price_match:
        # 也尝试原来的模式
        avg_price_match = re.search(
            r"(?:全国)?(?:猪肉|牛肉|鸡肉|羊肉)?\s*平均价格\s*[：:]\s*([\d,.]+)\s*元\s*/\s*(?:公斤|kg)", full_text
        )
    price = avg_price_match.group(1) if avg_price_match else ""

    # 提取日环比涨跌幅
    change_match = re.search(r"日环比涨跌幅\s*[：:]\s*([+-]?[\d,.]+%)", full_text)
    change_str = change_match.group(1) if change_match else ""

    # 提取汇率信息
    exchange_rates = []
    usd_cny = re.search(r"美元\s*兑\s*离岸人民币\s*([\d,.]+)", full_text)
    if usd_cny:
        exchange_rates.append(f"USD/CNY: {usd_cny.group(1)}")
    eur_usd = re.search(r"欧元\s*兑\s*美元\s*([\d,.]+)", full_text)
    if eur_usd:
        exchange_rates.append(f"EUR/USD: {eur_usd.group(1)}")
    eur_cny = re.search(r"欧元\s*兑\s*人民币\s*([\d,.]+)", full_text)
    if eur_cny:
        exchange_rates.append(f"EUR/CNY: {eur_cny.group(1)}")
    usd_brl = re.search(r"美元\s*兑\s*巴西雷亚尔\s*([\d,.]+)", full_text)
    if usd_brl:
        exchange_rates.append(f"USD/BRL: {usd_brl.group(1)}")

    # 提取所有产地
    origins_found = []
    for origin in ORIGINS:
        if origin in full_text:
            origins_found.append(origin)

    # 构建备注
    notes_parts = []
    if price:
        notes_parts.append("全国平均价格")
    if change_str:
        notes_parts.append(f"日环比: {change_str}")
    if exchange_rates:
        notes_parts.append("汇率: " + ", ".join(exchange_rates))
    notes = " | ".join(notes_parts) if notes_parts else ""

    if price:
        if origins_found:
            # 为每个产地创建独立记录
            for origin in origins_found:
                record = {
                    "数据源": source_name,
                    "数据日期": article_date,
                    "品名": product_type,
                    "部位名称": "",
                    "产地": origin,
                    "厂号": "",
                    "价格": price,
                    "货物地点": "",
                    "报价方式": quote_type,
                    "备注": notes,
                    "原始文本": f"{product_type}——{origin} | {avg_price_match.group(0) if avg_price_match else ''}",
                }
                results.append(record)
        else:
            # 没有产地信息，创建一个记录
            record = {
                "数据源": source_name,
                "数据日期": article_date,
                "品名": product_type,
                "部位名称": "",
                "产地": "",
                "厂号": "",
                "价格": price,
                "货物地点": "",
                "报价方式": quote_type,
                "备注": notes,
                "原始文本": avg_price_match.group(0) if avg_price_match else "",
            }
            results.append(record)

    return results


# ── 冻师傅-查理：4行模式文本解析 ──────────────────────────


def parse_dongshifu_text(text, source_name, article_title, pub_date):
    """
    解析冻师傅-查理的文本价格数据。
    格式（4行一组）：
      产品名称（含产地+厂号+品名）
      价格（纯数字）
      库存地点
      备注
    中间穿插分类头：[SHEEP] 羊肉系列、[MEAT] 羊排/羊腿、产品名称、价格(元/kg) 等
    """
    results = []
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    # 提取日期
    date_match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if not date_match:
        date_match = re.search(r"(\d{4})[年.\s]*(\d{1,2})[月.\s]*(\d{1,2})[日]?", text)
    article_date = (
        f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
        if date_match
        else pub_date
    )

    # 跳过行关键词
    skip_keywords = [
        "产品名称",
        "价格",
        "库存地点",
        "备注",
        "推荐理由",
        "报价",
        "更新时间",
        "一手货源",
        "品质保证",
        "欢迎询价",
        "联系方式",
        "温馨提示",
        "免责声明",
        "以上价格为参考",
        "现货产品数量",
        "预售产品请提前",
        "所有产品手续",
        "冻师傅-牛羊肉",
        "特价推荐",
        "超值爆款",
    ]

    # 过滤无关行
    filtered = []
    for line in lines:
        if any(kw in line for kw in skip_keywords):
            continue
        if re.match(r"^[[SHEEP][COW]🦴[MEAT][MEAT]🥓🐏🦐⭐💥📞]+", line) and len(line) < 12:
            continue
        if re.match(r"^\d{4}\s*年", line):
            continue
        filtered.append(line)

    # 价格模式
    price_pattern = re.compile(r"^(\d{1,5}\.?\d{0,2})$")

    # 产地+厂号+品名 模式
    product_pattern = re.compile(
        r"^(" + "|".join(sorted(ORIGINS, key=len, reverse=True)) + r")"
        r"\s*(\d{1,8}(?:/\d{1,8})*)\s*"
        r"(.+)$"
    )

    # 地点列表（扩展）
    locations = CITIES + [
        "食心库",
        "物流港",
        "高碑店",
        "阳信",
        "本斋",
        "昆山",
        "济南",
        "洛阳",
        "石家庄",
        "邢台",
        "厦门",
        "西宁",
        "长沙",
        "沈阳",
        "大连",
        "成都",
        "南京",
        "盐田",
        "临港",
        "德流",
        "金三",
        "鑫汇洋",
        "飞熊库",
        "二期冷库",
        "河北",
    ]

    # 4行滑动窗口
    i = 0
    while i < len(filtered) - 2:
        l0 = filtered[i]  # 产品名
        l1 = filtered[i + 1]  # 价格
        l2 = filtered[i + 2] if i + 2 < len(filtered) else ""  # 地点

        # 检查l1是否为价格
        if not price_pattern.match(l1):
            i += 1
            continue

        # 检查l0是否为产品名（不是分类头）
        if len(l0) < 3:
            i += 1
            continue
        if re.match(r"^[[SHEEP][COW]🦴[MEAT][MEAT]🥓🐏🦐⭐💥📞]", l0):
            i += 1
            continue

        price = l1

        # 提取产地、厂号、部位
        origin = ""
        factory = ""
        product = l0

        m = product_pattern.match(l0)
        if m:
            origin = m.group(1)
            factory = m.group(2)
            product = m.group(3).strip()
        else:
            # 尝试 relaxed match
            for o in sorted(ORIGINS, key=len, reverse=True):
                if o in l0:
                    origin = o
                    product = l0.replace(o, "").strip()
                    break
            # 提取厂号
            fac_match = re.search(r"(\d{2,8}(?:/\d{2,8})*)", product)
            if fac_match:
                factory = fac_match.group(1)
                product = product.replace(fac_match.group(1), "").strip()

        # 提取部位名称
        cut_name = None
        for cut in sorted(CUT_NAMES, key=len, reverse=True):
            if cut in product:
                cut_name = cut
                break
        if not cut_name:
            cut_name = product

        # 提取地点
        location = ""
        for loc in sorted(locations, key=len, reverse=True):
            if loc in l2:
                location = loc
                break

        # 判断产品类型
        product_type = ""
        if any(
            kw in text
            for kw in [
                "牛肉",
                "牛腩",
                "牛腱",
                "牛霖",
                "牛骨",
                "牛副",
                "牛碎",
                "牛板",
                "牛肚",
                "牛百叶",
                "牛心",
                "牛尾",
                "牛排",
                "牛肋",
                "牛前",
                "牛后",
                "牛胸",
                "肥牛",
                "牛柳",
                "西冷",
                "上脑",
                "眼肉",
            ]
        ):
            product_type = product_type if product_type else "牛肉"
        if any(
            kw in text
            for kw in ["羊肉", "羊排", "羊腿", "羊骨", "羊副", "羊宝", "羊肚", "羊碎", "羔羊", "大羊", "绵羊"]
        ):
            product_type = "羊肉"

        record = {
            "数据源": source_name,
            "数据日期": article_date,
            "品名": product_type,
            "部位名称": cut_name,
            "产地": origin,
            "厂号": factory,
            "价格": price,
            "货物地点": location,
            "报价方式": "现货",
            "备注": "",
            "原始文本": f"{l0} | {price} | {l2}",
        }
        results.append(record)
        i += 3  # 跳过3行
        continue

    return results


# ── 牛小号：价格区间解析 ──────────────────────────────────


def parse_niuxiaohao_text(text, source_name, article_title, pub_date):
    """
    解析牛小号文本中的价格区间数据。
    格式: 大米龙均价区间 57.5-58.8 元/公斤
    """
    results = []

    # 提取日期
    date_match = re.search(r"(\d{4})[年.\s]*(\d{1,2})[月.\s]*(\d{1,2})[日]?", text)
    if not date_match:
        date_match = re.search(r"(\d{1,2})月(\d{1,2})日", text)
        if date_match:
            article_date = f"2025-{date_match.group(1).zfill(2)}-{date_match.group(2).zfill(2)}"
        else:
            article_date = pub_date
    else:
        article_date = f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"

    # 提取部位名称和价格区间
    # 模式: 部位名 + 均价区间 + 价格范围
    price_range_pattern = re.compile(
        r"([\u4e00-\u9fff]{2,6}(?:肉|龙|腱|腩|排|前|后|霖|柳|脑|骨)?)\s*"
        r"(?:均价区间|均价|价格)?\s*"
        r"([\d,.]+)\s*[-~至]\s*([\d,.]+)"
        r"(?:\s*元\s*/\s*(?:公斤|kg))?"
    )

    matches = price_range_pattern.findall(text)
    for m in matches:
        cut_name = m[0]
        price_low = m[1]
        price_high = m[2]

        # 提取日变动（当前未使用，保留注释以便后续扩展）
        # re.search(
        #     rf'{re.escape(cut_name)}.*?(?:日|周)?(?:均)?(?:价|变动)[^0-9]*?([+-]?[\d,.]+%)',
        #     text
        # )

        record = {
            "数据源": source_name,
            "数据日期": article_date,
            "品名": "牛肉",
            "部位名称": cut_name,
            "产地": "",
            "厂号": "",
            "价格": f"{price_low}-{price_high}",
            "货物地点": "",
            "报价方式": "现货",
            "备注": f"均价区间: {price_low}-{price_high}元/公斤",
            "原始文本": f"{cut_name}: {price_low}-{price_high}",
        }
        results.append(record)

    # 也提取厂号价格示例
    factory_price_pattern = re.compile(
        r"(?:厂号\s*)?([A-Za-z]*\d{2,6})\s*"
        r"([\u4e00-\u9fff]{2,6})\s*"
        r"([\d,.]+)\s*元"
    )
    fac_matches = factory_price_pattern.findall(text)
    for m in fac_matches:
        factory = m[0]
        cut_name = m[1]
        price = m[2]
        record = {
            "数据源": source_name,
            "数据日期": article_date,
            "品名": "牛肉",
            "部位名称": cut_name,
            "产地": "",
            "厂号": factory,
            "价格": price,
            "货物地点": "",
            "报价方式": "现货",
            "备注": "厂号示例价格",
            "原始文本": f"{factory} {cut_name} {price}元",
        }
        results.append(record)

    return results


def parse_generic_text(text, source_name, article_title, pub_date):
    """
    通用文本价格解析器。
    支持多种格式：
    1. 乔东强: "巴西1110牛腩｜48.8元/公斤"
    2. 食心食意: "大庄园大米龙63.0/公斤" 或 "商品名称报价（单位：公斤）"
    3. 冻师傅: "澳盛源羔羊排肉40.0 郑州 备注"
    4. 蔡金素: "蒙得羔羊半排7片43.5"
    """
    results = []
    lines = text.split("\n")
    orig_lines = [l.strip() for l in lines if l.strip()]

    # 合并被分割的文本行
    merged = []
    i = 0
    while i < len(orig_lines):
        line = orig_lines[i]
        if merged and (line in ["：", ":", "，", ","] or line.endswith(("：", ":"))):
            merged[-1] = merged[-1] + line
            i += 1
            continue
        if i + 1 < len(orig_lines):
            next_line = orig_lines[i + 1]
            if re.match(r"^[\d,.]+(?:元|￥|¥|USD|美元|美金)", next_line) or re.match(r"^[：:][\d,.]+", next_line):
                merged.append(line + next_line)
                i += 2
                continue
        merged.append(line)
        i += 1

    full_text = "\n".join(merged)

    # 提取日期
    date_match = re.search(r"(\d{4})[年.\s]*(\d{1,2})[月.\s]*(\d{1,2})[日]?", full_text)
    article_date = (
        f"{date_match.group(1)}-{date_match.group(2).zfill(2)}-{date_match.group(3).zfill(2)}"
        if date_match
        else pub_date
    )

    # 判断报价方式
    quote_type = ""
    if "期货" in full_text:
        quote_type = "期货"
    if "现货" in full_text or "现价" in full_text or "报盘" in full_text or "报价" in full_text:
        quote_type = "现货"

    # 判断产品类型
    if "牛肉" in full_text or "牛腩" in full_text or "牛腱" in full_text:
        product_type = "牛肉"
    elif "羊肉" in full_text or "羊排" in full_text or "羊腿" in full_text:
        product_type = "羊肉"
    elif "猪肉" in full_text:
        product_type = "猪肉"
    elif "鸡肉" in full_text or "鸡翅" in full_text:
        product_type = "鸡肉"
    else:
        product_type = ""

    # 提取产地
    origins_found = []
    for origin in ORIGINS:
        if origin in full_text:
            origins_found.append(origin)

    # 提取所有价格行
    # 价格模式: 数字.数字 后跟 元/公斤、元/kg、/公斤、元 等
    # 或者: 数字(无小数点) 后跟 元/公斤
    price_patterns = [
        # 完整格式: "XX.XX元/公斤" 或 "XX元/公斤"
        re.compile(r"([\d,]+\.?\d*)\s*(?:元\s*/\s*(?:公斤|kg|千克)|元/公斤)"),
        # 简化格式: "XX.XX/公斤" 或 "XX/公斤"
        re.compile(r"([\d,]+\.?\d*)\s*/\s*(?:公斤|kg)"),
        # 紧凑格式: "品名XX.XX" (数字结尾)
        re.compile(r"([\d,]+\.?\d*)\s*元?\s*$"),
        # 分隔符格式: "｜XX.XX元" 或 "|XX.XX"
        re.compile(r"[｜|]\s*([\d,]+\.?\d*)\s*(?:元|$)"),
    ]

    # 遍历每行，匹配价格
    for line in merged:
        # 跳过无关行
        if len(line) < 5:
            continue
        if any(kw in line for kw in ["联系", "电话", "微信", "手机", "关注", "扫码", "小程序", "小编", "版权", "参考"]):
            continue

        price = None

        for pat in price_patterns:
            m = pat.search(line)
            if m:
                price_val = m.group(1).replace(",", "")
                try:
                    p = float(price_val)
                    if 1.0 <= p <= 500.0:  # 合理价格范围
                        price = price_val
                        break
                except ValueError:
                    continue

        if not price:
            continue

        # 从行中提取品名、产地、厂号、地点
        # 获取价格前的文本
        before_price = line[: line.find(price)]

        # 提取厂号（纯数字，2-8位）
        factory = ""
        factory_match = re.search(r"(?:^|\s)(\d{2,8})(?:\s|$|[A-Za-z])", before_price)
        if factory_match:
            factory = factory_match.group(1)

        # 提取产地
        origin = ""
        for o in ORIGINS:
            if o in before_price:
                origin = o
                break

        # 提取部位名称
        cut_name = ""
        for cut in sorted(CUT_NAMES, key=len, reverse=True):
            if cut in before_price:
                cut_name = cut
                break

        # 提取地点
        location = ""
        after_price = line[line.find(price) + len(price) :]
        # 检查价格后的文本
        full_context = before_price + " " + after_price
        for city in CITIES:
            if city in full_context:
                location = city
                break

        # 如果没有找到部位名称，用价格前的剩余文本
        if not cut_name:
            # 去掉产地和厂号后，剩余的中文文本作为品名
            remaining = before_price
            if origin:
                remaining = remaining.replace(origin, "")
            if factory:
                remaining = remaining.replace(factory, "")
            # 清理分隔符
            remaining = re.sub(
                r"[【】《》\[\]\(\)\s·•●○\-_=—｜|[CRITICAL][MEAT][MEAT][SHEEP][COW][OK][MONEY]]", "", remaining
            )
            remaining = remaining.strip()
            if remaining and len(remaining) >= 2:
                cut_name = remaining

        if not cut_name:
            continue

        record = {
            "数据源": source_name,
            "数据日期": article_date,
            "品名": product_type,
            "部位名称": cut_name,
            "产地": origin,
            "厂号": factory,
            "价格": price,
            "货物地点": location,
            "报价方式": quote_type,
            "备注": "",
            "原始文本": line[:200],
        }
        results.append(record)

    return results


# ── 检查点管理 ──────────────────────────────────────────────


def load_checkpoint():
    import json

    if CHECKPOINT_FILE.exists():
        try:
            with open(CHECKPOINT_FILE, encoding="utf-8") as f:
                data = json.load(f)
            return {"processed_urls": data.get("processed_urls", []), "all_data": data.get("all_data", [])}
        except Exception:
            pass
    return {"processed_urls": [], "all_data": []}


def save_checkpoint(processed_urls, all_data):
    import json

    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "processed_urls": processed_urls,
                "all_data_count": len(all_data),
            },
            f,
            ensure_ascii=False,
        )


# ── 主流程 ─────────────────────────────────────────────────


def main():
    print("=" * 70)
    print("公众号报价数据提取 V2")
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # 读取Excel
    print("\n[1/6] 读取文章列表...")
    wb = openpyxl.load_workbook(INPUT_EXCEL)
    ws = wb["命中文章"]
    rows = list(ws.iter_rows(values_only=True))

    articles = []
    for r in rows[1:]:
        if r[0] in TARGETS:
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
    # 过滤掉无价格数据的公众号
    articles = [a for a in articles if a["公众号"] not in SKIP_SOURCES]

    print(f"  共 {len(articles)} 篇文章")
    for t in TARGETS:
        print(f"  {t}: {sum(1 for a in articles if a['公众号'] == t)} 篇")

    # 加载检查点
    cp = load_checkpoint()
    processed_urls = set(cp["processed_urls"])
    all_data = cp["all_data"]
    if processed_urls:
        print(f"  从检查点恢复: 已处理 {len(processed_urls)} 篇, 已有 {len(all_data)} 条数据")

    # 初始化OCR
    print("\n[2/6] 初始化EasyOCR引擎...")
    try:
        reader = get_ocr_reader()
        print("  EasyOCR引擎就绪")
    except Exception as e:
        print(f"  EasyOCR初始化失败: {e}")
        print("  将跳过图片OCR，仅处理文本数据")
        reader = None

    # 处理文章
    print("\n[3/6] 开始处理文章...")
    session = get_session()
    processed_count = 0
    failed_count = 0
    img_count = 0
    total = len(articles)

    for i, art in enumerate(articles):
        url = art["文章链接"]
        name = art["公众号"]
        title = art["文章标题"]
        pub_date = art["发布日期"]

        # 跳过已处理的
        if url in processed_urls:
            continue

        # 进度显示
        if (i + 1) % 20 == 0:
            print(
                f"  进度: {i + 1}/{total} (成功:{processed_count}, 失败:{failed_count}, 图片:{img_count}, 数据:{len(all_data)})"
            )
            # 每20个请求保存检查点
            save_checkpoint(list(processed_urls), all_data)
            # 换session
            session = get_session()

        html = fetch_article_html(url, session)
        if not html:
            failed_count += 1
            processed_urls.add(url)
            continue

        processed_count += 1

        if name in IMAGE_SOURCES:
            # 使用OCR提取图片中的表格数据
            img_urls = extract_images(html)
            data_img_urls = []
            for u in img_urls:
                if "wx_fmt=gif" in u.lower() or "qr_code" in u.lower():
                    continue
                data_img_urls.append(u)

            if reader and data_img_urls:
                for j, img_url in enumerate(data_img_urls):
                    img_filename = IMAGE_DIR / f"_temp_{i:04d}_{j:02d}.png"
                    if download_image(img_url, img_filename, session):
                        img_count += 1
                        ocr_lines = ocr_image(img_filename)
                        if ocr_lines:
                            # 根据数据源选择不同的解析器
                            if name == "鑫雪进出口":
                                parsed = parse_xinxue_ocr_lines(ocr_lines, name, pub_date)
                            else:
                                # 中仓国际、上海一骥等使用3行模式解析器
                                parsed = parse_zhongcang_ocr_lines(ocr_lines, name, pub_date)
                            if parsed:
                                all_data.extend(parsed)
                                if i < 5 and j < 3:
                                    print(f"    [{title[:25]}] img{j}: {len(parsed)}条数据")
                        try:
                            os.remove(img_filename)
                        except Exception:
                            pass
        elif name == "国际冷链":
            # 国际冷链：专项文本解析
            text_content = extract_text_content(html)
            if text_content:
                text_prices = parse_guoji_text(text_content, name, title, pub_date)
                if text_prices:
                    all_data.extend(text_prices)
        elif name == "冻师傅-查理":
            # 冻师傅：4行模式文本解析
            text_content = extract_text_content(html)
            if text_content:
                text_prices = parse_dongshifu_text(text_content, name, title, pub_date)
                if text_prices:
                    all_data.extend(text_prices)
                    if i < 10:
                        print(f"    [{name}][{title[:25]}] {len(text_prices)}条数据")
        elif name == "牛小号":
            # 牛小号：价格区间解析
            text_content = extract_text_content(html)
            if text_content:
                text_prices = parse_niuxiaohao_text(text_content, name, title, pub_date)
                if text_prices:
                    all_data.extend(text_prices)
                    if i < 10:
                        print(f"    [{name}][{title[:25]}] {len(text_prices)}条数据")
        else:
            # 其他文本型公众号：通用文本解析
            text_content = extract_text_content(html)
            if text_content:
                text_prices = parse_generic_text(text_content, name, title, pub_date)
                if text_prices:
                    all_data.extend(text_prices)
                    if i < 10:
                        print(f"    [{name}][{title[:25]}] {len(text_prices)}条数据")

        processed_urls.add(url)
        time.sleep(random.uniform(0.3, 0.8))

    print(
        f"\n  处理完成: {processed_count} 篇文章有数据, {failed_count} 篇失败, {img_count} 张图片, {len(all_data)} 条数据"
    )

    # 保存检查点
    save_checkpoint(list(processed_urls), all_data)

    # 输出Excel
    print("\n[4/6] 保存结果...")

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

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = OUTPUT_DIR / f"公众号价格数据提取_{timestamp}.xlsx"

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="价格数据", index=False)

        # 统计
        stats = []
        for name in TARGETS:
            count = sum(1 for a in all_data if a.get("数据源") == name)
            stats.append({"公众号": name, "数据条数": count})
        stats.append({"公众号": "总计", "数据条数": len(all_data)})
        pd.DataFrame(stats).to_excel(writer, sheet_name="统计", index=False)

    print(f"  已保存至: {output_path}")

    # 摘要
    print("\n[5/6] 数据摘要:")
    if all_data:
        for name in TARGETS:
            count = sum(1 for a in all_data if a.get("数据源") == name)
            print(f"  {name}: {count} 条价格数据")
        # 统计报价方式
        futures = sum(1 for a in all_data if a.get("报价方式") == "期货")
        spot = sum(1 for a in all_data if a.get("报价方式") == "现货")
        print(f"  期货: {futures} 条, 现货: {spot} 条")

    print("\n[6/6] 完成!")

    # 清理检查点
    if CHECKPOINT_FILE.exists():
        CHECKPOINT_FILE.unlink()


if __name__ == "__main__":
    main()
