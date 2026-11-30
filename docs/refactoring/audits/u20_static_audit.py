"""BATCH U2.0 static audit: pyflakes (external target lib), py_compile
canonical count, AST startup chain — same method as prior batches."""
import os, pathlib, sys, py_compile

OUT = pathlib.Path(r"E:\Dev\Work_temp\SupervertalerPortable\u20")
sys.path.insert(0, r"E:\Dev\Work_temp\SupervertalerPortable\qa\env\pyflakes-ext")
os.chdir(r"E:\Dev\SupervertalerPortable")

from pyflakes.api import checkPath
from pyflakes.reporter import Reporter

files = ["Supervertaler.py"] + sorted(str(p) for p in pathlib.Path("modules").rglob("*.py"))
warning_count = 0
log_path = OUT / f"pyflakes_{sys.argv[1]}.log"
with open(log_path, "w", encoding="utf-8") as fh:
    reporter = Reporter(fh, fh)
    for f in files:
        warning_count += checkPath(f, reporter=reporter)
print("pyflakes warnings (repo):", warning_count, "/", len(files))

lines = log_path.read_text(encoding="utf-8").splitlines()
def count(prefix):
    return sum(1 for l in lines if l.startswith(prefix))
print("okapi_sidecar warnings:", count("modules/okapi_sidecar.py") + count("modules\\okapi_sidecar.py"))
print("monolith warnings:", count("Supervertaler.py"))

# py_compile canonical: code outside docs/ (all .py at repo root + modules + dialogs + tools?)
canon_files = []
for root in ("modules", "dialogs", "tools", "assets"):
    p = pathlib.Path(root)
    if p.exists():
        canon_files.extend(str(x) for x in p.rglob("*.py"))
canon_files.extend(str(x) for x in pathlib.Path(".").glob("*.py"))
canon_files = [f for f in canon_files if "__pycache__" not in f and not f.startswith("docs")]
errors = 0
for f in canon_files:
    try:
        py_compile.compile(f, doraise=True)
    except Exception as e:
        errors += 1
        print("COMPILE FAIL:", f, e)
print("py_compile canonical:", errors, "errors /", len(canon_files), "files")

# AST startup chain (same as previous batches: count of defs in init chain is
# not part of the standard; report main-class method count instead)
import ast
tree = ast.parse(open("Supervertaler.py", encoding="utf-8").read())
cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SupervertalerQt"]
if cls:
    print("SupervertalerQt methods:", len([m for m in cls[0].body if isinstance(m, ast.FunctionDef)]))
