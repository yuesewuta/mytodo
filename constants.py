"""
常量定义
"""

APP_NAME = "My Todo"
VERSION = "1.0.0"
SETTINGS_FILE = "todo_settings.json"
DATA_FILE = "todo_data.md"

POMODORO_FOCUS_DEFAULT = 25
POMODORO_BREAK_DEFAULT = 5

RESIZE_MARGIN = 8
HIDE_MARGIN = 2

REMINDER_OPTIONS = {
    0: "不提醒",
    15: "提前15分钟",
    30: "提前30分钟",
    60: "提前1小时",
    120: "提前2小时",
    360: "提前6小时",
    720: "提前12小时",
    1440: "提前1天",
    2880: "提前2天",
}

REPEAT_TYPES = {
    "daily": "每日",
    "weekly": "每周",
    "monthly": "每月",
    "yearly": "每年",
}

DIALOG_STYLE = """
    QDialog { background-color: #1e1e2e; color: #cdd6f4; }
    QLabel { color: #cdd6f4; font-size: 13px; }
    QLineEdit {
        background-color: #313244; color: #cdd6f4;
        border: 1px solid #45475a; border-radius: 6px; padding: 8px; font-size: 13px;
    }
    QLineEdit:focus { border-color: #89b4fa; }
    QComboBox {
        background-color: #313244; color: #cdd6f4;
        border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 13px;
    }
    QComboBox::drop-down { border: none; }
    QComboBox QAbstractItemView {
        background-color: #313244; color: #cdd6f4; selection-background-color: #45475a;
    }
    QDateEdit {
        background-color: #313244; color: #cdd6f4;
        border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 13px;
    }
    QRadioButton { color: #cdd6f4; font-size: 13px; spacing: 6px; }
    QRadioButton::indicator { width: 16px; height: 16px; }
    QPushButton { font-size: 13px; border-radius: 6px; padding: 8px 20px; }
"""

MAIN_STYLE = """
    QWidget { background: transparent; }
    QScrollBar { width: 6px; background: transparent; }
    QScrollBar::handle { background: #45475a; border-radius: 3px; min-height: 20px; }
    QScrollBar::handle:hover { background: #585b70; }
    QScrollBar::add-line, QScrollBar::sub-line { height: 0px; }
"""

TASK_ITEM_STYLE = """
    QWidget#task_item {
        background-color: rgba(49, 50, 68, 180);
        border-radius: 8px;
        padding: 10px;
        margin: 4px 0px;
    }
    QWidget#task_item:hover {
        background-color: rgba(69, 70, 90, 200);
    }
"""
