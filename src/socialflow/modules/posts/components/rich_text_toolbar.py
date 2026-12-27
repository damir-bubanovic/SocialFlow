from PySide6.QtCore import QSize, Qt, QSignalBlocker, QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QFont,
    QFontInfo,
    QKeySequence,
    QTextBlock,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextListFormat,
)
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFontComboBox,
    QHBoxLayout,
    QInputDialog,
    QMessageBox,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from socialflow.ui.icons import get_icon


class RichTextToolbar(QWidget):
    """Provide formatting controls for a rich-text editor."""

    def __init__(
        self,
        editor: QTextEdit,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._editor = editor

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(4)

        font_layout = QHBoxLayout()
        font_layout.setSpacing(4)

        self.font_family_selector = QFontComboBox(self)
        self.font_family_selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy
            .AdjustToMinimumContentsLengthWithIcon
        )
        self.font_family_selector.setMinimumContentsLength(14)
        self.font_family_selector.setMaximumWidth(240)
        self.font_family_selector.setToolTip("Font family")
        self.font_family_selector.setAccessibleName(
            "Font family"
        )

        self.font_size_selector = QDoubleSpinBox(self)
        self.font_size_selector.setRange(6.0, 96.0)
        self.font_size_selector.setDecimals(1)
        self.font_size_selector.setSingleStep(1.0)
        self.font_size_selector.setSuffix(" pt")
        self.font_size_selector.setKeyboardTracking(False)
        self.font_size_selector.setToolTip("Font size")
        self.font_size_selector.setAccessibleName(
            "Font size"
        )

        self.paragraph_style_selector = QComboBox(self)
        self.paragraph_style_selector.setToolTip(
            "Paragraph style"
        )
        self.paragraph_style_selector.setAccessibleName(
            "Paragraph style"
        )

        self.paragraph_style_selector.addItem(
            "Paragraph", 0
        )

        for level in range(1, 7):
            self.paragraph_style_selector.addItem(
                f"Heading {level}",
                level,
            )

        font_layout.addWidget(
            self.paragraph_style_selector
        )
        font_layout.addWidget(
            self.font_family_selector, 1
        )
        font_layout.addWidget(self.font_size_selector)

        main_layout.addLayout(font_layout)

        layout = QHBoxLayout()
        layout.setSpacing(4)
        main_layout.addLayout(layout)

        self.bold_action = self._add_action(
            layout,
            "Bold",
            "bold",
            checkable=True,
            shortcut=QKeySequence(
                QKeySequence.StandardKey.Bold
            ),
        )

        self.italic_action = self._add_action(
            layout,
            "Italic",
            "italic",
            checkable=True,
            shortcut=QKeySequence(
                QKeySequence.StandardKey.Italic
            ),
        )

        self.underline_action = self._add_action(
            layout,
            "Underline",
            "underline",
            checkable=True,
            shortcut=QKeySequence(
                QKeySequence.StandardKey.Underline
            ),
        )

        self.strikethrough_action = self._add_action(
            layout,
            "Strikethrough",
            "strikethrough",
            checkable=True,
        )

        layout.addSpacing(8)

        self.align_left_action = self._add_action(
            layout,
            "Align left",
            "align-left",
            checkable=True,
        )

        self.align_center_action = self._add_action(
            layout,
            "Align center",
            "align-center",
            checkable=True,
        )

        self.align_right_action = self._add_action(
            layout,
            "Align right",
            "align-right",
            checkable=True,
        )

        self.align_justify_action = self._add_action(
            layout,
            "Justify",
            "align-justify",
            checkable=True,
        )

        self._alignment_group = QActionGroup(self)
        self._alignment_group.setExclusive(True)

        for action, alignment in (
                (
                        self.align_left_action,
                        Qt.AlignmentFlag.AlignLeft,
                ),
                (
                        self.align_center_action,
                        Qt.AlignmentFlag.AlignHCenter,
                ),
                (
                        self.align_right_action,
                        Qt.AlignmentFlag.AlignRight,
                ),
                (
                        self.align_justify_action,
                        Qt.AlignmentFlag.AlignJustify,
                ),
        ):
            self._alignment_group.addAction(action)

            action.triggered.connect(
                lambda _checked, value=alignment: (
                    self._set_alignment(value)
                )
            )

        layout.addSpacing(8)

        self.text_color_action = self._add_action(
            layout,
            "Text color",
            "text-color",
        )
        self.text_color_action.triggered.connect(
            self._choose_text_color
        )

        self.text_highlight_action = self._add_action(
            layout,
            "Text highlight",
            "text-highlight",
        )
        self.text_highlight_action.triggered.connect(
            self._choose_text_highlight
        )

        layout.addSpacing(8)

        self.bulleted_list_action = self._add_action(
            layout,
            "Bulleted list",
            "list-bulleted",
            checkable=True,
        )

        self.numbered_list_action = self._add_action(
            layout,
            "Numbered list",
            "list-numbered",
            checkable=True,
        )

        self.bulleted_list_action.triggered.connect(
            lambda _checked: self._toggle_list(
                QTextListFormat.Style.ListDisc
            )
        )

        self.numbered_list_action.triggered.connect(
            lambda _checked: self._toggle_list(
                QTextListFormat.Style.ListDecimal
            )
        )

        layout.addSpacing(8)

        self.insert_link_action = self._add_action(
            layout,
            "Insert link",
            "link",
        )

        self.remove_link_action = self._add_action(
            layout,
            "Remove link from selection",
            "unlink",
        )

        self.insert_link_action.triggered.connect(
            self._insert_link
        )

        self.remove_link_action.triggered.connect(
            self._remove_link
        )

        layout.addSpacing(8)

        self.clear_formatting_action = self._add_action(
            layout,
            "Clear formatting",
            "clear",
        )

        self.clear_formatting_action.triggered.connect(
            self._clear_formatting
        )

        font_layout.addSpacing(8)

        self.undo_action = self._add_action(
            font_layout,
            "Undo",
            "undo",
        )

        self.redo_action = self._add_action(
            font_layout,
            "Redo",
            "redo",
        )

        font_layout.addStretch()
        layout.addStretch()

        self.bold_action.triggered.connect(
            self._set_bold
        )
        self.italic_action.triggered.connect(
            self._set_italic
        )
        self.underline_action.triggered.connect(
            self._set_underline
        )
        self.strikethrough_action.triggered.connect(
            self._set_strikethrough
        )

        self.undo_action.triggered.connect(
            editor.undo
        )
        self.redo_action.triggered.connect(
            editor.redo
        )

        editor.undoAvailable.connect(
            self.undo_action.setEnabled
        )
        editor.redoAvailable.connect(
            self.redo_action.setEnabled
        )

        self.undo_action.setEnabled(
            editor.document().isUndoAvailable()
        )
        self.redo_action.setEnabled(
            editor.document().isRedoAvailable()
        )

        editor.currentCharFormatChanged.connect(
            self._sync_formatting
        )

        self.font_family_selector.currentFontChanged.connect(
            self._set_font_family
        )
        self.font_size_selector.valueChanged.connect(
            self._set_font_size
        )

        editor.cursorPositionChanged.connect(
            self._sync_alignment
        )
        editor.document().contentsChanged.connect(
            self._sync_alignment
        )

        self._sync_formatting(
            editor.currentCharFormat()
        )
        self._sync_alignment()

        self.paragraph_style_selector.activated.connect(
            self._set_paragraph_style
        )

        editor.cursorPositionChanged.connect(
            self._sync_structure
        )
        editor.document().contentsChanged.connect(
            self._sync_structure
        )

        self._sync_structure()

    def _add_action(
        self,
        layout: QHBoxLayout,
        text: str,
        icon_name: str,
        *,
        checkable: bool = False,
        shortcut: QKeySequence | None = None,
    ) -> QAction:
        """Create a toolbar button and its associated action."""
        action = QAction(
            get_icon(icon_name),
            text,
            self,
        )
        action.setCheckable(checkable)

        if shortcut is not None:
            action.setShortcut(shortcut)
            action.setShortcutContext(
                Qt.ShortcutContext.WidgetShortcut
            )
            self._editor.addAction(action)

            action.setToolTip(
                f"{text} ({shortcut.toString()})"
            )
        else:
            action.setToolTip(text)

        button = QToolButton(self)
        button.setDefaultAction(action)
        button.setIconSize(QSize(18, 18))
        button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        layout.addWidget(button)

        return action

    def _set_bold(self, enabled: bool) -> None:
        text_format = QTextCharFormat()
        text_format.setFontWeight(
            QFont.Weight.Bold.value
            if enabled
            else QFont.Weight.Normal.value
        )
        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_italic(self, enabled: bool) -> None:
        text_format = QTextCharFormat()
        text_format.setFontItalic(enabled)

        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_underline(self, enabled: bool) -> None:
        text_format = QTextCharFormat()
        text_format.setFontUnderline(enabled)

        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_strikethrough(
        self,
        enabled: bool,
    ) -> None:
        text_format = QTextCharFormat()
        text_format.setFontStrikeOut(enabled)

        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_font_family(self, font: QFont) -> None:
        """Apply the selected font family."""
        text_format = QTextCharFormat()
        text_format.setFontFamilies([font.family()])

        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_font_size(self, size: float) -> None:
        """Apply the selected font size."""
        text_format = QTextCharFormat()
        text_format.setFontPointSize(size)

        self._editor.mergeCurrentCharFormat(
            text_format
        )

    def _set_alignment(
            self,
            alignment: Qt.AlignmentFlag,
    ) -> None:
        """Apply alignment to the selected paragraphs."""
        self._editor.setAlignment(alignment)
        self._sync_alignment()

    def _sync_alignment(self) -> None:
        """Reflect the current paragraph alignment."""
        alignment = self._editor.alignment()

        if alignment & Qt.AlignmentFlag.AlignHCenter:
            self.align_center_action.setChecked(True)
        elif alignment & Qt.AlignmentFlag.AlignRight:
            self.align_right_action.setChecked(True)
        elif alignment & Qt.AlignmentFlag.AlignJustify:
            self.align_justify_action.setChecked(True)
        else:
            self.align_left_action.setChecked(True)

    def _selected_blocks(
            self,
            cursor: QTextCursor,
    ) -> tuple[QTextBlock, ...]:
        """Return the paragraphs affected by the selection."""
        if not cursor.hasSelection():
            return (cursor.block(),)

        document = self._editor.document()
        block = document.findBlock(
            cursor.selectionStart()
        )
        end = cursor.selectionEnd()

        blocks = []

        while block.isValid() and block.position() < end:
            blocks.append(block)
            block = block.next()

        return tuple(blocks)

    def _heading_char_format(
            self,
            level: int,
    ) -> QTextCharFormat:
        """Return the visual style for a paragraph or heading."""
        default_font = (
            self._editor.document().defaultFont()
        )

        base_size = QFontInfo(default_font).pointSizeF()

        if base_size <= 0:
            base_size = 12.0

        scale = (
            1.0,
            2.0,
            1.7,
            1.4,
            1.2,
            1.1,
            1.0,
        )[level]

        text_format = QTextCharFormat()
        text_format.setFontPointSize(base_size * scale)

        text_format.setFontWeight(
            QFont.Weight.Bold.value
            if level > 0
            else QFont.Weight.Normal.value
        )

        return text_format

    def _apply_heading_to_block(
            self,
            block: QTextBlock,
            level: int,
    ) -> None:
        """Apply heading structure and appearance to one block."""
        cursor = QTextCursor(block)

        block_format = QTextBlockFormat()
        block_format.setHeadingLevel(level)

        cursor.mergeBlockFormat(block_format)

        text_format = self._heading_char_format(level)

        cursor.mergeBlockCharFormat(text_format)

        cursor.movePosition(
            QTextCursor.MoveOperation.EndOfBlock,
            QTextCursor.MoveMode.KeepAnchor,
        )

        if cursor.hasSelection():
            cursor.mergeCharFormat(text_format)

    @staticmethod
    def _remove_from_list(block: QTextBlock) -> None:
        """Remove one paragraph from its list."""
        text_list = block.textList()

        if text_list is None:
            return

        text_list.remove(block)

        cursor = QTextCursor(block)
        block_format = QTextBlockFormat()
        block_format.setIndent(0)

        cursor.mergeBlockFormat(block_format)

    def _set_paragraph_style(self, index: int) -> None:
        """Apply a paragraph or heading style."""
        level = self.paragraph_style_selector.itemData(index)

        if type(level) is not int or not 0 <= level <= 6:
            return

        cursor = self._editor.textCursor()
        blocks = self._selected_blocks(cursor)

        cursor.beginEditBlock()

        try:
            for block in blocks:
                self._remove_from_list(block)
                self._apply_heading_to_block(
                    block,
                    level,
                )
        finally:
            cursor.endEditBlock()

        self._editor.setTextCursor(cursor)

        if not cursor.hasSelection():
            self._editor.mergeCurrentCharFormat(
                self._heading_char_format(level)
            )

        self._sync_structure()

    def _toggle_list(
            self,
            style: QTextListFormat.Style,
    ) -> None:
        """Toggle a list for the selected paragraphs."""
        cursor = self._editor.textCursor()
        blocks = self._selected_blocks(cursor)

        if not blocks:
            return

        remove_only = True

        for block in blocks:
            text_list = block.textList()

            if (
                    text_list is None
                    or text_list.format().style() != style
            ):
                remove_only = False
                break

        cursor.beginEditBlock()

        try:
            for block in blocks:
                self._remove_from_list(block)

                if block.blockFormat().headingLevel() != 0:
                    self._apply_heading_to_block(
                        block, 0
                    )

            if not remove_only:
                list_format = QTextListFormat()
                list_format.setStyle(style)
                list_format.setIndent(1)

                first_cursor = QTextCursor(blocks[0])
                text_list = first_cursor.createList(
                    list_format
                )

                for block in blocks[1:]:
                    text_list.add(block)

        finally:
            cursor.endEditBlock()

        self._editor.setTextCursor(cursor)
        self._sync_structure()

    def _sync_structure(self) -> None:
        """Reflect the heading and list state at the cursor."""
        cursor = self._editor.textCursor()

        level = cursor.blockFormat().headingLevel()
        index = self.paragraph_style_selector.findData(level)

        with QSignalBlocker(
                self.paragraph_style_selector
        ):
            self.paragraph_style_selector.setCurrentIndex(
                index if index >= 0 else 0
            )

        text_list = cursor.currentList()

        style = (
            text_list.format().style()
            if text_list is not None
            else None
        )

        self.bulleted_list_action.setChecked(
            style == QTextListFormat.Style.ListDisc
        )
        self.numbered_list_action.setChecked(
            style == QTextListFormat.Style.ListDecimal
        )

    def _choose_text_color(self) -> None:
        color = QColorDialog.getColor(
            self._editor.textColor(),
            self,
            "Text color",
        )

        if not color.isValid():
            return

        text_format = QTextCharFormat()
        text_format.setForeground(color)

        self._editor.mergeCurrentCharFormat(text_format)

    def _choose_text_highlight(self) -> None:
        current_format = self._editor.currentCharFormat()
        background = current_format.background()

        initial_color = (
            QColor("#ffff00")
            if background.style() == Qt.BrushStyle.NoBrush
            else background.color()
        )

        color = QColorDialog.getColor(
            initial_color,
            self,
            "Text highlight",
        )

        if not color.isValid():
            return

        text_format = QTextCharFormat()
        text_format.setBackground(color)

        self._editor.mergeCurrentCharFormat(text_format)

    def _insert_link(self) -> None:
        """Create a hyperlink using the selected text or URL."""
        cursor = self._editor.textCursor()

        address, accepted = QInputDialog.getText(
            self,
            "Insert link",
            "URL:",
            text=cursor.charFormat().anchorHref(),
        )

        if not accepted:
            return

        address = address.strip()

        url = QUrl(
            address,
            QUrl.ParsingMode.StrictMode,
        )

        if (
            not url.isValid()
            or url.scheme().lower() not in ("http", "https")
            or not url.host()
            or url.userInfo()
        ):
            QMessageBox.warning(
                self,
                "Invalid link",
                "Enter a valid HTTP or HTTPS URL.",
            )
            return

        href = url.toEncoded().data().decode("ascii")

        link_format = QTextCharFormat()
        link_format.setAnchor(True)
        link_format.setAnchorHref(href)
        link_format.setFontUnderline(True)

        if cursor.hasSelection():
            self._editor.mergeCurrentCharFormat(
                link_format
            )
            return

        original_format = cursor.charFormat()

        insertion_format = QTextCharFormat(
            original_format
        )
        insertion_format.merge(link_format)

        cursor.insertText(
            address,
            insertion_format,
        )

        self._editor.setTextCursor(cursor)

        original_format.setAnchor(False)
        original_format.setAnchorHref("")

        self._editor.setCurrentCharFormat(
            original_format
        )

    def _remove_link(self) -> None:
        """Remove hyperlinks from selected text."""
        cursor = self._editor.textCursor()

        if not cursor.hasSelection():
            return

        start = cursor.selectionStart()
        end = cursor.selectionEnd()

        block = self._editor.document().findBlock(start)
        ranges: list[tuple[int, int]] = []

        while block.isValid() and block.position() < end:
            iterator = block.begin()

            while not iterator.atEnd():
                fragment = iterator.fragment()

                if fragment.isValid():
                    fragment_format = fragment.charFormat()

                    if (
                        fragment_format.isAnchor()
                        and fragment_format.anchorHref()
                    ):
                        range_start = max(
                            start,
                            fragment.position(),
                        )
                        range_end = min(
                            end,
                            fragment.position()
                            + fragment.length(),
                        )

                        if range_start < range_end:
                            ranges.append(
                                (range_start, range_end)
                            )

                iterator += 1

            block = block.next()

        if not ranges:
            return

        link_format = QTextCharFormat()
        link_format.setAnchor(False)
        link_format.setAnchorHref("")
        link_format.setFontUnderline(False)

        cursor.beginEditBlock()

        try:
            for range_start, range_end in ranges:
                link_cursor = QTextCursor(
                    self._editor.document()
                )

                link_cursor.setPosition(range_start)
                link_cursor.setPosition(
                    range_end,
                    QTextCursor.MoveMode.KeepAnchor,
                )

                link_cursor.mergeCharFormat(link_format)
        finally:
            cursor.endEditBlock()

        self._editor.setTextCursor(cursor)

    def _clear_formatting(self) -> None:
        """Reset character formatting without changing structure."""
        cursor = self._editor.textCursor()

        if not cursor.hasSelection():
            level = cursor.blockFormat().headingLevel()

            text_format = (
                self._heading_char_format(level)
                if 1 <= level <= 6
                else QTextCharFormat()
            )

            self._editor.setCurrentCharFormat(
                text_format
            )
            return

        start = cursor.selectionStart()
        end = cursor.selectionEnd()

        blocks = self._selected_blocks(cursor)

        cursor.beginEditBlock()

        try:
            for block in blocks:
                range_start = max(
                    start,
                    block.position(),
                )

                range_end = min(
                    end,
                    block.position() + block.length() - 1,
                )

                if range_start >= range_end:
                    continue

                level = block.blockFormat().headingLevel()

                text_format = (
                    self._heading_char_format(level)
                    if 1 <= level <= 6
                    else QTextCharFormat()
                )

                block_cursor = QTextCursor(block)

                block_cursor.setPosition(range_start)
                block_cursor.setPosition(
                    range_end,
                    QTextCursor.MoveMode.KeepAnchor,
                )

                block_cursor.setCharFormat(text_format)
        finally:
            cursor.endEditBlock()

        self._editor.setTextCursor(cursor)

    def _sync_formatting(
        self,
        text_format: QTextCharFormat,
    ) -> None:
        """Update toolbar actions from the cursor format."""
        self.bold_action.setChecked(
            text_format.fontWeight()
            >= QFont.Weight.Bold.value
        )
        self.italic_action.setChecked(
            text_format.fontItalic()
        )
        self.underline_action.setChecked(
            text_format.fontUnderline()
        )
        self.strikethrough_action.setChecked(
            text_format.fontStrikeOut()
        )

        default_font = (
            self._editor.document().defaultFont()
        )

        families = text_format.fontFamilies()
        family = (
            families[0]
            if families
            else default_font.family()
        )

        size = text_format.fontPointSize()

        if size <= 0:
            size = QFontInfo(default_font).pointSizeF()

        if size <= 0:
            size = 12.0

        with (
            QSignalBlocker(self.font_family_selector),
            QSignalBlocker(self.font_size_selector),
        ):
            self.font_family_selector.setCurrentFont(
                QFont(family)
            )
            self.font_size_selector.setValue(size)