"""
content_fetcher.py — 文章内容抓取与提取模块

功能：
  1. 判断 URL 类型（PDF / 微信公众号 → 不处理，直接返回标志）
  2. 抓取页面原始 HTML
  3. 用 trafilatura 提取干净的正文（自动去广告/导航/图片）
  4. 返回提取后的正文 HTML，保存到数据库
"""

import logging
from urllib.parse import urlparse

import requests
import trafilatura

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

# ── 请求头 ──────────────────────────────────────────────────
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/134.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

REQUEST_TIMEOUT = 20  # 秒


def is_pdf_url(url: str) -> bool:
    """判断 URL 是否指向 PDF 文件"""
    path = urlparse(url).path.lower()
    return path.endswith(".pdf")


def is_wechat_url(url: str) -> bool:
    """判断 URL 是否为微信公众号文章"""
    host = urlparse(url).netloc.lower()
    return "mp.weixin.qq.com" in host


def fetch_article_content(url: str, source: str = "") -> dict:
    """
    主入口：抓取原始 HTML → trafilatura 提取正文 → 去掉图片。

    返回 dict：
      {
        "type":    "pdf" | "wechat" | "html",
        "content": "<干净正文 HTML，已去图片>",   # pdf/wechat 时为空
        "error":   ""                           # 非空表示失败原因
      }
    """
    if is_pdf_url(url):
        return {"type": "pdf", "content": "", "error": ""}

    if is_wechat_url(url):
        return {"type": "wechat", "content": "", "error": ""}

    try:
        html = _fetch_html(url)
    except Exception as e:
        logger.warning(f"[ContentFetcher] 抓取失败 url={url} err={e}")
        return {"type": "html", "content": "", "error": str(e)}

    # trafilatura 提取正文
    try:
        # trafilatura 提取正文（include_images=False 已去图片，target_language 非 trafilatura 参数，不传）
        extracted = trafilatura.extract(
            html,
            include_tables=True,
            include_comments=False,
            include_images=False,
            deduplicate=True,
        )
        if not extracted:
            logger.warning(f"[ContentFetcher] trafilatura 未提取到内容 url={url}")
            return {"type": "html", "content": "", "error": "未能提取到正文内容"}

        # 去掉所有图片标签（虽然已设置 include_images=False，但双重保险）
        extracted = _remove_images(extracted)
        return {"type": "html", "content": extracted, "error": ""}
    except Exception as e:
        logger.warning(f"[ContentFetcher] trafilatura 提取失败 url={url} err={e}")
        return {"type": "html", "content": "", "error": str(e)}


# ──────────────────────────────────────────────────────────────
# 内部实现
# ──────────────────────────────────────────────────────────────


def _fetch_html(url: str) -> str:
    """抓取页面原始 HTML，自动跟重定向"""
    resp = requests.get(guard_url(url), headers=_HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
    resp.raise_for_status()
    if resp.encoding and resp.encoding.lower() not in ("iso-8859-1", "ascii"):
        return resp.text
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def _remove_images(html: str) -> str:
    """从 HTML 中删除所有 img/figure/picture 标签"""
    try:
        import re

        # 用正则删除 <img> 和 <figure> 标签
        html = re.sub(r"<img[^>]*/?>", "", html, flags=re.IGNORECASE)
        html = re.sub(r"<figure[^>]*>.*?</figure>", "", html, flags=re.IGNORECASE | re.DOTALL)
        html = re.sub(r"<picture[^>]*>.*?</picture>", "", html, flags=re.IGNORECASE | re.DOTALL)
        return html
    except Exception as e:
        logger.warning(f"[ContentFetcher] 删除图片失败: {e}")
        return html
