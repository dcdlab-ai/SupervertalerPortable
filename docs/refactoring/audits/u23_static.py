"""BATCH U2.3 static audit + reconciliation.

  * py_compile CANONICAL — every tracked .py outside docs/ (+ the new
    modules/app_style.py before it is committed), 0 errors required;
  * pyflakes — Supervertaler.py + modules/ (the U2.2 scope, 100 files -> 101);
  * importsmoke 17/17 via docs/templates/packaging_helper.py;
  * U2.3-specific source checks:
      - the theme emits no ::indicator rules (root cause of the missing ✓);
      - the AppStyle proxy is installed from theme_manager and from main();
      - the LLM profile notification is a single method with a single caller;
      - only one line in the code writes custom_openai_active_profile
        (Settings → AI Settings → Save); QuickTrans chips resolve a profile by
        name and never touch the global active profile;
      - the chat view re-lays out on resize and sizes new items from the
        viewport (scrollbar-aware);
      - editor minimum widths are recomputed on the three intended moments.

Run: E:/Dev/python-embed/python.exe -u u23_static.py
Exit: 0 when py_compile has 0 errors and importsmoke is all-OK.
"""
import os
import pathlib
import subprocess
import sys

REPO = r"E:\Dev\SupervertalerPortable"
os.chdir(REPO)
sys.path.insert(0, REPO)

SUMMARY = []


def tracked_py():
    out = subprocess.run(["git", "ls-files", "*.py"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace",
                         cwd=REPO).stdout
    return [l.strip().replace("/", os.sep) for l in out.splitlines() if l.strip()]


import py_compile

all_py = set(tracked_py())
for extra in ("modules/app_style.py",):
    if os.path.exists(extra):
        all_py.add(extra.replace("/", os.sep))
canonical = sorted(f for f in all_py if not f.startswith("docs" + os.sep))
errors = 0
for f in canonical:
    try:
        py_compile.compile(f, doraise=True)
    except Exception as e:
        errors += 1
        print("COMPILE FAIL:", f, e, flush=True)
print(f"[1] py_compile CANONICAL: {errors} errors / {len(canonical)} files", flush=True)
SUMMARY.append(("py_compile", errors, len(canonical)))

# ── pyflakes (U2.2 scope) ──────────────────────────────────────────────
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
    print(f"[2] pyflakes: {warnings} warnings / {len(pf_files)} files", flush=True)
    for line in buf.getvalue().splitlines()[:20]:
        print("   ", line, flush=True)
    SUMMARY.append(("pyflakes", warnings, len(pf_files)))
except Exception as e:
    print(f"[2] pyflakes unavailable: {e}", flush=True)

# ── importsmoke 17/17 ──────────────────────────────────────────────────
import importlib.util

helper_path = os.path.join(REPO, "docs", "templates", "packaging_helper.py")
spec = importlib.util.spec_from_file_location("packaging_helper_u23", helper_path)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
rc = helper.cmd_importsmoke()
print(f"[3] importsmoke exit={rc}", flush=True)
SUMMARY.append(("importsmoke", rc, 17))

# ── U2.3 source checks ─────────────────────────────────────────────────
theme_src = open("modules/theme_manager.py", encoding="utf-8").read()
app_style_src = open("modules/app_style.py", encoding="utf-8").read()
chat_view_src = open("modules/chat_view_widget.py", encoding="utf-8").read()
mono_src = open("Supervertaler.py", encoding="utf-8").read()
quicktrans_src = open("modules/quicktrans.py", encoding="utf-8").read()

checks = {
    "theme: no QCheckBox::indicator rule": "QCheckBox::indicator" not in theme_src,
    "theme: no QRadioButton::indicator rule": "QRadioButton::indicator" not in theme_src,
    "theme: installs AppStyle": "ensure_app_style(app)" in theme_src,
    "app_style: draws both indicators": ("PE_IndicatorCheckBox" in app_style_src
                                         and "PE_IndicatorRadioButton" in app_style_src),
    "app_style: partial dash": "State_NoChange" in app_style_src,
    "main: installs AppStyle": "ensure_app_style(app)" in mono_src,
    "profile notify: single def": mono_src.count("def _notify_llm_profile_changed") == 1,
    "profile notify: single call": mono_src.count("self._notify_llm_profile_changed()") == 1,
    "active profile written once": mono_src.count(
        "'custom_openai_active_profile': active_profile_name") == 1,
    "QuickTrans resolves by name (no global switch)": (
        "profile_name=profile_name" in quicktrans_src
        and "custom_openai_active_profile" not in quicktrans_src),
    "chat: resize relayout": ("def resizeEvent" in chat_view_src
                              and "_relayout_message_heights" in chat_view_src),
    "chat: viewport-based hint": "viewport().rect()" in chat_view_src,
    "editor: dynamic min widths": mono_src.count("self._apply_editor_min_widths()") >= 2,
    "editor: recomputes on show": "def showEvent" in mono_src and "_editor_min_widths_shown" in mono_src,
}
for k, v in checks.items():
    print(f"[4] {'OK  ' if v else 'FAIL'} {k}", flush=True)

# AST startup-chain counter used as a rolling baseline: number of methods on
# SupervertalerQt (U2.2: 891). Informational, reported as was/became.
import ast
tree = ast.parse(mono_src)
cls = [n for n in tree.body
       if isinstance(n, ast.ClassDef) and n.name == "SupervertalerQt"]
methods = len([m for m in cls[0].body if isinstance(m, ast.FunctionDef)]) if cls else 0
print(f"[5] SupervertalerQt methods: {methods}", flush=True)

ok = all(checks.values()) and errors == 0 and rc == 0
print("\n[static] summary:", SUMMARY, flush=True)
print("[static] VERDICT:", "PASS" if ok else "FAIL", flush=True)
sys.exit(0 if ok else 1)
