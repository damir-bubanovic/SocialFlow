from PySide6.QtCore import QSize
from PySide6.QtWidgets import QVBoxLayout, QWidget

from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import CenteredIconTabBar


class Navigation(QWidget):
    """Primary navigation for SocialFlow."""

    POSTS_INDEX = 0
    ACCOUNTS_INDEX = 1
    SETTINGS_INDEX = 2

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.tab_bar = CenteredIconTabBar(self)
        self.tab_bar.setIconSize(QSize(18, 18))

        self.tab_bar.addTab(get_icon("posts"), "Posts")
        self.tab_bar.addTab(get_icon("accounts"), "Accounts")
        self.tab_bar.addTab(get_icon("settings"), "Settings")

        layout = QVBoxLayout()
        layout.addWidget(self.tab_bar)

        self.setLayout(layout)