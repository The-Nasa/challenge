"""Harness Check: Markdown Task Board Auditor (specs/03-tasks/).

Reads MASTER_BOARD.md and all *.tasks.md files, computing real checkbox
completion ([x], [/], [ ]) and optionally enforcing 100% completion on gates.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK_RE = re.compile(r"^\s*[-*]\s+\[(?P<state>[ xX/])\]\s+(?P<title>.+?)\s*$")


def parse_task_file(path: Path) -> dict:
    done = 0
    in_progress = 0
    pending = 0
    pending_items: list[str] = []

    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        match = TASK_RE.match(line)
        if not match:
            continue
        state = match.group("state").lower()
        title = match.group("title")
        if state == "x":
            done += 1
        elif state == "/":
            in_progress += 1
            pending_items.append(f"L{line_no} [/]: {title}")
        else:
            pending += 1
            pending_items.append(f"L{line_no} [ ]: {title}")

    total = done + in_progress + pending
    pct = round((done / total) * 100.0, 1) if total else 0.0
    return {
        "file": path.name,
        "total": total,
        "done": done,
        "in_progress": in_progress,
        "pending": pending,
        "completion_pct": pct,
        "remaining_items": pending_items,
    }


def run_check(
    root: Path = ROOT,
    require_exists: bool = True,
    require_complete: bool = False,
    scope: str | None = None,
) -> dict:
    tasks_dir = root / "specs" / "03-tasks"
    if not tasks_dir.exists():
        return {
            "check": "tasks",
            "passed": not require_exists,
            "message": "Directorio specs/03-tasks/ aún no existe" if not require_exists else "Falta directorio obligatorio specs/03-tasks/",
            "files": [],
            "totals": {"total": 0, "done": 0, "in_progress": 0, "pending": 0, "completion_pct": 0.0},
        }

    md_files = sorted(tasks_dir.glob("*.md"))
    if scope:
        md_files = [f for f in md_files if scope.lower() in f.name.lower()]

    if not md_files:
        return {
            "check": "tasks",
            "passed": not require_exists,
            "message": f"No se encontraron archivos de tareas en specs/03-tasks/ (scope={scope})",
            "files": [],
            "totals": {"total": 0, "done": 0, "in_progress": 0, "pending": 0, "completion_pct": 0.0},
        }

    reports = [parse_task_file(f) for f in md_files]
    total = sum(r["total"] for r in reports)
    done = sum(r["done"] for r in reports)
    in_progress = sum(r["in_progress"] for r in reports)
    pending = sum(r["pending"] for r in reports)
    pct = round((done / total) * 100.0, 1) if total else 0.0

    errors: list[str] = []
    for r in reports:
        if r["total"] == 0:
            errors.append(f"{r['file']} no contiene checkboxes Markdown (- [ ] / - [x])")
    if require_complete and (pending > 0 or in_progress > 0):
        errors.append(f"Quedan {pending} tareas pendientes y {in_progress} en progreso")

    return {
        "check": "tasks",
        "passed": len(errors) == 0,
        "errors": errors,
        "files": reports,
        "totals": {
            "total": total,
            "done": done,
            "in_progress": in_progress,
            "pending": pending,
            "completion_pct": pct,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audita checklists en specs/03-tasks/")
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--scope", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    result = run_check(
        require_exists=not args.allow_missing,
        require_complete=args.require_complete,
        scope=args.scope,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        t = result["totals"]
        print(
            f"[HARNESS:TASKS] {status} — {t['done']}/{t['total']} completadas "
            f"({t['completion_pct']}%, en progreso: {t['in_progress']}, pendientes: {t['pending']})"
        )
        for f in result["files"]:
            print(f"  - {f['file']}: {f['done']}/{f['total']} ({f['completion_pct']}%)")
        for err in result.get("errors", []):
            print(f"  ! {err}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
