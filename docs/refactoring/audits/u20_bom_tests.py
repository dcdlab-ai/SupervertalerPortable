"""BATCH U2.0 u20_bom_tests — 2.9 BOM resilience of user-editable JSON
settings (upstream 1.10.381: Notepad / PowerShell 5 save a BOM; the data
"disappeared"). No Qt, no app.

 B1  settings.json with BOM -> llm_settings load intact (profiles, keys);
 B2  settings.json with BOM -> general settings load;
 B3  last_directory.json with BOM -> get_last_directory intact;
 B4  shortcuts.json with BOM -> ShortcutManager loads custom shortcuts;
 B5  corrupted settings.json (garbage bytes) -> load returns defaults, no
     crash, warning logged, file left untouched on disk;
 B6  missing drive/folder -> load no-crash, save reports and does not raise.
"""
import io
import json
import os
import shutil
import sys
from pathlib import Path

REPO = r"E:\Dev\SupervertalerPortable"
STAGE = os.path.dirname(os.path.abspath(__file__))
ISO = os.path.join(STAGE, "iso-bom")

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

shutil.rmtree(ISO, ignore_errors=True)
os.makedirs(ISO, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = ISO

sys.path.insert(0, REPO)

from modules.settings_service import SettingsService
from modules.config_manager import ConfigManager

LOGGED = []
SETTINGS_DIR = Path(ISO) / "Supervertaler" / "workbench" / "settings"
SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
svc = SettingsService(SETTINGS_DIR, log=lambda m: LOGGED.append(m))
SETTINGS_JSON = SETTINGS_DIR / "settings.json"

def write_bom(doc: dict, path: Path):
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8"))

llm = {"provider": "custom_openai",
       "custom_openai_active_profile": "P1",
       "custom_openai_profiles": [{"name": "P1", "endpoint": "https://x/v1", "model": "m", "api_key": "k"}]}
general = {"restore_last_project": True, "target_language": "Russian"}

# B1/B2: llm + general survive a BOM
write_bom({"api_keys": {}, "general": general, "features": {},
           "ui": {"llm_settings": llm}}, SETTINGS_JSON)
got = svc.load_llm_settings()
check("B1 llm profiles survive BOM",
      [p["name"] for p in got.get("custom_openai_profiles", [])] == ["P1"], str(got)[:120])
check("B1 llm endpoint survives BOM",
      got.get("custom_openai_profiles", [{}])[0].get("endpoint") == "https://x/v1")
gen = svc._load_general_settings_from_file()
check("B2 general survives BOM", gen.get("target_language") == "Russian", str(gen)[:120])

# B3: last_directory.json with BOM
cm = ConfigManager()
ld = cm.state_path
ld.write_bytes(b"\xef\xbb\xbf" + json.dumps({"last_directory": "E:\\proj"}).encode())
check("B3 last_directory BOM", cm.get_last_directory() == "E:\\proj", cm.get_last_directory())

# B4: shortcuts.json with BOM
from modules.shortcut_manager import ShortcutManager
SH_DIR = SETTINGS_DIR
sh_path = SH_DIR / "shortcuts.json"
sh_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(
    {"shortcuts": {"open_project": {"key": "Ctrl+R", "description": "Open project"}},
     "disabled": [], "applied_migrations": []}).encode())
sm = ShortcutManager(sh_path)
check("B4 shortcuts BOM", sm.custom_shortcuts.get("open_project", {}).get("key") == "Ctrl+R",
      str(sm.custom_shortcuts))

# B5: corrupted settings.json -> defaults, warning, file untouched
raw_before = SETTINGS_JSON.read_bytes()
SETTINGS_JSON.write_bytes(b"\x00\xff\xfe{not json at all")
LOGGED.clear()
got = svc.load_llm_settings()
check("B5 corrupted -> defaults", got.get("custom_openai_profiles", []) == [] and "custom_openai_profiles" not in got or got.get("custom_openai_profiles") in (None, []),
      str(got)[:120])
check("B5 warning logged", any("Could not read" in m for m in LOGGED), str(LOGGED))
check("B5 file untouched", SETTINGS_JSON.read_bytes() == b"\x00\xff\xfe{not json at all")

# B6: missing folder on the path -> no crash on load, no crash on save
svc_missing = SettingsService(Path(ISO) / "no-such-place" / "deeper", log=lambda m: LOGGED.append(m))
try:
    got = svc_missing._load_general_settings_from_file()
    check("B6 load missing dir no-crash", isinstance(got, dict))
except Exception as e:
    check("B6 load missing dir no-crash", False, repr(e))
try:
    svc_missing.save_general_settings({"target_language": "Dutch"})
    check("B6 save missing dir no-crash", (Path(ISO) / "no-such-place" / "deeper" / "settings.json").exists())
except Exception as e:
    check("B6 save missing dir no-crash", False, repr(e))

print(f"\n== u20_bom_tests: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
sys.exit(0 if not FAIL else 1)
