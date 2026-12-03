"""
Chat View Widget for Supervertaler
=====================================

A self-contained QWidget that displays a chat conversation and provides
input controls. Multiple instances connect to the same ChatBackend so
they all stay in sync.
"""

import base64
from io import BytesIO

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QCursor, QAction, QImage
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QLabel, QFrame, QMenu, QApplication,
    QAbstractItemView, QListView, QSizePolicy, QToolTip,
)

from modules.chat_backend import ChatBackend
from modules.chat_message_delegate import ChatMessageDelegate
from modules.llm_clients import LLMTruncatedError


class ChatViewWidget(QWidget):
    """
    Complete chat view: message list + input + send/clear buttons.

    Parameters:
        backend: ChatBackend instance (shared across views)
        compact: tighter spacing for embedding in a floating window

    Note: the AutoPrompt button used to live in this widget (gated by a
    ``show_autoprompt`` constructor flag). It now lives in the Prompt
    Library toolbar instead, since AutoPrompt creates a prompt that
    naturally belongs in the library next to other prompts.
    """

    # Emitted when the user presses Escape in the input field
    escape_pressed = pyqtSignal()

    def __init__(self, backend: ChatBackend, parent=None, *,
                 compact: bool = False):
        super().__init__(parent)
        self._backend = backend
        self._compact = compact

        self._chat_display: QListWidget = None
        self._chat_input: QPlainTextEdit = None
        self._thinking_label: QLabel = None
        self._thinking_timer: QTimer = None
        self._thinking_dots: int = 0
        self._pending_images: list = []  # List of (label, base64_str) tuples
        self._drag_start = None  # tracks a drag attempt for the copy hint
        # BATCH U2.3: debounced re-layout of message heights on panel resize.
        self._relayout_timer: QTimer = None

        self._init_ui()
        self._connect_backend()
        self._load_existing_history()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _init_ui(self):
        layout = QVBoxLayout(self)
        m = 2 if self._compact else 5
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(3 if self._compact else 5)

        # Chat display
        self._chat_display = QListWidget()
        self._chat_display.setItemDelegate(ChatMessageDelegate(self._chat_display))
        self._chat_display.setStyleSheet("""
            QListWidget {
                background-color: #FFFFFF;
                border: 1px solid #E8E8EA;
                border-radius: 4px;
                font-size: 9pt;
                font-family: 'Segoe UI', system-ui, sans-serif;
            }
            QListWidget::item { border: none; background: transparent; }
            QListWidget::item:selected { background: transparent; }
            QListWidget::item:hover { background: transparent; }
        """)
        self._chat_display.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._chat_display.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._chat_display.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._chat_display.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        # BATCH U2.3: bubble heights depend on the viewport width (the delegate
        # wraps the message text). «Fixed» resize mode kept the geometry that
        # was calculated for the old width, so narrowing the panel made the
        # bubbles overlap. Adjust mode re-lays out on resize; resizeEvent()
        # additionally re-computes each item's height (see
        # _relayout_message_heights) once the scrollbar state has settled.
        self._chat_display.setResizeMode(QListView.ResizeMode.Adjust)
        self._chat_display.setSpacing(0)
        self._chat_display.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self._chat_display.customContextMenuRequested.connect(
            self._show_context_menu
        )
        # Double-clicking a message opens it in a selectable/copyable viewer.
        # The list items are painted (not real widgets), so in-place text
        # selection isn't possible; this viewer is how users select and copy
        # part of a message rather than only the whole thing.
        self._chat_display.itemDoubleClicked.connect(
            self._open_message_viewer
        )
        # The bubbles are painted, not text widgets, so click-dragging to
        # select does nothing. Watch the viewport for a drag attempt and
        # nudge the user toward the right-click copy menu (improves
        # discoverability without the full inline-selection rewrite).
        self._chat_display.viewport().installEventFilter(self)
        layout.addWidget(self._chat_display, 1)

        # Context chips row (above input)
        self._context_chips_row = QHBoxLayout()
        self._context_chips_row.setContentsMargins(2, 0, 2, 0)
        self._context_chips_row.setSpacing(4)
        self._context_toggles = {}
        self._init_context_chips()
        layout.addLayout(self._context_chips_row, 0)

        # Image attachment strip (hidden until images are pasted)
        self._image_strip = QHBoxLayout()
        self._image_strip.setContentsMargins(2, 0, 2, 0)
        self._image_strip.setSpacing(4)
        self._image_strip_widget = QWidget()
        self._image_strip_widget.setLayout(self._image_strip)
        self._image_strip_widget.hide()
        layout.addWidget(self._image_strip_widget, 0)

        # Input area
        input_frame = QFrame()
        input_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #E0E0E0;
                border-radius: 5px;
                padding: 5px;
            }
        """)
        input_layout = QVBoxLayout(input_frame)
        input_layout.setContentsMargins(5, 5, 5, 5)
        input_layout.setSpacing(5)

        self._chat_input = QPlainTextEdit()
        self._chat_input.setMaximumHeight(80 if not self._compact else 60)
        self._chat_input.setPlaceholderText(
            "Type your message here... (Shift+Enter for new line, Esc to return)"
        )
        self._chat_input.setStyleSheet("""
            QPlainTextEdit {
                border: none; font-size: 10pt;
                color: #1a1a1a; background-color: white;
                padding: 4px;
            }
        """)
        self._chat_input.installEventFilter(self)
        input_layout.addWidget(self._chat_input)

        # Bottom row: Clear (left) | stretch | model selector | Send (right)
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)
        bottom_row.setSpacing(6)

        clear_btn = QPushButton("Clear")
        clear_btn.setStyleSheet("""
            QPushButton {
                color: #787878; background: transparent;
                border: none; font-size: 8pt; padding: 2px 6px;
            }
            QPushButton:hover { color: #424242; }
        """)
        clear_btn.clicked.connect(self._clear_chat)
        bottom_row.addWidget(clear_btn)

        bottom_row.addStretch()

        # Clickable model selector (opens provider/model menu)
        self._model_btn = QPushButton(self._backend.get_model_display_name())
        self._model_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._model_btn.setStyleSheet("""
            QPushButton {
                color: #8C8C8C; background: transparent;
                border: none; font-size: 7pt; padding: 2px 6px;
            }
            QPushButton:hover { color: #1976D2; text-decoration: underline; }
        """)
        self._model_btn.setToolTip("Click to change model")
        self._model_btn.clicked.connect(self._show_model_menu)
        bottom_row.addWidget(self._model_btn)

        send_btn = QPushButton("Send")
        send_btn.setStyleSheet("""
            QPushButton {
                background-color: #1976D2; color: white;
                font-weight: bold; padding: 8px 20px;
                border-radius: 5px; border: none;
            }
            QPushButton:hover { background-color: #1565C0; }
            QPushButton:pressed { background-color: #0D47A1; }
        """)
        send_btn.clicked.connect(self._send_message)
        bottom_row.addWidget(send_btn)

        input_layout.addLayout(bottom_row)
        layout.addWidget(input_frame, 0)

    # ------------------------------------------------------------------
    # Backend connection
    # ------------------------------------------------------------------

    def _connect_backend(self):
        self._backend.message_added.connect(self._on_message_added)
        self._backend.chat_cleared.connect(self._on_chat_cleared)
        self._backend.thinking_started.connect(self._on_thinking_started)
        self._backend.thinking_finished.connect(self._on_thinking_finished)
        # BATCH U2.2: the profile label follows client re-initialisation
        # (profile switched in Settings → AI Settings while the chat is open).
        self._backend.llm_client_changed.connect(self._refresh_model_label)

    def _load_existing_history(self):
        """Populate display from existing backend history (for late-created views)."""
        for msg in self._backend.get_recent_history(10):
            self._add_display_item(msg)

    # ------------------------------------------------------------------
    # Slots (from backend signals)
    # ------------------------------------------------------------------

    def _on_message_added(self, msg: dict):
        self._add_display_item(msg)
        self._chat_display.scrollToBottom()

    def _on_chat_cleared(self):
        self._chat_display.clear()
        self._on_thinking_finished()

    def _on_thinking_started(self):
        """Show an animated 'Thinking...' label below the chat."""
        if not self._thinking_label:
            self._thinking_label = QLabel()
            self._thinking_label.setStyleSheet(
                "color: #646464; font-size: 8pt; font-style: italic; "
                "padding: 4px 8px; background-color: #FCFCFC; "
                "border-top: 1px solid #E8E8EA;"
            )
            # Insert just above the input frame (second-to-last widget)
            layout = self.layout()
            layout.insertWidget(layout.count() - 1, self._thinking_label, 0)

        self._thinking_dots = 0
        self._thinking_label.setText("  Thinking")
        self._thinking_label.show()

        if not self._thinking_timer:
            self._thinking_timer = QTimer(self)
            self._thinking_timer.timeout.connect(self._animate_thinking)
        self._thinking_timer.start(400)

        self._chat_display.scrollToBottom()
        QApplication.processEvents()

    def _animate_thinking(self):
        """Cycle through Thinking, Thinking., Thinking.., Thinking..."""
        self._thinking_dots = (self._thinking_dots + 1) % 4
        dots = "." * self._thinking_dots
        self._thinking_label.setText(f"  Thinking{dots}")

    def _on_thinking_finished(self):
        """Hide the thinking indicator."""
        if self._thinking_timer:
            self._thinking_timer.stop()
        if self._thinking_label:
            self._thinking_label.hide()

    # ------------------------------------------------------------------
    # Context chips
    # ------------------------------------------------------------------

    _CHIP_OFF = """
        QPushButton {
            background-color: #F0F0F0; color: #888;
            border: 1px solid #DDD; border-radius: 10px;
            font-size: 7.5pt; padding: 2px 8px;
        }
        QPushButton:hover { background-color: #E0E0E0; color: #555; }
    """
    _CHIP_ON = """
        QPushButton {
            background-color: #D6E4F0; color: #3D5A80;
            border: 1px solid #9BB8D3; border-radius: 10px;
            font-size: 7.5pt; padding: 2px 8px; font-weight: bold;
        }
        QPushButton:hover { background-color: #C2D6E8; }
    """

    def _init_context_chips(self):
        """Create toggleable context-source chips above the input.

        Left-click toggles on/off. Right-click opens a popover with details.
        """
        chips = [
            ("doc",       "\U0001F4C4 Document",    False),
            ("tm",        "\U0001F4BE TMs",          False),
            ("termbase",  "\U0001F4DA Termbases",    False),
            ("files",     "\U0001F4CE Files",        False),
        ]

        label = QLabel("Context:")
        label.setStyleSheet("color: #999; font-size: 7pt; padding-right: 2px;")
        self._context_chips_row.addWidget(label)

        for key, text, default_on in chips:
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setChecked(default_on)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setStyleSheet(self._CHIP_ON if default_on else self._CHIP_OFF)
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.toggled.connect(lambda checked, k=key, b=btn: self._on_chip_toggled(k, checked, b))
            btn.customContextMenuRequested.connect(
                lambda pos, k=key, b=btn: self._show_chip_popover(k, b)
            )
            self._context_chips_row.addWidget(btn)
            self._context_toggles[key] = btn

        self._context_chips_row.addStretch()

    def _on_chip_toggled(self, key: str, checked: bool, btn):
        """Handle context chip toggle (left-click)."""
        btn.setStyleSheet(self._CHIP_ON if checked else self._CHIP_OFF)

        # Sync with prompt manager toggles
        pm = self._get_prompt_manager()
        if pm:
            if key == "tm":
                pm.include_tm_data = checked
            elif key == "termbase":
                pm.include_termbase_data = checked

    def _get_prompt_manager(self):
        return getattr(self._backend._parent_app, 'prompt_manager_qt', None)

    def _get_parent_app(self):
        return self._backend._parent_app

    def _show_chip_popover(self, key: str, chip_btn):
        """Show a context menu popover for the given chip (right-click)."""
        if key == "doc":
            self._popover_document(chip_btn)
        elif key == "tm":
            self._popover_tms(chip_btn)
        elif key == "termbase":
            self._popover_termbases(chip_btn)
        elif key == "files":
            self._popover_files(chip_btn)

    def _popover_document(self, chip_btn):
        """Show current document info."""
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 9pt; } QMenu::item { padding: 4px 16px; }")

        app = self._get_parent_app()
        if hasattr(app, 'current_project') and app.current_project:
            proj = app.current_project
            name = getattr(proj, 'name', 'Unnamed')
            src = getattr(proj, 'source_lang', '?')
            tgt = getattr(proj, 'target_lang', '?')
            seg_count = len(proj.segments) if hasattr(proj, 'segments') else 0
            menu.addAction(f"\U0001F4C4 {name}").setEnabled(False)
            menu.addAction(f"   {src} \u2192 {tgt} \u2022 {seg_count} segments").setEnabled(False)
        else:
            menu.addAction("No document loaded").setEnabled(False)

        menu.exec(chip_btn.mapToGlobal(chip_btn.rect().bottomLeft()))

    def _popover_tms(self, chip_btn):
        """Show available TMs with checkboxes to select which to include."""
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 9pt; } QMenu::item { padding: 4px 16px; }")

        app = self._get_parent_app()
        tm_list = []
        if hasattr(app, 'tm_database') and app.tm_database:
            try:
                tm_list = app.tm_database.get_tm_list()
            except Exception:
                pass

        if not tm_list:
            menu.addAction("No translation memories loaded").setEnabled(False)
        else:
            header = menu.addAction(f"\U0001F4BE {len(tm_list)} TM(s) available")
            header.setEnabled(False)
            menu.addSeparator()
            for tm in tm_list:
                name = tm.get('name', tm.get('tm_id', '?'))
                count = tm.get('entry_count', 0)
                action = menu.addAction(f"{name} ({count:,} entries)")
                action.setCheckable(True)
                action.setChecked(tm.get('enabled', True))

        menu.addSeparator()
        toggle = menu.addAction("\u2713 Include TM data in AI context" if self._context_toggles["tm"].isChecked()
                                else "Include TM data in AI context")
        toggle.triggered.connect(lambda: self._context_toggles["tm"].toggle())

        menu.exec(chip_btn.mapToGlobal(chip_btn.rect().bottomLeft()))

    def _popover_termbases(self, chip_btn):
        """Show available termbases."""
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 9pt; } QMenu::item { padding: 4px 16px; }")

        app = self._get_parent_app()
        tb_list = []
        if hasattr(app, 'termbase_mgr') and app.termbase_mgr:
            try:
                tb_list = app.termbase_mgr.get_all_termbases()
            except Exception:
                pass

        if not tb_list:
            menu.addAction("No termbases loaded").setEnabled(False)
        else:
            header = menu.addAction(f"\U0001F4DA {len(tb_list)} termbase(s) available")
            header.setEnabled(False)
            menu.addSeparator()
            for tb in tb_list:
                name = tb.get('name', '?')
                count = tb.get('term_count', 0)
                action = menu.addAction(f"{name} ({count:,} terms)")
                action.setCheckable(True)
                action.setChecked(True)

        menu.addSeparator()
        toggle = menu.addAction("\u2713 Include termbase data in AI context" if self._context_toggles["termbase"].isChecked()
                                else "Include termbase data in AI context")
        toggle.triggered.connect(lambda: self._context_toggles["termbase"].toggle())

        menu.exec(chip_btn.mapToGlobal(chip_btn.rect().bottomLeft()))

    def _popover_files(self, chip_btn):
        """Show attached files with options to add/remove."""
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 9pt; } QMenu::item { padding: 4px 16px; }")

        pm = self._get_prompt_manager()
        files = getattr(pm, 'attached_files', []) if pm else []

        if not files:
            menu.addAction("No files attached").setEnabled(False)
        else:
            header = menu.addAction(f"\U0001F4CE {len(files)} file(s) attached")
            header.setEnabled(False)
            menu.addSeparator()
            for f in files:
                name = f.get('name', '?')
                action = menu.addAction(f"\u2022 {name}")
                action.setEnabled(False)

        menu.addSeparator()
        attach_action = menu.addAction("\U0001F4C1 Attach file\u2026")
        attach_action.triggered.connect(self._attach_file)

        menu.exec(chip_btn.mapToGlobal(chip_btn.rect().bottomLeft()))

    def _attach_file(self):
        """Open a file dialog to attach a file to the chat context."""
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Attach file",
            "",
            "All supported (*.txt *.md *.csv *.json *.xml *.html *.pdf *.docx *.xlsx *.tmx *.sdlxliff *.xliff);;"
            "Text files (*.txt *.md *.csv *.json *.xml *.html);;"
            "Documents (*.pdf *.docx *.xlsx);;"
            "Translation files (*.tmx *.sdlxliff *.xliff);;"
            "All files (*)"
        )
        if not path:
            return

        import os
        try:
            name = os.path.basename(path)
            size = os.path.getsize(path)

            # Read content (text files only for now)
            content = ""
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()[:50000]  # First 50K chars
            except (UnicodeDecodeError, Exception):
                content = f"[Binary file: {name}, {size:,} bytes]"

            file_data = {
                'name': name,
                'path': path,
                'size': size,
                'content': content,
                'type': os.path.splitext(name)[1].lower(),
            }

            pm = self._get_prompt_manager()
            if pm:
                pm.attached_files.append(file_data)

            # Enable the files chip
            self._context_toggles["files"].setChecked(True)

            self._backend.add_message("system", f"\U0001F4CE Attached: {name} ({size:,} bytes)")

        except Exception as e:
            self._backend.add_message("system", f"\u26A0 Failed to attach file: {e}")

    def get_context_state(self) -> dict:
        """Return which context sources are enabled."""
        return {k: btn.isChecked() for k, btn in self._context_toggles.items()}

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------

    def _add_display_item(self, msg: dict) -> QListWidgetItem:
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, msg)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        self._chat_display.addItem(item)

        # Force delegate to compute correct size
        delegate = self._chat_display.itemDelegate()
        from PyQt6.QtWidgets import QStyleOptionViewItem
        option = QStyleOptionViewItem()
        # BATCH U2.3: the delegate wraps text to option.rect.width(). Using the
        # viewport rect (not the widget rect) accounts for the vertical
        # scrollbar, whose ~18 px previously made new messages too short and
        # they overlapped the previous bubble.
        option.rect = self._chat_display.viewport().rect()
        size = delegate.sizeHint(option, self._chat_display.indexFromItem(item))
        item.setSizeHint(size)
        # The scrollbar may appear after this item; recompute all heights once
        # the viewport width is final.
        self._schedule_chat_relayout(0)

        return item

    # ------------------------------------------------------------------
    # Width-dependent layout (BATCH U2.3)
    # ------------------------------------------------------------------
    def _schedule_chat_relayout(self, delay_ms: int = 80):
        """Coalesce height re-computation (resize storms, scrollbar toggles)."""
        if self._chat_display is None:
            return
        if self._relayout_timer is None:
            self._relayout_timer = QTimer(self)
            self._relayout_timer.setSingleShot(True)
            self._relayout_timer.timeout.connect(self._relayout_message_heights)
        self._relayout_timer.start(max(0, int(delay_ms)))

    def _relayout_message_heights(self):
        """Recompute every item's height for the current viewport width.

        Heights are a pure function of the viewport width (delegate.sizeHint
        wraps the text to it), so a panel resize leaves every item wrong until
        they are recalculated. The scroll position is preserved unless the view
        was already at the bottom.
        """
        view = self._chat_display
        if view is None or view.count() == 0:
            return
        scrollbar = view.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 2
        old_value = scrollbar.value()

        from PyQt6.QtWidgets import QStyleOptionViewItem
        delegate = view.itemDelegate()
        option = QStyleOptionViewItem()
        option.rect = view.viewport().rect()
        for i in range(view.count()):
            item = view.item(i)
            item.setSizeHint(delegate.sizeHint(option, view.indexFromItem(item)))
        view.doItemsLayout()

        if at_bottom:
            view.scrollToBottom()
        else:
            scrollbar.setValue(min(old_value, scrollbar.maximum()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Panel width changed: bubble heights must follow (debounced).
        self._schedule_chat_relayout(80)

    def _refresh_model_label(self):
        self._model_btn.setText(self._backend.get_model_display_name())

    def showEvent(self, event):
        super().showEvent(event)
        # BATCH U2.2: pick up a profile switch made while this view was hidden
        # (the chat label must match the profile the next send will use).
        try:
            self._backend.refresh_llm_client()
        except Exception:
            pass
        self._refresh_model_label()

    def _show_model_menu(self):
        """Show the active Custom profile/model and a link to AI Settings.

        Batch #9.4: облачные провайдеры и Ollama удалены — чат использует
        активный профиль Custom (OpenAI-Compatible) из AI Settings; модель
        переключается там же, не из чата."""
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { font-size: 9pt; } QMenu::item { padding: 4px 16px; }")

        parent_app = getattr(self._backend, '_parent_app', None)
        settings = None
        if parent_app is not None and hasattr(parent_app, 'load_llm_settings'):
            try:
                settings = parent_app.load_llm_settings()
            except Exception:
                settings = None
        profile = None
        if parent_app is not None and hasattr(parent_app, '_get_active_custom_profile'):
            try:
                profile = parent_app._get_active_custom_profile(settings)
            except Exception:
                profile = None

        if profile:
            header = menu.addAction(
                f"🔌 {profile.get('name', 'Custom')} – {profile.get('model', '')}")
        else:
            header = menu.addAction("🔌 Custom profile not configured")
        header.setEnabled(False)

        menu.addSeparator()
        act = menu.addAction("AI Settings…")
        act.triggered.connect(self._open_ai_settings)

        pos = self._model_btn.mapToGlobal(self._model_btn.rect().topLeft())
        pos.setY(pos.y() - menu.sizeHint().height())
        menu.exec(pos)

    def _open_ai_settings(self):
        """Navigate the main window to Settings → AI Settings."""
        parent_app = getattr(self._backend, '_parent_app', None)
        if parent_app is not None and hasattr(parent_app, '_go_to_settings_tab'):
            parent_app._go_to_settings_tab("AI Settings")


    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _send_message(self):
        text = self._chat_input.toPlainText().strip()
        if not text and not self._pending_images:
            return

        # BATCH U2.2: the active profile may have changed since the chat was
        # opened. Rebuild the client from the CURRENT settings first, so the
        # availability check, the label and the request all refer to the same
        # profile (no-op when nothing changed).
        self._backend.refresh_llm_client()

        if not self._backend.llm_client:
            self._backend.add_message(
                "system",
                "\u26A0 AI Assistant not available. Please configure API keys in Settings."
            )
            return

        # Add user message (mention images if attached)
        display_text = text or ""
        if self._pending_images:
            display_text += f" [\U0001F5BC {len(self._pending_images)} image(s)]"
        self._backend.add_message("user", display_text.strip())
        self._chat_input.clear()
        self._refresh_model_label()

        # Grab images before clearing
        images = list(self._pending_images)
        self._clear_pending_images()

        # This will be overridden by UnifiedPromptManagerQt to inject context
        self._do_send(text, images=images)

    def _do_send(self, user_text: str, images=None):
        """
        Default send: call backend directly with minimal context.
        UnifiedPromptManagerQt replaces this with context-aware sending.
        """
        prompt = user_text or "Describe this image."
        system_prompt = "You are an AI assistant for Supervertaler, a professional translation tool."

        try:
            response, metadata = self._backend.send_ai_request(
                prompt, system_prompt, images=images or None,
            )
            if response and response.strip():
                self._backend.add_message("assistant", response, metadata=metadata)
            else:
                self._backend.add_message(
                    "system", "\u26A0 Received empty response from AI."
                )
        except LLMTruncatedError as e:
            # Coordinator verdict Q8 (G3.2e): a truncated chat answer stays
            # useful — the recovered text is shown as a normal assistant
            # reply with a short note, not as the error bubble.
            partial = getattr(e, 'partial_text', '') or ''
            self._backend._log(
                f"[Chat] \u26A0 answer truncated by Max tokens "
                f"({len(partial)} chars recovered)")
            if partial.strip():
                self._backend.add_message(
                    "assistant",
                    partial + "\n\n\u26A0 Answer truncated by Max tokens",
                )
            else:
                self._backend.add_message(
                    "assistant",
                    "\u26A0 Answer truncated by Max tokens (no recovered text).",
                )
        except Exception as e:
            self._backend.add_message(
                "system",
                f"\u26A0 Error communicating with AI: {e}\n\nCheck the log for details.",
            )

    def _clear_chat(self):
        from PyQt6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "Clear Chat",
            "Are you sure you want to clear the chat history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._backend.clear_history()

    # ------------------------------------------------------------------
    # Context menu
    # ------------------------------------------------------------------

    def _show_context_menu(self, pos):
        item = self._chat_display.itemAt(pos)
        if not item:
            return

        msg_data = item.data(Qt.ItemDataRole.UserRole)
        if not msg_data:
            return

        menu = QMenu(self)
        copy_action = menu.addAction("\U0001F4CB Copy whole message")
        select_action = menu.addAction("\U0001F5B1 Select / copy text…")
        action = menu.exec(self._chat_display.mapToGlobal(pos))

        if action == copy_action:
            clipboard = QApplication.clipboard()
            clipboard.setText(msg_data.get('content', ''))
        elif action == select_action:
            self._show_selectable_text(msg_data)

    def _open_message_viewer(self, item):
        """Open the selectable-text viewer for a double-clicked list item."""
        if not item:
            return
        msg_data = item.data(Qt.ItemDataRole.UserRole)
        if msg_data:
            self._show_selectable_text(msg_data)

    def _show_selectable_text(self, msg_data: dict):
        """Show a message's text in a read-only, selectable, copyable viewer.

        The chat bubbles are custom-painted, so their text can't be selected
        in place. This lightweight viewer lets the user select any portion
        and copy it (Ctrl+C), or copy the whole message with one button.
        """
        from PyQt6.QtWidgets import (
            QDialog, QTextEdit, QDialogButtonBox, QPushButton,
        )

        content = msg_data.get('content', '') or ''
        role = msg_data.get('role', 'system')
        title = {
            'user': 'Your message',
            'assistant': 'Supervertaler Sidekick',
        }.get(role, 'System message')

        dlg = QDialog(self)
        dlg.setWindowTitle(f"{title} – select & copy")
        dlg.setMinimumSize(480, 320)

        dlg_layout = QVBoxLayout(dlg)

        viewer = QTextEdit()
        viewer.setReadOnly(True)
        viewer.setPlainText(content)
        viewer.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        viewer.setStyleSheet(
            "QTextEdit { background-color: #FFFFFF; color: #1a1a1a; "
            "border: 1px solid #E0E0E0; border-radius: 4px; "
            "font-size: 10pt; padding: 6px; }"
        )
        # Pre-select everything so a plain Ctrl+C copies the full message;
        # the user can still drag to narrow the selection to a portion.
        viewer.selectAll()
        viewer.setFocus()
        dlg_layout.addWidget(viewer, 1)

        buttons = QDialogButtonBox()
        copy_all_btn = QPushButton("\U0001F4CB Copy all")
        copy_all_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(content)
        )
        buttons.addButton(copy_all_btn, QDialogButtonBox.ButtonRole.ActionRole)
        close_btn = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        close_btn.setDefault(True)
        buttons.rejected.connect(dlg.reject)
        close_btn.clicked.connect(dlg.reject)
        dlg_layout.addWidget(buttons)

        dlg.exec()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def insert_text(self, text: str):
        """Insert text into the input field."""
        if text and text.strip():
            current = self._chat_input.toPlainText()
            if current.strip():
                self._chat_input.setPlainText(current + "\n" + text.strip())
            else:
                self._chat_input.setPlainText(text.strip())
            cursor = self._chat_input.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            self._chat_input.setTextCursor(cursor)

    def focus_input(self):
        """Focus the input text field."""
        self._chat_input.setFocus()
        cursor = self._chat_input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self._chat_input.setTextCursor(cursor)

    def get_input_text(self) -> str:
        return self._chat_input.toPlainText().strip()

    # ------------------------------------------------------------------
    # Event filter (keyboard handling)
    # ------------------------------------------------------------------

    def _maybe_show_copy_hint(self, event):
        """Show a one-shot tooltip when the user tries to drag-select chat text.

        The chat bubbles are painted rather than real text widgets, so a
        drag selects nothing. Rather than leave that as a silent dead end,
        we point the user at the right-click copy menu.
        """
        et = event.type()
        if et == event.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                self._drag_start = event.position().toPoint()
        elif et == event.Type.MouseMove:
            if (self._drag_start is not None
                    and event.buttons() & Qt.MouseButton.LeftButton):
                moved = (event.position().toPoint() - self._drag_start).manhattanLength()
                if moved > 12:
                    QToolTip.showText(
                        event.globalPosition().toPoint(),
                        "Text selection isn't available here yet — right-click "
                        "a message to copy it, or double-click to open a "
                        "selectable view.",
                        self._chat_display,
                    )
                    self._drag_start = None  # show once per drag gesture
        elif et == event.Type.MouseButtonRelease:
            self._drag_start = None

    def eventFilter(self, obj, event):
        # Copy-hint on the chat viewport (see _maybe_show_copy_hint). Never
        # consumes the event, so right-click menu / double-click still work.
        if obj is self._chat_display.viewport():
            self._maybe_show_copy_hint(event)
            return False
        if obj is self._chat_input and event.type() == event.Type.KeyPress:
            key = event.key()
            modifiers = event.modifiers()

            if key == Qt.Key.Key_Escape:
                self.escape_pressed.emit()
                return False  # Don't consume – let parent window handle it too

            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if modifiers & Qt.KeyboardModifier.ShiftModifier:
                    return False  # Allow newline
                self._send_message()
                return True

            # Ctrl+V with image on clipboard
            if key == Qt.Key.Key_V and modifiers & Qt.KeyboardModifier.ControlModifier:
                if self._try_paste_image():
                    return True
                # Fall through to normal text paste

        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------
    # Image attachments
    # ------------------------------------------------------------------

    def _try_paste_image(self) -> bool:
        """Check clipboard for an image and add it if found. Returns True if handled."""
        try:
            clipboard = QApplication.clipboard()
            mime = clipboard.mimeData()
            if not mime:
                return False

            # Try QImage first
            if mime.hasImage():
                image = QImage(mime.imageData())
                if not image.isNull():
                    self._add_pasted_image(image)
                    return True

            # Try image formats in mime data
            for fmt in ['image/png', 'image/jpeg', 'image/bmp']:
                if mime.hasFormat(fmt):
                    data = mime.data(fmt)
                    if data and len(data) > 0:
                        image = QImage()
                        image.loadFromData(data)
                        if not image.isNull():
                            self._add_pasted_image(image)
                            return True

        except Exception as e:
            print(f"[ChatView] Image paste error: {e}")
        return False

    def _add_pasted_image(self, image: QImage):
        """Convert a QImage to base64 PNG and add to pending images."""
        from PyQt6.QtCore import QBuffer, QByteArray, QIODevice

        byte_array = QByteArray()
        qbuffer = QBuffer(byte_array)
        qbuffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(qbuffer, "PNG")
        qbuffer.close()

        img_base64 = base64.b64encode(bytes(byte_array)).decode('ascii')
        label = f"image_{len(self._pending_images) + 1}"
        self._pending_images.append((label, img_base64))

        self._refresh_image_strip()

        self._backend.add_message(
            "system",
            f"\U0001F5BC Image pasted ({image.width()}\u00D7{image.height()}px)",
            save=False,
        )

    def _refresh_image_strip(self):
        """Update the image strip to show pending image thumbnails."""
        # Clear existing
        while self._image_strip.count():
            item = self._image_strip.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._pending_images:
            self._image_strip_widget.hide()
            return

        for i, (label, img_b64) in enumerate(self._pending_images):
            # Thumbnail
            thumb_label = QLabel()
            img_data = base64.b64decode(img_b64)
            qimg = QImage()
            qimg.loadFromData(img_data)
            from PyQt6.QtGui import QPixmap
            pixmap = QPixmap.fromImage(qimg).scaled(
                48, 48, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            thumb_label.setPixmap(pixmap)
            thumb_label.setStyleSheet("border: 1px solid #ccc; border-radius: 4px; padding: 1px;")
            self._image_strip.addWidget(thumb_label)

            # Remove button
            remove_btn = QPushButton("\u00D7")
            remove_btn.setFixedSize(16, 16)
            remove_btn.setStyleSheet("""
                QPushButton {
                    background: #e74c3c; color: white; border: none;
                    border-radius: 8px; font-size: 9pt; font-weight: bold;
                }
                QPushButton:hover { background: #c0392b; }
            """)
            remove_btn.clicked.connect(lambda checked, idx=i: self._remove_pending_image(idx))
            self._image_strip.addWidget(remove_btn)

        self._image_strip.addStretch()
        self._image_strip_widget.show()

    def _remove_pending_image(self, idx: int):
        """Remove a pending image by index."""
        if 0 <= idx < len(self._pending_images):
            self._pending_images.pop(idx)
            self._refresh_image_strip()

    def _clear_pending_images(self):
        """Clear all pending images."""
        self._pending_images.clear()
        self._refresh_image_strip()
