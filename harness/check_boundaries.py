"""Harness Check: Microservice Boundary & Database-per-Service Guard.

Guarantees strict microservice isolation:
1. Every backend service has Dockerfile (non-root USER), requirements.txt, app/main.py, tests/.
2. No service imports Python modules from another sibling service.
3. No service references another service's exclusive database name.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

IGNORED_SERVICE_DIRS = {"_template", "frontend", "__pycache__"}

DB_OWNERSHIP: dict[str, str] = {
    "auth-service": "auth_db",
    "events-service": "events_db",
    "tickets-service": "tickets_db",
    "payments-analytics-service": "payments_db",
}


def run_check(root: Path = ROOT) -> dict:
    services_root = root / "services"
    if not services_root.exists():
        return {
            "check": "boundaries",
            "passed": False,
            "errors": ["Falta directorio services/"],
            "services": [],
        }

    service_dirs = sorted(
        d for d in services_root.iterdir()
        if d.is_dir() and d.name not in IGNORED_SERVICE_DIRS and not d.name.startswith(".")
    )
    if not service_dirs:
        return {
            "check": "boundaries",
            "passed": False,
            "errors": ["No se encontraron microservicios en services/"],
            "services": [],
        }

    sibling_tokens = {
        d.name: {d.name, d.name.replace("-", "_")}
        for d in service_dirs
    }

    errors: list[str] = []
    checked: list[dict] = []

    for svc_dir in service_dirs:
        svc_name = svc_dir.name
        svc_errors: list[str] = []

        # 1. Golden Template structure check
        for required_rel in ("Dockerfile", "requirements.txt", "app/main.py", "tests"):
            if not (svc_dir / required_rel).exists():
                svc_errors.append(f"Falta archivo/carpeta obligatoria: {required_rel}")

        # 2. Dockerfile non-root check
        dockerfile = svc_dir / "Dockerfile"
        if dockerfile.exists():
            df_text = dockerfile.read_text(encoding="utf-8", errors="ignore")
            if not re.search(r"^\s*USER\s+(?!root\b)\S+", df_text, re.MULTILINE):
                svc_errors.append("Dockerfile debe ejecutar con usuario no-root (directiva USER)")

        # 3. Cross-service import & DB isolation check
        other_import_tokens = set()
        for other_name, tokens in sibling_tokens.items():
            if other_name != svc_name:
                other_import_tokens.update(tokens)

        other_dbs = {
            db_name for owner, db_name in DB_OWNERSHIP.items() if owner != svc_name
        }

        for py_file in (svc_dir / "app").rglob("*.py") if (svc_dir / "app").exists() else []:
            rel = py_file.relative_to(root).as_posix()
            text = py_file.read_text(encoding="utf-8", errors="ignore")

            try:
                tree = ast.parse(text, filename=rel)
            except SyntaxError as exc:
                svc_errors.append(f"Error de sintaxis en {rel}: {exc}")
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if any(tok in alias.name for tok in other_import_tokens):
                            svc_errors.append(f"Import cruzado prohibido en {rel}: {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if any(tok in node.module for tok in other_import_tokens):
                        svc_errors.append(f"Import cruzado prohibido en {rel}: from {node.module}")

            for foreign_db in other_dbs:
                if re.search(rf"\b{re.escape(foreign_db)}\b", text):
                    svc_errors.append(f"Acceso prohibido a BD ajena '{foreign_db}' en {rel}")

        checked.append({"service": svc_name, "passed": len(svc_errors) == 0, "errors": svc_errors})
        errors.extend([f"[{svc_name}] {e}" for e in svc_errors])

    return {
        "check": "boundaries",
        "passed": len(errors) == 0,
        "services": checked,
        "errors": errors,
    }


def main() -> int:
    result = run_check()
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        print(f"[HARNESS:BOUNDARIES] {status} (servicios={len(result['services'])})")
        for svc in result["services"]:
            tag = "OK" if svc["passed"] else "FAIL"
            print(f"  - {svc['service']}: {tag}")
            for err in svc["errors"]:
                print(f"      ! {err}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
