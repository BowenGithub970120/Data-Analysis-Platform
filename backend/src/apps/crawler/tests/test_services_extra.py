"""Tests for crawler domain services (ArticleFilterService, CrawlTaskService, DataSourceService only)."""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND = pathlib.Path(__file__).resolve().parents[4]
SRC_DOMAIN = BACKEND / "src" / "apps" / "crawler" / "domain"


def _patch(src: str) -> str:
    return re.sub(r"^from \.\.?\S+ import .+", "# patched", src, flags=re.MULTILINE)


def _b64(s):
    return base64.b64encode(s.encode()).decode()


class TestCrawlerServicesExtra:
    def test_simple_services(self):
        ent_src = (SRC_DOMAIN / "entities.py").read_text(encoding="utf-8")
        vo_src = (SRC_DOMAIN / "value_objects.py").read_text(encoding="utf-8")
        svc_src = _patch((SRC_DOMAIN / "services.py").read_text(encoding="utf-8"))

        L = []
        A = L.append
        A("import sys,types,base64")
        for m in [
            "sqlalchemy",
            "sqlalchemy.orm",
            "supabase",
            "backend",
            "backend.src.shared.core.auth",
            "backend.src.shared.core.config",
            "anyio",
            "fastapi",
            "backend.src.apps.business_crawler",
            "backend.src.apps.business_crawler.config",
            "backend.src.apps.business_crawler.scheduler",
            "backend.utils",
            "backend.src.shared.common.db_path",
        ]:
            A(f"sys.modules.setdefault('{m}',types.ModuleType('{m}'))")

        A(
            f"ns_e={{'__name__':'e','__file__':'e'}}; exec(compile(base64.b64decode({repr(_b64(ent_src))}).decode(),'e','exec'),ns_e,ns_e)"
        )
        A(
            f"ns_vo=dict(ns_e); ns_vo.update({{'__name__':'vo','__file__':'vo'}}); exec(compile(base64.b64decode({repr(_b64(vo_src))}).decode(),'vo','exec'),ns_vo,ns_vo)"
        )
        A(
            f"ns_s=dict(ns_vo); ns_s.update({{'__name__':'s','__file__':'s'}}); exec(compile(base64.b64decode({repr(_b64(svc_src))}).decode(),'s','exec'),ns_s,ns_s)"
        )
        A("p=f=0; e=[]")
        A("def c(d,v): global p,f; (p:=p+1,print('  [OK]',d)) if v else (f:=f+1,e.append(d),print('  [FAIL]',d))")
        A("Art=ns_e['Article']; Task=ns_e['CrawlTask']; DS=ns_e['DataSource']; FC=ns_vo['FilterCriteria']")
        A("AFS=ns_s['ArticleFilterService']; CTS=ns_s['CrawlTaskService']; DSS=ns_s['DataSourceService']")
        A("")

        # ArticleFilterService - deduplicate by url
        A(
            "a1=Art(title='a1',content='hello world',url='u1'); a2=Art(title='a2',content='hi',url='u2'); a3=Art(title='a3',url='u1')"
        )
        A("dedup=AFS.deduplicate_articles([a1,a2,a3]); c('deduplicate', len(dedup)==2)")
        A("")
        # ArticleFilterService - filter by keywords
        A("crit=FC(keywords=['hello']); filtered=AFS.filter_articles([a1,a2],crit)")
        A("c('filter by keyword', len(filtered)==1 and filtered[0].title=='a1')")

        # CrawlTaskService
        A("t=Task(name='test',source='web'); c('validate_task valid', CTS.validate_task(t)==(True,''))")
        A("t2=Task(name=''); c('validate_task no name', CTS.validate_task(t2)==(False,'任务名称不能为空'))")
        A("t3=Task(name='t',status='done')")
        A("c('validate_task bad status', CTS.validate_task(t3)[0]==False)")
        A("t4=Task(name='t',source='w',status='pending'); c('can_start pending', CTS.can_start(t4)==(True,''))")
        A(
            "t5=Task(name='t',source='w',status='running'); c('can_start running', CTS.can_start(t5)==(False,'任务正在运行中'))"
        )
        A(
            "t6=Task(name='t',source='w',status='completed'); c('can_start completed', CTS.can_start(t6)==(False,'任务已完成'))"
        )

        # DataSourceService
        A("ds=DS(name='x',url='http://test',source_type='web',enabled=True)")
        A("c('validate_source valid', DSS.validate_source(ds)==(True,''))")
        A("ds2=DS(name=''); c('validate_source no name', DSS.validate_source(ds2)==(False,'数据源名称不能为空'))")
        A("ds3=DS(name='x',url='http://x',enabled=True); c('is_enabled true', DSS.is_enabled(ds3))")
        A("ds4=DS(name='x',url='http://x',enabled=False); c('is_enabled false', not DSS.is_enabled(ds4))")

        A("print();print(f'  Result: {p} passed, {f} failed')")
        A("if e:\n    print('  Failures:')\n    for x in e: print('    -',x)")
        A("sys.exit(1 if f else 0)")

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write("\n".join(L))
            path = f.name
        try:
            r = subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=60, cwd=str(BACKEND))
            print(r.stdout)
            if r.returncode:
                print("STDERR:", r.stderr)
            assert r.returncode == 0, f"Failed rc={r.returncode}\n{r.stderr}"
        finally:
            with contextlib.suppress(OSError):
                os.unlink(path)
