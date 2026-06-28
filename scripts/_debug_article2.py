"""Fetch article via Playwright with WeChat cookies"""

import asyncio
import base64
import sys
from pathlib import Path

from dotenv import load_dotenv

for p in [
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/backend/.env"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env.local"),
    Path("c:/Users/Scarcity/Desktop/Data-analysis/.env"),
]:
    if p.exists():
        load_dotenv(p)

sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis/backend")
sys.path.insert(0, "c:/Users/Scarcity/Desktop/Data-analysis")
from beef_crawler.db_modules.wechat_db import get_wechat_config

from services.exchange_service import ExchangeService

config = get_wechat_config()
svc = ExchangeService()
cookie_str = svc.decrypt_value(base64.b64decode(config["cookie"]))

from urllib.parse import urlparse

from crawlers.stealth_utils import STEALTH_INIT_SCRIPT, build_stealth_context_opts, build_stealth_launch_args
from playwright.async_api import async_playwright


def cookie_str_to_dict(cookie_str):
    """Parse cookie string to dict"""
    cookies = {}
    for item in cookie_str.split(";"):
        item = item.strip()
        if "=" in item:
            k, v = item.split("=", 1)
            cookies[k.strip()] = v.strip()
    return cookies


async def fetch_article(url, name):
    cookies = cookie_str_to_dict(cookie_str)
    async with async_playwright() as p:
        launch_args = build_stealth_launch_args()
        browser = await p.chromium.launch(headless=False, args=launch_args)
        ctx_opts = build_stealth_context_opts()
        context = await browser.new_context(**ctx_opts)
        await context.add_init_script(STEALTH_INIT_SCRIPT)

        # Set cookies
        domain = urlparse(url).netloc
        cookie_list = []
        for k, v in cookies.items():
            cookie_list.append({"name": k, "value": v, "domain": domain, "path": "/"})
        await context.add_cookies(cookie_list)

        page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(3000)

            try:
                await page.wait_for_selector("#js_content", timeout=5000)
            except Exception:
                pass

            content = await page.content()
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(content, "html.parser")

            js = soup.find(id="js_content")
            if not js:
                js = soup.find("div", class_="rich_media_content")

            if js and len(js.get_text(strip=True)) > 50:
                imgs = js.find_all("img")
                print(
                    f"[{name}] OK! Images: {len(imgs)} Tables: {len(js.find_all('table'))} Text: {len(js.get_text())}"
                )
                for i, img in enumerate(imgs[:5]):
                    src = img.get("data-src", img.get("src", ""))
                    print(f"  img[{i}] {str(src)[:130]}")
                text = js.get_text()
                print("=== First 1500 chars ===")
                print(text[:1500])
                print("=== Last 500 chars ===")
                print(text[-500:])
            else:
                body = soup.get_text()
                if "环境异常" in body or "参数错误" in body:
                    print(f"[{name}] ANTI-BOT: {body[:100].strip()}")
                else:
                    print(f"[{name}] Empty content: {body[:200]}")
        finally:
            await browser.close()


async def main():
    url1 = "http://mp.weixin.qq.com/s?__biz=MzkyODQwODQwNg==&mid=2247492544&idx=1&sn=848b0dc32803ff13204d797c362777bb&chksm=c21b95f9f56c1cef782aa314f3344de74c2b8cbf8ec6bb9e6c2358b5e2a3e61fc5fae1a8a0f4#rd"
    await fetch_article(url1, "鑫雪-报价表")
    print("\n" + "=" * 70 + "\n")
    url2 = "http://mp.weixin.qq.com/s?__biz=Mzg2MDkwOTM5Mg==&mid=2247515987&idx=4&sn=7231579c397c6ea5b4bc97cf1ed6c414&chksm=ce1dc56cf96a4c7ae8d2a233bf37baf1122688abff8eca1a5a1d1d5a9cf00c2ca95382893681#rd"
    await fetch_article(url2, "国际冷链-牛肉")


asyncio.run(main())
