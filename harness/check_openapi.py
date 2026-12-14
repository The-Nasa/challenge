"""Harness Check: OpenAPI 3.1 Spec Validator & Live FastAPI Contract Conformance.

1. Validates every specs/01-services/<svc>/openapi.yaml (valid YAML, OpenAPI 3.x,
   info, paths, mandatory /healthz and /readyz probes).
2. With --compare-code, introspects each implemented FastAPI app in an isolated
   subprocess and verifies 100% of contracted (METHOD, PATH) pairs exist in code.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
PARAM_RE = re.compile(r"\{[^}]+\}")


def _normalize_path(path: str) -> str:
    # Normalize parameter names (e.g. {event_id} vs {id}) and trailing slashes
    normalized = PARAM_RE.sub("{}", path.strip())
    if normalized != "/" and normalized.endswith("/"):
        normalized = normalized[:-1]
    return normalized


def _extract_operations(spec_dict: dict) -> set[tuple[str, str]]:
    ops: set[tuple[str, str]] = set()
    for path, methods in (spec_dict.get("paths") or {}).items():
        if not isinstance(methods, dict):
            continue
        for method in methods:
            m = method.lower()
            if m in HTTP_METHODS:
                ops.add((m.upper(), _normalize_path(path)))
    return ops


def _find_service_python(service_dir: Path) -> str:
    candidates = [
        service_dir / ".venv" / "Scripts" / "python.exe",
        service_dir / ".venv" / "bin" / "python",
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return sys.executable


def _extract_live_openapi(service_dir: Path) -> tuple[dict | None, str | None]:
    python_exe = _find_service_python(service_dir)
    code = (
        "import json, os, sys; "
        "os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:'); "
        "os.environ.setdefault('JWT_SECRET_KEY', 'harness-contract-check-secret-0123456789'); "
        "os.environ.setdefault('INTERNAL_SERVICE_TOKEN', 'harness-internal-token'); "
        "from app.main import app; "
        "print(json.dumps(app.openapi()))"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(service_dir)
    proc = subprocess.run(
        [python_exe, "-c", code],
        cwd=str(service_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return None, (proc.stderr or proc.stdout).strip()[-1000:]
    try:
        # Take the last JSON line in case startup logs printed to stdout
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        return json.loads(lines[-1]), None
    except Exception as exc:
        return None, f"No se pudo parsear app.openapi(): {exc}"


def run_check(root: Path = ROOT, compare_code: bool = False) -> dict:
    services_spec_root = root / "specs" / "01-services"
    if not services_spec_root.exists():
        return {
            "check": "openapi",
            "passed": False,
            "errors": ["Falta directorio specs/01-services/"],
            "services": [],
        }

    spec_files = sorted(services_spec_root.glob("*/openapi.yaml"))
    if not spec_files:
        return {
            "check": "openapi",
            "passed": False,
            "errors": ["No se encontraron contratos openapi.yaml en specs/01-services/*/"],
            "services": [],
        }

    service_results: list[dict] = []
    all_errors: list[str] = []

    for spec_path in spec_files:
        svc_name = spec_path.parent.name
        svc_errors: list[str] = []
        try:
            spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        except Exception as exc:
            svc_errors.append(f"YAML inválido en {spec_path.relative_to(root).as_posix()}: {exc}")
            service_results.append({"service": svc_name, "passed": False, "errors": svc_errors})
            all_errors.extend(svc_errors)
            continue

        if not isinstance(spec, dict):
            svc_errors.append("El documento OpenAPI debe ser un objeto YAML")
        else:
            version = str(spec.get("openapi", ""))
            if not (version.startswith("3.1") or version.startswith("3.0")):
                svc_errors.append(f"Versión OpenAPI inválida: '{version}' (esperada 3.1.x o 3.0.x)")
            info = spec.get("info") or {}
            if not info.get("title") or not info.get("version"):
                svc_errors.append("Falta info.title o info.version en openapi.yaml")
            spec_ops = _extract_operations(spec)
            if not spec_ops:
                svc_errors.append("No hay endpoints definidos en paths")
            for required_probe in (("GET", "/healthz"), ("GET", "/readyz")):
                if required_probe not in spec_ops:
                    svc_errors.append(f"Falta sonda obligatoria {required_probe[0]} {required_probe[1]} en openapi.yaml")

            # Verify companion SPEC.md and DATA_MODEL.md exist for each microservice
            for companion in ("SPEC.md", "DATA_MODEL.md"):
                if not (spec_path.parent / companion).exists():
                    svc_errors.append(f"Falta especificación obligatoria specs/01-services/{svc_name}/{companion}")

            missing_in_code: list[str] = []
            if compare_code and not svc_errors:
                svc_dir = root / "services" / svc_name
                if not (svc_dir / "app" / "main.py").exists():
                    svc_errors.append(f"No existe implementación services/{svc_name}/app/main.py")
                else:
                    live_spec, err = _extract_live_openapi(svc_dir)
                    if err or live_spec is None:
                        svc_errors.append(f"Error cargando FastAPI de {svc_name}: {err}")
                    else:
                        live_ops = _extract_operations(live_spec)
                        for op in sorted(spec_ops - live_ops):
                            missing_in_code.append(f"{op[0]} {op[1]}")
                        if missing_in_code:
                            svc_errors.append(
                                f"{len(missing_in_code)} endpoints del contrato faltan en código: {', '.join(missing_in_code[:8])}"
                            )

        passed = len(svc_errors) == 0
        service_results.append({
            "service": svc_name,
            "passed": passed,
            "operations_count": len(_extract_operations(spec)) if isinstance(spec, dict) else 0,
            "errors": svc_errors,
        })
        all_errors.extend([f"[{svc_name}] {e}" for e in svc_errors])

    return {
        "check": "openapi",
        "compare_code": compare_code,
        "passed": len(all_errors) == 0,
        "services": service_results,
        "errors": all_errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida contratos OpenAPI y conformidad con código")
    parser.add_argument("--compare-code", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    result = run_check(compare_code=args.compare_code)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        print(f"[HARNESS:OPENAPI] {status} (compare_code={args.compare_code}, servicios={len(result['services'])})")
        for svc in result["services"]:
            s_tag = "OK" if svc["passed"] else "FAIL"
            print(f"  - {svc['service']}: {s_tag} ({svc.get('operations_count', 0)} endpoints)")
            for err in svc["errors"]:
                print(f"      ! {err}")
        for err in result["errors"]:
            if not err.startswith("["):
                print(f"  ! {err}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
