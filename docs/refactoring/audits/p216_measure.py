"""BATCH U2.0 probe 2.16 — measurements (no behaviour change intended).

Runs on both trees:
  QT_QPA_PLATFORM=offscreen python -u p216_measure.py <tree-dir>

 M1  300 files x 57 lines (~17,100 segments) built through the real
     simple_import_builder path — import (parse) time;
 M2  the same project loaded into the real grid (load_segments_to_grid) —
     grid build time;
 M3  a segment taller than the window: vertical scroll mode is per-pixel
     (upstream 1.10.382) and the scrollbar can stop anywhere inside the
     tall row (max offset > viewport height, mid-offsets accepted);
 M4  one wheel-sized scroll step over the tall row — time.
"""
import json
import os
import shutil
import sys
import time

STAGE = os.path.dirname(os.path.abspath(__file__))
TREE = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\SupervertalerPortable"
TAG = "after" if "head-wt" not in TREE else "before"
PROFILE = os.path.join(STAGE, f"iso-p216-{TAG}")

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
faulthandler.dump_traceback_later(420, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox, QAbstractItemView

app = QApplication.instance() or QApplication(sys.argv)

def modal_stub(dialog):
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
QMessageBox.exec = modal_stub
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

PASS, FAIL = [], []
RESULT = {"tag": TAG}

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

from modules.simple_import_builder import build_segments_from_lines

# ── M1: ~17k segments through the real builder (300 files x 57 lines) ─
t0 = time.perf_counter()
segments = []
next_id = 1
for f in range(300):
    lines = [f"File {f+1} line {n}: the quick brown fox jumps over the lazy dog."
             for n in range(1, 58)]
    part = build_segments_from_lines(lines, id_start=next_id,
                                     file_id=f + 1, file_name=f"doc_{f+1}.txt")
    next_id += len(part)
    segments.extend(part)
t_import = time.perf_counter() - t0
RESULT["import_seconds"] = round(t_import, 2)
RESULT["segments"] = len(segments)
print(f"M1 import: {len(segments)} segments in {t_import:.2f}s", flush=True)
check("M1 project built (~17k segments)", len(segments) > 16000, str(len(segments)))

import Supervertaler as SV
print("booting app...", flush=True)
t_boot0 = time.perf_counter()
win = SV.SupervertalerQt()
t_boot = time.perf_counter() - t_boot0
RESULT["boot_seconds"] = round(t_boot, 1)
print(f"booted in {t_boot:.1f}s", flush=True)
for _ in range(30):
    app.processEvents()

# ── M2: real grid load ──────────────────────────────────────────────
from modules.models import Project
project = Project(name="p216", source_lang="English", target_lang="Dutch")
project.segments = segments
win.current_project = project
win.project_modified = False
win._original_segment_order = project.segments.copy()

# make one segment dramatically taller than the window
segments[3].target = ("word " * 1200).strip()
segments[3].status = "draft"

t0 = time.perf_counter()
win.load_segments_to_grid()
t_grid = time.perf_counter() - t0
RESULT["grid_seconds"] = round(t_grid, 2)
print(f"M2 grid load: {t_grid:.2f}s", flush=True)
check("M2 grid loaded all rows", win.table.rowCount() == len(segments),
      f"{win.table.rowCount()} vs {len(segments)}")

# ── M3: per-pixel scrolling over the tall segment ───────────────────
mode = win.table.verticalScrollMode()
RESULT["scroll_mode"] = "PerPixel" if mode == QAbstractItemView.ScrollMode.ScrollPerPixel else "PerItem"
check("M3 per-pixel vertical scrolling", mode == QAbstractItemView.ScrollMode.ScrollPerPixel,
      RESULT["scroll_mode"])

win.table.setCurrentCell(0, 2)
for _ in range(10):
    app.processEvents()
win.table.scrollToItem(win.table.item(3, 2), QAbstractItemView.ScrollHint.PositionAtTop)
for _ in range(10):
    app.processEvents()

row_h = win.table.rowHeight(3)
vp_h = win.table.viewport().height()
sb = win.table.verticalScrollBar()
RESULT["tall_row_height"] = row_h
RESULT["viewport_height"] = vp_h
RESULT["scrollbar_max"] = sb.maximum()
print(f"M3 tall row {row_h}px, viewport {vp_h}px, scrollbar max {sb.maximum()}", flush=True)
check("M3 tall row taller than viewport", row_h > vp_h, f"{row_h} vs {vp_h}")
check("M3 can scroll past a full viewport inside the tall row", sb.maximum() > vp_h,
      str(sb.maximum()))
# mid-row stop: an offset that keeps the tall row in view but is not row-aligned
mid = max(1, (row_h - vp_h) // 2)
sb.setValue(mid)
for _ in range(5):
    app.processEvents()
check("M3 mid-row offset accepted", sb.value() == mid, str(sb.value()))

# ── M4: one wheel-sized step ────────────────────────────────────────
t0 = time.perf_counter()
for _ in range(20):
    sb.setValue(sb.value() + 60)
    app.processEvents()
t_scroll = (time.perf_counter() - t0) / 20 * 1000
RESULT["scroll_step_ms"] = round(t_scroll, 1)
print(f"M4 average scroll step: {t_scroll:.1f} ms", flush=True)
check("M4 scroll step is fast (<100 ms)", t_scroll < 100, f"{t_scroll:.1f} ms")

with open(os.path.join(STAGE, f"p216_result_{TAG}.json"), "w", encoding="utf-8") as f:
    json.dump({"result": RESULT, "pass": PASS, "fail": FAIL}, f, indent=1)
print(f"\n== p216[{TAG}]: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
