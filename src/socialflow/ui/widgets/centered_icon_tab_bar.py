"""Reusable tab bar with centered icon and text groups."""

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QIcon, QPaintEvent, QPalette
from PySide6.QtWidgets import (
    QStyle,
    QStyleOptionTab,
    QStylePainter,
    QTabBar,
)


class CenteredIconTabBar(QTabBar):
    """Keep tab icons and labels together when tabs expand."""

    ICON_TEXT_SPACING = 6

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QStylePainter(self)
        selected_index = self.currentIndex()

        for index in range(self.count()):
            if index != selected_index:
                self._draw_tab(painter, index)

        if selected_index >= 0:
            self._draw_tab(painter, selected_index)

    def _draw_tab(
        self,
        painter: QStylePainter,
        index: int,
    ) -> None:
        option = QStyleOptionTab()
        self.initStyleOption(option, index)

        painter.drawControl(
            QStyle.ControlElement.CE_TabBarTabShape,
            option,
        )

        if option.icon.isNull():
            painter.drawControl(
                QStyle.ControlElement.CE_TabBarTabLabel,
                option,
            )
            return

        tab_rect = QRect(option.rect)

        icon_width = option.iconSize.width()
        icon_height = option.iconSize.height()

        text_width = option.fontMetrics.horizontalAdvance(
            option.text
        )

        group_width = (
            icon_width
            + self.ICON_TEXT_SPACING
            + text_width
        )

        group_x = (
            tab_rect.x()
            + (tab_rect.width() - group_width) // 2
        )

        icon_rect = QRect(
            group_x,
            tab_rect.y()
            + (tab_rect.height() - icon_height) // 2,
            icon_width,
            icon_height,
        )

        text_rect = QRect(
            group_x + icon_width + self.ICON_TEXT_SPACING,
            tab_rect.y(),
            text_width,
            tab_rect.height(),
        )

        enabled = bool(
            option.state & QStyle.StateFlag.State_Enabled
        )

        icon_mode = (
            QIcon.Mode.Normal
            if enabled
            else QIcon.Mode.Disabled
        )

        painter.save()
        painter.setClipRect(tab_rect)

        option.icon.paint(
            painter,
            icon_rect,
            Qt.AlignmentFlag.AlignCenter,
            icon_mode,
        )

        painter.drawItemText(
            text_rect,
            int(Qt.AlignmentFlag.AlignCenter),
            option.palette,
            enabled,
            option.text,
            QPalette.ColorRole.ButtonText,
        )

        painter.restore()