# -*- coding: utf-8 -*-
"""Translation Memories for this project (BATCH TM7.2, Часть А).

Modal dialog shown AFTER a project is created from any creation path
(New Project / import_simple_txt / import_docx_from_path /
_import_multifile_project) and from the Project menu in edit mode for the
OPEN project. Decides which TMs the project reads (Read = tm_activation
for the project) — the choice is applied by
apply_project_tm_choice() in the main window, not here.

Design constraints (решения координатора, BATCH TM7.2):
  - no DB schema / .svproj format changes: only the existing
    tm_activation table and the existing tm_settings['activated_tm_ids']
    snapshot key are used;
  - Write stays a GLOBAL flag (translation_memories.read_only): the
    dialog shows it read-only and never modifies it;
  - three modes: create a new TM for the project (name defaults to the
    project name, languages = the project pair, Read+Write on — the same
    create_tm/activate_tm primitives as "+ Create New TM"), use existing
    TMs (per-TM Read checkboxes), or no TM for this project;
  - Cancel: in creation mode = "No TM for this project" (with a log
    line); in edit mode = nothing changes.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView,
    QLabel, QPushButton, QStackedWidget, QVBoxLayout,
    QTableWidget, QTableWidgetItem, QLineEdit, QWidget,
)
from modules.styled_widgets import CheckmarkCheckBox, CheckmarkRadioButton


def _slugify(name: str) -> str:
    """TM id from a display name — the same rule as _show_create_tm_dialog's
    auto-generation (lowercase, spaces/hyphens → underscores, alnum only)."""
    slug = (name or "").strip().lower().replace(' ', '_').replace('-', '_')
    return ''.join(c for c in slug if c.isalnum() or c == '_')


class ProjectTMDialog(QDialog):
    """«Translation Memories for this project» — see the module docstring.

    create_mode=True  — a project has just been created; the "create a new
                        TM" radio is the default; Cancel acts as "No TM".
    create_mode=False — edit mode for the OPEN project (Project menu);
                        the mode starts on "Use existing TMs" with the
                        CURRENT per-project Read state; Cancel keeps
                        everything as it was.
    """

    def __init__(self, parent, tms, project_name, project_pair,
                 active_slugs=(), create_mode=True):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Translation Memories for this project"))
        self.setMinimumWidth(560)
        self.setModal(True)

        self._tms = list(tms or [])
        self._create_mode = bool(create_mode)
        self._apply_create = None  # set below (button inside the stack page)

        layout = QVBoxLayout(self)

        title = QLabel(self.tr("Translation Memories for this project"))
        f = title.font()
        f.setBold(True)
        title.setFont(f)
        layout.addWidget(title)

        # --- Mode radios -------------------------------------------------
        # BATCH TM7.3 (задача 1): CheckmarkRadioButton вместо «голых»
        # QRadioButton — под темой QSS сырой QRadioButton не рисует отметку
        # выбранного состояния (замер tm73 recon «до»), Checkmark-виджеты
        # вкладки TMs рисуют зелёную заливку + белую точку/галочку всегда.
        self.rb_create = CheckmarkRadioButton(
            self.tr("Create a new TM for this project"))
        self.rb_existing = CheckmarkRadioButton(self.tr("Use existing TMs"))
        self.rb_none = CheckmarkRadioButton(self.tr("No TM for this project"))

        layout.addWidget(self.rb_create)
        layout.addWidget(self.rb_existing)
        layout.addWidget(self.rb_none)

        # --- Stacked detail pages ---------------------------------------
        self.stack = QStackedWidget()

        # Page 0: create a new TM
        page_create = QWidget()
        form = QVBoxLayout(page_create)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel(self.tr("TM name:")))
        self.name_edit = QLineEdit(project_name or "")
        name_row.addWidget(self.name_edit)
        form.addLayout(name_row)
        pair_text = " → ".join(p or "?" for p in project_pair)
        self.pair_label = QLabel(self.tr("Languages: {0}").format(pair_text))
        self.pair_label.setToolTip(self.tr(
            "The TM uses the language pair of this project"))
        form.addWidget(self.pair_label)
        form.addWidget(QLabel(self.tr(
            "The new TM will be created with Read and Write enabled "
            "when OK is pressed")))
        form.addStretch()
        self.stack.addWidget(page_create)

        # Page 1: use existing TMs
        page_existing = QWidget()
        ex_layout = QVBoxLayout(page_existing)
        self.tm_table = QTableWidget(len(self._tms), 5)
        self.tm_table.setHorizontalHeaderLabels([
            self.tr("Read"), self.tr("Name"), self.tr("Languages"),
            self.tr("Entries"), self.tr("Write")])
        self.tm_table.verticalHeader().setVisible(False)
        self.tm_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tm_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.tm_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._fill_tm_table(active_slugs)
        ex_layout.addWidget(self.tm_table)
        btn_row = QHBoxLayout()
        select_all_btn = QPushButton(self.tr("Select all"))
        select_all_btn.clicked.connect(lambda: self._set_all_read(True))
        clear_btn = QPushButton(self.tr("Clear"))
        clear_btn.clicked.connect(lambda: self._set_all_read(False))
        btn_row.addWidget(select_all_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()
        ex_layout.addLayout(btn_row)
        hint = QLabel(self.tr(
            "TMs with Write on will also receive confirmed segments"))
        hint.setWordWrap(True)
        ex_layout.addWidget(hint)
        self.stack.addWidget(page_existing)

        # Page 2: no TM
        page_none = QWidget()
        none_layout = QVBoxLayout(page_none)
        none_layout.addWidget(QLabel(self.tr(
            "No TM will be active for this project: segments will not be "
            "matched against any TM and confirmed segments will not be "
            "saved to any TM.")))
        none_layout.addStretch()
        self.stack.addWidget(page_none)

        layout.addWidget(self.stack)

        # --- OK / Cancel --------------------------------------------------
        btns = QHBoxLayout()
        btns.addStretch()
        ok_btn = QPushButton(self.tr("OK"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton(self.tr("Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

        # Radio wiring: mode radio → stacked page.
        self.rb_create.toggled.connect(
            lambda on: on and self.stack.setCurrentIndex(0))
        self.rb_existing.toggled.connect(
            lambda on: on and self.stack.setCurrentIndex(1))
        self.rb_none.toggled.connect(
            lambda on: on and self.stack.setCurrentIndex(2))

        # Initial mode.
        if self._create_mode:
            self.rb_create.setChecked(True)
        else:
            self.rb_existing.setChecked(True)

    # ------------------------------------------------------------------
    # Table helpers
    # ------------------------------------------------------------------

    def _fill_tm_table(self, active_slugs):
        active = set(active_slugs or ())
        for row, tm in enumerate(self._tms):
            # BATCH TM7.3 (задача 1): CheckmarkCheckBox — тот же вид, что у
            # галок Read на вкладке TMs (зелёная заливка + белая галочка у
            # включённых, пустая рамка у выключенных).
            read_cb = CheckmarkCheckBox()
            read_cb.setChecked(tm['tm_id'] in active)
            self.tm_table.setCellWidget(row, 0, read_cb)
            self.tm_table.setItem(row, 1, QTableWidgetItem(tm['name']))
            pair = f"{tm.get('source_lang') or '?'} → {tm.get('target_lang') or '?'}"
            self.tm_table.setItem(row, 2, QTableWidgetItem(pair))
            self.tm_table.setItem(
                row, 3, QTableWidgetItem(str(tm.get('entry_count', 0))))
            # Write is a GLOBAL flag — indicator only, never edited here.
            writable = not bool(tm.get('read_only', False))
            write_item = QTableWidgetItem("✓" if writable else "—")
            write_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            write_item.setToolTip(self.tr(
                "Write is a global flag (set it in the TMs tab)"))
            write_item.setForeground(QColor("#2196F3" if writable else "#999999"))
            self.tm_table.setItem(row, 4, write_item)

    def _set_all_read(self, checked):
        for row in range(self.tm_table.rowCount()):
            cb = self.tm_table.cellWidget(row, 0)
            if cb is not None:
                cb.setChecked(checked)

    # ------------------------------------------------------------------
    # Result
    # ------------------------------------------------------------------

    def mode(self) -> str:
        """'create' | 'existing' | 'none' — the current radio choice."""
        if self.rb_create.isChecked():
            return "create"
        if self.rb_existing.isChecked():
            return "existing"
        return "none"

    def new_tm_name(self) -> str:
        return self.name_edit.text().strip()

    def selected_slugs(self):
        """tm_id slugs ticked Read on the existing-TMs page."""
        out = []
        for row, tm in enumerate(self._tms):
            cb = self.tm_table.cellWidget(row, 0)
            if cb is not None and cb.isChecked():
                out.append(tm['tm_id'])
        return out
