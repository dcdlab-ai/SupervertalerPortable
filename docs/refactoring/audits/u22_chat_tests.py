"""BATCH U2.2 suite «после» — Chat profile label vs the client really used.

Real app, real Settings → AI Settings save path, real ChatBackend and
ChatViewWidget, two fake OpenAI-compatible loopback endpoints.

  C1  chat opened with profile A active: label names A + model-a; a send
      reaches endpoint A;
  C2  switching the active profile to B (combo + Save) refreshes the label
      and the «[ChatBackend] LLM client: …» log line to B immediately;
  C3  the next send reaches endpoint B (label == real client);
  C4  switching back to A refreshes and the next send reaches A;
  C5  connection error names the profile that was really used (A);
  C6  a fresh app instance (restart) shows the persisted active profile.

Run (repo cwd, from the audits dir):
  QT_QPA_PLATFORM=windows python -u u22_chat_tests.py
Code exit: 0 = all PASS, 1 = any FAIL. os._exit after the verdict.
"""
import json
import os
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STAGE = os.environ.get(
    "U22_STAGE_DIR",
    os.path.join(r"E:\Dev\Work_temp\SupervertalerPortable", "u22", "suite-chat"))
ISO = os.path.join(STAGE, "iso")
REPO = os.environ.get("U22_REPO", r"E:\Dev\SupervertalerPortable")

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
        self.server.bodies.append(self.rfile.read(length))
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
EP_A = f"http://127.0.0.1:{portA}/v1"
EP_B = f"http://127.0.0.1:{portB}/v1"


def seed_settings(active="A"):
    doc = {
        "api_keys": {}, "general": {}, "features": {},
        "ui": {"llm_settings": {
            "provider": "custom_openai",
            "custom_openai_active_profile": active,
            "custom_openai_model": "model-a",
            "custom_openai_profiles": [
                {"name": "A", "endpoint": EP_A, "model": "model-a", "api_key": "k-a"},
                {"name": "B", "endpoint": EP_B, "model": "model-b", "api_key": "k-b"},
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
                             QMessageBox, QPushButton, QTabWidget, QWidget)

QDialog.exec = lambda self: QDialog.DialogCode.Rejected
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

import Supervertaler as SV

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" +
          (f"  [{detail}]" if detail and not cond else ""), flush=True)


app = QApplication.instance() or QApplication(sys.argv)
print("[u22] booting app (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
print("[u22] booted", flush=True)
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
check("C0 chat view exists", view is not None)
if view is None:
    os._exit(1)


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


def find_le(page, ph):
    for le in page.findChildren(QLineEdit):
        if le.placeholderText() == ph:
            return le
    return None


def switch_profile(ai_page, name):
    combo = None
    for cb in ai_page.findChildren(QComboBox):
        if any(cb.itemText(i) == name for i in range(cb.count())):
            combo = cb
            break
    combo.setCurrentIndex(combo.findText(name))
    for _ in range(5):
        app.processEvents()
    find_btn(ai_page, "💾 Save AI Settings").click()
    for _ in range(15):
        app.processEvents()


def send(text):
    srvA.bodies.clear()
    srvB.bodies.clear()
    view._chat_input.setPlainText(text)
    view._send_message()
    for _ in range(10):
        app.processEvents()
    last = backend.chat_history[-1] if backend.chat_history else {}
    return {
        "A": len(srvA.bodies), "B": len(srvB.bodies),
        "label": view._model_btn.text(),
        "role": last.get("role"), "content": (last.get("content") or "")[:200],
    }


# ── C1: A active at open ───────────────────────────────────────────────
r = send("ping-one")
check("C1 label names profile A + model-a",
      "A" in r["label"] and "model-a" in r["label"], r["label"])
check("C1 request reaches endpoint A", r["A"] == 1 and r["B"] == 0, str(r))
check("C1 assistant reply from A", "reply from A" in r["content"], r["content"])

# ── C2: switch A -> B in the real Settings UI ─────────────────────────
win._switch_main_tab("Settings")
for _ in range(15):
    app.processEvents()
ai_page = find_page(win, "AI Settings")
check("C2 AI Settings page found", ai_page is not None)
switch_profile(ai_page, "B")
label_after = view._model_btn.text()
check("C2 label refreshed to B immediately",
      "B" in label_after and "model-b" in label_after, label_after)
check("C2 label no longer shows A", "model-a" not in label_after, label_after)
check("C2 client rebuilt to B",
      backend.llm_client is not None
      and backend.llm_client.base_url == EP_B
      and backend.llm_client.model == "model-b",
      str(backend.llm_client and (backend.llm_client.base_url, backend.llm_client.model)))
check("C2 log line shows B",
      any("LLM client: custom_openai/model-b" in l for l in LOGS),
      str([l for l in LOGS if "LLM client" in l][-3:]))

# ── C3: send after the switch ──────────────────────────────────────────
r = send("ping-two")
check("C3 request reaches endpoint B", r["B"] == 1 and r["A"] == 0, str(r))
check("C3 reply from B; label still B",
      "reply from B" in r["content"] and "model-b" in r["label"], str(r))

# ── C4: switch back to A ───────────────────────────────────────────────
switch_profile(ai_page, "A")
r = send("ping-three")
check("C4 back on A: label + request",
      "model-a" in r["label"] and r["A"] == 1 and r["B"] == 0, str(r))

# ── C5: connection error names the profile really used ────────────────
ep = find_le(ai_page, "https://api.example.com/v1")
check("C5 endpoint field found", ep is not None)
if ep is not None:
    ep.setText("http://127.0.0.1:1/v1")
    ep.editingFinished.emit()
    find_btn(ai_page, "💾 Save AI Settings").click()
    for _ in range(15):
        app.processEvents()
    r = send("ping-dead")
    check("C5 error names profile A and the dead host",
          "profile 'A'" in r["content"] and "127.0.0.1:1" in r["content"],
          r["content"])
    # restore the working endpoint for the restart case
    ep = find_le(ai_page, "https://api.example.com/v1")
    ep.setText(EP_A)
    ep.editingFinished.emit()
    find_btn(ai_page, "💾 Save AI Settings").click()
    for _ in range(15):
        app.processEvents()

# ── C6: fresh app instance reads the persisted active profile ─────────
try:
    win.close()
    for _ in range(20):
        app.processEvents()
    del win
    print("[u22] re-booting app for the restart case...", flush=True)
    win2 = SV.SupervertalerQt()
    for _ in range(40):
        app.processEvents()
    pm2 = win2.prompt_manager_qt
    view2 = pm2._ai_tab_chat_view
    label2 = view2._model_btn.text()
    check("C6 restart: label names the persisted profile A",
          "A" in label2 and "model-a" in label2, label2)
    srvA.bodies.clear()
    view2._chat_input.setPlainText("ping-restart")
    view2._send_message()
    for _ in range(10):
        app.processEvents()
    check("C6 restart: send reaches endpoint A", len(srvA.bodies) == 1,
          str(len(srvA.bodies)))
except Exception as e:
    check("C6 restart: label names the persisted profile A", False, repr(e))

print(f"\nSUITE U2.2 chat: {len(PASS)} pass, {len(FAIL)} fail", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(1 if FAIL else 0)
