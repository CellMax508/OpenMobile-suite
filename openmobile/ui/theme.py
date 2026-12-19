"""Tema visual de la aplicación (Qt Style Sheets)."""

from __future__ import annotations

DARK_THEME = """
QWidget {
    color: #e6e8ec;
    font-family: "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 13px;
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
}
QLabel#MutedLabel {
    color: #8b93a1;
}
QLabel#StageBadge {
    color: #9dc1ff;
    font-weight: 600;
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
"""
