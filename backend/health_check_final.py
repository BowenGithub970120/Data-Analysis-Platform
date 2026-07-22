"""Crawler health check — multiprocessing with timeout, simple and reliable."""
import multiprocessing
import os
import sys
import time

spiders = [
    'bls', 'drovers', 'fegasacruz', 'globo_rural', 'inac',
    'infobae', 'la_nacion', 'meat_import_list', 'mla_au', 'moa_data',
    'mofcom_meat', 'mofcom_trade_remedy', 'nahs_cattle',
    'pfsc_analysis_report', 'rss_beef', 'scot_consultoria',
    'usda_fas', 'wechat_mp', 'yuhu_baiying'
]

def run_one_in_process(name, queue):
    """Top-level entry for multiprocessing."""
    queue.put(run_one(name))


def run_one(name):
    """Run a single spider and return (name, items, errors, msg)."""
    try:
        sys.path.insert(0, '.')
        os.environ['SCRAPY_SETTINGS_MODULE'] = 'beef_crawler.scrapy_spiders.beef_project.settings'
        from scrapy import signals
        from scrapy.crawler import CrawlerProcess
        from scrapy.utils.project import get_project_settings

        settings = get_project_settings()
        settings.set('LOG_LEVEL', 'ERROR')
        settings.set('ITEM_PIPELINES', {})
        settings.set('DOWNLOAD_TIMEOUT', 10)
        settings.set('DOWNLOAD_DELAY', 0.3)
        settings.set('CONCURRENT_REQUESTS', 1)
        settings.set('RETRY_TIMES', 0)
        settings.set('DOWNLOADER_MIDDLEWARES', {})

        count = [0]
        errors = [0]
        err_msg = ['']

        def item_scraped(item, response, spider):
            count[0] += 1

        def spider_error(failure, response, spider):
            errors[0] += 1
            if not err_msg[0]:
                err_msg[0] = str(failure.value)[:120]

        process = CrawlerProcess(settings)
        crawler = process.create_crawler(name)
        crawler.signals.connect(item_scraped, signal=signals.item_scraped)
        crawler.signals.connect(spider_error, signal=signals.spider_error)
        process.crawl(crawler, max_articles=2)
        process.start()

        return (name, count[0], errors[0], err_msg[0])
    except Exception as e:
        return (name, -1, 0, str(e)[:120])


def main():
    results = {}
    max_time = 45  # seconds per spider

    for i, name in enumerate(spiders):
        sys.stdout.write(f'[{i+1}/{len(spiders)}] {name:25s} ... ')
        sys.stdout.flush()
        t0 = time.time()

        ctx = multiprocessing.get_context('spawn')
        queue = ctx.Queue()
        p = ctx.Process(target=run_one_in_process, args=(name, queue))
        p.start()
        p.join(max_time)

        if p.is_alive():
            p.terminate()
            p.join(5)
            elapsed = time.time() - t0
            sys.stdout.write(f'TIMEOUT ({elapsed:.0f}s)\n')
            results[name] = {'items': -2, 'errors': 0, 'msg': f'TIMEOUT({max_time}s)'}
        elif not queue.empty():
            n, items, errors, msg = queue.get()
            elapsed = time.time() - t0
            sys.stdout.write(f'items={items:>3d}  errors={errors}  ({elapsed:.0f}s)\n')
            results[name] = {'items': items, 'errors': errors, 'msg': msg}
        else:
            elapsed = time.time() - t0
            sys.stdout.write(f'CRASH no result ({elapsed:.0f}s)\n')
            results[name] = {'items': -1, 'errors': 0, 'msg': 'No result from subprocess'}

    # Summary
    print()
    print('=' * 70)
    print('  CRAWLER HEALTH CHECK RESULTS')
    print('=' * 70)
    ok = zero = err = timeout = 0
    for name in spiders:
        r = results[name]
        items = r['items']
        if items > 0:
            ok += 1
            icon = '✅'
        elif items == 0:
            zero += 1
            icon = '⚠️ '
        elif items == -2:
            timeout += 1
            icon = '⏱ '
        else:
            err += 1
            icon = '❌'
        detail = f'errors={r["errors"]}'
        if r.get('msg'):
            detail += f' | {r["msg"][:70]}'
        print(f'  {icon} {name:25s} items={items:>3d}  {detail}')

    print(f'\n  合计: {len(spiders)} 爬虫 | {ok} 正常  {zero} 无数据  {timeout} 超时  {err} 崩溃')

    if zero + timeout + err > 0:
        print('\n--- 需修复 ---')
        for name in spiders:
            r = results[name]
            if r['items'] <= 0:
                print(f'  [{name}] items={r["items"]} errors={r["errors"]} | {r["msg"][:100]}')

if __name__ == '__main__':
    main()
