"""Crawler health check v4 — inline single-process, short timeouts."""
import os
import signal
import sys

sys.path.insert(0, '.')
os.environ['SCRAPY_SETTINGS_MODULE'] = 'beef_crawler.scrapy_spiders.beef_project.settings'
from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

spiders = [
    'bls', 'drovers', 'fegasacruz', 'globo_rural', 'inac',
    'infobae', 'la_nacion', 'meat_import_list', 'mla_au', 'moa_data',
    'mofcom_meat', 'mofcom_trade_remedy', 'nahs_cattle',
    'pfsc_analysis_report', 'rss_beef', 'scot_consultoria',
    'usda_fas', 'wechat_mp', 'yuhu_baiying'
]

results = {}

class Alarm(Exception):
    pass

def alarm_handler(signum, frame):
    raise Alarm()

signal.signal(signal.SIGALRM, alarm_handler)

for name in spiders:
    sys.stdout.flush()
    try:
        settings = get_project_settings()
        settings.set('LOG_LEVEL', 'ERROR')
        settings.set('ITEM_PIPELINES', {})
        settings.set('DOWNLOAD_TIMEOUT', 10)
        settings.set('DOWNLOAD_DELAY', 0.3)
        settings.set('CONCURRENT_REQUESTS', 1)
        settings.set('RETRY_TIMES', 0)
        settings.set('DOWNLOADER_MIDDLEWARES', {})  # strip retry middleware to avoid bls crash
        
        count = [0]
        errors = [0]
        err_msg = ['']
        
        def item_scraped(item, response, spider):
            count[0] += 1
        
        def spider_error(failure, response, spider):
            errors[0] += 1
            if not err_msg[0]:
                err_msg[0] = str(failure.value)[:80]
        
        process = CrawlerProcess(settings)
        crawler = process.create_crawler(name)
        crawler.signals.connect(item_scraped, signal=signals.item_scraped)
        crawler.signals.connect(spider_error, signal=signals.spider_error)
        process.crawl(crawler, max_articles=2)
        
        signal.alarm(45)  # 45 second timeout per spider
        try:
            process.start()
        except Alarm:
            pass
        finally:
            signal.alarm(0)
        
        if count[0] > 0:
            status = 'OK'
        elif errors[0] > 0:
            status = 'ERR'
        else:
            status = 'ZERO'
        
        detail = f'errors={errors[0]}'
        if err_msg[0]:
            detail += f' | {err_msg[0][:60]}'
        print(f'[{status:5s}] {name:25s} items={count[0]:>3d}  {detail}')
        results[name] = {'items': count[0], 'errors': errors[0], 'msg': err_msg[0]}
        
    except Alarm:
        results[name] = {'items': -2, 'errors': 0, 'msg': 'TIMEOUT(45s)'}
        print(f'[TIME ] {name:25s} TIMEOUT')
    except Exception as e:
        results[name] = {'items': -1, 'errors': 0, 'msg': str(e)[:120]}
        print(f'[CRASH] {name:25s} {str(e)[:80]}')

# Summary
print()
print('=' * 65)
print('  HEALTH CHECK SUMMARY')
print('=' * 65)
ok = zero = err = timeout = 0
for name in spiders:
    r = results.get(name, {'items': -9})
    if r['items'] > 0:
        ok += 1
    elif r['items'] == 0:
        zero += 1
    elif r['items'] == -2:
        timeout += 1
    else:
        err += 1
print(f'  19 个爬虫 | {ok} OK  {zero} 0-items  {timeout} timeout  {err} crash')

if zero + timeout + err > 0:
    print()
    print('--- 需修复的爬虫 ---')
    for name in spiders:
        r = results[name]
        if r['items'] <= 0:
            print(f'  [{name}] items={r["items"]} errors={r["errors"]} msg={r["msg"][:100]}')
else:
    print()
    print('  All 19 spiders OK!')
