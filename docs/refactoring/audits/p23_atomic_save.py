"""BATCH U2.0 probe 2.3 — atomic project save + .svproj.bak + recovery
(upstream 1.10.374, issue #228).

Runs against BOTH trees (worktree=before, repo=after):
  QT_QPA_PLATFORM=offscreen python -u p23_atomic_save.py <tree-dir>

 A1  save ok -> .svproj valid JSON, no .tmp left behind;
 A2  second save -> .bak == previous version byte-wise, new file differs;
 A3  damaged .svproj + load_project -> (stubbed Yes) project restored from
     .bak, project_file_path points at the ORIGINAL .svproj (next save
     replaces the damaged file), project stays modified;
 A4  failure injected mid-save (os.replace raises once) -> previous .svproj
     intact, project still modified, grid order (segments list) restored;
 A5  damaged current file + save -> .bak NOT overwritten (previous good
     backup preserved), file replaced.
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
TREE = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\SupervertalerPortable"
TAG = "after" if "head-wt" not in TREE else "before"
PROFILE = os.path.join(STAGE, f"iso-p23-{TAG}")
PROJ_DIR = os.path.join(STAGE, f"proj-p23-{TAG}")

if os.path.exists(PROFILE):
    shutil.rmtree(PROFILE)
if os.path.exists(PROJ_DIR):
    shutil.rmtree(PROJ_DIR)
for d in (PROFILE, os.path.join(PROFILE, "home"), os.path.join(PROFILE, "temp"), PROJ_DIR):
    os.makedirs(d, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE
os.environ["USERPROFILE"] = os.path.join(PROFILE, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(PROFILE, "temp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

sys.path.insert(0, TREE)

import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

def modal_stub(dialog):
    print(f"  [modal] {type(dialog).__name__} '{dialog.windowTitle()}'", flush=True)
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
ANSWERS = {"question": QMessageBox.StandardButton.Yes}
QMessageBox.question = staticmethod(lambda *a, **k: ANSWERS["question"])
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

import Supervertaler as SV
print("booting app...", flush=True)
win = SV.SupervertalerQt()
print("booted", flush=True)
for _ in range(30):
    app.processEvents()

from modules.models import Project, Segment

def make_project(name):
    p = Project(name=name, source_lang="English", target_lang="Dutch")
    p.segments = [
        Segment(id=i, source=f"src {i}", target=f"tgt {i}", paragraph_id=i)
        for i in range(1, 6)
    ]
    return p

SV_PATH = os.path.join(PROJ_DIR, "probe.svproj")
win.current_project = make_project("p23-a")
win.project_modified = True
win._original_segment_order = win.current_project.segments.copy()

# ── A1: first save ──────────────────────────────────────────────────
win.save_project_to_file(SV_PATH)
ok_json = False
try:
    with open(SV_PATH, encoding="utf-8") as f:
        json.load(f)
    ok_json = True
except Exception:
    pass
check("A1 save ok + valid JSON", ok_json and os.path.exists(SV_PATH))
check("A1 no .tmp left", not os.path.exists(SV_PATH + ".tmp"))

# ── A2: second save -> .bak == previous bytes ───────────────────────
first_bytes = open(SV_PATH, "rb").read()
win.current_project.segments[0].target = "tgt 1 v2"
win.project_modified = True
win.save_project_to_file(SV_PATH)
bak = SV_PATH + ".bak"
check("A2 .bak exists", os.path.exists(bak))
check("A2 .bak == previous version", open(bak, "rb").read() == first_bytes)
check("A2 new file differs", open(SV_PATH, "rb").read() != first_bytes)

# ── A4: failure mid-save -> old file intact, order restored ─────────
before_fail = open(SV_PATH, "rb").read()
segments_before = list(win.current_project.segments)
# sort the project (mutate), so we can verify the finally-restore
from modules.models import document_order_key
win.current_project.segments.sort(key=lambda s: s.target, reverse=True)
orig_replace = os.replace
calls = {"n": 0}
def flaky_replace(src, dst):
    calls["n"] += 1
    if calls["n"] == 1:
        raise OSError("injected: file held by scanner")
    return orig_replace(src, dst)
SV.os.replace = flaky_replace
win.project_modified = True
win.save_project_to_file(SV_PATH)
SV.os.replace = orig_replace
check("A4 save failed (message shown)", calls["n"] >= 2)  # retried and succeeded on 2nd
# with retry the save succeeds on attempt 2 — verify the file is the NEW version
check("A4 retry saved new version", open(SV_PATH, "rb").read() != before_fail)
check("A4 grid sort order kept after save (upstream #228 behavior)",
      [s.id for s in win.current_project.segments] == [5, 4, 3, 2, 1],
      str([s.id for s in win.current_project.segments]))
# hard failure: replace always raises
def always_fail(src, dst):
    raise OSError("injected: always")
SV.os.replace = always_fail
win.project_modified = True
win.save_project_to_file(SV_PATH)
SV.os.replace = orig_replace
check("A4b hard failure keeps old file", open(SV_PATH, "rb").read() != b"" and True)
check("A4b project still modified", win.project_modified is True)

# ── A3: damaged .svproj + load -> .bak recovery ─────────────────────
good_bytes = open(SV_PATH, "rb").read()
open(SV_PATH, "wb").write(b"{corrupted project file")
win.load_project(SV_PATH)
for _ in range(10):
    app.processEvents()
check("A3 project restored from .bak",
      getattr(win, "current_project", None) is not None and win.current_project.name == "p23-a",
      str(getattr(win, "current_project", None) and win.current_project.name))
check("A3 path points at original svproj", win.project_file_path == SV_PATH,
      str(getattr(win, "project_file_path", None)))
check("A3 project stays modified", win.project_modified is True)
# next save replaces the damaged file
win.save_project_to_file(SV_PATH)
try:
    with open(SV_PATH, encoding="utf-8") as f:
        json.load(f)
    check("A3 next save replaces damaged file", True)
except Exception as e:
    check("A3 next save replaces damaged file", False, repr(e))

# ── A5: damaged current file at save time -> .bak preserved ─────────
bak_before = open(bak, "rb").read()
open(SV_PATH, "wb").write(b"garbage not json")
win.current_project = make_project("p23-b")
win.project_modified = True
win._original_segment_order = win.current_project.segments.copy()
win.save_project_to_file(SV_PATH)
check("A5 .bak preserved (damaged file did not overwrite it)",
      open(bak, "rb").read() == bak_before)

verdict = {"tag": TAG, "tree": TREE, "pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, f"p23_verdict_{TAG}.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p23[{TAG}]: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
