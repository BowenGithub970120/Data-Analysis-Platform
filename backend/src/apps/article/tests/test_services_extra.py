"""Tests for article domain services (ArticleService, ArticleVersionService, ArticleCategoryService)."""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND = pathlib.Path(__file__).resolve().parents[4]
SRC_DOMAIN = BACKEND / "src" / "apps" / "article" / "domain"


def _patch(src: str) -> str:
    return re.sub(r"^from \.\.?\S+ import .+", "# patched", src, flags=re.MULTILINE)


def _b64(s):
    return base64.b64encode(s.encode()).decode()


class TestArticleServicesExtra:
    def test_all_services(self):
        ent_src = (SRC_DOMAIN / "entities.py").read_text(encoding="utf-8")
        svc_src = _patch((SRC_DOMAIN / "services.py").read_text(encoding="utf-8"))

        L = []
        A = L.append
        A("import sys,types,base64")
        A(
            "for m in ['sqlalchemy','sqlalchemy.orm','supabase','backend','backend.core','backend.core.auth','backend.core.config','anyio','fastapi']:"
        )
        A("    sys.modules.setdefault(m,types.ModuleType(m))")
        A(
            f"ns_e={{'__name__':'e','__file__':'e'}}; exec(compile(base64.b64decode({repr(_b64(ent_src))}).decode(),'e','exec'),ns_e,ns_e)"
        )
        A(
            f"ns_s=dict(ns_e); ns_s.update({{'__name__':'s','__file__':'s'}}); exec(compile(base64.b64decode({repr(_b64(svc_src))}).decode(),'s','exec'),ns_s,ns_s)"
        )
        A("p=f=0; e=[]")
        A("def c(d,v): global p,f; (p:=p+1,print('  [OK]',d)) if v else (f:=f+1,e.append(d),print('  [FAIL]',d))")
        A("A=ns_e['Article']; AV=ns_e['ArticleVersion']; AC=ns_e['ArticleCategory']")
        A("AS=ns_s['ArticleService']; AVS=ns_s['ArticleVersionService']; ACS=ns_s['ArticleCategoryService']")
        A("")
        # ArticleService
        A("a=A(); c('validate_article empty title', AS.validate_article(a)==(False,'标题不能为空'))")
        A("a.title='t'; a.content='c'; c('validate_article valid', AS.validate_article(a)==(True,''))")
        A("a.status='bad'; c('validate_article bad status', AS.validate_article(a)[0]==False)")
        A("a.status='draft'")
        A("c('can_publish draft', AS.can_publish(a)==(True,''))")
        A("a.status='published'; c('can_publish already published', AS.can_publish(a)==(False,'文章已发布'))")
        A("a.status='draft'; a.title=''; c('can_publish no title', AS.can_publish(a)==(False,'标题不能为空'))")
        A("a.title='t'; a.content=''; c('can_publish no content', AS.can_publish(a)==(False,'内容不能为空'))")
        A("c('generate_summary empty', AS.generate_summary('')=='')")
        A("c('generate_summary short', AS.generate_summary('hello')=='hello')")
        A("c('generate_summary long', AS.generate_summary('x'*300,50).endswith('...'))")
        A("c('generate_summary html strip', 'html' not in AS.generate_summary('<p>test</p>'))")
        A("c('extract_tags', AS.extract_tags('test')==[])")
        A("c('calculate_read_time empty', AS.calculate_read_time('')==0)")
        A("c('calculate_read_time normal', AS.calculate_read_time('x'*1000,500)==2)")
        A("c('calculate_read_time min 1', AS.calculate_read_time('x'*100,500)==1)")
        # ArticleVersionService
        A("a.content='save me'; a.id='abc'")
        A("v=AVS.create_version(a,'user','desc')")
        A("c('create_version content', v.content=='save me')")
        A("c('create_version changed_by', v.changed_by=='user')")
        A("c('create_version desc', v.change_description=='desc')")
        A("c('create_version article_id', v.article_id=='abc')")
        # ArticleCategoryService
        A("cat=AC(name='test'); c('validate_category valid', ACS.validate_category(cat)==(True,''))")
        A("cat.name=''; c('validate_category empty', ACS.validate_category(cat)==(False,'分类名称不能为空'))")
        A("cat.name='t'; cat.enabled=True")
        A("c('can_delete enabled', ACS.can_delete(cat)==(True,''))")
        A("cat.enabled=False; c('can_delete disabled', ACS.can_delete(cat)==(False,'分类已禁用'))")
        A(
            "c1=AC(id=1,name='p'); c2=AC(id=2,name='c1',parent_id=1); c3=AC(id=3,name='c2',parent_id=1); c4=AC(id=4,name='o',parent_id=2)"
        )
        A("subs=ACS.get_subcategories(1,[c1,c2,c3,c4]); c('get_subcategories count', len(subs)==2)")
        A("c('get_subcategories names', {s.name for s in subs}=={'c1','c2'})")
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
