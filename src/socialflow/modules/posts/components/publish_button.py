from PySide6.QtWidgets import QPushButton, QWidget

from socialflow.ui.icons import set_button_icon


class PublishButton(QPushButton):
    """Button used to begin publishing a post."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Publish", parent)

        set_button_icon(self, "publish")
        self.setEnabled(False)

    def set_post_available(self, available: bool) -> None:
        """Enable publishing when a post contains content."""
        self.setEnabled(available)