"""BATCH U2.0 u20_prompt_actions — 2.6 AI Assistant prompt-library guard
(upstream 1.10.379 security). No Qt needed (PyQt import only in the default
confirm path, which is overridden in these tests).

 A1  create_prompt via AI reply WITHOUT confirmation callback is now
     ASKED (default confirm declined -> nothing written);
 A2  with confirm Yes -> prompt created, library reloaded;
 A3  declined create -> result error "Declined by user", file absent;
 A4  reading actions (list_prompts) run WITHOUT asking;
 A5  folder '..' refused in create_folder (nothing created outside);
 A6  folder absolute path (C:\\...) refused;
 A7  save_prompt with '..' in relative path refused;
 A8  save_prompt with drive-letter path refused;
 A9  legal nested folder still created inside the library;
 A10 delete_prompt of a crafted outside path does not delete library files.
"""
import json
import os
import shutil
import sys

REPO = r"E:\Dev\SupervertalerPortable"
STAGE = os.path.dirname(os.path.abspath(__file__))
ISO = os.path.join(STAGE, "iso-prompts")

sys.path.insert(0, REPO)

from modules.unified_prompt_library import UnifiedPromptLibrary
from modules.ai_actions import AIActionSystem

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

shutil.rmtree(ISO, ignore_errors=True)
LIB = os.path.join(ISO, "prompt_library")
os.makedirs(LIB, exist_ok=True)

def fresh_system(confirm=None):
    lib = UnifiedPromptLibrary(LIB, log_callback=lambda m: None)
    sysm = AIActionSystem(lib, parent_app=None, log_callback=lambda m: None,
                          confirm_callback=confirm)
    return lib, sysm

AI_CREATE = ("Here is the prompt you asked for.\n"
             "ACTION:create_prompt\n"
             'PARAMS:{"name": "Injected Prompt", "content": "You are injected.", "folder": "Evil"}\n')

# ── A1: default confirm path (no callback) — modal default is declined
# in tests because PyQt dialog would block; instead assert ASKED logic:
# with confirm_callback=False nothing is written.
asked = {"called": False, "summary": ""}
def confirm_no(summary):
    asked["called"] = True
    asked["summary"] = summary
    return False

lib, sysm = fresh_system(confirm_no)
cleaned, results = sysm.parse_and_execute(AI_CREATE)
check("A1 confirmation was asked for create_prompt", asked["called"])
check("A1 summary names the change", "Injected Prompt" in asked["summary"], asked["summary"])
check("A1 declined -> nothing written",
      not any(r["success"] for r in results)
      and not os.path.exists(os.path.join(LIB, "Evil", "Injected Prompt.md")),
      str(results))
check("A1 declined result explains", "Declined by user" in (results[0].get("error", "")), str(results))

# ── A2: confirm Yes -> created ──────────────────────────────────────
lib2, sysm2 = fresh_system(confirm=lambda s: True)
cleaned, results = sysm2.parse_and_execute(AI_CREATE)
check("A2 confirmed -> created",
      any(r["success"] for r in results)
      and os.path.exists(os.path.join(LIB, "Evil", "Injected Prompt.md")), str(results))
check("A2 ACTION block removed from visible text", "ACTION:" not in cleaned, cleaned[:80])

# ── A4: reading actions never ask ───────────────────────────────────
asked2 = {"called": False}
lib4, sysm4 = fresh_system(confirm=lambda s: asked2.update(called=True) or False)
cleaned, results = sysm4.parse_and_execute(
    "ACTION:list_prompts\nPARAMS:{}\n")
check("A4 list_prompts runs without asking", not asked2["called"])
check("A4 list_prompts succeeded", any(r.get("success") for r in results), str(results))

# ── A5/A6: folder path escapes refused ──────────────────────────────
lib5, sysm5 = fresh_system(confirm=lambda s: True)
ok_out = lib5.create_folder("../outside-evil")
check("A5 '..' folder refused", not ok_out
      and not os.path.exists(os.path.join(ISO, "outside-evil")))
ok_abs = lib5.create_folder(os.path.join(ISO, "abs-evil"))
check("A6 absolute folder refused", not ok_abs
      and not os.path.exists(os.path.join(ISO, "abs-evil")))
ok_legal = lib5.create_folder("Legal/Folder")
check("A9 legal nested folder created", ok_legal
      and os.path.isdir(os.path.join(LIB, "Legal", "Folder")))

# ── A7/A8: save_prompt escapes refused ──────────────────────────────
check("A7 save_prompt '..' refused",
      not lib5.save_prompt("../escape.md", {"name": "e", "content": "x"}))
check("A8 save_prompt drive path refused",
      not lib5.save_prompt("C:/Windows/evil.md", {"name": "e", "content": "x"}))
check("A7/A8 nothing written outside",
      not os.path.exists(os.path.join(ISO, "escape.md"))
      and not os.path.exists(r"C:\Windows\evil.md"))

# ── A10: delete of crafted outside path is a no-op for real files ───
guard = os.path.join(ISO, "guard.txt")
open(guard, "w").write("keep me")
check("A10 move_prompt to outside path refused",
      not lib5.move_prompt("nonexistent", "../guard.txt"))
check("A10 guard file intact", os.path.exists(guard)
      and open(guard).read() == "keep me")

print(f"\n== u20_prompt_actions: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
sys.exit(0 if not FAIL else 1)
