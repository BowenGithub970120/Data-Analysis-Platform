"""Crawler health check — runs each spider in a subprocess with timeout.
Uses JSON to avoid shell escaping issues."""
import subprocess
import sys
import json

PYTHON = r"C:/ML/.venv/Scripts/python.exe"
CWD = r"C:/Users/Scarcity/Desktop/Data-analysis/backend"

spiders = [
    'bls', 'drovers', 'fegasacruz', 'globo_rural', 'inac',
    'infobae', 'la_nacion', 'meat_import_list', 'mla_au', 'moa_data',
    'mofcom_meat', 'mofcom_trade_remedy', 'nahs_cattle',
    'pfsc_analysis_report', 'rss_beef', 'scot_consultoria',
    'usda_fas', 'wechat_mp', 'yuhu_baiying'
]

TEMPLATE = r"""
import sys, os, json
sys.path.insert(0, ".")
os.environ["SCRAPY_SETTINGS_MODULE"] = "beef_crawler.scrapy_spiders.beef_project.settings"
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy import signals

spider_name = json.loads(sys.argv[1])

settings = get_project_settings()
settings.set("LOG_LEVEL", "ERROR")
settings.set("ITEM_PIPELINES", {})
settings.set("DOWNLOAD_TIMEOUT", 15)
settings.set("DOWNLOAD_DELAY", 0.5)
settings.set("CONCURRENT_REQUESTS", 2)
settings.set("RETRY_TIMES", 1)

class Counter:
    items = 0
    errors = 0
    err_msg = ""

def item_scraped(item, response, spider):
    Counter.items += 1

def spider_error(failure, response, spider):
    Counter.errors += 1
    if not Counter.err_msg:
        Counter.err_msg = str(failure.value)[:120]

try:
    process = CrawlerProcess(settings)
    crawler = process.create_crawler(spider_name)
    crawler.signals.connect(item_scraped, signal=signals.item_scraped)
    crawler.signals.connect(spider_error, signal=signals.spider_error)
    process.crawl(crawler, max_articles=3)
    process.start()
    result = {"items": Counter.items, "errors": Counter.errors, "msg": Counter.err_msg}
except Exception as e:
    result = {"items": -1, "errors": Counter.errors, "msg": str(e)[:120]}

print("RESULT" + json.dumps(result))
"""

results = {}

for name in spiders:
    try:
        r = subprocess.run(
            [PYTHON, '-c', TEMPLATE, json.dumps(name)],
            capture_output=True, text=True, timeout=60,
            cwd=CWD
        )
        found = False
        for line in r.stdout.strip().split('\n'):
            if line.startswith('RESULT'):
                data = json.loads(line[6:])
                items = data['items']
                errs = data['errors']
                msg = data.get('msg', '')
                results[name] = data

                if items > 0:
                    status = 'OK'
                elif items == 0 and errs == 0:
                    status = 'ZERO'
                elif errs > 0:
                    status = 'ERR'
                else:
                    status = 'CRASH'

                detail = f'errors={errs}'
                if msg and msg != 'None':
                    detail += f' | {msg[:80]}'
                print(f'[{status:5s}] {name:25s} items={items:>3d}  {detail}')
                found = True
                break
        if not found:
            stderr = r.stderr.strip()[:200] if r.stderr else 'no output'
            results[name] = {'items': -1, 'errors': 0, 'msg': stderr}
            print(f'[CRASH] {name:25s} items= -1  {stderr}')
    except subprocess.TimeoutExpired:
        results[name] = {'items': -2, 'errors': 0, 'msg': 'TIMEOUT'}
        print(f'[TIME ] {name:25s} TIMEOUT (60s)')
    except Exception as e:
        results[name] = {'items': -3, 'errors': 0, 'msg': str(e)[:120]}
        print(f'[BOOM ] {name:25s} {e}')

# Summary
print()
print('=' * 65)
print('  HEALTH CHECK SUMMARY')
print('=' * 65)
ok = zero = err = timeout = 0
for name in spiders:
    r = results.get(name, {'items': -9, 'errors': 0, 'msg': ''})
    items = r['items']
    if items > 0:
        ok += 1
    elif items == 0:
        zero += 1
    elif items == -2:
        timeout += 1
    else:
        err += 1
print(f'  19 个爬虫 | {ok} OK  {zero} 0-items  {timeout} timeout  {err} crash')

if zero + timeout + err > 0:
    print()
    print('--- 需修复的爬虫 ---')
    for name in spiders:
        r = results.get(name, {'items': -9, 'errors': 0, 'msg': ''})
        if r['items'] <= 0:
            print(f'  [{name}] items={r["items"]} errors={r["errors"]} msg={r["msg"][:120]}')
else:
    print()
    print('  ✅ 所有爬虫正常！')
