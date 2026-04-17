#!/usr/bin/env python3
"""HAL isolation lint — ensures no hardware-specific imports leak outside allowed directories.

Forbidden modules: picamera2, RPi, gpiozero, firebase_admin
Allowed locations: dms/hal/**, dms/notifications/firebase.py

Uses AST parsing to avoid false positives from comments or strings.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

FORBIDDEN_MODULES = {"picamera2", "RPi", "gpiozero", "firebase_admin"}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DMS_ROOT = PROJECT_ROOT / "dms"


def is_allowed_path(file_path: Path) -> bool:
    """Check if the file is in an allowed location for hardware imports."""
    rel = file_path.relative_to(DMS_ROOT)
    parts = rel.parts

    # Allow anything under dms/hal/
    if parts and parts[0] == "hal":
        return True

    # Allow dms/notifications/firebase.py
    if parts == ("notifications", "firebase.py"):
        return True

    return False


def check_imports(file_path: Path) -> list[str]:
    """Return a list of violation messages for forbidden imports in the file."""
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))
    except (SyntaxError, UnicodeDecodeError):
        return []

    violations = []
    for node in ast.walk(tree):
        module_names: list[str] = []

        if isinstance(node, ast.Import):
            module_names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            module_names = [node.module]

        for module in module_names:
            top_level = module.split(".")[0]
            if top_level in FORBIDDEN_MODULES:
                rel_path = file_path.relative_to(PROJECT_ROOT)
                violations.append(
                    f"  {rel_path}:{node.lineno} — imports '{module}' "
                    f"(forbidden outside dms/hal/ and dms/notifications/firebase.py)"
                )

    return violations


def main() -> int:
    """Scan all Python files under dms/ and report violations."""
    all_violations: list[str] = []

    for py_file in sorted(DMS_ROOT.rglob("*.py")):
        if is_allowed_path(py_file):
            continue
        all_violations.extend(check_imports(py_file))

    if all_violations:
        print("HAL isolation violations found:")
        for v in all_violations:
            print(v)
        print(f"\n{len(all_violations)} violation(s) found.")
        return 1

    print("HAL lint passed — no isolation violations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
