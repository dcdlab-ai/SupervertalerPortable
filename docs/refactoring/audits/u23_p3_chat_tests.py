"""BATCH U2.3 Part 3 repro/tests — chat bubble geometry under panel resizing.

Standalone real ChatViewWidget + real ChatBackend (stub parent app, no network).
Sequence matching the report: messages arrive while the panel is WIDE
(900 px), then the panel is narrowed to 300/500 and widened back to 900.

Metrics per stage: visual item rects (overlap = next.top() < prev.bottom()),
and stored item height vs delegate height needed at the current viewport.

Run:
  QT_QPA_PLATFORM=windows E:\\Dev\\python-embed\\python.exe -u u23_p3_chat_tests.py <outdir>
Exit code 0 = all checks passed.
"""
import json
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\Work_temp\SupervertalerPortable\u23\tests\p3"
os.makedirs(OUT, exist_ok=True)

REPO = r"E:\Dev\SupervertalerPortable"
os.environ.setdefault("QT_QPA_PLATFORM", "windows")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.path.insert(0, REPO)

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QStyleOptionViewItem

app = QApplication.instance() or QApplication(sys.argv)

from modules.chat_backend import ChatBackend
from modules.chat_view_widget import ChatViewWidget

PROFILE = {"name": "P", "endpoint": "http://127.0.0.1:9/v1", "model": "model-p",
           "api_key": "k"}


class StubApp:
    current_provider = "custom_openai"
    current_model = "model-p"

    def load_llm_settings(self):
        return {"provider": "custom_openai",
                "custom_openai_active_profile": "P",
                "custom_openai_profiles": [dict(PROFILE)]}

    def load_api_keys(self):
        return {}

    def _get_active_custom_profile(self, settings, profile_name=None):
        return dict(PROFILE)

    def _custom_llm_ready(self, settings=None):
        return True

    def create_llm_client(self, provider, model, api_keys, settings=None,
                          profile_name=None):
        return None


backend = ChatBackend(StubApp(), Path(OUT) / "conversation.json",
                      log_callback=lambda m: None)
view = ChatViewWidget(backend)
view.resize(900, 800)
view.show()
QTest.qWait(150)

LONG = ("This is a long chat message used to reproduce the narrow-panel layout "
        "in the editor's right-hand Chat tab. Several sentences, so it wraps "
        "across many lines at any sensible panel width. ") * 3


def add_msgs(n=3):
    for i in range(n):
        backend.add_message("user", f"Question {i + 1}. " + LONG, save=False)
        backend.add_message("assistant", f"Answer {i + 1}. " + LONG, save=False,
                            metadata={"model": "model-p", "tokens_in": 1200,
                                      "tokens_out": 800, "cost_usd": 0.0,
                                      "duration_s": 2.5})
    QTest.qWait(150)


def measure(tag):
    v = view._chat_display
    items = [v.item(i) for i in range(v.count())]
    rects = [v.visualItemRect(it) for it in items]
    overlaps = []
    for i in range(1, len(rects)):
        if rects[i].top() < rects[i - 1].bottom():
            overlaps.append({"pair": [i - 1, i], "prev_bottom": rects[i - 1].bottom(),
                             "next_top": rects[i].top(),
                             "by_px": rects[i - 1].bottom() - rects[i].top()})
    opt = QStyleOptionViewItem()
    opt.rect = v.viewport().rect()
    delegate = v.itemDelegate()
    short = []
    for i, it in enumerate(items):
        needed = delegate.sizeHint(opt, v.indexFromItem(it)).height()
        if it.sizeHint().height() < needed - 1:
            short.append({"i": i, "stored": it.sizeHint().height(), "needed": needed})
    return {
        "tag": tag, "view_w": view.width(),
        "viewport_w": v.viewport().width(), "count": len(items),
        "overlaps": overlaps, "short": short,
        "rects": [[r.top(), r.bottom(), r.width()] for r in rects],
    }


report = {"stages": []}
# 1) messages arrive at a WIDE panel (the editor case from the report)
view.resize(900, 800)
QTest.qWait(150)
add_msgs(3)
report["add_at_900"] = measure("add_at_900")

# 2) narrow to 300, 500, back to 900
for w in (300, 500, 900):
    view.resize(w, 800)
    QTest.qWait(250)
    m = measure(f"resize_{w}")
    report["stages"].append(m)
    print(f"[p3] new={w} viewport={m['viewport_w']} overlaps={len(m['overlaps'])} "
          f"short={len(m['short'])}", flush=True)

# 3) a new message arriving while the panel is narrow
view.resize(300, 800)
QTest.qWait(200)
backend.add_message("assistant", "New narrow answer. " + LONG, save=False,
                    metadata={"model": "model-p", "tokens_in": 10, "tokens_out": 900,
                              "cost_usd": 0.0, "duration_s": 1.0})
backend.add_message("user", "New narrow question. " + LONG, save=False)
QTest.qWait(250)
report["new_at_300"] = measure("new_at_300")
print(f"[p3] new_at_300 overlaps={len(report['new_at_300']['overlaps'])} "
      f"short={len(report['new_at_300']['short'])}", flush=True)

# 4) footer / sender label inside the painted bubble: an assistant bubble must be
#    tall enough for text + label + timestamp + metadata (delegate contract).
opt = QStyleOptionViewItem()
opt.rect = view._chat_display.viewport().rect()
dlg = view._chat_display.itemDelegate()
extra = dlg.label_height + dlg.timestamp_height + dlg.meta_height
report["height_contract"] = {
    "label+timestamp+meta": extra,
    "assistant_item_height": report["new_at_300"]["rects"][-2][2] if report["new_at_300"]["rects"] else None,
}

# verdict
checks = {
    "wide_add_no_overlap": not report["add_at_900"]["overlaps"],
    "narrow_no_overlap": all(not s["overlaps"] for s in report["stages"]),
    "new_narrow_no_overlap": not report["new_at_300"]["overlaps"],
    "no_short_items_narrow": (not report["stages"][0]["short"]
                              and not report["new_at_300"]["short"]),
}
report["checks"] = checks
with open(os.path.join(OUT, "p3_verdict.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

ok = all(checks.values())
print("CHECKS:", json.dumps(checks), flush=True)
print("VERDICT:", "PASS" if ok else "FAIL", flush=True)
with open(os.path.join(OUT, "p3_tests.log"), "w", encoding="utf-8") as f:
    json.dump(checks, f, indent=2)
app.quit()
sys.exit(0 if ok else 1)
