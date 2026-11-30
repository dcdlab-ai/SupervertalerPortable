"""BATCH U2.0 probe 2.12 — TermLens "No matches with terms present" after
term changes on looked-ahead segments (upstream 1.10.382).

Runs against BOTH trees: python p212_termlens.py <tree-dir>
  QT_QPA_PLATFORM=offscreen python -u p212_termlens.py E:\\...\\u20\\head-wt

 T1 single source on CACHE-HIT: the look-ahead cache holds an entry for the
    segment with an EMPTY "Termbases" list (the remembered second copy);
    landing on the segment must still show the termbase's terms in TermLens
    (fresh in-memory index), not "No matches";
 T2 single source in the glossary-only path: same poison + that path;
 T3 one clearing place: _build_termbase_index() (which every term-change
    path goes through) empties termbase_cache AND translation_matches_cache.
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
TREE = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\SupervertalerPortable"
TAG = "after" if "head-wt" not in TREE else "before"
PROFILE = os.path.join(STAGE, f"iso-p212-{TAG}")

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
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

def modal_stub(dialog):
    print(f"  [modal] {type(dialog).__name__} '{dialog.windowTitle()}'", flush=True)
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
QMessageBox.exec = modal_stub
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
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

# ── project + termbase ──────────────────────────────────────────────
from modules.models import Project, Segment
project = Project(name="p212", source_lang="English", target_lang="Dutch")
project.segments = [
    Segment(id=1, source="apple juice is good", target="appelsap is goed",
            status="confirmed", paragraph_id=1),
    Segment(id=2, source="nothing matches here", target="", paragraph_id=2),
]
win.current_project = project
win.project_modified = False
win._original_segment_order = project.segments.copy()

tb_id = win.termbase_mgr.create_termbase("ProbeTB", "en", "nl")
win.termbase_mgr.add_term(tb_id, "apple", "appel")
win.db_manager.connection.commit()
# the index contains ACTIVATED termbases only — activate for this project
_project_id = project.id if getattr(project, 'id', None) else 0
try:
    win.termbase_mgr.activate_termbase(tb_id, _project_id)
except Exception as e:
    print("activate failed:", e, flush=True)
win._build_termbase_index()
for _ in range(10):
    app.processEvents()

fresh = win.find_termbase_matches_in_source("apple juice is good")
check("T0 index finds the term", bool(fresh), str(fresh))

# populate the grid with the project (real grid rows)
try:
    win.load_segments_to_grid()
except Exception as e:
    print("load_segments_to_grid:", e, flush=True)
for _ in range(10):
    app.processEvents()

row = 0
id_item = win.table.item(row, 0)
check("T0 grid row 0 matches segment 1", id_item is not None and str(id_item.text()).strip() == "1",
      str(id_item.text() if id_item else None))

# ── poison the look-ahead caches (the remembered second copy) ───────
fake_tm = object()
poison = {"TM": [fake_tm], "Termbases": [], "MT": [], "LLM": [], "NT": [], "NonTrans": []}
with win.translation_matches_cache_lock:
    win.translation_matches_cache[1] = poison
with win.termbase_cache_lock:
    win.termbase_cache.clear()

def tl_terms(tl):
    """Terms the widget has received: applied (_last_...) or pending (the
    widget stores the latest data in _pending_update while not visible —
    which is always the case for an offscreen probe)."""
    if tl is None:
        return None
    got = getattr(tl, '_last_termbase_matches', None)
    pending = getattr(tl, '_pending_update', None)
    if (not got) and pending:
        got = pending[1]
    return got

# ── T1: full selection handler, cache HIT path ─────────────────────
try:
    win._on_cell_selected_full(row, 2, -1, -1)
except Exception as e:
    print("T1 handler exception:", e, flush=True)
for _ in range(10):
    app.processEvents()
tl = getattr(win, 'termlens_widget', None) or getattr(win, 'termlens_widget_match', None)
got = tl_terms(tl)
check("T1 TermLens shows the term despite stale cache",
      bool(got) and any('apple' in (m.get('source_term') or '').lower() for m in got),
      str(got)[:160])

# ── T2: glossary-only path, same poison ────────────────────────────
with win.translation_matches_cache_lock:
    win.translation_matches_cache[1] = poison
with win.termbase_cache_lock:
    win.termbase_cache.clear()
try:
    win._on_cell_selected_glossary_only(row)
except Exception as e:
    print("T2 handler exception:", e, flush=True)
for _ in range(10):
    app.processEvents()
got2 = tl_terms(tl)
check("T2 glossary-only path shows the term",
      bool(got2) and any('apple' in (m.get('source_term') or '').lower() for m in got2),
      str(got2)[:160])

# ── T3: one clearing place on index rebuild ────────────────────────
win._build_termbase_index()
with win.translation_matches_cache_lock:
    tmc_empty = len(win.translation_matches_cache) == 0
with win.termbase_cache_lock:
    tbc_empty = len(win.termbase_cache) == 0
check("T3 index rebuild clears translation_matches_cache", tmc_empty)
check("T3 index rebuild clears termbase_cache", tbc_empty)

verdict = {"tag": TAG, "tree": TREE, "pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, f"p212_verdict_{TAG}.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p212[{TAG}]: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
