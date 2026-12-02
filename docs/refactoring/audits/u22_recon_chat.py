"""BATCH U2.2 recon (BEFORE) — Chat profile label vs the client really used.

Two fake OpenAI-compatible loopback endpoints A and B log every request.
Real app, real AI Settings save path, real ChatBackend/ChatViewWidget.

Flow: open chat with A active -> send -> switch the active profile to B in
Settings -> AI Settings -> Save -> observe
  * which endpoint received the next request,
  * the label under the input («custom_openai / <model>»),
  * the «[ChatBackend] LLM client: …» log line,
  * the connection-error text with a dead endpoint (names the profile?).

Run (repo cwd):
  QT_QPA_PLATFORM=windows python -u u22_recon_chat.py
"""
import json
import os
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STAGE = os.path.join(r"E:\Dev\Work_temp\SupervertalerPortable", "u22", "recon-chat-before")
ISO = os.path.join(STAGE, "iso")
REPO = r"E:\Dev\SupervertalerPortable"

if os.path.exists(STAGE):
    shutil.rmtree(STAGE)
for d in (STAGE, ISO, os.path.join(ISO, "home"), os.path.join(ISO, "tmp")):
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
def make_completion(content):
    return {
        "id": "chatcmpl-u22", "object": "chat.completion", "created": 1730000000,
        "model": "fake-model",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 5},
    }


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(length)
        self.server.bodies.append(raw)
        payload = json.dumps(make_completion(f"reply from {self.server.tag}")).encode()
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
print(f"[recon] stub endpoints A=127.0.0.1:{portA} B=127.0.0.1:{portB}", flush=True)


def seed_settings(active="A"):
    doc = {
        "api_keys": {}, "general": {}, "features": {},
        "ui": {"llm_settings": {
            "provider": "custom_openai",
            "custom_openai_active_profile": active,
            "custom_openai_profiles": [
                {"name": "A", "endpoint": f"http://127.0.0.1:{portA}/v1",
                 "model": "model-a", "api_key": "k-a"},
                {"name": "B", "endpoint": f"http://127.0.0.1:{portB}/v1",
                 "model": "model-b", "api_key": "k-b"},
            ],
        }},
    }
    with open(SETTINGS_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)


seed_settings("A")

sys.path.insert(0, REPO)
import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import (QApplication, QComboBox, QDialog, QLineEdit,
                             QMessageBox, QPushButton)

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
for _ in range(40):
    app.processEvents()

LOGS = []
_orig_log = win.log
win.log = lambda m, *a, **k: (LOGS.append(str(m)), _orig_log(m, *a, **k))[1]
pm = win.prompt_manager_qt
pm.log = win.log
backend = pm.chat_backend
backend._log = lambda m: (LOGS.append(str(m)), _orig_log(m))[1]
view = pm._ai_tab_chat_view
print("[recon] chat view:", view is not None, flush=True)


def find_page(root, title):
    from PyQt6.QtWidgets import QTabWidget, QWidget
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


def find_le(page, ph):
    for le in page.findChildren(QLineEdit):
        if le.placeholderText() == ph:
            return le
    return None


def send(text):
    srvA.bodies.clear()
    srvB.bodies.clear()
    view._chat_input.setPlainText(text)
    view._send_message()
    for _ in range(10):
        app.processEvents()
    last = backend.chat_history[-1] if backend.chat_history else {}
    return {
        "A_reqs": len(srvA.bodies),
        "B_reqs": len(srvB.bodies),
        "label": view._model_btn.text(),
        "last_role": last.get("role"),
        "last_content": (last.get("content") or "")[:160],
        "log_tail": [l for l in LOGS if "LLM client" in l or "Sending to" in l][-2:],
    }


print("\n=== 1. chat opened with A active; send ===", flush=True)
print(send("ping-one"), flush=True)

print("\n=== 2. switch active profile A -> B in Settings -> AI Settings -> Save ===", flush=True)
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
for _ in range(15):
    app.processEvents()
print("after save: label =", repr(view._model_btn.text()), flush=True)
print("backend client:", backend.llm_client.provider, backend.llm_client.model,
      backend.llm_client.base_url, flush=True)
print("log lines:", [l for l in LOGS if "LLM client" in l][-3:], flush=True)

print("\n=== 3. send after the switch (which endpoint answers?) ===", flush=True)
print(send("ping-two"), flush=True)

print("\n=== 4. dead endpoint on the active profile B; error text ===", flush=True)
ep = find_le(ai_page, "https://api.example.com/v1")
if ep is not None:
    ep.setText("http://127.0.0.1:1/v1")
    ep.editingFinished.emit()
    find_btn(ai_page, "💾 Save AI Settings").click()
    for _ in range(15):
        app.processEvents()
    print(send("ping-dead"), flush=True)
else:
    print("endpoint input not found", flush=True)

print("\n=== done ===", flush=True)
os._exit(0)
