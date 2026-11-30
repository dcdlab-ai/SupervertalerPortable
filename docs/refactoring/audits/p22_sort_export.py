"""BATCH U2.0 probe 2.2 — grid sort vs export order (upstream 1.10.374).

Runs against BOTH trees (worktree=before, repo=after) with the same script:
  QT_QPA_PLATFORM=offscreen python -u p22_sort_export.py <tree-dir>

Real paths exercised:
 S1  project built programmatically (current_project assigned — the
     documented non-modal way), 6 segments + a 2x2 md table;
 S2  apply_sort('target_desc') — the REAL grid sort handler (menu ->
     apply_sort), which MUTATES current_project.segments;
 S3  export engine of Export TXT / Export InDesign Tagged Text
     (_collect_translated_lines -> _group_export_items): lines must come
     out in document order, table row cells in column order;
 S4  multifile plain-text export engine (_export_file_as_txt): one line
     per PARAGRAPH (no duplicated paragraph blocks after sorting);
 S5  Export for AI (export_for_ai with stubbed dialogs): [SEGMENT NNNN]
     blocks in document order.

Writes p22_verdict.json next to this script; os._exit(0).
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
TREE = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\SupervertalerPortable"
TAG = "after" if "head-wt" not in TREE else "before"
PROFILE = os.path.join(STAGE, f"iso-p22-{TAG}")

if os.path.exists(PROFILE):
    shutil.rmtree(PROFILE)
for d in (PROFILE, os.path.join(PROFILE, "home"), os.path.join(PROFILE, "temp")):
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
faulthandler.dump_traceback_later(240, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QMessageBox)

app = QApplication.instance() or QApplication(sys.argv)

def modal_stub(dialog):
    print(f"  [modal] {type(dialog).__name__} '{dialog.windowTitle()}'", flush=True)
    return QDialog.DialogCode.Accepted

QDialog.exec = modal_stub
QMessageBox.exec = modal_stub
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QFileDialog.getSaveFileName = staticmethod(
    lambda *a, **k: (os.path.join(STAGE, f"out-p22-{TAG}", os.path.basename(a[1] or "export.txt")), ""))
os.makedirs(os.path.join(STAGE, f"out-p22-{TAG}"), exist_ok=True)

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

# ── S1: project (document order = ids 1..6 + table cells 7..10) ─────
from modules.models import Project, Segment
segs = [
    Segment(id=1, source="Apple pie", target="Apfelkuchen", paragraph_id=1),
    Segment(id=2, source="Zebra crossing", target="Zebrapad", paragraph_id=2),
    Segment(id=3, source="Mango juice", target="Mangoensap", paragraph_id=3),
    Segment(id=4, source="", target="", paragraph_id=4),
    Segment(id=5, source="Banana split", target="Bananensplit", paragraph_id=5),
    Segment(id=6, source="Cherry cake", target="Kersentaart", paragraph_id=6),
]
table = [
    Segment(id=7,  source="H1a", target="T1a", is_table_cell=True,
            table_info=(0, 0, 0, True), paragraph_id=7),
    Segment(id=8,  source="H1b", target="T1b", is_table_cell=True,
            table_info=(0, 0, 1, True), paragraph_id=7),
    Segment(id=9,  source="B2a", target="T2a", is_table_cell=True,
            table_info=(0, 1, 0, False), paragraph_id=8),
    Segment(id=10, source="B2b", target="T2b", is_table_cell=True,
            table_info=(0, 1, 1, False), paragraph_id=8),
]
project = Project(name="p22", source_lang="English", target_lang="German")
project.segments = segs + table
win.current_project = project
win.project_modified = True
for _ in range(10):
    app.processEvents()

doc_order_sources = [s.source for s in segs] + ["H1a|H1b", "B2a|B2b"]

# ── S2: the REAL sort handler ───────────────────────────────────────
win.apply_sort("target_desc")
for _ in range(10):
    app.processEvents()
check("S2 sort mutated segments (precondition)",
      project.segments[0].source == "Zebra crossing",
      str([s.source for s in project.segments][:3]))

# ── S3: TXT / Tagged Text engine ────────────────────────────────────
lines = win._collect_translated_lines(list(project.segments), use_source_fallback=False)
# document order expectation (targets exist): Apfelkuchen, Zebrapad, ..., empty line
expected = ["Apfelkuchen", "Zebrapad", "Mangoensap", "", "Bananensplit", "Kersentaart",
            "| T1a | T1b |", "|---|---|", "| T2a | T2b |"]
check("S3 TXT/Tagged lines in document order", lines == expected, str(lines))

src_lines = win._collect_source_lines(list(project.segments))
expected_src = ["Apple pie", "Zebra crossing", "Mango juice", "", "Banana split", "Cherry cake",
                "| H1a | H1b |", "|---|---|", "| B2a | B2b |"]
check("S3b source lines aligned", src_lines == expected_src, str(src_lines))

# ── S4: multifile plain-text engine (groupby paragraph) ─────────────
mf_segs = [
    Segment(id=101, source="First line", target="Eerste regel", paragraph_id=1),
    Segment(id=102, source="Second line", target="Tweede regel", paragraph_id=2),
    Segment(id=103, source="Third line", target="Derde regel", paragraph_id=3),
]
# the same list as the grid hands it over after a sort (target Z→A):
# consecutive same-paragraph ids are gone — groupby must not split/duplicate
mf_sorted = sorted(mf_segs, key=lambda s: s.target, reverse=True)
out_txt = os.path.join(STAGE, f"out-p22-{TAG}", "multifile.txt")
win._export_file_as_txt(mf_sorted, out_txt)
got = open(out_txt, encoding="utf-8").read().splitlines()
check("S4 multifile txt doc order", got == ["Eerste regel", "Tweede regel", "Derde regel"], str(got))

# ── S5: Export for AI ───────────────────────────────────────────────
try:
    win.export_for_ai()
    for _ in range(10):
        app.processEvents()
    out_dir = os.path.join(STAGE, f"out-p22-{TAG}")
    cands = [f for f in os.listdir(out_dir) if f.endswith(".txt") and f != "multifile.txt"]
    ok_ai, detail = False, "no output files"
    if cands:
        txt = open(os.path.join(out_dir, sorted(cands)[-1]), encoding="utf-8").read()
        pos = [txt.find(f"[SEGMENT {n:04d}]") for n in (1, 2, 3)]
        ok_ai = all(p >= 0 for p in pos) and pos == sorted(pos)
        detail = f"pos={pos}"
    check("S5 export_for_ai document order", ok_ai, detail)
except Exception as e:
    check("S5 export_for_ai document order", False, repr(e))

verdict = {"tag": TAG, "tree": TREE, "pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, f"p22_verdict_{TAG}.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p22[{TAG}]: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
