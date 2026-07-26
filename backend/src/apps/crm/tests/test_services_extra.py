"""Tests for crm domain services (CustomerValidationService, CustomerDomainService)."""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND = pathlib.Path(__file__).resolve().parents[4]
SRC_DOMAIN = BACKEND / "src" / "apps" / "crm" / "domain"


def _patch(src: str) -> str:
    return re.sub(r"^from \.\.?\S+ import .+", "# patched", src, flags=re.MULTILINE)


def _b64(s):
    return base64.b64encode(s.encode()).decode()


class TestCrmServicesExtra:
    def test_validation_services(self):
        ent_src = (SRC_DOMAIN / "entities.py").read_text(encoding="utf-8")
        svc_src = _patch((SRC_DOMAIN / "services.py").read_text(encoding="utf-8"))

        L = []
        A = L.append
        A("import sys,types,base64")
        for m in [
            "sqlalchemy",
            "sqlalchemy.orm",
            "supabase",
            "backend",
            "backend.core",
            "backend.core.auth",
            "backend.core.config",
            "anyio",
            "fastapi",
        ]:
            A(f"sys.modules.setdefault('{m}',types.ModuleType('{m}'))")
        A(
            f"ns_e={{'__name__':'e','__file__':'e'}}; exec(compile(base64.b64decode({repr(_b64(ent_src))}).decode(),'e','exec'),ns_e,ns_e)"
        )
        A(
            f"ns_s=dict(ns_e); ns_s.update({{'__name__':'s','__file__':'s'}}); exec(compile(base64.b64decode({repr(_b64(svc_src))}).decode(),'s','exec'),ns_s,ns_s)"
        )
        A("p=f=0; e=[]")
        A("def c(d,v): global p,f; (p:=p+1,print('  [OK]',d)) if v else (f:=f+1,e.append(d),print('  [FAIL]',d))")
        A("Cust=ns_e['Customer']; Cont=ns_e['Contact']; Cat=ns_e['CustomerCategory']")
        A("CVS=ns_s['CustomerValidationService']; CDS=ns_s['CustomerDomainService']")
        A("")

        # CustomerValidationService.validate_customer
        A("cu=Cust(name='Test'); c('validate valid', CVS.validate_customer(cu)==[])")
        A("cu2=Cust(name=''); c('validate empty name', '客户名称不能为空' in CVS.validate_customer(cu2))")
        A("cu3=Cust(name='t',email='bad'); c('validate bad email', '邮箱格式不正确' in CVS.validate_customer(cu3))")
        A("cu4=Cust(name='t',phone='abc'); c('validate bad phone', '电话格式不正确' in CVS.validate_customer(cu4))")
        A("cu5=Cust(name='t',phone='138-1234-5678'); c('validate good phone', CVS.validate_customer(cu5)==[])")
        A(
            "cu6=Cust(name='t',status='bad'); c('validate bad status', any('状态' in x for x in CVS.validate_customer(cu6)))"
        )

        # CustomerValidationService.validate_contact
        A("co=Cont(name='Joe',customer_id=1); c('validate_contact valid', CVS.validate_contact(co)==[])")
        A("co2=Cont(name=''); c('validate_contact empty name', '联系人姓名不能为空' in CVS.validate_contact(co2))")
        A(
            "co3=Cont(name='x',customer_id=0); c('validate_contact bad customer', '有效的客户' in CVS.validate_contact(co3)[0])"
        )

        # CustomerValidationService.validate_category
        A("cc=Cat(name='VIP'); c('validate_category valid', CVS.validate_category(cc)==[])")
        A("cc2=Cat(name=''); c('validate_category empty', '分类名称不能为空' in CVS.validate_category(cc2))")

        # CustomerDomainService.can_delete_category
        A("custs=[Cust(id=1,name='a',category_id=2),Cust(id=2,name='b')]")
        A(
            "c('can_delete_category has refs', CDS.can_delete_category(2,custs)==(False,'分类下还有 2 个客户，无法删除'))"
        )
        A("c('can_delete_category no refs', CDS.can_delete_category(99,[])==(True,''))")

        # CustomerDomainService.get_primary_contact
        A("contacts=[Cont(id=1,name='a'),Cont(id=2,name='b',is_primary=True),Cont(id=3,name='c')]")
        A("pri=CDS.get_primary_contact(contacts)")
        A("c('get_primary_contact found', pri is not None and pri.name=='b')")
        A("c('get_primary_contact none', CDS.get_primary_contact([]) is None)")

        # CustomerDomainService.can_deactivate_customer
        A("cu_act=Cust(name='t',status='active'); cu_inact=Cust(name='t',status='inactive')")
        A("c('can_deactivate active', CDS.can_deactivate_customer(cu_act,[])==(True,''))")
        A("c('can_deactivate inactive', CDS.can_deactivate_customer(cu_inact,[])==(False,'客户已经是停用状态'))")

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
