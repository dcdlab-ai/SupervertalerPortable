"""BATCH U2.0 probe 2.1 — Custom endpoint / Custom MT profiles via the REAL
UI path (Settings -> AI Settings / QuickTrans), upstream v1.10.381 bug class.

Scenarios (all on the live widgets, offscreen):
 P1 seed 2 profiles, open app, AI tab shows them;
 P2 "+" adds a profile (fields filled) -> Save -> settings.json has 3;
 P3 "-" removes the OTHER profile -> Save -> it stays removed and the
    remaining profiles keep their OWN endpoint/model/key (the upstream
    resurrection bug);
 P4 edit a NON-visible profile's fields then save -> edit preserved;
 P5 switch sidebar page away and back -> combo/profiles unchanged;
 P6 quit and re-instantiate the app -> profiles survive restart;
 P7 Custom MT page: add / del / edit / Save -> custom_mt_profiles persisted;
 P8 BOM: settings.json written with UTF-8 BOM -> unified settings still load
    (upstream 381: Notepad/PowerShell 5 saved config unreadable -> data
    "disappeared").

Run (repo cwd, isolated profile):
  QT_QPA_PLATFORM=offscreen python -u p21_profiles_recon.py
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
REPO = r"E:\Dev\SupervertalerPortable"
PROFILE = os.path.join(STAGE, "iso-p21")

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

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QComboBox, QDialog, QInputDialog,
                             QLineEdit, QMessageBox, QPushButton, QWidget)

DATA = os.path.join(PROFILE, "Supervertaler")
SETTINGS_DIR = os.path.join(DATA, "workbench", "settings")
SETTINGS_JSON = os.path.join(SETTINGS_DIR, "settings.json")

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

def seed_settings():
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    doc = {
        "api_keys": {},
        "general": {},
        "features": {},
        "ui": {"llm_settings": {
            "provider": "custom_openai",
            "custom_openai_active_profile": "AlphaOne",
            "custom_openai_profiles": [
                {"name": "AlphaOne", "endpoint": "https://alpha.example.com/v1",
                 "model": "alpha-model", "api_key": "sk-alpha-111"},
                {"name": "BetaTwo", "endpoint": "https://beta.example.com/v1",
                 "model": "beta-model", "api_key": "sk-beta-222"},
            ],
            "custom_mt_profiles": [
                {"name": "MT-One", "endpoint": "https://mt1.example.com/v1",
                 "model": "mt-model-1", "api_key": "sk-mt-1", "raw_mode": True, "enabled": True},
            ],
        }},
    }
    with open(SETTINGS_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)

def read_llm():
    with open(SETTINGS_JSON, "r", encoding="utf-8") as f:
        return json.load(f)["ui"]["llm_settings"]

def find_page(root, title):
    """Find the page whose tab title contains the given text, in any
    QTabWidget or SettingsSidebar (QTabWidget-API mimic) under root
    (root itself included)."""
    from PyQt6.QtWidgets import QTabWidget
    containers = list(root.findChildren(QTabWidget))
    sidebars = [w for w in root.findChildren(QWidget)
                if type(w).__name__ == "SettingsSidebar"]
    if type(root).__name__ == "SettingsSidebar" or isinstance(root, QTabWidget):
        containers.append(root) if isinstance(root, QTabWidget) else sidebars.append(root)
    for c in containers + sidebars:
        for i in range(c.count()):
            if title in c.tabText(i):
                return c.widget(i)
    return None

def find_combo_with(page, text):
    for cb in page.findChildren(QComboBox):
        if any(cb.itemText(i) == text for i in range(cb.count())):
            return cb
    return None

def find_btn(page, text):
    for b in page.findChildren(QPushButton):
        if b.text() == text:
            return b
    return None

def find_lineedit_placeholder(page, ph):
    for le in page.findChildren(QLineEdit):
        if le.placeholderText() == ph:
            return le
    return None

def modal_stub(dialog):
    """Snapshot-only modal stub: reject everything."""
    print(f"  [modal] {type(dialog).__name__} '{dialog.windowTitle()}'", flush=True)
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QInputDialog.getText = staticmethod(lambda *a, **k: ("GammaThree", True))

app = QApplication.instance() or QApplication(sys.argv)

# ── P1: seed + boot ─────────────────────────────────────────────────
seed_settings()
import Supervertaler as SV
print("booting app...", flush=True)
win = SV.SupervertalerQt()
print("booted", flush=True)

for _ in range(30):
    app.processEvents()

win._switch_main_tab("Settings")
for _ in range(10):
    app.processEvents()

ai_page = find_page(win, "AI Settings")
check("P1 ai page found", ai_page is not None)
if ai_page is None:
    json.dump({"pass": PASS, "fail": FAIL}, open(os.path.join(STAGE, "p21_verdict.json"), "w"), indent=1)
    os._exit(1)

combo = find_combo_with(ai_page, "AlphaOne")
check("P1 profile combo found (AlphaOne visible)", combo is not None)
check("P1 both profiles in combo", combo is not None and combo.count() == 2,
      str(combo.count() if combo else -1))
ep = find_lineedit_placeholder(ai_page, "https://api.example.com/v1")
md = find_lineedit_placeholder(ai_page, "e.g. qwen-plus, ep-xxxxx, deepseek-chat")
key = find_lineedit_placeholder(ai_page, "API key for this endpoint (leave empty to use api_keys.txt)")
check("P1 endpoint/model/key inputs found", all(x is not None for x in (ep, md, key)))

save_ai = find_btn(ai_page, "💾 Save AI Settings")
check("P1 save button found", save_ai is not None)

# ── P2: "+" adds a profile, fill fields, Save ───────────────────────
add_btn = None
for b in ai_page.findChildren(QPushButton):
    if b.text() == "+" and b.toolTip() == "Add a new custom API profile":
        add_btn = b
        break
check("P2 + button found", add_btn is not None)
add_btn.click()
for _ in range(5):
    app.processEvents()
check("P2 combo has GammaThree", find_combo_with(ai_page, "GammaThree") is not None)
gcombo = find_combo_with(ai_page, "GammaThree")
gcombo.setCurrentIndex(gcombo.findText("GammaThree"))
for _ in range(5):
    app.processEvents()
ep.setText("https://gamma.example.com/v1")
ep.editingFinished.emit()
md.setText("gamma-model")
md.editingFinished.emit()
key.setText("sk-gamma-333")
key.editingFinished.emit()
save_ai.click()
for _ in range(10):
    app.processEvents()
llm = read_llm()
names = [p["name"] for p in llm.get("custom_openai_profiles", [])]
check("P2 file has 3 profiles", names == ["AlphaOne", "BetaTwo", "GammaThree"], str(names))
g = next((p for p in llm["custom_openai_profiles"] if p["name"] == "GammaThree"), {})
check("P2 gamma fields saved",
      g.get("endpoint") == "https://gamma.example.com/v1" and g.get("model") == "gamma-model"
      and g.get("api_key") == "sk-gamma-333", str(g))

# ── P3: remove BetaTwo -> stays removed, others keep own data ───────
combo.setCurrentIndex(combo.findText("BetaTwo"))
for _ in range(5):
    app.processEvents()
rm_btn = None
for b in ai_page.findChildren(QPushButton):
    if b.text() == "−" and b.toolTip() == "Remove the selected profile":
        rm_btn = b
        break
check("P3 − button found", rm_btn is not None)
rm_btn.click()
for _ in range(5):
    app.processEvents()
save_ai.click()
for _ in range(10):
    app.processEvents()
llm = read_llm()
names = [p["name"] for p in llm.get("custom_openai_profiles", [])]
check("P3 BetaTwo removed from file", names == ["AlphaOne", "GammaThree"], str(names))
a = next((p for p in llm["custom_openai_profiles"] if p["name"] == "AlphaOne"), {})
check("P3 AlphaOne keeps own data",
      a.get("endpoint") == "https://alpha.example.com/v1" and a.get("api_key") == "sk-alpha-111",
      str(a))
g = next((p for p in llm["custom_openai_profiles"] if p["name"] == "GammaThree"), {})
check("P3 GammaThree keeps own data", g.get("api_key") == "sk-gamma-333", str(g))
check("P3 combo shows 2", combo.count() == 2, str(combo.count()))
check("P3 BetaTwo not resurrected in combo",
      combo.findText("BetaTwo") < 0)

# ── P4: edit non-visible profile then save ──────────────────────────
combo.setCurrentIndex(combo.findText("AlphaOne"))
for _ in range(5):
    app.processEvents()
md.setText("alpha-model-v2")
md.editingFinished.emit()
# switch selection so AlphaOne is not the visible profile when saving
combo.setCurrentIndex(combo.findText("GammaThree"))
for _ in range(5):
    app.processEvents()
save_ai.click()
for _ in range(10):
    app.processEvents()
llm = read_llm()
a = next((p for p in llm["custom_openai_profiles"] if p["name"] == "AlphaOne"), {})
check("P4 non-visible edit preserved", a.get("model") == "alpha-model-v2", str(a))

# ── P5: switch sidebar page away and back ───────────────────────────
idx_settings = win.main_tabs.indexOf(win.main_tabs.findChild(QWidget)) if False else None
# navigate away by switching main tab and back
win._switch_main_tab("Editor")
for _ in range(10):
    app.processEvents()
win._switch_main_tab("Settings")
for _ in range(10):
    app.processEvents()
ai_page2 = find_page(win, "AI Settings")
combo2 = find_combo_with(ai_page2, "AlphaOne")
check("P5 page persists after tab switch", combo2 is not None and combo2.count() == 2,
      str(combo2.count() if combo2 else -1))
llm_now = read_llm()
check("P5 file unchanged by navigation",
      [p["name"] for p in llm_now["custom_openai_profiles"]] == ["AlphaOne", "GammaThree"])

# ── P7: Custom MT page add/edit/del ─────────────────────────────────
qt_page = find_page(win.settings_tabs, "QuickTrans")
check("P7 quicktrans page found", qt_page is not None)
mtcombo = find_combo_with(qt_page, "MT-One")
check("P7 mt combo found", mtcombo is not None)
mtep = find_lineedit_placeholder(qt_page, "http://127.0.0.1:1234/v1")
check("P7 mt endpoint input found", mtep is not None)
# add
QInputDialog.getText = staticmethod(lambda *a, **k: ("MT-Two", True))
mt_add = None
for b in qt_page.findChildren(QPushButton):
    if b.text() == "+":
        mt_add = b
        break
if mt_add:
    mt_add.click()
    for _ in range(5):
        app.processEvents()
mtcombo2 = find_combo_with(qt_page, "MT-Two")
check("P7 MT-Two added", mtcombo2 is not None)
if mtcombo2:
    mtcombo2.setCurrentIndex(mtcombo2.findText("MT-Two"))
    for _ in range(5):
        app.processEvents()
    mtep = find_lineedit_placeholder(qt_page, "http://127.0.0.1:1234/v1")
    mtep.setText("https://mt2.example.com/v1")
    mtep.editingFinished.emit()
    # edit MT-One while not visible
    mtcombo2.setCurrentIndex(mtcombo2.findText("MT-One"))
    for _ in range(5):
        app.processEvents()
    mtep.setText("https://mt1b.example.com/v1")
    mtep.editingFinished.emit()
    mtcombo2.setCurrentIndex(mtcombo2.findText("MT-Two"))
    for _ in range(5):
        app.processEvents()
    # delete MT-Two
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    mt_del = None
    for b in qt_page.findChildren(QPushButton):
        if b.text() == "−":
            mt_del = b
            break
    if mt_del:
        mt_del.click()
        for _ in range(5):
            app.processEvents()
qt_save = find_btn(qt_page, "💾 Save QuickTrans Settings")
check("P7 quicktrans save button", qt_save is not None)
if qt_save:
    qt_save.click()
    for _ in range(10):
        app.processEvents()
llm = read_llm()
mt = llm.get("custom_mt_profiles", [])
mt_names = [p["name"] for p in mt]
check("P7 mt profiles == [MT-One] (MT-Two deleted)", mt_names == ["MT-One"], str(mt_names))
if mt:
    check("P7 MT-One edit persisted", mt[0].get("endpoint") == "https://mt1b.example.com/v1",
          str(mt[0]))

# ── P6: restart persistence (second instantiation, same profile) ────
try:
    win.close()
except Exception as e:
    print("  close:", e, flush=True)
for _ in range(20):
    app.processEvents()
print("booting app again...", flush=True)
win2 = SV.SupervertalerQt()
print("booted 2", flush=True)
for _ in range(30):
    app.processEvents()
llm_loaded = win2.settings_service.load_llm_settings()
names = [p["name"] for p in llm_loaded.get("custom_openai_profiles", [])]
check("P6 restart: profiles survive", names == ["AlphaOne", "GammaThree"], str(names))
a = next((p for p in llm_loaded["custom_openai_profiles"] if p["name"] == "AlphaOne"), {})
check("P6 restart: AlphaOne model v2", a.get("model") == "alpha-model-v2", str(a))
mt = llm_loaded.get("custom_mt_profiles", [])
check("P6 restart: mt profiles survive", [p["name"] for p in mt] == ["MT-One"], str(mt))
win2.close()
for _ in range(20):
    app.processEvents()

# ── P8: BOM in settings.json ────────────────────────────────────────
raw = open(SETTINGS_JSON, "rb").read()
open(SETTINGS_JSON, "wb").write(b"\xef\xbb\xbf" + raw)
llm_bom = win2.settings_service.load_llm_settings()
check("P8 BOM settings.json still readable",
      [p["name"] for p in llm_bom.get("custom_openai_profiles", [])] == ["AlphaOne", "GammaThree"],
      str(llm_bom.get("custom_openai_profiles"))[:120])

# P8b: last_directory.json with BOM (state_root = build root = PROFILE)
try:
    from modules.config_manager import ConfigManager
    cm = ConfigManager()
    ld = os.path.join(PROFILE, "last_directory.json")
    os.makedirs(os.path.dirname(ld), exist_ok=True)
    open(ld, "wb").write(b"\xef\xbb\xbf" + json.dumps({"last_directory": "E:\\x"}).encode())
    check("P8b last_directory BOM readable", cm.get_last_directory() == "E:\\x",
          cm.get_last_directory())
except Exception as e:
    check("P8b last_directory BOM readable", False, repr(e))

verdict = {"pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, "p21_verdict.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p21: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
