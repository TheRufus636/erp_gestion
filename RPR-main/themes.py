TEMA_CLARO = """
QMainWindow, QWidget {
    background-color: #F4F6F9;
    color: #111827;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QToolBar {
    background-color: #FFFFFF;
    border-bottom: 2px solid #00A4E4;
    spacing: 4px;
    padding: 4px 8px;
}

QToolBar QToolButton {
    color: #111827;
    background-color: transparent;
    padding: 6px 10px;
    border-radius: 5px;
    font-weight: 600;
}

QToolBar QToolButton:hover {
    background-color: #E0F2FE;
    color: #006E9F;
}

QToolBar QToolButton:checked {
    background-color: #006E9F;
    color: #FFFFFF;
}

QToolBar QToolButton:checked {
    background-color: #00A4E4;
    color: #FFFFFF;
}

QLabel[tipo="banner"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #006E9F, stop:1 #00A4E4);
    color: #FFFFFF;
    font-weight: bold;
    font-size: 13px;
    padding: 7px 12px;
    border-radius: 4px;
}

QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
    color: #006E9F;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}

QLineEdit, QTextEdit, QComboBox, QDateEdit {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
    padding: 4px 6px;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1.5px solid #00A4E4;
}

QLineEdit[readOnly="true"] {
    background-color: #E9EEF4;
    color: #334155;
    border: 1px solid #CBD5E1;
}

QLineEdit[tipo="total"] {
    background-color: #E0F2FE;
    color: #006E9F;
    font-size: 15px;
    font-weight: bold;
    border: 1.5px solid #00A4E4;
}

QPushButton {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #E0F2FE;
    border-color: #00A4E4;
    color: #006E9F;
}

QPushButton:pressed {
    background-color: #006E9F;
    color: #FFFFFF;
}

QTabWidget::pane {
    border: 1px solid #CBD5E1;
    background-color: #FFFFFF;
    border-radius: 4px;
}

QTabBar::tab {
    background-color: #E2E8F0;
    color: #334155;
    padding: 7px 16px;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    margin-right: 2px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #006E9F;
    color: #FFFFFF;
}

QTableWidget, QListWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #111827;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
}

QHeaderView::section {
    background-color: #006E9F;
    color: #FFFFFF;
    padding: 6px;
    border: none;
    border-right: 1px solid #0088C2;
    font-weight: bold;
}

QStatusBar {
    background-color: #FFFFFF;
    color: #334155;
    border-top: 1px solid #CBD5E1;
}
"""

TEMA_OSCURO = """
QMainWindow, QWidget {
    background-color: #12161C;
    color: #F1F5F9;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QToolBar {
    background-color: #181E27;
    border-bottom: 2px solid #00A4E4;
    spacing: 4px;
    padding: 4px 8px;
}

QToolBar QToolButton {
    color: #E2E8F0;
    background-color: transparent;
    padding: 6px 10px;
    border-radius: 5px;
    font-weight: 600;
}

QToolBar QToolButton:hover {
    background-color: #1E3A52;
    color: #38BDF8;
}

QToolBar QToolButton:checked {
    background-color: #00A4E4;
    color: #FFFFFF;
}

QToolBar QToolButton:checked:hover {
    background-color: #008EC7;
    color: #FFFFFF;
}

QLabel[tipo="banner"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #005882, stop:1 #008EC7);
    color: #FFFFFF;
    font-weight: bold;
    font-size: 13px;
    padding: 7px 12px;
    border-radius: 4px;
}

QGroupBox {
    background-color: #181E27;
    border: 1px solid #2B3544;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
    color: #38BDF8;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}

QLineEdit, QTextEdit, QComboBox, QDateEdit {
    background-color: #1E2631;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 4px;
    padding: 4px 6px;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1.5px solid #00A4E4;
}

QLineEdit[readOnly="true"] {
    background-color: #141921;
    color: #94A3B8;
    border: 1px solid #283241;
}

QLineEdit[tipo="total"] {
    background-color: #003B5C;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: bold;
    border: 1.5px solid #00A4E4;
}

QPushButton {
    background-color: #1E2631;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 5px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #005882;
    border-color: #00A4E4;
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #00A4E4;
    color: #FFFFFF;
}

QTabWidget::pane {
    border: 1px solid #2B3544;
    background-color: #181E27;
    border-radius: 4px;
}

QTabBar::tab {
    background-color: #1E2631;
    color: #94A3B8;
    padding: 7px 16px;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    margin-right: 2px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #006E9F;
    color: #FFFFFF;
}

QTableWidget, QListWidget {
    background-color: #181E27;
    alternate-background-color: #1E2631;
    color: #F1F5F9;
    gridline-color: #2B3544;
    border: 1px solid #334155;
    border-radius: 4px;
}

QHeaderView::section {
    background-color: #005882;
    color: #FFFFFF;
    padding: 6px;
    border: none;
    border-right: 1px solid #0074A8;
    font-weight: bold;
}

QStatusBar {
    background-color: #181E27;
    color: #94A3B8;
    border-top: 1px solid #2B3544;
}
"""