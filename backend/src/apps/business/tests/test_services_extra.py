"""Tests for business domain services (BreakEvenCalculationService)."""

import base64
import contextlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND = pathlib.Path(__file__).resolve().parents[4]
SRC_DOMAIN = BACKEND / "src" / "apps" / "business" / "domain"


def _patch(src: str) -> str:
    return re.sub(r"^from \.\.?\S+ import .+", "# patched", src, flags=re.MULTILINE)


def _b64(s):
    return base64.b64encode(s.encode()).decode()


class TestBusinessServicesExtra:
    def test_break_even_calculation(self):
        # business/services.py has NO relative imports — only stdlib dataclass
        svc_src = (SRC_DOMAIN / "services.py").read_text(encoding="utf-8")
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
            f"ns={{'__name__':'s','__file__':'s'}}; exec(compile(base64.b64decode({repr(_b64(svc_src))}).decode(),'s','exec'),ns,ns)"
        )
        A("p=f=0; e=[]")
        A("def c(d,v): global p,f; (p:=p+1,print('  [OK]',d)) if v else (f:=f+1,e.append(d),print('  [FAIL]',d))")
        A("BP=ns['BreakEvenCalculationParams']; BCS=ns['BreakEvenCalculationService']")
        A("")
        # Test with default params
        A("params=BP()")
        A("r=BCS().calculate(params)")
        A("c('result has intermediate', hasattr(r,'intermediate'))")
        A("c('result has fund_cost', hasattr(r,'fund_cost'))")
        A("c('result has margin', hasattr(r,'margin'))")
        A("c('result has profit', hasattr(r,'profit'))")
        A("c('result has total_cost', hasattr(r,'total_cost'))")
        A("c('result has break_even_point', hasattr(r,'break_even_point'))")
        A("c('result has profit_margin', hasattr(r,'profit_margin'))")
        # fund_cost fields
        A("fc=r.fund_cost")
        A("c('fund_cost advance_fund_cost >= 0', fc.advance_fund_cost >= 0)")
        A("c('fund_cost final_fund_cost >= 0', fc.final_fund_cost >= 0)")
        A("c('fund_cost total_fund_cost >= 0', fc.total_fund_cost >= 0)")
        # margin fields
        A("m=r.margin")
        A("c('margin joint_margin >= 0', m.joint_margin >= 0)")
        A("c('margin entrusted_margin >= 0', m.entrusted_margin >= 0)")
        # profit fields
        A("p2=r.profit")
        A("c('profit operating_income >= 0', p2.operating_income >= 0)")
        A("c('profit total_income >= 0', p2.total_income >= 0)")
        # Custom params
        A("params2=BP(unit_price=100000, quantity=10, daily_interest_rate=0.0002)")
        A("r2=BCS().calculate(params2)")
        A("c('custom params works', r2.total_cost >= 0)")
        # DTO to_dict
        A("c('result to_dict', isinstance(r.to_dict(), dict))")
        A("c('result to_dict has keys', 'break_even_point' in r.to_dict() and 'fund_cost' in r.to_dict())")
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
