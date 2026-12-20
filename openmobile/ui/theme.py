"""Tema visual de la aplicación (Qt Style Sheets)."""

from __future__ import annotations

DARK_THEME = """
QWidget {
    color: #e6e8ec;
    font-family: "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 13px;
    background-color: #15171c;
}

QWidget#Root, QStackedWidget {
    background-color: #15171c;
}

QMainWindow, QWidget#Root, QStackedWidget {
    background-color: #15171c;
}

QWidget#Sidebar {
    background-color: #1c1f26;
    border-right: 1px solid #2a2f39;
}

QLabel#AppTitle {
    font-size: 20px;
    font-weight: 700;
    color: #ffffff;
    padding: 18px 16px 2px 16px;
}

QLabel#AppTagline {
    color: #8b93a1;
    padding: 0 16px 12px 16px;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 6px 8px;
}

QListWidget#NavList::item {
    padding: 10px 12px;
    margin: 2px 0;
    border-radius: 6px;
    color: #c3c9d4;
}

QListWidget#NavList::item:hover {
    background-color: #262b35;
}

QListWidget#NavList::item:selected {
    background-color: #2b3648;
    color: #ffffff;
    border-left: 3px solid #4f8cff;
}

QLabel#SectionTitle {
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#SectionSubtitle {
    color: #8b93a1;
}

QFrame#Card {
    background-color: #1c1f26;
    border: 1px solid #2a2f39;
    border-radius: 8px;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#ValueLabel {
    font-size: 15px;
    font-weight: 600;
    color: #ffffff;
}

QLabel#MutedLabel {
    color: #a8b0bd;
}

QLabel#BannerOk {
    background-color: #143321;
    color: #9be7b4;
    padding: 6px 14px;
    border-top: 1px solid #1f4a30;
}

QLabel#BannerLimited {
    background-color: #3a1d1d;
    color: #ffb3b3;
    padding: 6px 14px;
    border-top: 1px solid #5a2a2a;
}

QLabel#StorageBanner {
    background-color: #1c1f26;
    color: #e6e8ec;
    border-top: 1px solid #2a2f39;
}

QListWidget#DataList {
    background-color: transparent;
    border: none;
    outline: none;
}

QListWidget#DataList::item {
    padding: 4px 0;
    color: #c3c9d4;
}

QDialog {
    background-color: #15171c;
    color: #e6e8ec;
}

QMenu {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
}

QMenu::item {
    padding: 6px 24px;
    background-color: transparent;
    color: #e6e8ec;
}

QMenu::item:selected {
    background-color: #2b3648;
    color: #ffffff;
}

QToolTip {
    background-color: #232833;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
}

QLineEdit {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    padding: 4px 8px;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
}

QLineEdit:disabled {
    background-color: #181a20;
    color: #7a828e;
}

QLineEdit::placeholder {
    color: #7a828e;
}

QPlainTextEdit, QTextEdit, QTextBrowser {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    padding: 4px 8px;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
}

QPlainTextEdit:disabled, QTextEdit:disabled, QTextBrowser:disabled {
    background-color: #181a20;
    color: #7a828e;
}

QPlainTextEdit::placeholder, QTextEdit::placeholder {
    color: #7a828e;
}

QComboBox {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    padding: 4px 8px;
    min-width: 120px;
}

QComboBox:disabled {
    background-color: #181a20;
    color: #7a828e;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #232833;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
    outline: none;
}

QComboBox QAbstractItemView::item {
    padding: 6px 8px;
    color: #e6e8ec;
}

QComboBox QAbstractItemView::item:selected {
    background-color: #2b3648;
    color: #ffffff;
}

QSpinBox, QDoubleSpinBox {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    padding: 4px 8px;
}

QSpinBox:disabled, QDoubleSpinBox:disabled {
    background-color: #181a20;
    color: #7a828e;
}

QPushButton, QToolButton {
    background-color: #232833;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    padding: 6px 14px;
    min-width: 80px;
}

QPushButton:hover, QToolButton:hover {
    background-color: #2b3648;
    border-color: #4f8cff;
}

QPushButton:pressed {
    background-color: #1c1f26;
}

QPushButton:disabled, QToolButton:disabled {
    background-color: #181a20;
    color: #7a828e;
    border-color: #2a2f39;
}

QCheckBox, QRadioButton {
    color: #e6e8ec;
    spacing: 6px;
}

QCheckBox::indicator, QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #2a2f39;
    background-color: #1c1f26;
    border-radius: 3px;
}

QCheckBox::indicator:checked, QRadioButton::indicator:checked {
    background-color: #4f8cff;
    border-color: #4f8cff;
}

QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {
    border-color: #3d424e;
    background-color: #181a20;
}

QTabWidget::pane {
    background-color: #1c1f26;
    border: 1px solid #2a2f39;
    border-radius: 4px;
}

QTabBar::tab {
    background-color: #232833;
    color: #a8b0bd;
    border: 1px solid #2a2f39;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    padding: 6px 14px;
    min-width: 80px;
}

QTabBar::tab:selected {
    background-color: #1c1f26;
    color: #ffffff;
    border-color: #2a2f39;
    border-bottom-color: #1c1f26;
}

QTabBar::tab:hover:!selected {
    background-color: #2b3648;
    color: #e6e8ec;
}

QTableWidget, QTableView {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    gridline-color: #2a2f39;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
    alternate-background-color: #232833;
}

QTableWidget::item, QTableView::item {
    color: #e6e8ec;
    padding: 4px 8px;
    border: none;
}

QTableWidget::item:selected, QTableView::item:selected {
    background-color: #2b3648;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #232833;
    color: #c3c9d4;
    border: 1px solid #2a2f39;
    padding: 6px 8px;
    font-weight: 600;
}

QHeaderView::section:selected {
    background-color: #2b3648;
    color: #ffffff;
}

QListWidget {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
}

QListWidget::item {
    padding: 6px 8px;
    border: none;
}

QListWidget::item:selected {
    background-color: #2b3648;
    color: #ffffff;
}

QTreeView {
    background-color: #1c1f26;
    color: #e6e8ec;
    border: 1px solid #2a2f39;
    selection-background-color: #2b3648;
    selection-color: #ffffff;
    alternate-background-color: #232833;
}

QTreeView::item {
    padding: 4px 8px;
}

QScrollArea {
    background-color: #15171c;
    border: none;
}

QScrollArea > QWidget#Viewport {
    background-color: #15171c;
}

QGroupBox {
    background-color: #1c1f26;
    border: 1px solid #2a2f39;
    border-radius: 6px;
    margin-top: 12px;
    padding: 12px;
    color: #e6e8ec;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #e6e8ec;
}

QProgressBar {
    background-color: #1c1f26;
    border: 1px solid #2a2f39;
    border-radius: 4px;
    text-align: center;
    color: #e6e8ec;
}

QProgressBar::chunk {
    background-color: #4f8cff;
    border-radius: 3px;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #232833;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #4f8cff;
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -4px 0;
}

QSplitter::handle {
    background-color: #2a2f39;
}

QScrollBar:vertical {
    background-color: #15171c;
    width: 12px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #232833;
    min-height: 24px;
    border-radius: 6px;
}

QScrollBar::handle:vertical:hover {
    background-color: #2b3648;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    background: none;
    height: 0;
}

QScrollBar:horizontal {
    background-color: #15171c;
    height: 12px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background-color: #232833;
    min-width: 24px;
    border-radius: 6px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #2b3648;
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {
    background: none;
    width: 0;
}
"""
