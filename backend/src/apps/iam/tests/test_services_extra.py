"""Missing tests for iam domain services (FieldPermDomainService, AuthService).

Strategy: stub sys.modules → base64-encode source → exec in subprocess.
Avoids all relative-import / package-resolution issues.
"""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

# tests/apps/iam/test_services_extra.py
# parents[0]=iam, [1]=apps, [2]=tests, [3]=backend
BACKEND = pathlib.Path(__file__).resolve().parents[4]
SRC_DOMAIN = BACKEND / "src" / "apps" / "iam" / "domain"


def _read(name: str) -> str:
    return (SRC_DOMAIN / name).read_text(encoding="utf-8")


def _patch_relative_imports(src: str) -> str:
    """Comment out all relative-import lines (from ..xxx / from .xxx)."""
    # 匹配 from ..foo.bar import X 或 from .foo import X
    src = re.sub(
        r"^from \.\.?\S+ import .+",
        "# patched: relative import removed",
        src,
        flags=re.MULTILINE,
    )
    return src


def _build_script() -> str:
    # Read & patch sources
    entities_src = _read("entities.py")  # stdlib only
    value_objects_src = _read("value_objects.py")  # stdlib only (usually)
    repos_src = _patch_relative_imports(_read("repositories.py"))
    services_src = _patch_relative_imports(_read("services.py"))

    b64 = {
        "ent": base64.b64encode(entities_src.encode()).decode(),
        "vo": base64.b64encode(value_objects_src.encode()).decode(),
        "r": base64.b64encode(repos_src.encode()).decode(),
        "svc": base64.b64encode(services_src.encode()).decode(),
    }

    L = []
    A = L.append

    A("import sys, types, traceback, base64")
    A("")
    A("# ── Stub ALL possibly-imported modules ─────────────────────")
    stubs = [
        "sqlalchemy",
        "sqlalchemy.orm",
        "supabase",
        "supabase._async",
        "sqlalchemy.ext",
        "sqlalchemy.ext.declarative",
        "sqlalchemy.dialects",
        "sqlalchemy.orm.decl_api",
        "anyio",
        "fastapi",
        "fastapi.security",
        "jwt",
        "jose",
        "jose.jwt",
        "backend",
        "backend.src.shared.core.auth",
        "backend.src.shared.core.config",
        "backend.src.shared.core.errors",
        "backend.src.shared.core.database",
        "backend.src.shared.core.cache",
        "backend.src.shared.core.events",
        "backend.src.shared.core.tasks",
    ]
    for mod in stubs:
        A(f"sys.modules.setdefault('{mod}', types.ModuleType('{mod}'))")
    A("")

    # backend.src.shared.core.auth stub
    A("_auth = sys.modules['backend.src.shared.core.auth']")
    A("_auth.get_current_user  = lambda *a, **kw: None")
    A("_auth.get_optional_user = lambda *a, **kw: None")
    A("")

    # backend.src.shared.core.config stub
    A("_cfg = sys.modules['backend.src.shared.core.config']")
    A("class _Settings:")
    A('    SUPABASE_URL       = "x"')
    A('    SUPABASE_KEY       = "x"')
    A('    SUPABASE_SERVICE_KEY = "x"')
    A('    DATABASE_URL        = "sqlite:///:memory:"')
    A('    APP_ENV            = "testing"')
    A('    JWT_SECRET         = "x"')
    A('    JWT_ALGORITHM      = "HS256"')
    A("_cfg.Settings = _Settings")
    A("_cfg.settings = _Settings()")
    A("")

    # fastapi stub
    A("_fa = sys.modules['fastapi']")
    A("class _R:")
    A("    def get(self,    *a, **kw): return lambda f: f")
    A("    def post(self,   *a, **kw): return lambda f: f")
    A("    def put(self,    *a, **kw): return lambda f: f")
    A("    def delete(self, *a, **kw): return lambda f: f")
    A("    def include_router(self, *a, **kw): pass")
    A("_fa.APIRouter    = _R")
    A("_fa.Depends      = lambda x: x")
    A("_fa.HTTPException = type('_HE', (Exception,), {})")
    A("_fa.Query         = lambda *a, **kw: None")
    A("_fa.Path          = lambda *a, **kw: None")
    A("_fa.Security      = lambda *a, **kw: None")
    A("")

    # jose/jwt stub (AuthService uses它做 JWT)
    A("_jwt = sys.modules['jose.jwt']")
    A("def _encode(payload, secret, algorithm, **kw): return 'fake.jwt.token'")
    A("def _decode(token, secret, algorithms, **kw): return {'sub':'t','exp':9999999999}")
    A("_jwt.encode = _encode")
    A("_jwt.decode = _decode")
    A("")

    # PyJWT (jwt) stub — 适配 `import jwt as _jwt` 风格的源代码
    A("_pjwt = sys.modules['jwt']")
    A("class _PyJWTError(Exception):")
    A("    pass")
    A("_pjwt.PyJWTError = _PyJWTError")
    A("_pjwt.encode = _encode")
    A("_pjwt.decode = _decode")
    A("")

    # ── Exec entities.py ─────────────
    A("# ── Exec entities.py (stdlib only) ──────────────────────────")
    A(f"_E_B64 = {repr(b64['ent'])}")
    A("_src = base64.b64decode(_E_B64).decode('utf-8')")
    A("ns_ent = {'__name__': 'entities.py', '__file__': 'entities.py'}")
    A("exec(compile(_src, 'entities.py', 'exec'), ns_ent, ns_ent)")
    A("")

    # ── Exec value_objects.py ─────────
    A("# ── Exec value_objects.py ───────────────────────────────────")
    A(f"_VO_B64 = {repr(b64['vo'])}")
    A("_src = base64.b64decode(_VO_B64).decode('utf-8')")
    A("ns_vo = {'__name__': 'value_objects.py', '__file__': 'value_objects.py'}")
    A("exec(compile(_src, 'value_objects.py', 'exec'), ns_vo, ns_vo)")
    A("")

    # ── Exec repositories.py (patched, with entities+vo ns) ───────
    A("# ── Exec repositories.py (patched) ──────────────────────────")
    A(f"_R_B64 = {repr(b64['r'])}")
    A("_src = base64.b64decode(_R_B64).decode('utf-8')")
    A("ns_r = dict(ns_ent)")
    A("ns_r.update(ns_vo)")
    A("ns_r['__name__'] = 'repositories.py'")
    A("ns_r['__file__'] = 'repositories.py'")
    A("# SQLAlchemy Base stub (repos may reference it)")
    A("class _Base: pass")
    A("ns_r['Base'] = _Base")
    A("exec(compile(_src, 'repositories.py', 'exec'), ns_r, ns_r)")
    A("")

    # ── Exec services.py (patched, with all namespaces) ───────────
    A("# ── Exec services.py (patched) ─────────────────────────────")
    A(f"_S_B64 = {repr(b64['svc'])}")
    A("_src = base64.b64decode(_S_B64).decode('utf-8')")
    A("ns_svc = dict(ns_ent)")
    A("ns_svc.update(ns_vo)")
    A("ns_svc.update(ns_r)")
    A("ns_svc['__name__'] = 'services.py'")
    A("ns_svc['__file__'] = 'services.py'")
    A("# Stub repo classes that services.py references as type hints")
    A("class _SR: pass")
    A("for _n in ['UserRepository','RoleRepository','PermissionRepository',")
    A("             'FieldPermissionRepository','ApiPermissionRepository','UserRoleRepository']:")
    A("    ns_svc[_n] = _SR")
    A("exec(compile(_src, 'services.py', 'exec'), ns_svc, ns_svc)")
    A("")

    # ── Tests ──────────────────────────
    A("# ── Tests ────────────────────────────────────────────────────")
    A("passed = 0")
    A("failed = 0")
    A("errors = []")
    A("")
    A("def check(desc, cond):")
    A("    global passed, failed")
    A("    if cond:")
    A("        passed += 1")
    A("        print('  [OK]  ' + desc)")
    A("    else:")
    A("        failed += 1")
    A("        errors.append(desc)")
    A("        print('  [FAIL]  ' + desc)")
    A("")

    # FieldPermDomainService
    A("FP   = ns_ent['FieldPerm']")
    A("FPDS = ns_svc['FieldPermDomainService']")
    A("")

    A("# merge_permissions")
    A("check('FPDS.merge_permissions single hidden',")
    A("      FPDS.merge_permissions([FP('x','f1','1',0)]) == {'f1': 0})")
    A("check('FPDS.merge_permissions multi',")
    A("      FPDS.merge_permissions([FP('x','f1','1',1),FP('x','f2','1',2)]) == {'f1':1,'f2':2})")
    A("check('FPDS.merge_permissions max',")
    A("      FPDS.merge_permissions([FP('x','f','1',1),FP('x','f','2',2)]) == {'f': 2})")
    A("check('FPDS.merge_permissions empty', FPDS.merge_permissions([]) == {})")
    A("")

    A("# filter_editable_fields")
    A("check('FPDS.filter_editable basic',")
    A("      FPDS.filter_editable_fields({'price':2,'title':1,'id':0}) == ['price'])")
    A("check('FPDS.filter_editable none',")
    A("      FPDS.filter_editable_fields({'price':0,'title':1}) == [])")
    A("")

    A("# filter_readonly_fields")
    A("check('FPDS.filter_readonly basic',")
    A("      FPDS.filter_readonly_fields({'price':1,'title':2,'id':0}) == ['price'])")
    A("")

    A("# filter_hidden_fields")
    A("check('FPDS.filter_hidden basic',")
    A("      FPDS.filter_hidden_fields({'price':0,'title':1,'id':2}) == ['price'])")
    A("")

    A("# apply_permissions_to_columns")
    A("cols = [{'field':'price','label':'价格'},{'field':'title','label':'标题'},{'field':'id','label':'ID'}]")
    A("result = FPDS.apply_permissions_to_columns(cols, {'price':2,'title':1,'id':0})")
    A("keys = [c['field'] for c in result]")
    A("check('FPDS.apply_permissions removes hidden', 'id' not in keys and 'price' in keys)")
    A("")

    # AuthService
    A("U    = ns_ent['User']")
    A("ASvc = ns_svc['AuthService']")
    A("from datetime import timedelta")
    A("")
    A("u = U(username='t', email='t@t.com')")
    A("u.set_password('secret')")
    A("check('AuthService.set+verify', u.verify_password('secret') is True)")
    A("check('AuthService.verify wrong', u.verify_password('wrong') is False)")
    A("")
    A("tok = ASvc.generate_token(u, expires_delta=timedelta(hours=1))")
    A("check('AuthService.gen_token is str', isinstance(tok, str) and len(tok) > 5)")
    A("# JWT is stubbed — validate_token returns fake payload")
    A("payload = ASvc.validate_token(tok)")
    A("check('AuthService.validate_token stubbed', payload is not None)")
    A("")

    # Summary
    A("print('')")
    A("print(f'  Result: {passed} passed, {failed} failed')")
    A("if errors:")
    A("    print('  Failures:')")
    A("    for e in errors:")
    A("        print('    - ' + e)")
    A("sys.exit(0 if failed == 0 else 1)")

    return "\n".join(L)


class TestIamServicesExtra:
    def test_field_perm_domain_service(self):
        script = _build_script()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(script)
            path = f.name

        try:
            result = subprocess.run(
                [sys.executable, path],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=str(BACKEND),
            )
            if result.stdout.strip():
                print(result.stdout)
            if result.returncode != 0:
                print("SUBPROCESS STDERR:")
                print(result.stderr)
            assert result.returncode == 0, (
                f"Subprocess failed (rc={result.returncode}):\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
            )
        finally:
            with contextlib.suppress(OSError):
                os.unlink(path)
