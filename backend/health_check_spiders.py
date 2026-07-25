"""爬虫健康检查 - 逐个独立运行，记录 item 数量"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, ".")

CWD = str(Path(__file__).parent)

spiders = [
    'bls', 'drovers', 'fegasacruz', 'globo_rural', 'inac',
    'infobae', 'la_nacion', 'meat_import_list', 'mla_au', 'moa_data',
    'mofcom_meat', 'mofcom_trade_remedy', 'nahs_cattle',
    'pfsc_analysis_report', 'rss_beef', 'scot_consultoria',
    'usda_fas', 'wechat_mp', 'yuhu_baiying'
]

results = {}

for name in spiders:
    code = f'''
import sys, os
sys.path.insert(0, ".")
os.environ["SCRAPY_SETTINGS_MODULE"] = "beef_crawler.scrapy_spiders.beef_project.settings"
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from scrapy import signals

settings = get_project_settings()
settings.set("LOG_LEVEL", "ERROR")
settings.set("ITEM_PIPELINES", {{}})
settings.set("DOWNLOAD_TIMEOUT", 25)

count = [0]
errors = [0]

def item_scraped(item, response, spider):
    count[0] += 1

def spider_error(failure, response, spider):
    errors[0] += 1

process = CrawlerProcess(settings)
crawler = process.create_crawler("{name}")
crawler.signals.connect(item_scraped, signal=signals.item_scraped)
crawler.signals.connect(spider_error, signal=signals.spider_error)
process.crawl(crawler, max_articles=3)
process.start()
print(f"RESULT:{name}:{{count[0]}}:{{errors[0]}}")
'''
    try:
        r = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, text=True, timeout=60,
            cwd=CWD
        )
        found = False
        for line in r.stdout.strip().split('\n'):
            if line.startswith('RESULT:'):
                parts = line.split(':')
                results[name] = {'items': int(parts[2]), 'errors': int(parts[3])}
                print(f'  {name:25s} items={parts[2]:>4s}  errors={parts[3]}')
                found = True
                break
        if not found:
            stderr_short = r.stderr[:200].replace('\n', ' | ')
            results[name] = {'items': -1, 'errors': 0, 'reason': stderr_short}
            print(f'  {name:25s} items=  -1  CRASH: {stderr_short}')
    except subprocess.TimeoutExpired:
        results[name] = {'items': -2, 'errors': 0, 'reason': 'TIMEOUT'}
        print(f'  {name:25s} items=  -2  TIMEOUT')
    except Exception as e:
        results[name] = {'items': -3, 'errors': 0, 'reason': str(e)[:100]}
        print(f'  {name:25s} items=  -3  {e}')

print()
print('=' * 65)
print('  HEALTH CHECK SUMMARY')
print('=' * 65)
for name in spiders:
    r = results.get(name, {'items': -9})
    items = r['items']
    if items > 0:
        status = 'OK'
    elif items == 0:
        status = '0 items'
    elif items == -2:
        status = 'TIMEOUT'
    else:
        status = 'CRASH'
    detail = ''
    if 'reason' in r:
        detail = f' | {r["reason"][:80]}'
    elif 'errors' in r and r['errors'] > 0:
        detail = f' | {r["errors"]} download errors'
    print(f'  {status:10s} {name:25s} items={items:>4d}{detail}')

ok = sum(1 for r in results.values() if r.get('items', 0) > 0)
zero = sum(1 for r in results.values() if r.get('items', 0) == 0)
crash = sum(1 for r in results.values() if r.get('items', -1) < 0)
print(f'\n  Total: {len(spiders)} spiders | {ok} OK, {zero} no data, {crash} crashed')
