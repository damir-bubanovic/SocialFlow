from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QHBoxLayout,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QWidgetAction,
)

from socialflow.modules.posts.models.tag import Tag
from socialflow.ui.icons import set_button_icon


class TagSelector(QWidget):
    """UI control for selecting and creating post tags."""

    tag_created = Signal(Tag)
    selection_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._available_tags: tuple[Tag, ...] = ()
        self._selected_tags: tuple[Tag, ...] = ()
        self._tag_checkboxes: list[QCheckBox] = []

        self.tag_input = QLineEdit(self)
        self.tag_input.setPlaceholderText("Enter a tag")

        self.add_button = QPushButton("Add tag", self)
        set_button_icon(self.add_button, "tag")

        self.clear_button = QPushButton("Clear tags", self)
        set_button_icon(self.clear_button, "clear")

        self.status_label = QLabel("No tags selected.", self)
        self.selected_tags_label = QLabel("", self)
        self.selected_tags_label.setWordWrap(False)
        self.selected_tags_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.selected_tags_label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Fixed,
        )

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setSpacing(8)
        input_layout.addWidget(self.tag_input, 1)
        input_layout.addWidget(self.add_button)

        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(8)
        status_layout.addWidget(self.status_label, 1)
        status_layout.addWidget(self.selected_tags_label, 1)
        status_layout.addWidget(self.clear_button)

        self.selected_tags_label.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.tag_dropdown = QToolButton(self)
        self.tag_dropdown.setText("Select tags...")
        self.tag_dropdown.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextOnly
        )
        self.tag_dropdown.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.tag_dropdown.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.tag_dropdown.setStyleSheet("""
            QToolButton::menu-indicator {
                subcontrol-origin: padding;
                subcontrol-position: center right;
                right: 5px;
            }
        """)
        self.tag_dropdown.setEnabled(False)

        self.tags_menu = QMenu(self.tag_dropdown)

        self.available_tags_scroll = QScrollArea(
            self.tags_menu
        )
        self.available_tags_scroll.setWidgetResizable(True)
        self.available_tags_scroll.setFixedHeight(160)
        self.available_tags_scroll.setMinimumWidth(240)

        self.available_tags_container = QWidget()
        self.available_tags_layout = QVBoxLayout(
            self.available_tags_container
        )
        self.available_tags_layout.setContentsMargins(
            6, 6, 6, 6
        )
        self.available_tags_layout.setSpacing(4)
        self.available_tags_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )

        self.available_tags_scroll.setWidget(
            self.available_tags_container
        )

        tags_action = QWidgetAction(self.tags_menu)
        tags_action.setDefaultWidget(
            self.available_tags_scroll
        )
        self.tags_menu.addAction(tags_action)

        self.tag_dropdown.setMenu(self.tags_menu)

        layout.addWidget(self.tag_dropdown)
        layout.addLayout(input_layout)
        layout.addLayout(status_layout)

        self.setSizePolicy(
            self.sizePolicy().horizontalPolicy(),
            self.sizePolicy().Policy.Maximum,
        )

        self.add_button.clicked.connect(self._add_tag)
        self.clear_button.clicked.connect(self._clear_tags)

    def available_tags(self) -> tuple[Tag, ...]:
        """Return the currently available tags."""
        return self._available_tags

    def selected_tags(self) -> tuple[Tag, ...]:
        """Return the currently selected tags."""
        return self._selected_tags

    def set_selected_tags(
            self,
            tags: tuple[Tag, ...],
    ) -> None:
        """Replace the currently selected tags."""
        self._selected_tags = tags

        for index, available_tag in enumerate(self._available_tags):
            self._tag_checkboxes[index].setChecked(
                available_tag in tags
            )

        self._update_selection_display()

    def set_creation_enabled(self, enabled: bool) -> None:
        """Set whether new tags can be created."""
        self.tag_input.setEnabled(enabled)
        self.add_button.setEnabled(enabled)

    def _refresh_available_tags(self) -> None:
        """Refresh controls for available tags."""
        while self.available_tags_layout.count():
            item = self.available_tags_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self._tag_checkboxes.clear()

        for tag in self._available_tags:
            checkbox = QCheckBox(
                tag.name,
                self.available_tags_container,
            )
            checkbox.setChecked(
                tag in self._selected_tags
            )
            checkbox.toggled.connect(
                lambda checked, selected_tag=tag: (
                    self._set_tag_selected(
                        tag=selected_tag,
                        selected=checked,
                    )
                )
            )

            self._tag_checkboxes.append(checkbox)
            self.available_tags_layout.addWidget(checkbox)

    def set_available_tags(
        self,
        tags: tuple[Tag, ...],
    ) -> None:
        """Set the tags available for selection."""
        self._available_tags = tags
        self._refresh_available_tags()
        self.tag_dropdown.setEnabled(bool(tags))

    def _set_tag_selected(
        self,
        tag: Tag,
        selected: bool,
    ) -> None:
        """Update selection for an available tag."""
        if selected:
            if tag not in self._selected_tags:
                self._selected_tags += (tag,)
        else:
            self._selected_tags = tuple(
                selected_tag
                for selected_tag in self._selected_tags
                if selected_tag != tag
            )

        self._update_selection_display()

    def _add_tag(self) -> None:
        """Add the entered tag to the current selection."""
        name = self.tag_input.text().strip()

        if not name:
            return

        tag = Tag(name=name)
        available_tag_index = self._available_tag_index(tag)

        if tag not in self._selected_tags:
            self._selected_tags += (tag,)

        if available_tag_index is not None:
            self._tag_checkboxes[
                available_tag_index
            ].setChecked(True)
        else:
            self.tag_created.emit(tag)

        self.tag_input.clear()
        self._update_selection_display()

    def _available_tag_index(self, tag: Tag) -> int | None:
        """Return the index of an available tag when present."""
        for index, available_tag in enumerate(self._available_tags):
            if available_tag == tag:
                return index

        return None

    def remove_tag(self, tag: Tag) -> None:
        """Remove one tag from the current selection."""
        self._selected_tags = tuple(
            selected_tag
            for selected_tag in self._selected_tags
            if selected_tag != tag
        )

        available_tag_index = self._available_tag_index(tag)

        if available_tag_index is not None:
            self._tag_checkboxes[
                available_tag_index
            ].setChecked(False)

        self._update_selection_display()

    def _clear_tags(self) -> None:
        """Remove all currently selected tags."""
        self._selected_tags = ()

        for checkbox in self._tag_checkboxes:
            checkbox.setChecked(False)

        self._update_selection_display()

    def _update_selection_display(self) -> None:
        """Refresh the selected-tag display and notify listeners."""
        has_selection = bool(self._selected_tags)

        self.status_label.setVisible(not has_selection)
        self.selected_tags_label.setVisible(has_selection)

        if not has_selection:
            self.status_label.setText("No tags selected.")
            self.selected_tags_label.clear()
        else:
            self.status_label.clear()
            self.selected_tags_label.setText(
                ", ".join(tag.name for tag in self._selected_tags)
            )

        self.selected_tags_label.setToolTip(
            self.selected_tags_label.text()
        )

        self.selection_changed.emit()