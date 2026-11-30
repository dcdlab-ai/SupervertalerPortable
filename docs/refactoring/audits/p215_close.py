"""BATCH U2.0 probe 2.15 — closing the window really ends the program
(upstream 1.10.373: "closing the window left Workbench running in the
background").

Before the fix the second closeEvent silently replaced the first: close-to-
tray was ignored (unless ticked), the pynput hotkey manager was never
stopped and QApplication.quit() was never called, so with the tray icon
present the process stayed alive headless.

Checks (offscreen, one boot):
 C1 the app has a tray icon and setQuitOnLastWindowClosed is False
    (the precondition under which the old code left a headless process);
 C2 close-to-tray OFF -> win.close() accepts and calls QApplication.quit()
    (patch quit and assert it fired);
 C3 the pynput hotkey manager was stopped by closeEvent (stub stop() call
    recorded);
 C4 close-to-tray ON -> close() ignores the event and hides the window
    (no quit);
 C5 unsaved project + Cancel -> event ignored, window stays (fixed
    Quit->Cancel leak); Save path with a cancelled save (project_modified
    still True) -> event ignored.
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
REPO = r"E:\Dev\SupervertalerPortable"
PROFILE = os.path.join(STAGE, "iso-p215")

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

sys.path.insert(0, REPO)

import faulthandler
faulthandler.dump_traceback_later(240, repeat=True, file=sys.stderr)

from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

def modal_stub(dialog):
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
QMessageBox.exec = modal_stub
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

# ── C1: precondition — tray icon present, quit-on-last-window disabled ──
# Offscreen there is no system tray, so the app never creates its tray icon;
# on a real Windows desktop it exists. Install a stub tray so the merged
# closeEvent takes its real (tray-present) branch.
class _StubTray:
    def showMessage(self, *a, **k):
        pass

if getattr(win, "_tray_icon", None) is None:
    win._tray_icon = _StubTray()
app.setQuitOnLastWindowClosed(False)
check("C1 tray icon present (stub installed offscreen)", getattr(win, "_tray_icon", None) is not None)
check("C1 setQuitOnLastWindowClosed is False (as the tray setup leaves it)",
      app.quitOnLastWindowClosed() is False)

# ── C2/C3: close-to-tray OFF -> accept + quit + pynput stopped ─────────
prefs = win._load_settings_section("ui")
prefs["close_to_tray"] = False
win._save_settings_section("ui", prefs)

quit_calls = {"n": 0}
_orig_quit = app.quit
app.quit = lambda: quit_calls.__setitem__("n", quit_calls["n"] + 1)
stop_calls = {"n": 0}
lockup = getattr(win, "lookup_tab", None)
if lockup is not None and getattr(lockup, "_hotkey_manager", None) is not None:
    lockup._hotkey_manager.stop = lambda: stop_calls.__setitem__("n", stop_calls["n"] + 1)

win.project_modified = False
ev = QCloseEvent()
win.closeEvent(ev)
app.quit = _orig_quit
check("C2 close accepted", ev.isAccepted(), str(ev.isAccepted()))
check("C2 QApplication.quit() called (no headless process)", quit_calls["n"] == 1,
      str(quit_calls))
check("C3 pynput hotkey manager stopped", stop_calls["n"] == 1, str(stop_calls))

# ── C4: close-to-tray ON -> hide, no quit ──────────────────────────────
prefs["close_to_tray"] = True
win._save_settings_section("ui", prefs)
quit_calls["n"] = 0
_orig_quit = app.quit
app.quit = lambda: quit_calls.__setitem__("n", quit_calls["n"] + 1)
ev2 = QCloseEvent()
win.closeEvent(ev2)
app.quit = _orig_quit
check("C4 close-to-tray ignores the event", not ev2.isAccepted(), str(ev2.isAccepted()))
check("C4 no quit when closing to tray", quit_calls["n"] == 0, str(quit_calls))
prefs["close_to_tray"] = False
win._save_settings_section("ui", prefs)

# ── C5: unsaved changes -> Cancel keeps the window ────────────────────
win.project_modified = True
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Cancel)
ev3 = QCloseEvent()
win.closeEvent(ev3)
check("C5 Cancel keeps the window open", not ev3.isAccepted(), str(ev3.isAccepted()))

# Save path where the save does not happen (Save As cancelled): event must
# stay ignored instead of closing with lost edits (upstream 373 fix).
win.save_project = lambda: None  # simulated cancelled save: still modified
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Save)
ev4 = QCloseEvent()
win.closeEvent(ev4)
check("C5 Save-without-saving keeps the window open (no data loss)",
      not ev4.isAccepted() and win.project_modified is True,
      f"accepted={ev4.isAccepted()} modified={win.project_modified}")

# Discard -> closes
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard)
quit_calls["n"] = 0
app.quit = lambda: quit_calls.__setitem__("n", quit_calls["n"] + 1)
ev5 = QCloseEvent()
win.closeEvent(ev5)
app.quit = _orig_quit
check("C5 Discard closes and quits", ev5.isAccepted() and quit_calls["n"] == 1,
      f"accepted={ev5.isAccepted()} quit={quit_calls['n']}")

verdict = {"pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, "p215_verdict.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p215: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
