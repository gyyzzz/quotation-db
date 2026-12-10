"""Shared visual tokens and Qt styles for the quotation workspace."""

COLORS = {
    'primary': '#18785d', 'success': '#18785d', 'danger': '#bd4249',
    'warning': '#a57422', 'info': '#426ca6', 'light': '#f6f7f9',
    'dark': '#252b35', 'white': '#ffffff', 'gray': '#77808c',
}

MAIN_STYLE = """
QWidget {
    font-family: "Inter", "PingFang SC", "Microsoft YaHei", "Segoe UI";
    font-size: 13px;
    color: #252b35;
}
QMainWindow, QWidget#workspace { background: #f6f7f9; }
QDialog, QMessageBox { background: #ffffff; }
QLabel { background: transparent; }
QLabel#pageTitle { font-size: 23px; font-weight: 600; }
QLabel#subtitle, QLabel#fieldLabel, QLabel#mutedLabel { color: #77808c; }
QLabel#subtitle { font-size: 12px; }
QLabel#sectionTitle { font-size: 14px; font-weight: 600; }
QLabel#countBadge {
    color: #426ca6; background: #eaf0f9;
    border-radius: 4px; padding: 3px 8px; font-size: 12px;
}
QLabel#localBadge {
    color: #18785d; background: #e8f3ed;
    border-radius: 4px; padding: 5px 10px; font-size: 12px;
}
QLabel#selectionLabel { color: #77808c; font-size: 12px; }
QWidget#queryPanel { background: #ffffff; border-bottom: 1px solid #e6e9ee; }
QWidget#resultsToolbar, QWidget#historySection { background: #ffffff; }
QWidget#headerDivider { background: #e1e5eb; }
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {
    background: #ffffff; border: 1px solid #dce1e7;
    border-radius: 5px; padding: 7px 10px;
    selection-background-color: #dceee6; selection-color: #205b47;
    min-height: 20px;
}
QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QDoubleSpinBox:hover { border-color: #afb9c4; }
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {
    border-color: #18785d; background: #fcfefd;
}
QLineEdit:read-only { background: #f7f8fa; color: #6b7380; }
QComboBox { padding-right: 27px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView {
    background: #ffffff; border: 1px solid #dce1e7;
    selection-background-color: #e8f3ed; selection-color: #205b47;
    padding: 4px; outline: none;
}
QPushButton {
    background: #ffffff; border: 1px solid #dce1e7;
    border-radius: 5px; padding: 8px 13px;
    color: #414a58; min-height: 18px; font-weight: 500;
}
QPushButton:hover { background: #f0f3f6; border-color: #bcc5cf; }
QPushButton:pressed { background: #e8edf1; }
QPushButton:focus { border-color: #18785d; }
QPushButton#primaryBtn { background: #18785d; border-color: #18785d; color: #ffffff; }
QPushButton#primaryBtn:hover { background: #12654e; border-color: #12654e; }
QPushButton#primaryBtn:pressed { background: #10533f; }
QPushButton#ghostBtn { background: transparent; border-color: transparent; }
QPushButton#ghostBtn:hover { background: #eaeef2; }
QPushButton#dangerBtn { color: #bd4249; background: #ffffff; border-color: #ecd7da; }
QPushButton#dangerBtn:hover { background: #fff0f1; border-color: #dba6ad; }
QPushButton:disabled, QPushButton#dangerBtn:disabled {
    color: #a9b1bc; background: #f8f9fa; border-color: #e8ebef;
}
QTableWidget {
    background: #ffffff; alternate-background-color: #fafbfd;
    border: none; gridline-color: #edf0f4;
    selection-background-color: #e5f1eb; selection-color: #205b47; outline: none;
}
QTableWidget::item { padding: 0px 12px; border-bottom: 1px solid #edf0f4; }
QTableWidget::item:selected { background: #e5f1eb; color: #205b47; }
QHeaderView { background: #f4f6f9; }
QHeaderView::section {
    background: #f4f6f9; color: #77808c; padding: 10px 12px;
    border: none; border-bottom: 1px solid #e4e8ee; font-size: 12px; font-weight: 500;
}
QTextEdit {
    background: #ffffff; border: 1px solid #e2e6ec;
    border-radius: 5px; padding: 10px; selection-background-color: #dceee6;
}
QTextEdit#historyPanel { background: #ffffff; border: none; padding: 0px 12px; }
QSplitter::handle { background: #edf0f4; height: 1px; }
QSplitter::handle:hover { background: #b9d6c9; }
QScrollBar:vertical { background: #fafbfd; width: 9px; margin: 0px; }
QScrollBar::handle:vertical { background: #ccd3dc; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #aeb8c4; }
QScrollBar:horizontal { background: #fafbfd; height: 9px; margin: 0px; }
QScrollBar::handle:horizontal { background: #ccd3dc; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QStatusBar { background: #f6f7f9; border-top: 1px solid #e1e5eb; color: #77808c; }
QStatusBar::item { border: none; }
QToolTip { background: #252b35; color: #ffffff; border: none; padding: 6px 9px; }
"""

TABLE_COLUMN_WIDTHS = {
    '件号': 138, '品名中文': 132, '品名外文': 145, '客户名称': 112,
    '供应商名称': 132, '供应商报价': 120, '供应商报价币种': 130,
    '我的报价': 110, '我的报价币种': 118,
    '原厂副厂': 90, '报价日期': 116, '来源订单': 180,
}
