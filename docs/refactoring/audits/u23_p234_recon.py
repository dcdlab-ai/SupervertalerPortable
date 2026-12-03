"""BATCH U2.3 recon — narrow editor layout, narrow chat panel, chat profile label.

One full-app boot on QT_QPA_PLATFORM=windows with an isolated data root.

Part 2: real Editor tab; filter toolbar / pagination / bottom segment row —
        minimum widths, and label clipping at window widths 1900/1400/1100/900
        with the right panel forced to 900 px (chat width from the report).
Part 3: right-panel ChatViewWidget; 3 long messages; stored item heights vs
        heights needed at the real viewport width, message-rect overlaps after
        900 -> 300 -> 500 -> 900 px and for a new message at 300 px.
Part 4: profiles A/B on fake loopback endpoints; the exact Dmitry scenario on
        the RIGHT-PANEL chat instance (Settings -> AI Settings -> Save), then the
        same on the AI -> Chat instance; label / status-bar / log / endpoint.

Run (repo cwd):
  QT_QPA_PLATFORM=windows E:\\Dev\\python-embed\\python.exe -u u23_p234_recon.py <outdir>
"""
import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\Work_temp\SupervertalerPortable\u23\recon\p234-before"
REPO = r"E:\Dev\SupervertalerPortable"
ISO = os.path.join(OUT, "iso")

if os.path.exists(OUT):
    shutil.rmtree(OUT)
for d in (OUT, ISO, os.path.join(ISO, "home"), os.path.join(ISO, "tmp")):
    os.makedirs(d, exist_ok=True)
DATA = os.path.join(ISO, "Supervertaler")
SETTINGS_DIR = os.path.join(DATA, "workbench", "settings")
SETTINGS_JSON = os.path.join(SETTINGS_DIR, "settings.json")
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

# ── fake endpoints ──────────────────────────────────────────────────────
def completion(content):
    return {
        "id": "chatcmpl-u23", "object": "chat.completion", "created": 1730000000,
        "model": "fake-model",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 5},
    }


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length") or 0)
        self.rfile.read(length)
        self.server.bodies.append(1)
        payload = json.dumps(completion(f"reply from {self.server.tag}")).encode()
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
print(f"[recon] endpoints A={portA} B={portB}", flush=True)

with open(SETTINGS_JSON, "w", encoding="utf-8") as f:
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
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSplitter, QStyleOptionViewItem, QTabWidget, QWidget,
)

QDialog.exec = lambda self: QDialog.DialogCode.Rejected
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

import Supervertaler as SV

app = QApplication.instance() or QApplication(sys.argv)
print("[recon] booting app (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
print("[recon] booted", flush=True)
win.show()
app.processEvents()

LOGS = []
_orig_log = win.log
win.log = lambda m, *a, **k: (LOGS.append(str(m)), _orig_log(m, *a, **k))[1]
pm = win.prompt_manager_qt
pm.log = win.log
backend = pm.chat_backend
_orig_blog = backend._log
backend._log = lambda m: (LOGS.append(str(m)), _orig_blog(m))[1]

result = {"part2": {}, "part3": {}, "part4": {}}

win._switch_main_tab("Editor")
for _ in range(20):
    app.processEvents()

# ── locate the editor splitter ────────────────────────────────────────
split = None
for s in win.findChildren(QSplitter):
    if s.indexOf(win.right_tabs) != -1:
        split = s
        break
assert split is not None, "editor splitter not found"
left = split.widget(0)
print("[recon] splitter sizes", split.sizes(), "left", left.width(), "right", win.right_tabs.width(), flush=True)

fpc = win.filter_pagination_container
rows = {
    "filter": fpc.layout().itemAt(0).widget(),
    "pagination": fpc.layout().itemAt(1).widget(),
    "bottom": win.tab_seg_info.parentWidget(),
}

CHECK_TEXTS = [
    "Source:", "Target:", "Filter", "Clear Filters", "⚡ Quick Filters",
    "⚙️ Advanced Filters", "⇅ Sort", "¶ Show Invisibles", "📝 Spellcheck",
    "⏮ First", "◀ Prev", "Next ▶", "Last ⏭", "Page:", "Per page:",
    "WYSIWYG", "Compact", "Tags", "🧪 Preview Prompts", "🏷️ AutoTagger",
    "📋 Log", "✓ Confirm && Next", "Segment: -",
]


def row_info(row):
    lay = row.layout()
    lay.activate()
    return {
        "width": row.width(),
        "sizeHint": row.sizeHint().width(),
        "minHint": row.minimumSizeHint().width(),
        "layout_min": lay.minimumSize().width(),
        "layout_hint": lay.sizeHint().width(),
    }


def clipped(row):
    out = []
    for w in row.findChildren((QPushButton, QLabel, QComboBox, QLineEdit)):
        if not w.isVisible():
            continue
        want = w.sizeHint().width()
        if w.width() + 1 < want:
            txt = ""
            if hasattr(w, "text"):
                txt = w.text()
            elif isinstance(w, QComboBox):
                txt = w.currentText()
            out.append({"cls": type(w).__name__, "text": txt[:40],
                        "width": w.width(), "want": want})
    return out


p2 = result["part2"]
p2["childrenCollapsible"] = split.childrenCollapsible()
p2["left_min_width"] = left.minimumWidth()
p2["left_min_hint"] = left.minimumSizeHint().width()
p2["right_min_width"] = win.right_tabs.minimumWidth()
p2["window_min_width"] = win.minimumWidth()
p2["rows"] = {k: row_info(v) for k, v in rows.items()}

for W in (1900, 1400, 1100, 900):
    win.resize(W, 1000)
    for _ in range(10):
        app.processEvents()
    total = split.width()
    split.setSizes([max(1, total - 900), 900])
    for _ in range(10):
        app.processEvents()
    entry = {
        "requested_w": W,
        "actual_window_w": win.width(),
        "sizes": split.sizes(),
        "left_w": left.width(),
        "right_w": win.right_tabs.width(),
        "rows": {k: row_info(v) for k, v in rows.items()},
        "clipped": {k: clipped(v) for k, v in rows.items()},
    }
    p2[f"W{W}"] = entry
    print(f"[p2] W={W} actual={win.width()} sizes={split.sizes()} "
          f"clipped={ {k: len(v) for k, v in entry['clipped'].items()} }", flush=True)

# splitter collapse attempt: drag left edge beyond minimum
split.setSizes([10, 1400])
for _ in range(10):
    app.processEvents()
p2["collapse_attempt_sizes"] = split.sizes()
split.setSizes([1400, 10])
for _ in range(10):
    app.processEvents()
p2["collapse_attempt_right_sizes"] = split.sizes()
print("[p2] collapse attempts:", p2["collapse_attempt_sizes"], p2["collapse_attempt_right_sizes"], flush=True)

# ── Part 3: right-panel chat geometry ─────────────────────────────────
win._switch_main_tab("Editor")
win.resize(1900, 1000)
for _ in range(10):
    app.processEvents()
win.right_tabs.setCurrentWidget(pm.assistant_tab)
for _ in range(10):
    app.processEvents()
grid_view = pm._grid_chat_view
view_list = grid_view._chat_display

backend.clear_history()
LONG = ("This is a long chat message used to reproduce the narrow-panel layout. "
        "It has several sentences so that it wraps across many lines. ") * 3
for i in range(3):
    backend.add_message("user", f"Question {i + 1}. " + LONG, save=False)
    backend.add_message("assistant", f"Answer {i + 1}. " + LONG, save=False,
                        metadata={"model": "model-a", "tokens_in": 1200,
                                  "tokens_out": 800, "cost_usd": 0.0,
                                  "duration_s": 2.5})
for _ in range(20):
    app.processEvents()


def chat_measure(tag):
    v = view_list
    items = [v.item(i) for i in range(v.count())]
    rects = [v.visualItemRect(it) for it in items]
    overlaps = []
    for i in range(1, len(rects)):
        if rects[i].top() < rects[i - 1].bottom():
            overlaps.append((i - 1, i, rects[i - 1].bottom(), rects[i].top()))
    opt = QStyleOptionViewItem()
    opt.rect = v.viewport().rect()
    delegate = v.itemDelegate()
    rows_ = []
    for i, it in enumerate(items):
        stored = it.sizeHint().height()
        needed = delegate.sizeHint(opt, v.indexFromItem(it)).height()
        rows_.append({"i": i, "stored": stored, "needed": needed,
                      "short": stored < needed - 1})
    return {
        "tag": tag, "panel_w": win.right_tabs.width(),
        "viewport_w": v.viewport().width(), "count": len(items),
        "overlaps": overlaps, "items": rows_,
        "short_count": sum(1 for r in rows_ if r["short"]),
    }


def set_chat_width(px):
    total = split.width()
    split.setSizes([max(1, total - px), px])
    QTest.qWait(250)
    for _ in range(5):
        app.processEvents()


p3 = result["part3"]
for px in (900, 300, 500, 900):
    set_chat_width(px)
    m = chat_measure(f"w{px}")
    p3[f"w{px}"] = m
    print(f"[p3] panel={m['panel_w']} viewport={m['viewport_w']} "
          f"overlaps={len(m['overlaps'])} short={m['short_count']}/{m['count']}", flush=True)

set_chat_width(300)
backend.add_message("assistant", "New narrow answer. " + LONG, save=False,
                    metadata={"model": "model-b", "tokens_in": 10, "tokens_out": 900,
                              "cost_usd": 0.0, "duration_s": 1.0})
backend.add_message("user", "New narrow question. " + LONG, save=False)
QTest.qWait(250)
for _ in range(10):
    app.processEvents()
p3["new_at_300"] = chat_measure("new300")
print("[p3] new message at 300:", len(p3["new_at_300"]["overlaps"]), "overlaps, short",
      p3["new_at_300"]["short_count"], flush=True)


# ── Part 4: profile label paths ───────────────────────────────────────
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


def label_state(tag):
    return {
        "tag": tag,
        "grid_label": grid_view._model_btn.text(),
        "ai_label": pm._ai_tab_chat_view._model_btn.text(),
        "status": win.llm_indicator_label.text(),
        "client": (f"{backend.llm_client.provider}/{backend.llm_client.model}"
                   if backend.llm_client else None),
        "client_stamp_model": getattr(backend.llm_client, "model", None),
        "log_tail": [l for l in LOGS if "LLM client" in l][-2:],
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
        "grid_label": grid_view._model_btn.text(),
        "ai_label": pm._ai_tab_chat_view._model_btn.text(),
        "status": win.llm_indicator_label.text(),
    }


p4 = result["part4"]
backend.clear_history()
win._switch_main_tab("Editor")
win.right_tabs.setCurrentWidget(pm.assistant_tab)
for _ in range(10):
    app.processEvents()

p4["send1_A"] = send_from(grid_view, "ping-one")
p4["after_send1"] = label_state("after_send1")
print("[p4] send1:", p4["send1_A"], flush=True)

win._switch_main_tab("Settings")
for _ in range(15):
    app.processEvents()
ai_page = find_page(win, "AI Settings")
combo = None
for cb in ai_page.findChildren(QComboBox):
    if any(cb.itemText(i) == "B" for i in range(cb.count())):
        combo = cb
        break
combo.setCurrentIndex(combo.findText("B"))
for _ in range(5):
    app.processEvents()
find_btn(ai_page, "💾 Save AI Settings").click()
for _ in range(20):
    app.processEvents()
# still on the Settings tab: what does the chat know right now?
p4["after_save_hidden"] = label_state("after_save_hidden")
print("[p4] after save (panel hidden):", p4["after_save_hidden"], flush=True)

win._switch_main_tab("Editor")
for _ in range(20):
    app.processEvents()
p4["after_back_to_editor"] = label_state("after_back")
print("[p4] after back to Editor:", p4["after_back_to_editor"], flush=True)

p4["send2_B_rightpanel"] = send_from(grid_view, "ping-two")
print("[p4] send2:", p4["send2_B_rightpanel"], flush=True)

# same on the AI -> Chat instance
win._switch_main_tab("AI")
for _ in range(15):
    app.processEvents()
pm.sub_tabs.setCurrentWidget(pm._ai_tab_chat_view)
QTest.qWait(200)
for _ in range(10):
    app.processEvents()
p4["ai_view_before_send"] = label_state("ai_before")
p4["send3_B_aiview"] = send_from(pm._ai_tab_chat_view, "ping-three")
print("[p4] send3 (AI view):", p4["send3_B_aiview"], flush=True)

with open(os.path.join(OUT, "verdict.json"), "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
print("[recon] verdict written", flush=True)
app.quit()
os._exit(0)
