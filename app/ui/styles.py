"""Modern Light & Dark QSS design system for ComptaSCF Pro."""

from __future__ import annotations

PALETTES = {
    "light": {
        "bg": "#F1F5F9",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#E2E8F0",
        "border_strong": "#CBD5E1",
        "text": "#0F172A",
        "text_muted": "#64748B",
        "primary": "#2563EB",
        "primary_hover": "#1D4ED8",
        "primary_soft": "#EFF6FF",
        "success": "#059669",
        "success_hover": "#047857",
        "danger": "#DC2626",
        "danger_hover": "#B91C1C",
        "sidebar_top": "#0F172A",
        "sidebar_bot": "#1E293B",
        "sidebar_text": "#CBD5E1",
        "sidebar_hover": "#1E3A5F",
        "table_hdr": "#1E293B",
        "table_hdr_text": "#F8FAFC",
        "table_sel": "#DBEAFE",
        "table_sel_text": "#0F172A",
        "tab_bg": "#E2E8F0",
        "heading": "#0F172A",
    },
    "dark": {
        "bg": "#0B1120",
        "surface": "#111827",
        "surface_alt": "#162033",
        "border": "#1F2937",
        "border_strong": "#334155",
        "text": "#F1F5F9",
        "text_muted": "#94A3B8",
        "primary": "#3B82F6",
        "primary_hover": "#2563EB",
        "primary_soft": "#172554",
        "success": "#10B981",
        "success_hover": "#059669",
        "danger": "#EF4444",
        "danger_hover": "#DC2626",
        "sidebar_top": "#060B16",
        "sidebar_bot": "#0F172A",
        "sidebar_text": "#94A3B8",
        "sidebar_hover": "#1E293B",
        "table_hdr": "#1E293B",
        "table_hdr_text": "#E2E8F0",
        "table_sel": "#1E3A8A",
        "table_sel_text": "#FFFFFF",
        "tab_bg": "#1E293B",
        "heading": "#F8FAFC",
    },
}


def get_stylesheet(theme: str = "light") -> str:
    """Return complete QSS stylesheet for 'light' or 'dark' theme."""
    p = PALETTES.get(theme, PALETTES["light"])
    return f"""
QMainWindow, QWidget {{
    font-family: "Segoe UI", "Tahoma", "Arial", sans-serif;
    font-size: 10pt;
    color: {p['text']};
    background-color: {p['bg']};
}}

QDialog {{
    background-color: {p['surface']};
}}

QFrame#Sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['sidebar_top']}, stop:1 {p['sidebar_bot']});
    border: none;
}}

QFrame#BrandBox {{
    background-color: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
}}

QLabel#BrandTitle {{
    color: #FFFFFF;
    font-size: 12.5pt;
    font-weight: 700;
    background-color: transparent;
}}

QLabel#BrandSub {{
    color: #94A3B8;
    font-size: 8.5pt;
    background-color: transparent;
}}

QLabel#NavSection {{
    color: #64748B;
    font-size: 8pt;
    font-weight: 700;
    padding: 8px 10px 2px 10px;
    background-color: transparent;
}}

QPushButton#NavBtn {{
    padding: 9px 12px;
    border: none;
    border-radius: 8px;
    color: {p['sidebar_text']};
    background-color: transparent;
    font-weight: 500;
    font-size: 9.5pt;
}}

QPushButton#NavBtn:hover {{
    background-color: {p['sidebar_hover']};
    color: #FFFFFF;
}}

QPushButton#NavBtn[active="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #4F46E5);
    color: #FFFFFF;
    font-weight: 700;
}}

QFrame#TopBar {{
    background-color: {p['surface']};
    border-bottom: 1px solid {p['border']};
}}

QFrame#Card {{
    background-color: {p['surface']};
    border: 1px solid {p['border']};
    border-radius: 12px;
}}

QFrame#HeroBanner {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E3A8A, stop:1 #2563EB);
    border-radius: 12px;
    border: none;
}}

QLabel#PageTitle {{
    font-size: 15pt;
    font-weight: 700;
    color: {p['heading']};
    background-color: transparent;
}}

QLabel#SectionTitle {{
    font-size: 10.5pt;
    font-weight: 700;
    color: {p['heading']};
    background-color: transparent;
}}

QLabel#KpiValue {{
    font-size: 14.5pt;
    font-weight: 700;
    color: {p['text']};
    background-color: transparent;
}}

QLabel#KpiTitle {{
    font-size: 8.8pt;
    color: {p['text_muted']};
    font-weight: 600;
    background-color: transparent;
}}

QPushButton {{
    background-color: {p['surface']};
    border: 1px solid {p['border_strong']};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
    color: {p['text']};
}}

QPushButton:hover {{
    background-color: {p['surface_alt']};
    border-color: {p['primary']};
}}

QPushButton#PrimaryBtn {{
    background-color: {p['primary']};
    border-color: {p['primary']};
    color: #FFFFFF;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: {p['primary_hover']};
}}

QPushButton#SuccessBtn {{
    background-color: {p['success']};
    border-color: {p['success']};
    color: #FFFFFF;
}}

QPushButton#SuccessBtn:hover {{
    background-color: {p['success_hover']};
}}

QPushButton#DangerBtn {{
    background-color: {p['danger']};
    border-color: {p['danger']};
    color: #FFFFFF;
}}

QPushButton#DangerBtn:hover {{
    background-color: {p['danger_hover']};
}}

QPushButton#PillBtn {{
    background-color: {p['primary_soft']};
    border: 1px solid {p['border']};
    border-radius: 16px;
    padding: 5px 14px;
    color: {p['primary']};
    font-weight: 600;
}}

QPushButton#PillBtn:hover {{
    border-color: {p['primary']};
}}

QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {{
    background-color: {p['surface']};
    color: {p['text']};
    border: 1px solid {p['border_strong']};
    border-radius: 7px;
    padding: 5px 10px;
    min-height: 26px;
}}

QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{
    border: 1.5px solid {p['primary']};
}}

QComboBox QAbstractItemView {{
    background-color: {p['surface']};
    color: {p['text']};
    selection-background-color: {p['table_sel']};
    selection-color: {p['table_sel_text']};
    border: 1px solid {p['border']};
}}

QTableWidget {{
    background-color: {p['surface']};
    alternate-background-color: {p['surface_alt']};
    color: {p['text']};
    gridline-color: {p['border']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    selection-background-color: {p['table_sel']};
    selection-color: {p['table_sel_text']};
}}

QTableWidget::item {{
    padding: 4px 8px;
}}

QHeaderView::section {{
    background-color: {p['table_hdr']};
    color: {p['table_hdr_text']};
    padding: 8px 10px;
    border: none;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
    font-weight: 600;
    font-size: 9.2pt;
}}

QTabWidget::pane {{
    border: 1px solid {p['border']};
    background: {p['surface']};
    border-radius: 10px;
    padding: 4px;
}}

QTabBar::tab {{
    background: {p['tab_bg']};
    padding: 9px 18px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
    color: {p['text_muted']};
}}

QTabBar::tab:selected {{
    background: {p['surface']};
    color: {p['primary']};
    border-bottom: 2px solid {p['primary']};
}}

QCheckBox {{
    color: {p['text']};
    spacing: 6px;
    background-color: transparent;
}}

QLabel {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {p['border_strong']};
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}

QScrollBar::handle:horizontal {{
    background: {p['border_strong']};
    border-radius: 4px;
    min-width: 24px;
}}

QStatusBar {{
    background-color: {p['surface']};
    border-top: 1px solid {p['border']};
    color: {p['text_muted']};
    padding: 3px 12px;
}}
"""


APP_STYLESHEET = get_stylesheet("light")
