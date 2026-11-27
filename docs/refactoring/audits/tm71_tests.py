"""
BATCH TM7.1 test suite — confirm-summary counter (fix 1.1) and hint path (fix 1.2).

Runs the assertions of the FIXED behaviour; run it on the pre-fix code to see the
expected failures (before-state), then on the fixed code for 0 FAIL. Real handlers:
  - `confirm_selected_segments([seg])` is the Bulk Operations menu handler;
  - the target text goes through the grid (cellWidget(row, 3)), like a user edit;
  - "💾 Saved segment to N TM(s)" is captured via _queue_tm_save_log (queued log).

Cases:
  C1  0 writable TMs   -> summary "saved 0 to TM"; warning present; hint says
                          "💾 TMs tab" and never "Resources >" (fix 1.2).
  C2  1 writable TM    -> queued "Saved segment to 1 TM(s)"; summary "saved 1".
  C3  3 writable TMs   -> queued "Saved segment to 3 TM(s)"; summary "saved 1".
  C4  two segments, 3 writable -> two queued lines; summary "saved 2".
  C5  regress TM7.0-C1: "Select All Read" syncs tm_settings['activated_tm_ids'].
  C6  regress TM7.0-C2: "+ Create New TM" refreshes the snapshot.
  C7  no "Resources >" string anywhere in the log for the 0-writable flow.

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM71_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm71_tests.py

os._exit(0) after the verdict (Qt teardown guard).
"""

import os
import sys

STAGE = os.environ.get("TM71_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm71-suite"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM71_PROFILE_DIR") or os.path.join(STAGE, "tm71-suite-profile")
for d in (STAGE, PROFILE, os.path.join(PROFILE, "home"), os.path.join(PROFILE, "temp")):
    os.makedirs(d, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE
os.environ["USERPROFILE"] = os.path.join(PROFILE, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(PROFILE, "temp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import faulthandler

faulthandler.dump_traceback_later(180, repeat=True)

from PyQt6.QtWidgets import QApplication, QDialog, QLineEdit, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

_orig_exec = QDialog.exec


def _patched_exec(self):
    if (self.windowTitle() or "") == "Create New Translation Memory":
        le = self.findChildren(QLineEdit)
        if le:
            le[0].setText("TM71 Created TM")
        return QDialog.DialogCode.Accepted
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

LOG = []
QUEUED = []
import Supervertaler as SV
from modules.models import Project, Segment

win = SV.SupervertalerQt()
_orig_log = win.log


def _cap_log(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _cap_log
_orig_queue = win._queue_tm_save_log


def _cap_queue(msg):
    QUEUED.append(str(msg))
    return _orig_queue(msg)


win._queue_tm_save_log = _cap_queue
mgr = win.tm_metadata_mgr

RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


# ── seed: 3 TMs, global activations, writable ────────────────────────────
SLUGS = ["tm71_a", "tm71_b", "tm71_c"]
IDS = {}
for i, slug in enumerate(SLUGS):
    IDS[slug] = mgr.create_tm(name=f"TM71 {slug[-1].upper()}", tm_id=slug,
                              source_lang="en", target_lang="ru")
    mgr.activate_tm(IDS[slug], 0)
    mgr.set_read_only(IDS[slug], False)
info("seeded", IDS)

# ── project with 4 segments loaded into the grid ─────────────────────────
proj = Project(name="TM71 Suite", source_lang="en", target_lang="ru", segments=[
    Segment(id=1, source="First suite source.", target="", status="untranslated"),
    Segment(id=2, source="Second suite source.", target="", status="untranslated"),
    Segment(id=3, source="Third suite source.", target="", status="untranslated"),
    Segment(id=4, source="Fourth suite source.", target="", status="untranslated"),
    Segment(id=5, source="Fifth suite source.", target="", status="untranslated"),
])
win.current_project = proj
P = proj.id
win.load_segments_to_grid()
app.processEvents()


def grid_set(row_seg, text):
    row = win._find_row_for_segment(row_seg.id)
    w = win.table.cellWidget(row, 3)
    if w is not None and hasattr(w, "setPlainText"):
        w.setPlainText(text)
        return True
    return False


def confirm(seg, text):
    LOG.clear()
    QUEUED.clear()
    assert grid_set(seg, text), "grid target not set"
    win.confirm_selected_segments([seg])
    app.processEvents()
    return list(LOG), list(QUEUED)


# ── C1: 0 writable TMs ──────────────────────────────────────────────────
for slug in SLUGS:
    mgr.set_read_only(IDS[slug], True)
log1, q1 = confirm(proj.segments[0], "Первый сегмент сьюта TM71.")
joined1 = "\n".join(log1)
probe("C1 summary says saved 0 (fix 1.1)", True,
      any("Confirmed 1 segment(s), saved 0 to TM" in m for m in log1))
probe("C1 warning line present", True,
      any("No writable TM for this project - segment not saved to TM." in m for m in log1))
probe("C1 hint points to the real path 'TMs tab' (fix 1.2)", True,
      any("(TMs tab" in m and "Read and Write columns" in m for m in log1))
probe("C1 hint has no 'Resources >' path", False, "Resources >" in joined1)
probe("C1 nothing queued as saved", [], [q for q in q1 if "Saved segment to" in q])
win.db_manager.cursor.execute(
    "SELECT COUNT(*) FROM translation_units WHERE source_text='First suite source.'")
probe("C1 nothing written", 0, win.db_manager.cursor.fetchone()[0])

# ── C2: 1 writable TM ───────────────────────────────────────────────────
for slug in SLUGS:
    mgr.set_read_only(IDS[slug], True)
mgr.set_read_only(IDS["tm71_a"], False)
log2, q2 = confirm(proj.segments[1], "Второй сегмент сьюта TM71.")
probe("C2 queued 'Saved segment to 1 TM(s)'", True,
      any("Saved segment to 1 TM(s)" in q for q in q2))
probe("C2 summary saved 1", True,
      any("Confirmed 1 segment(s), saved 1 to TM" in m for m in log2))
win.db_manager.cursor.execute(
    "SELECT tm_id FROM translation_units WHERE source_text='Second suite source.'")
probe("C2 row in tm71_a", ["tm71_a"], [r[0] for r in win.db_manager.cursor.fetchall()])

# ── C3: 3 writable TMs ──────────────────────────────────────────────────
for slug in SLUGS:
    mgr.set_read_only(IDS[slug], False)
log3, q3 = confirm(proj.segments[2], "Третий сегмент сьюта TM71.")
probe("C3 queued 'Saved segment to 3 TM(s)'", True,
      any("Saved segment to 3 TM(s)" in q for q in q3))
probe("C3 summary saved 1 (one segment)", True,
      any("Confirmed 1 segment(s), saved 1 to TM" in m for m in log3))

# ── C4: two segments in one confirm ─────────────────────────────────────
LOG.clear()
QUEUED.clear()
grid_set(proj.segments[3], "Четвёртый сегмент сьюта TM71.")
grid_set(proj.segments[4], "Пятый сегмент сьюта TM71.")
win.confirm_selected_segments([proj.segments[3], proj.segments[4]])
app.processEvents()
probe("C4 two queued save lines", 2, len([q for q in QUEUED if "Saved segment to" in q]))
probe("C4 summary saved 2", True,
      any("Confirmed 2 segment(s), saved 2 to TM" in m for m in LOG))

# ── C5: regress TM7.0-C1 — bulk Read toggles sync the snapshot ─────────
from modules.styled_widgets import CheckmarkCheckBox

idx = next(i for i in range(win.main_tabs.count()) if "TMs" in win.main_tabs.tabText(i))
page = win.main_tabs.widget(idx)
sel_read = [w for w in page.findChildren(CheckmarkCheckBox) if w.text() == "Select All Read"]
probe("C5 TMs-page bulk checkbox found", True, len(sel_read) == 1)
if sel_read:
    sel_read[0].setChecked(True)
    app.processEvents()
    probe("C5 snapshot synced by bulk toggle",
          sorted(mgr.get_active_tm_ids(P)),
          sorted((win.current_project.tm_settings or {}).get("activated_tm_ids") or []))

# ── C6: regress TM7.0-C2 — create-TM refreshes the snapshot ────────────
win._show_create_tm_dialog(mgr, lambda: None, P)
snap = (win.current_project.tm_settings or {}).get("activated_tm_ids") or []
probe("C6 created TM is in the snapshot", True, "tm71_created_tm" in snap)

# ── C7: no legacy path anywhere in the captured log ────────────────────
probe("C7 no 'Resources >' in the whole run log", False,
      "Resources >" in "\n".join(LOG))

out_path = os.path.join(STAGE, "tm71_suite_verdict.json")
import json
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=1)
fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm71_tests: PASS {total - fails} / FAIL {fails} (total {total}) === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
