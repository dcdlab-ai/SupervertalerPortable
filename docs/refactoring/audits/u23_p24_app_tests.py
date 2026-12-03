"""BATCH U2.3 Parts 2 + 4 tests — real app window (QT_QPA_PLATFORM=windows).

Part 2 (narrow editor layout)
  * editor_left_container.minimumWidth == max(row minimumSizeHint) (dynamic,
    derived from the filter/pagination/bottom rows, not a hardcoded 400);
  * at window widths 1900/1400/1100/900 with the right panel pushed to 900 px,
    no visible QPushButton/QCheckBox/QLabel/QComboBox is narrower than its
    sizeHint (QLineEdit excluded: editable fields scroll their text);
  * widths below the window minimum are clamped (the window refuses to shrink
    into a clipped state) and the splitter cannot collapse either pane;
  * Dark theme re-check at 1900 px;
  * the real SuperLookup «Restrict to language direction» QCheckBox (the
    T-U22a widget) shows a ✓ with >= 3:1 contrast in Light and Dark.

Part 4 (chat profile label)
  * fake A/B endpoints; Settings → AI Settings → Save switches the profile;
  * both ChatViewWidget instances (editor right-panel Chat and AI → Chat),
    the status-bar indicator, the [ChatBackend] log line and the endpoint that
    really answers agree — including immediately after Save while the editor
    is hidden (no showEvent involved).

Run (repo cwd):
  QT_QPA_PLATFORM=windows E:\\Dev\\python-embed\\python.exe -u u23_p24_app_tests.py <outdir>
Exit code 0 = every check passed.
"""
import json
import os
import shutil
import sys
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\Work_temp\SupervertalerPortable\u23\tests\p24"
REPO = r"E:\Dev\SupervertalerPortable"
ISO = os.path.join(OUT, "iso")

if os.path.exists(OUT):
    shutil.rmtree(OUT)
for d in (OUT, ISO, os.path.join(ISO, "home"), os.path.join(ISO, "tmp")):
    os.makedirs(d, exist_ok=True)
DATA = os.path.join(ISO, "Supervertaler")
SETTINGS_DIR = os.path.join(DATA, "workbench", "settings")
os.makedirs(SETTINGS_DIR, exist_ok=True)

os.environ["SUPERVERTALER_DATA_ROOT"] = ISO
os.environ["USERPROFILE"] = os.path.join(ISO, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(ISO, "tmp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

# ── fake LLM endpoints ─────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        self.server.bodies.append(1)
        payload = json.dumps({
            "id": "chatcmpl-u23", "object": "chat.completion", "created": 1730000000,
            "model": "fake-model",
            "choices": [{"index": 0, "message": {"role": "assistant",
                                                "content": f"reply from {self.server.tag}"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 5},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


def start_server(tag):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True
    srv.tag = tag
    srv.bodies = []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


srvA, portA = start_server("A")
srvB, portB = start_server("B")

with open(os.path.join(SETTINGS_DIR, "settings.json"), "w", encoding="utf-8") as f:
    json.dump({
        "api_keys": {}, "general": {}, "features": {},
        "ui": {"llm_settings": {
            "provider": "custom_openai",
            "custom_openai_active_profile": "A",
            "custom_openai_profiles": [
                {"name": "A", "endpoint": f"http://127.0.0.1:{portA}/v1",
                 "model": "model-a", "api_key": "k-a"},
                {"name": "B", "endpoint": f"http://127.0.0.1:{portB}/v1",
                 "model": "model-b", "api_key": "k-b"},
            ],
        }},
    }, f, indent=2)

sys.path.insert(0, REPO)
import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSplitter, QStyleOptionButton, QTabWidget, QWidget,
)

QDialog.exec = lambda self: QDialog.DialogCode.Rejected
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

import Supervertaler as SV

app = QApplication.instance() or QApplication(sys.argv)
print("[test] booting app (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
win.move(-4000, -4000)
win.show()
for _ in range(30):
    app.processEvents()
print("[test] booted; min widths:", getattr(win, '_editor_rows_min_width', None), flush=True)

LOGS = []
_orig_log = win.log
win.log = lambda m, *a, **k: (LOGS.append(str(m)), _orig_log(m, *a, **k))[1]
pm = win.prompt_manager_qt
pm.log = win.log
backend = pm.chat_backend
_orig_blog = backend._log
backend._log = lambda m: (LOGS.append(str(m)), _orig_blog(m))[1]

checks = {}
measure = {}

win._switch_main_tab("Editor")
for _ in range(20):
    app.processEvents()

split = None
for s in win.findChildren(QSplitter):
    if s.indexOf(win.right_tabs) != -1:
        split = s
        break
assert split is not None
left = split.widget(0)
rows = [win._editor_filter_row, win._editor_pagination_row, win._editor_bottom_row]
row_min = max(max(r.layout().minimumSize().width(), r.minimumSizeHint().width())
              for r in rows)

measure["rows_min_width"] = row_min
measure["left_min_width"] = left.minimumWidth()
measure["right_min_width"] = win.right_tabs.minimumWidth()
measure["window_min_width"] = win.minimumWidth()
measure["children_collapsible"] = split.childrenCollapsible()

checks["left min is dynamic (max of rows)"] = (
    left.minimumWidth() == row_min and getattr(win, '_editor_rows_min_width', 0) == row_min
    and row_min > 400)
checks["right panel keeps >= 320"] = win.right_tabs.minimumWidth() >= 320
checks["window min covers both panes"] = (
    win.minimumWidth() >= left.minimumWidth() + win.right_tabs.minimumWidth())
checks["splitter not collapsible"] = split.childrenCollapsible() is False


def cut_widgets(row):
    """Visible buttons/checks/labels/combos narrower than their sizeHint."""
    out = []
    for w in row.findChildren((QPushButton, QCheckBox, QLabel, QComboBox)):
        if not w.isVisible():
            continue
        if w.width() + 1 < w.sizeHint().width():
            text = w.text() if hasattr(w, "text") else (
                w.currentText() if isinstance(w, QComboBox) else "")
            out.append({"cls": type(w).__name__, "text": text[:40],
                        "width": w.width(), "want": w.sizeHint().width()})
    return out


def layout_state(tag):
    st = {"tag": tag, "window_w": win.width(), "sizes": split.sizes(),
          "left_w": left.width(), "right_w": win.right_tabs.width(),
          "cut": {name: cut_widgets(row) for name, row in
                  (("filter", rows[0]), ("pagination", rows[1]), ("bottom", rows[2]))}}
    return st


def no_cut(st):
    return all(len(v) == 0 for v in st["cut"].values())


measure["widths"] = {}
for W in (1900, 1400, 1100, 900):
    win.resize(W, 1000)
    for _ in range(10):
        app.processEvents()
    total = split.width()
    split.setSizes([max(1, total - 900), 900])
    for _ in range(10):
        app.processEvents()
    st = layout_state(f"W{W}")
    measure["widths"][str(W)] = st
    if W >= win.minimumWidth():
        checks[f"W{W}: window width honoured"] = st["window_w"] == W
    else:
        checks[f"W{W}: clamped to window minimum"] = st["window_w"] == win.minimumWidth()
    checks[f"W{W}: left >= rows minimum"] = left.width() >= row_min
    checks[f"W{W}: no cut widgets"] = no_cut(st)
    print(f"[p2] W={W} actual={st['window_w']} sizes={st['sizes']} "
          f"cut={ {k: len(v) for k, v in st['cut'].items()} }", flush=True)

# collapse attempts
split.setSizes([10, 1400])
for _ in range(10):
    app.processEvents()
measure["collapse_left"] = split.sizes()
checks["left pane cannot collapse"] = split.sizes()[0] >= row_min
split.setSizes([1400, 10])
for _ in range(10):
    app.processEvents()
measure["collapse_right"] = split.sizes()
checks["right pane cannot collapse"] = split.sizes()[1] >= win.right_tabs.minimumWidth()

# Dark theme: same no-cut guarantee at 1900
win.theme_manager.set_theme("Dark")
win.theme_manager.apply_theme(app)
QTest.qWait(150)
win.resize(1900, 1000)
for _ in range(10):
    app.processEvents()
split.setSizes([max(1, split.width() - 900), 900])
for _ in range(10):
    app.processEvents()
dark_state = layout_state("dark1900")
measure["dark_1900"] = dark_state
checks["Dark 1900: no cut widgets"] = no_cut(dark_state)
win.theme_manager.set_theme("Light (Default)")
win.theme_manager.apply_theme(app)
QTest.qWait(150)

# ---------------------------------------------------------------------
# Part 1 real widget: SuperLookup «Restrict to language direction»
# ---------------------------------------------------------------------
def srgb(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def cont(a, b):
    def lum(hx):
        hx = hx.lstrip("#")
        return (0.2126 * srgb(int(hx[0:2], 16)) + 0.7152 * srgb(int(hx[2:4], 16))
                + 0.0722 * srgb(int(hx[4:6], 16)))
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def indicator_ink(widget):
    opt = QStyleOptionButton()
    widget.initStyleOption(opt)
    rect = widget.style().subElementRect(
        widget.style().SubElement.SE_CheckBoxIndicator, opt, widget)
    inner = rect.adjusted(2, 2, -2, -2)
    img = widget.grab().toImage().copy(inner).convertToFormat(QImage.Format.Format_RGB32)
    cols = [img.pixelColor(x, y).rgb() & 0xFFFFFF
            for y in range(img.height()) for x in range(img.width())]
    if not cols:
        return 0, None, None
    dom = Counter(cols).most_common(1)[0][0]
    dr, dg, db = (dom >> 16) & 255, (dom >> 8) & 255, dom & 255
    ink = [v for v in cols if (abs(((v >> 16) & 255) - dr) + abs(((v >> 8) & 255) - dg)
                              + abs((v & 255) - db)) > 90]
    top = Counter(ink).most_common(1)[0][0] if ink else None
    return (len(ink),
            f"#{dom:06x}",
            (f"#{top:06x}" if top is not None else None))


win._ensure_superlookup_top_tab()
QTest.qWait(300)
win._switch_main_tab("SuperLookup")
for _ in range(20):
    app.processEvents()
cb = getattr(win._superlookup_top_widget, 'restrict_direction_cb', None)
checks["SuperLookup checkbox found"] = isinstance(cb, QCheckBox)
if cb is not None:
    if not cb.isVisible():
        win._superlookup_top_widget.show()
        app.processEvents()
    cb.setChecked(True)
    QTest.qWait(80)
    sl = {}
    for theme_name in ("Light (Default)", "Dark"):
        win.theme_manager.set_theme(theme_name)
        win.theme_manager.apply_theme(app)
        QTest.qWait(120)
        ink_px, fill, ink = indicator_ink(cb)
        sl[theme_name] = {"ink_pixels": ink_px, "fill": fill, "ink": ink,
                          "contrast": (round(cont(ink, fill), 2) if ink and fill else None)}
        checks[f"SuperLookup {theme_name}: mark visible"] = ink_px > 0
        checks[f"SuperLookup {theme_name}: contrast>=3"] = bool(
            ink and fill and cont(ink, fill) >= 3.0)
    measure["superlookup_checkbox"] = sl
    win.theme_manager.set_theme("Light (Default)")
    win.theme_manager.apply_theme(app)
    QTest.qWait(120)

# ---------------------------------------------------------------------
# Part 4: profile label on BOTH chat instances
# ---------------------------------------------------------------------
def find_page(root, title):
    containers = list(root.findChildren(QTabWidget))
    for w in root.findChildren(QWidget):
        if type(w).__name__ == "SettingsSidebar":
            containers.append(w)
    for c in containers:
        for i in range(c.count()):
            if title in c.tabText(i):
                return c.widget(i)
    return None


def find_btn(page, text):
    for b in page.findChildren(QPushButton):
        if b.text() == text:
            return b
    return None


grid_view = pm._grid_chat_view
ai_view = pm._ai_tab_chat_view


def labels():
    return {
        "grid": grid_view._model_btn.text(),
        "ai": ai_view._model_btn.text(),
        "status": win.llm_indicator_label.text(),
        "client": (f"{backend.llm_client.provider}/{backend.llm_client.model}"
                   if backend.llm_client else None),
    }


def send_from(view, text):
    srvA.bodies.clear()
    srvB.bodies.clear()
    view._chat_input.setPlainText(text)
    view._send_message()
    for _ in range(15):
        app.processEvents()
    last = backend.chat_history[-1] if backend.chat_history else {}
    return {
        "A_reqs": len(srvA.bodies), "B_reqs": len(srvB.bodies),
        "last_role": last.get("role"),
        "last_model_meta": (last.get("metadata") or {}).get("model"),
        "labels": labels(),
        "log_tail": [l for l in LOGS if "LLM client" in l][-2:],
    }


backend.clear_history()
win._switch_main_tab("Editor")
win.right_tabs.setCurrentWidget(pm.assistant_tab)
for _ in range(10):
    app.processEvents()

measure["send1_A"] = send_from(grid_view, "ping-one")
checks["send1 uses endpoint A"] = measure["send1_A"]["A_reqs"] == 1
checks["send1 labels name A"] = (measure["send1_A"]["labels"]["grid"] == "🔌 A / model-a"
                                 and measure["send1_A"]["labels"]["status"] == "🔌 A: model-a")

win._switch_main_tab("Settings")
for _ in range(15):
    app.processEvents()
ai_page = find_page(win, "AI Settings")
combo = None
for cbx in ai_page.findChildren(QComboBox):
    if any(cbx.itemText(i) == "B" for i in range(cbx.count())):
        combo = cbx
        break
combo.setCurrentIndex(combo.findText("B"))
for _ in range(5):
    app.processEvents()
find_btn(ai_page, "💾 Save AI Settings").click()
for _ in range(20):
    app.processEvents()

measure["after_save_hidden"] = labels()
checks["save updates both labels while hidden"] = (
    measure["after_save_hidden"]["grid"] == "🔌 B / model-b"
    and measure["after_save_hidden"]["ai"] == "🔌 B / model-b")
checks["save updates status bar"] = measure["after_save_hidden"]["status"] == "🔌 B: model-b"
checks["save rebuilds chat client"] = measure["after_save_hidden"]["client"] == "custom_openai/model-b"

win._switch_main_tab("Editor")
for _ in range(20):
    app.processEvents()
measure["after_back"] = labels()
checks["back to Editor keeps B"] = measure["after_back"]["grid"] == "🔌 B / model-b"

measure["send2_B_rightpanel"] = send_from(grid_view, "ping-two")
s2 = measure["send2_B_rightpanel"]
checks["send2 uses endpoint B"] = s2["B_reqs"] == 1 and s2["A_reqs"] == 0
checks["send2 labels/status B"] = (s2["labels"]["grid"] == "🔌 B / model-b"
                                   and s2["labels"]["status"] == "🔌 B: model-b")
checks["send2 reply metadata model-b"] = s2["last_model_meta"] == "model-b"
checks["send2 log names model-b"] = any("custom_openai/model-b" in l for l in s2["log_tail"])

win._switch_main_tab("AI")
for _ in range(15):
    app.processEvents()
pm.sub_tabs.setCurrentWidget(ai_view)
QTest.qWait(200)
for _ in range(10):
    app.processEvents()
measure["ai_view_labels_before"] = labels()
checks["AI view label is B before send"] = measure["ai_view_labels_before"]["ai"] == "🔌 B / model-b"
measure["send3_B_aiview"] = send_from(ai_view, "ping-three")
s3 = measure["send3_B_aiview"]
checks["send3 uses endpoint B"] = s3["B_reqs"] == 1 and s3["A_reqs"] == 0
checks["send3 labels/status B"] = (s3["labels"]["ai"] == "🔌 B / model-b"
                                   and s3["labels"]["status"] == "🔌 B: model-b")
checks["send3 reply metadata model-b"] = s3["last_model_meta"] == "model-b"

ok = all(checks.values())
with open(os.path.join(OUT, "p24_verdict.json"), "w", encoding="utf-8") as f:
    json.dump({"checks": checks, "measurements": measure}, f, indent=2, ensure_ascii=False)
print(json.dumps(checks, indent=1), flush=True)
bad = [k for k, v in checks.items() if not v]
print(f"FAILED: {bad}" if bad else "ALL CHECKS PASSED", flush=True)
app.quit()
os._exit(0 if ok else 1)
