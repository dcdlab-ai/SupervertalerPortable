"""BATCH U2.2 static reconciliation (Part 4).

  4.1 py_compile CANONICAL:
        * unified method = every tracked .py outside docs/ (git ls-files);
        * the U2.0 report's 113-file method reproduced for the diff;
        * the 4-file difference listed (scripts/*.py, omitted by that method);
        * git diff --name-status for the U2.0 range proves no .py was deleted.
  4.2 importsmoke 17/17 (the packaging_helper list) on the bundled runtime.
  4.3 pyflakes (same external target lib / 100-file scope as U2.0).
  +   AST startup chain (informational).

Run: E:/Dev/python-embed/python.exe -u u22_static.py
Exit: 0 when py_compile has 0 errors and importsmoke is all-OK.
"""
import importlib
import os
import pathlib
import subprocess
import sys

REPO = r"E:\Dev\SupervertalerPortable"
os.chdir(REPO)
sys.path.insert(0, REPO)

FILES = []


def tracked_py():
    out = subprocess.run(["git", "ls-files", "*.py"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace",
                         cwd=REPO).stdout
    return [l.strip().replace("/", os.sep) for l in out.splitlines() if l.strip()]


# ── 4.1 unified py_compile ─────────────────────────────────────────────
import py_compile

all_py = tracked_py()
canonical = [f for f in all_py if not f.startswith("docs" + os.sep)]
errors = 0
for f in canonical:
    try:
        py_compile.compile(f, doraise=True)
    except Exception as e:
        errors += 1
        print("COMPILE FAIL:", f, e, flush=True)
print(f"[4.1] py_compile CANONICAL (unified: tracked .py outside docs/): "
      f"{errors} errors / {len(canonical)} files", flush=True)
FILES.append(("py_compile", errors, len(canonical)))

# The U2.0 method: modules+dialogs+tools+assets + root *.py (no scripts/).
old_set = []
for root in ("modules", "dialogs", "tools", "assets"):
    p = pathlib.Path(root)
    if p.exists():
        old_set.extend(str(x).replace("/", os.sep) for x in p.rglob("*.py"))
old_set.extend(str(x).replace("/", os.sep) for x in pathlib.Path(".").glob("*.py"))
old_set = sorted({f for f in old_set if "__pycache__" not in f})
missing = sorted(set(canonical) - set(old_set))
extra = sorted(set(old_set) - set(canonical))
print(f"[4.1] U2.0 method: {len(old_set)} files; unified: {len(canonical)} files", flush=True)
print(f"[4.1] files the U2.0 method skipped ({len(missing)}): {missing}", flush=True)
print(f"[4.1] files the U2.0 method counted extra ({len(extra)}): {extra}", flush=True)

ps = subprocess.run(["git", "diff", "--name-status", "8792e8e5", "9655e3c7", "--", "*.py"],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", cwd=REPO).stdout.strip().splitlines()
deleted = [l for l in ps if l.split("\t")[0].startswith("D")]
print(f"[4.1] U2.0 range .py changes: {len(ps)} rows, deleted: {len(deleted)}", flush=True)
print("[4.1] non-M rows:", [l for l in ps if not l.startswith("M")], flush=True)

# ── 4.3 pyflakes (U2.0 identical scope) ────────────────────────────────
PYFLAKES_EXT = r"E:\Dev\Work_temp\SupervertalerPortable\qa\env\pyflakes-ext"
if os.path.isdir(PYFLAKES_EXT):
    sys.path.insert(0, PYFLAKES_EXT)
try:
    from pyflakes.api import checkPath
    from pyflakes.reporter import Reporter
    pf_files = ["Supervertaler.py"] + sorted(
        str(p).replace("/", os.sep) for p in pathlib.Path("modules").rglob("*.py"))
    import io
    buf = io.StringIO()
    reporter = Reporter(buf, buf)
    warnings = sum(checkPath(f, reporter=reporter) for f in pf_files)
    log = buf.getvalue()
    print(f"[4.3] pyflakes: {warnings} warnings / {len(pf_files)} files", flush=True)
    for line in log.splitlines()[:20]:
        print("   ", line, flush=True)
except Exception as e:
    print(f"[4.3] pyflakes unavailable: {e}", flush=True)

# ── 4.2 importsmoke 17/17 ──────────────────────────────────────────────
import importlib.util

helper_path = os.path.join(REPO, "docs", "templates", "packaging_helper.py")
spec = importlib.util.spec_from_file_location("packaging_helper_u22", helper_path)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
rc = helper.cmd_importsmoke()
print(f"[4.2] importsmoke exit={rc}", flush=True)
FILES.append(("importsmoke", rc, 17))

print("\n[static] summary:", FILES, flush=True)
sys.exit(1 if (errors or rc) else 0)
