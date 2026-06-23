"""Tests for datacenter domain services (DataSourceValidationService, DataSourceService, DataTableService, SyncTaskService)."""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND = pathlib.Path(__file__).resolve().parents[3]
SRC_DOMAIN = BACKEND / "src" / "apps" / "datacenter" / "domain"


def _patch(src: str) -> str:
    return re.sub(r"^from \.\.?\S+ import .+", "# patched", src, flags=re.MULTILINE)


def _b64(s):
    return base64.b64encode(s.encode()).decode()


class TestDatacenterServicesExtra:
    def test_services(self):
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
            f"ns_vo=dict(ns_e); ns_vo.update({{'__name__':'vo','__file__':'vo'}}); exec(compile(base64.b64decode({repr(_b64(vo_src))}).decode(),'vo','exec'),ns_vo,ns_vo)"
        )
        A(
            f"ns_s=dict(ns_vo); ns_s.update({{'__name__':'s','__file__':'s'}}); exec(compile(base64.b64decode({repr(_b64(svc_src))}).decode(),'s','exec'),ns_s,ns_s)"
        )
        A("p=f=0; e=[]")
        A("def c(d,v): global p,f; (p:=p+1,print('  [OK]',d)) if v else (f:=f+1,e.append(d),print('  [FAIL]',d))")
        A("DS=ns_e['DataSource']; DSType=ns_e['DataSourceType']; DSTable=ns_e['DataTable']")
        A("DSTask=ns_e['DataSyncTask']; SyncStatus=ns_e['SyncStatus']")
        A("DSVS=ns_s['DataSourceValidationService']; DSS=ns_s['DataSourceService']")
        A("DTS=ns_s['DataTableService']; STS=ns_s['SyncTaskService']")
        A("")

        # DataSourceValidationService
        A(
            "c('validate_mysql_config valid', DSVS.validate_mysql_config({'host':'h','port':3306,'database':'d'})==(True,''))"
        )
        A("c('validate_mysql_config missing field', DSVS.validate_mysql_config({'host':'h'})[0]==False)")
        A(
            "c('validate_mysql_config bad port', DSVS.validate_mysql_config({'host':'h','port':0,'database':'d'})[0]==False)"
        )
        A("c('validate_api_config valid', DSVS.validate_api_config({'baseUrl':'https://api.test'})==(True,''))")
        A("c('validate_api_config missing', DSVS.validate_api_config({})[0]==False)")
        A("c('validate_api_config bad url', DSVS.validate_api_config({'baseUrl':'ftp://x'})[0]==False)")
        A("c('validate_file missing path', DSVS.validate_file_config({})[0]==False)")

        # DataSourceService
        A("ds_active=DS(name='x',is_active=True,config={'host':'h','port':3306,'database':'d'})")
        A("ds_off=DS(name='x',is_active=False)")
        A("ds_api=DS(name='x',is_active=True,config={'baseUrl':'https://api.test'},type=DSType.API)")
        A("c('can_sync active mysql', DSS.can_sync(ds_active)==(True,''))")
        A("c('can_sync inactive', DSS.can_sync(ds_off)==(False,'数据源未激活'))")
        A("c('can_sync no config', DSS.can_sync(DS(name='x',is_active=True))==(False,'数据源配置为空'))")
        # get_supported_types
        A("types=DSS.get_supported_types(); c('get_supported_types', 'mysql' in types and 'api' in types)")
        # build_connection_string
        A("c('build_conn_string', DSS.build_connection_string(ds_active).startswith('mysql+pymysql://'))")

        # DataTableService
        A("c('calculate_size_mb', abs(DTS.calculate_size_mb(1048576)-1.0)<0.01)")
        A("c('is_large_table true', DTS.is_large_table(2000000,1000000))")
        A("c('is_large_table false', not DTS.is_large_table(500000,1000000))")
        A("tbl=DSTable(name='t',columns=['a','b','c']); c('get_column_count', DTS.get_column_count(tbl)==3)")

        # SyncTaskService
        A(
            "task_ok=DSTask(status=SyncStatus.SUCCESS,records_synced=1000,start_time='2024-01-01T00:00:00',end_time='2024-01-01T00:00:10')"
        )
        A("task_fail=DSTask(status=SyncStatus.FAILED)")
        A("c('is_successful', STS.is_successful(task_ok) and not STS.is_successful(task_fail))")
        A("c('get_status_display success', STS.get_status_display(SyncStatus.SUCCESS)=='成功')")
        A("c('get_status_display pending', STS.get_status_display(SyncStatus.PENDING)=='等待中')")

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
