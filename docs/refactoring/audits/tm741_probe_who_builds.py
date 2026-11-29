"""Probe: which thread first builds the TM7.4 name cache during a real reopen.
Runs on the TM7.4 worktree; patches SupervertalerQt._tm_display_name to record
threading.get_ident() per call. Offscreen, same shared profile (read-only)."""
import os, sys, pathlib, threading, json

MODE = "reopen-probe"
STAGE = pathlib.Path(r"E:\Dev\Work_temp\Suportable")  # placeholder replaced below
STAGE = pathlib.Path(r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\tm741\recon\run-002")
ISO = STAGE / "iso-main"
OUT = STAGE / "out"; OUT.mkdir(parents=True, exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.path.insert(0, r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\tm741\recon\tm74-wt")

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox, QLineEdit, QComboBox, QTextEdit
app = QApplication.instance() or QApplication(sys.argv)
MAIN = threading.get_ident()
CALLS = []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

import PyQt6.QtWidgets as QW
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QW.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))

def _exec(self):
    t = self.windowTitle() or ""
    if t == "Import Text / Markdown File":
        return QDialog.DialogCode.Accepted
    return QDialog.DialogCode.Rejected
QDialog.exec = _exec

import Supervertaler as SV
_orig = SV.SupervertalerQt._tm_display_name
def patched(self, tm_id, default=None):
    tid = threading.get_ident()
    cache_before = SV.SupervertalerQt._tm_display_name_cache
    CALLS.append({"tid": tid, "main": tid == MAIN, "tm_id": tm_id,
                  "cache_was_none": cache_before is None})
    try:
        r = _orig(self, tm_id, default)
        CALLS[-1]["result"] = r
        return r
    except Exception as e:
        CALLS[-1]["exc"] = f"{type(e).__name__}: {e}"
        raise
SV.SupervertalerQt._tm_display_name = patched
# also patch _invalidate to record builder
_orig_inv = SV.SupervertalerQt._invalidate_tm_display_names
def patched_inv(self):
    tid = threading.get_ident()
    CALLS.append({"tid": tid, "main": tid == MAIN, "invalidate": True})
    return _orig_inv(self)
SV.SupervertalerQt._invalidate_tm_display_names = patched_inv

win = SV.SupervertalerQt()
for _ in range(60): app.processEvents()
win.load_project(str(STAGE / "tm741_recon.svproj"))
for _ in range(60): app.processEvents()
proj = win.current_project
seg = proj.segments[0]
win.translation_matches_cache.clear()
win._instant_tm_guard = None
win._start_prefetch_worker([seg.id])
w = getattr(win, 'prefetch_worker_thread', None)
if w: w.join(timeout=30)
for _ in range(40): app.processEvents()
row = None
for r in range(win.table.rowCount()):
    it = win.table.item(r, 0)
    if it is not None and it.text().isdigit():
        row = r; break
if row is not None:
    win.table.selectRow(row)
    for _ in range(40): app.processEvents()
win._instant_tm_guard = None
win._show_instant_tm_match(seg)
for _ in range(30): app.processEvents()

print("MAIN tid:", MAIN)
for c in CALLS:
    print(c)
json.dump({"main": MAIN, "calls": CALLS}, open(OUT / "who_builds.json", "w"), indent=1)
os._exit(0)
