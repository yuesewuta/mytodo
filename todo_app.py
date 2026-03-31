"""
My Todo - 桌面待办事项管理软件
支持 Windows / Ubuntu
技术栈: Python 3 + PyQt6
数据存储: 本地 Markdown 文件 (todo_data.md)
"""

import sys
import os
import json
import platform
from datetime import datetime, date, timedelta
from threading import Timer

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QListWidget, QListWidgetItem,
    QComboBox, QCheckBox, QSystemTrayIcon, QMenu, QDialog,
    QDateEdit, QRadioButton, QButtonGroup, QGroupBox,
    QSpinBox, QMessageBox, QSizePolicy, QFrame, QSplitter,
    QAbstractItemView, QScrollArea, QTimeEdit
)
from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QSize, QDate, QRect, pyqtSignal, QEvent, QTime
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QColor, QPainter, QFont, QAction, QCursor,
    QPen, QBrush
)


# ==================== 常量定义 ====================
APP_NAME = "My Todo"
DATA_FILE = "todo_data.md"
SETTINGS_FILE = "todo_settings.json"
DEFAULT_CATEGORIES = ["工作", "学习", "生活"]
POMODORO_FOCUS_DEFAULT = 25
POMODORO_BREAK_DEFAULT = 5

# 循环类型定义
REPEAT_TYPES = {
    "daily": "每日循环",
    "weekday": "每工作日",
    "weekly": "每周循环",
}
RESIZE_MARGIN = 10  # 窗口边缘拖拽缩放检测距离（增大以提高可操作性）


# ==================== 工具函数 ====================
def get_app_dir():
    """获取exe所在目录（用于数据存储，打包后不同于_MEIPASS）"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_icon_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ico_path = os.path.join(base_dir, "app.ico")
    if os.path.exists(ico_path):
        return ico_path
    png_path = os.path.join(base_dir, "app.png")
    if os.path.exists(png_path):
        return png_path
    return None

def get_resource_dir():
    """获取ResourceLibrary目录（打包后在_MEIPASS，未打包在原目录）"""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def get_resource_icon(name):
    """从ResourceLibrary加载图标"""
    resource_dir = os.path.join(get_resource_dir(), "ResourceLibrary")
    icon_path = os.path.join(resource_dir, name)
    if os.path.exists(icon_path):
        return QIcon(icon_path)
    return None

def create_tray_icon():
    """创建系统托盘图标"""
    icon = get_resource_icon("app.png")
    if icon:
        return icon

    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QBrush(QColor("#4FC3F7")))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 12, 12)
    painter.setPen(QPen(QColor("white"), 3))
    font = QFont("Arial", 28, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(QRect(4, 4, 56, 56), Qt.AlignmentFlag.AlignCenter, "T")
    painter.end()
    return QIcon(pixmap)


# ==================== 数据模型 ====================
# 提醒时间选项（分钟）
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


class Task:
    """任务数据模型"""
    def __init__(self, content="", category="工作", task_type="deadline",
                 due_date="", due_time="18:00", completed=False, created_date="",
                 weekday=0, reminder_minutes=0):
        self.content = content
        self.category = category
        self.task_type = task_type
        self.due_date = due_date
        self.due_time = due_time
        self.completed = completed
        self.created_date = created_date or date.today().isoformat()
        self.weekday = weekday
        self.reminder_minutes = reminder_minutes
        self.reminder_shown = False

    def to_md_line(self):
        """转为 Markdown 行"""
        status = "x" if self.completed else " "
        due_str = f" | 截止: {self.due_date} {self.due_time}" if self.due_date else ""
        reminder_str = f" | 提醒: {self.reminder_minutes}" if self.reminder_minutes > 0 else ""
        weekday_str = f" | 星期: {self.weekday}" if self.task_type == "weekly" else ""
        return (f"- [{status}] {self.content} "
                f"<!-- category:{self.category} | type:{self.task_type}"
                f"{due_str} | created:{self.created_date}{reminder_str}{weekday_str} -->")

    @staticmethod
    def from_md_line(line):
        """从 Markdown 行解析"""
        line = line.strip()
        if not line.startswith("- ["):
            return None
        try:
            completed = line[3] == "x"
            if "<!--" in line and "-->" in line:
                content = line[6:line.index("<!--")].strip()
                meta = line[line.index("<!--") + 4:line.index("-->")].strip()
                meta_dict = {}
                for part in meta.split("|"):
                    part = part.strip()
                    if ":" in part:
                        key, val = part.split(":", 1)
                        meta_dict[key.strip()] = val.strip()
                due_str = meta_dict.get("截止", "")
                due_date = ""
                due_time = "18:00"
                if due_str:
                    parts = due_str.strip().split()
                    due_date = parts[0] if len(parts) > 0 else ""
                    due_time = parts[1] if len(parts) > 1 else "18:00"
                weekday_str = meta_dict.get("星期", "0")
                return Task(
                    content=content,
                    category=meta_dict.get("category", "工作"),
                    task_type=meta_dict.get("type", "deadline"),
                    due_date=due_date,
                    due_time=due_time,
                    completed=completed,
                    created_date=meta_dict.get("created", date.today().isoformat()),
                    weekday=int(weekday_str) if weekday_str else 0,
                    reminder_minutes=int(meta_dict.get("提醒", "0")),
                )
            else:
                content = line[6:].strip()
                return Task(content=content, completed=completed)
        except Exception:
            return None

    def is_overdue(self):
        """检查是否已过期"""
        if self.task_type == "deadline" and self.due_date:
            try:
                due_dt = datetime.strptime(f"{self.due_date} {self.due_time}", "%Y-%m-%d %H:%M")
                return datetime.now() > due_dt
            except ValueError:
                return False
        return False

    def is_today(self):
        """检查是否为今日任务"""
        if self.due_date:
            try:
                return date.fromisoformat(self.due_date) == date.today()
            except ValueError:
                return False
        if self.task_type == "daily" or self.task_type == "weekday":
            return True
        if self.task_type == "weekly":
            return date.today().weekday() == self.weekday
        return False

    def is_repeating(self):
        """是否为循环任务"""
        return self.task_type in REPEAT_TYPES

    def type_display(self):
        """任务类型显示文字"""
        return REPEAT_TYPES.get(self.task_type, "截止日期")

    def get_due_datetime(self):
        """获取截止时间的datetime对象"""
        if self.task_type == "deadline" and self.due_date:
            try:
                return datetime.strptime(f"{self.due_date} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "daily":
            today = date.today()
            try:
                return datetime.strptime(f"{today.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "weekly":
            today = date.today()
            days_ahead = self.weekday - today.weekday()
            if days_ahead < 0:
                days_ahead += 7
            target_date = today + timedelta(days=days_ahead)
            try:
                return datetime.strptime(f"{target_date.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "weekday":
            today = date.today()
            if today.weekday() < 5:
                try:
                    return datetime.strptime(f"{today.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
                except ValueError:
                    return None
        return None

    def get_reminder_time(self):
        """获取提醒时间（datetime对象），返回None表示无需提醒"""
        if self.reminder_minutes <= 0 or self.completed:
            return None
        due_dt = self.get_due_datetime()
        if due_dt:
            reminder_dt = due_dt - timedelta(minutes=self.reminder_minutes)
            if reminder_dt > datetime.now():
                return reminder_dt
        return None


# ==================== Markdown 文件读写 ====================
class MarkdownStorage:
    """Markdown 文件存储管理"""

    def __init__(self, data_dir=None):
        self.base_dir = data_dir or get_app_dir()
        self.file_path = os.path.join(self.base_dir, DATA_FILE)
        self.categories = list(DEFAULT_CATEGORIES)
        self.tasks = []

    def set_data_dir(self, data_dir):
        """设置数据目录并更新文件路径"""
        self.base_dir = data_dir
        self.file_path = os.path.join(self.base_dir, DATA_FILE)

    def load(self):
        """从 Markdown 文件加载数据"""
        self.tasks = []
        self.categories = list(DEFAULT_CATEGORIES)
        if not os.path.exists(self.file_path):
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            return

        current_section = ""
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("## 分类列表"):
                current_section = "categories"
                continue
            elif stripped.startswith("## 任务列表"):
                current_section = "tasks"
                continue
            elif stripped.startswith("## "):
                current_section = ""
                continue

            if current_section == "categories" and stripped.startswith("- "):
                cat = stripped[2:].strip()
                if cat and cat not in self.categories:
                    self.categories.append(cat)
            elif current_section == "tasks" and stripped.startswith("- ["):
                task = Task.from_md_line(stripped)
                if task:
                    self.tasks.append(task)

        self._reset_repeating_tasks()

    def _reset_repeating_tasks(self):
        """重置循环型任务"""
        today = date.today()
        today_str = today.isoformat()
        for task in self.tasks:
            if not task.is_repeating():
                continue
            if task.created_date == today_str:
                continue
            # 根据循环类型判断是否需要重置
            should_reset = False
            if task.task_type == "daily":
                should_reset = True
            elif task.task_type == "weekday":
                should_reset = today.weekday() < 5  # 周一~周五
            elif task.task_type == "weekly":
                try:
                    created = date.fromisoformat(task.created_date)
                    should_reset = (today - created).days >= 7
                except ValueError:
                    should_reset = True
            elif task.task_type == "monthly":
                try:
                    created = date.fromisoformat(task.created_date)
                    should_reset = (today.month != created.month or today.year != created.year)
                except ValueError:
                    should_reset = True

            if should_reset:
                task.completed = False
                task.created_date = today_str

    def save(self):
        """保存到 Markdown 文件"""
        lines = []
        lines.append(f"# {APP_NAME} 数据文件\n")
        lines.append(f"> 最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append("")
        lines.append("## 分类列表\n")
        for cat in self.categories:
            lines.append(f"- {cat}")
        lines.append("")
        lines.append("## 任务列表\n")
        for task in self.tasks:
            lines.append(task.to_md_line())
        lines.append("")

        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except Exception as e:
            print(f"保存失败: {e}")

    def add_task(self, task):
        self.tasks.append(task)

    def remove_task(self, index):
        if 0 <= index < len(self.tasks):
            self.tasks.pop(index)

    def get_filtered_tasks(self, category=None, status=None):
        result = []
        for i, task in enumerate(self.tasks):
            if category and category != "全部" and task.category != category:
                continue
            if status == "待完成" and task.completed:
                continue
            if status == "已完成" and not task.completed:
                continue
            result.append((i, task))
        return result

    def get_stats(self):
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t.completed)
        pending = total - completed
        return total, completed, pending


# ==================== 设置管理 ====================
class Settings:
    def __init__(self, app_dir=None):
        self.app_dir = app_dir or get_app_dir()
        self.file_path = os.path.join(self.app_dir, SETTINGS_FILE)
        self.auto_start = False
        self.window_stay_on_top = False
        self.close_to_tray = True
        self.pomodoro_focus = POMODORO_FOCUS_DEFAULT
        self.pomodoro_break = POMODORO_BREAK_DEFAULT
        self.window_x = 100
        self.window_y = 100
        self.window_w = 700
        self.window_h = 500
        self.data_dir = ""
        self.load()

    def load(self):
        if not os.path.exists(self.file_path):
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.auto_start = data.get("auto_start", False)
            self.window_stay_on_top = data.get("window_stay_on_top", False)
            self.close_to_tray = data.get("close_to_tray", True)
            self.pomodoro_focus = data.get("pomodoro_focus", POMODORO_FOCUS_DEFAULT)
            self.pomodoro_break = data.get("pomodoro_break", POMODORO_BREAK_DEFAULT)
            self.window_x = data.get("window_x", 100)
            self.window_y = data.get("window_y", 100)
            self.window_w = data.get("window_w", 700)
            self.window_h = data.get("window_h", 500)
            self.data_dir = data.get("data_dir", "")
            if self.window_x < 0 or self.window_y < 0:
                self.window_x = 100
                self.window_y = 100
        except Exception:
            pass

    def save(self):
        data = {
            "auto_start": self.auto_start,
            "window_stay_on_top": self.window_stay_on_top,
            "close_to_tray": self.close_to_tray,
            "pomodoro_focus": self.pomodoro_focus,
            "pomodoro_break": self.pomodoro_break,
            "window_x": self.window_x,
            "window_y": self.window_y,
            "window_w": self.window_w,
            "window_h": self.window_h,
            "data_dir": self.data_dir,
        }
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_data_dir(self):
        """获取实际的数据存储目录"""
        if self.data_dir and os.path.isdir(self.data_dir):
            return self.data_dir
        return self.app_dir


# ==================== 设置对话框 ====================
class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("设置")
        self.setFixedSize(400, 340)
        self.setStyleSheet("""
            QDialog { background-color: #1e1e2e; color: #cdd6f4; }
            QLabel { color: #cdd6f4; font-size: 13px; }
            QComboBox {
                background-color: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px; padding: 4px 8px; font-size: 12px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #313244; color: #cdd6f4; selection-background-color: #45475a; }
        """)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        layout.addWidget(QLabel("<b>基础设置</b>"))

        auto_layout = QHBoxLayout()
        auto_layout.addWidget(QLabel("开机自启:"))
        auto_layout.addStretch()
        self.auto_check = QCheckBox()
        self.auto_check.setChecked(self.settings.auto_start)
        auto_layout.addWidget(self.auto_check)
        layout.addLayout(auto_layout)

        pin_layout = QHBoxLayout()
        pin_layout.addWidget(QLabel("默认置顶:"))
        pin_layout.addStretch()
        self.pin_check = QCheckBox()
        self.pin_check.setChecked(self.settings.window_stay_on_top)
        pin_layout.addWidget(self.pin_check)
        layout.addLayout(pin_layout)

        close_layout = QHBoxLayout()
        close_layout.addWidget(QLabel("关闭按钮:"))
        close_layout.addStretch()
        self.close_combo = QComboBox()
        self.close_combo.addItems(["最小化到托盘", "直接退出"])
        self.close_combo.setCurrentIndex(0 if self.settings.close_to_tray else 1)
        self.close_combo.setFixedWidth(120)
        close_layout.addWidget(self.close_combo)
        layout.addLayout(close_layout)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        layout.addWidget(sep)

        layout.addWidget(QLabel("<b>数据存储</b>"))

        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("存储位置:"))
        dir_layout.addStretch()
        self.data_dir_label = QLabel(self.settings.data_dir if self.settings.data_dir else "默认（程序目录）")
        self.data_dir_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        self.data_dir_label.setMinimumWidth(180)
        dir_layout.addWidget(self.data_dir_label)
        layout.addLayout(dir_layout)

        change_btn = QPushButton("更改存储目录")
        change_btn.setFixedHeight(28)
        change_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 6px;
                padding: 0px 16px;
                font-size: 12px;
                min-width: 100px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        change_btn.clicked.connect(self._change_data_dir)
        layout.addWidget(change_btn)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("保存")
        ok_btn.setFixedHeight(32)
        ok_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                padding: 0px 24px;
                font-size: 13px;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover { background-color: #74c7ec; }
        """)
        ok_btn.clicked.connect(self._save)
        btn_layout.addWidget(ok_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 6px;
                padding: 0px 24px;
                font-size: 13px;
                min-width: 80px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def _change_data_dir(self):
        from PyQt6.QtWidgets import QFileDialog
        dir_path = QFileDialog.getExistingDirectory(self, "选择数据存储目录", self.settings.get_data_dir())
        if dir_path:
            self.settings.data_dir = dir_path
            self.data_dir_label.setText(dir_path)
            self.data_dir_label.setStyleSheet("color: #89b4fa; font-size: 12px;")

    def _save(self):
        self.settings.auto_start = self.auto_check.isChecked()
        self.settings.window_stay_on_top = self.pin_check.isChecked()
        self.settings.close_to_tray = (self.close_combo.currentIndex() == 0)
        self.settings.save()
        self.accept()


# ==================== 任务对话框（复用） ====================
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

BTN_CANCEL_STYLE = "QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}"
BTN_OK_STYLE = "QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}"

WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

class TaskDialog(QDialog):
    """统一的添加/编辑任务对话框"""
    def __init__(self, categories, task=None, parent=None):
        super().__init__(parent)
        self.task = task
        self.is_edit = task is not None
        self.setWindowTitle("编辑任务" if self.is_edit else "添加任务")
        self.setFixedSize(320, 360)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(12, 8, 12, 8)

        self.content_edit = QLineEdit()
        self.content_edit.setPlaceholderText("请输入任务内容")
        if self.is_edit:
            self.content_edit.setText(task.content)
        self.content_edit.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:6px;padding:4px 8px;font-size:13px;}QLineEdit:focus{border-color:#89b4fa;}")
        layout.addWidget(self.content_edit)

        cat_layout = QHBoxLayout()
        cat_layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(categories)
        if self.is_edit and task.category in categories:
            self.category_combo.setCurrentText(task.category)
        cat_layout.addWidget(self.category_combo, 1)
        layout.addLayout(cat_layout)

        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("类型:"))
        self.type_group = QButtonGroup(self)
        self.repeat_radio = QRadioButton("循环任务")
        self.deadline_radio = QRadioButton("截止日期")
        self.deadline_radio.setChecked(True)
        if self.is_edit and task.task_type in REPEAT_TYPES:
            self.repeat_radio.setChecked(True)
            self.deadline_radio.setChecked(False)
        self.type_group.addButton(self.repeat_radio)
        self.type_group.addButton(self.deadline_radio)
        type_layout.addWidget(self.repeat_radio)
        type_layout.addWidget(self.deadline_radio)
        layout.addLayout(type_layout)

        self.repeat_layout = QHBoxLayout()
        self.repeat_layout.addWidget(QLabel("方式:"))
        self.repeat_combo = QComboBox()
        for key, label in REPEAT_TYPES.items():
            self.repeat_combo.addItem(label, key)
        if self.is_edit and task.task_type in REPEAT_TYPES:
            self.repeat_combo.setCurrentIndex(self.repeat_combo.findData(task.task_type))
        self.repeat_layout.addWidget(self.repeat_combo, 1)
        layout.addLayout(self.repeat_layout)

        self.weekday_layout = QHBoxLayout()
        self.weekday_layout.addWidget(QLabel("星期:"))
        self.weekday_combo = QComboBox()
        for i, name in enumerate(WEEKDAY_NAMES):
            self.weekday_combo.addItem(name, i)
        if self.is_edit and task.task_type == "weekly":
            self.weekday_combo.setCurrentIndex(self.weekday_combo.findData(task.weekday))
        self.weekday_layout.addWidget(self.weekday_combo, 1)
        layout.addLayout(self.weekday_layout)

        self.date_layout = QHBoxLayout()
        self.date_label = QLabel("截止日期:")
        self.date_layout.addWidget(self.date_label)
        self.date_edit = QDateEdit()
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        if self.is_edit and task.due_date:
            try:
                self.date_edit.setDate(QDate.fromString(task.due_date, "yyyy-MM-dd"))
            except:
                pass
        self.date_layout.addWidget(self.date_edit, 1)

        self.time_label = QLabel("时间:")
        self.time_edit = QTimeEdit(QTime(18, 0))
        self.time_edit.setDisplayFormat("HH:mm")
        if self.is_edit and task.due_time:
            try:
                parts = task.due_time.split(":")
                self.time_edit.setTime(QTime(int(parts[0]), int(parts[1])))
            except:
                pass
        self.date_layout.addWidget(self.time_label)
        self.date_layout.addWidget(self.time_edit)
        layout.addLayout(self.date_layout)

        reminder_layout = QHBoxLayout()
        reminder_layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for minutes, label in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(label, minutes)
        if self.is_edit:
            self.reminder_combo.setCurrentIndex(self.reminder_combo.findData(task.reminder_minutes))
        reminder_layout.addWidget(self.reminder_combo, 1)
        layout.addLayout(reminder_layout)

        self._update_type_ui()
        self.repeat_radio.toggled.connect(self._update_type_ui)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(BTN_CANCEL_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("保存" if self.is_edit else "添加")
        ok_btn.setStyleSheet(BTN_OK_STYLE)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _update_type_ui(self):
        is_repeat = self.repeat_radio.isChecked()
        self.repeat_combo.setVisible(is_repeat)
        for i in range(self.repeat_layout.count()):
            w = self.repeat_layout.itemAt(i).widget()
            if w:
                w.setVisible(is_repeat)
        show_weekday = is_repeat and self.repeat_combo.currentData() == "weekly"
        for i in range(self.weekday_layout.count()):
            w = self.weekday_layout.itemAt(i).widget()
            if w:
                w.setVisible(show_weekday)
        self.date_edit.setVisible(not is_repeat)
        self.date_label.setVisible(not is_repeat)
        self.time_label.setVisible(not is_repeat)
        self.time_edit.setVisible(not is_repeat)

    def get_task_data(self):
        content = self.content_edit.text().strip()
        if not content:
            return None
        task_type = "deadline"
        due_date = ""
        due_time = "18:00"
        weekday = 0
        if self.repeat_radio.isChecked():
            task_type = self.repeat_combo.currentData()
            due_time = self.time_edit.time().toString("HH:mm")
            if task_type == "weekly":
                weekday = self.weekday_combo.currentData()
        else:
            due_date = self.date_edit.date().toString("yyyy-MM-dd")
            due_time = self.time_edit.time().toString("HH:mm")
        reminder_minutes = self.reminder_combo.currentData()
        return Task(
            content=content,
            category=self.category_combo.currentText(),
            task_type=task_type,
            due_date=due_date,
            due_time=due_time,
            weekday=weekday,
            reminder_minutes=reminder_minutes,
        )



# ==================== 添加分类对话框 ====================
class AddCategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加分类")
        self.setFixedSize(300, 150)
        self.setStyleSheet(DIALOG_STYLE)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addWidget(QLabel("分类名称:"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("请输入分类名称...")
        layout.addWidget(self.name_edit)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(BTN_CANCEL_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet(BTN_OK_STYLE)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def get_name(self):
        return self.name_edit.text().strip()


# ==================== 番茄时钟对话框 ====================
class PomodoroDialog(QDialog):
    """番茄时钟设置/控制对话框"""
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setWindowTitle("番茄时钟")
        self.setFixedSize(360, 400)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self._setup_ui()
        self._sync_from_main()

    def _setup_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #1e1e2e; color: #cdd6f4; }
            QLabel { color: #cdd6f4; }
            QSpinBox {
                background-color: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 14px;
            }
            QPushButton { font-size: 13px; border-radius: 6px; padding: 10px 20px; font-weight: bold; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        self.status_label = QLabel("专注时间")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f38ba8;")
        layout.addWidget(self.status_label)

        self.time_label = QLabel("25:00")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #89b4fa;")
        layout.addWidget(self.time_label)

        settings_group = QGroupBox("自定义时间 (分钟)")
        settings_group.setStyleSheet("""
            QGroupBox { color: #a6adc8; border: 1px solid #45475a; border-radius: 8px;
                        margin-top: 10px; padding-top: 15px; font-size: 12px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
        """)
        settings_layout = QHBoxLayout(settings_group)
        settings_layout.addWidget(QLabel("专注:"))
        self.focus_spin = QSpinBox()
        self.focus_spin.setRange(1, 120)
        settings_layout.addWidget(self.focus_spin)
        settings_layout.addWidget(QLabel("休息:"))
        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        settings_layout.addWidget(self.break_spin)
        layout.addWidget(settings_group)

        btn_layout = QHBoxLayout()
        self.start_btn = QPushButton("开始")
        self.start_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;}QPushButton:hover{background:#94e2d5;}")
        self.start_btn.clicked.connect(self._toggle_timer)
        btn_layout.addWidget(self.start_btn)
        self.reset_btn = QPushButton("重置")
        self.reset_btn.setStyleSheet("QPushButton{background:#f38ba8;color:#1e1e2e;}QPushButton:hover{background:#eba0ac;}")
        self.reset_btn.clicked.connect(self._reset)
        btn_layout.addWidget(self.reset_btn)
        layout.addLayout(btn_layout)

    def _sync_from_main(self):
        """从主窗口同步番茄钟状态"""
        mw = self.main_window
        self.focus_spin.setValue(mw.pomo_focus_min)
        self.break_spin.setValue(mw.pomo_break_min)
        self._update_display()

    def _update_display(self):
        mw = self.main_window
        self.time_label.setText(self._format_time(mw.pomo_remaining))
        if mw.pomo_is_focus:
            self.status_label.setText("专注时间")
            self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f38ba8;")
            self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #89b4fa;")
        else:
            self.status_label.setText("休息时间")
            self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #a6e3a1;")
            self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #a6e3a1;")
        if mw.pomo_running:
            self.start_btn.setText("暂停")
            self.focus_spin.setEnabled(False)
            self.break_spin.setEnabled(False)
        else:
            self.start_btn.setText("继续" if mw.pomo_remaining < mw.pomo_focus_min * 60 else "开始")
            self.focus_spin.setEnabled(True)
            self.break_spin.setEnabled(True)

    def _format_time(self, seconds):
        m, s = divmod(max(0, seconds), 60)
        return f"{m:02d}:{s:02d}"

    def _toggle_timer(self):
        mw = self.main_window
        if mw.pomo_running:
            mw.pomo_pause()
        else:
            # 如果是全新开始，应用自定义设置
            if mw.pomo_remaining == mw.pomo_focus_min * 60 and mw.pomo_is_focus:
                mw.pomo_focus_min = self.focus_spin.value()
                mw.pomo_break_min = self.break_spin.value()
                mw.pomo_remaining = mw.pomo_focus_min * 60
            mw.pomo_start()
            self.close()

    def _reset(self):
        mw = self.main_window
        mw.pomo_focus_min = self.focus_spin.value()
        mw.pomo_break_min = self.break_spin.value()
        mw.pomo_reset()
        self._update_display()

    def showEvent(self, event):
        """每次显示时同步状态"""
        self._sync_from_main()
        # 连接主窗口的更新信号
        self.main_window.pomo_tick_signal.connect(self._on_tick)
        super().showEvent(event)

    def hideEvent(self, event):
        try:
            self.main_window.pomo_tick_signal.disconnect(self._on_tick)
        except (TypeError, RuntimeError):
            pass
        # 保存自定义时间
        self.main_window.settings.pomodoro_focus = self.focus_spin.value()
        self.main_window.settings.pomodoro_break = self.break_spin.value()
        super().hideEvent(event)

    def _on_tick(self):
        self._update_display()

    def closeEvent(self, event):
        # 不停止计时器，只关闭对话框
        try:
            self.main_window.pomo_tick_signal.disconnect(self._on_tick)
        except (TypeError, RuntimeError):
            pass
        self.main_window.settings.pomodoro_focus = self.focus_spin.value()
        self.main_window.settings.pomodoro_break = self.break_spin.value()
        event.accept()


# ==================== 任务项组件 ====================
class TaskItemWidget(QWidget):
    toggled = pyqtSignal(int)
    deleted = pyqtSignal(int)
    edited = pyqtSignal(int)

    def __init__(self, index, task, parent=None):
        super().__init__(parent)
        self.index = index
        self.task = task
        self._setup_ui()

    def mouseDoubleClickEvent(self, event):
        self.edited.emit(self.index)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        # 完成按钮
        self.check_btn = QPushButton()
        self.check_btn.setFixedSize(24, 24)
        self.check_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        if self.task.completed:
            self.check_btn.setStyleSheet("QPushButton{background-color:#a6e3a1;border:2px solid #a6e3a1;border-radius:12px;}")
        else:
            self.check_btn.setStyleSheet("QPushButton{background:transparent;border:2px solid #585b70;border-radius:12px;}QPushButton:hover{border-color:#89b4fa;}")
        self.check_btn.clicked.connect(lambda: self.toggled.emit(self.index))
        layout.addWidget(self.check_btn)

        # 内容区域
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        self.content_label = QLabel(self.task.content)
        self.content_label.setWordWrap(True)
        if self.task.completed:
            self.content_label.setStyleSheet("font-size:14px;color:#6c7086;text-decoration:line-through;")
        elif self.task.is_today():
            self.content_label.setStyleSheet("font-size:14px;color:#f9e2af;font-weight:bold;")
        elif self.task.is_overdue():
            self.content_label.setStyleSheet("font-size:14px;color:#f38ba8;")
        else:
            self.content_label.setStyleSheet("font-size:14px;color:#cdd6f4;")
        info_layout.addWidget(self.content_label)

        meta_parts = [f"[{self.task.category}]", self.task.type_display()]
        if self.task.due_date:
            meta_parts.append(self.task.due_date)
        if self.task.is_overdue() and not self.task.completed:
            meta_parts.append("已过期!")
        meta_label = QLabel("  ".join(meta_parts))
        if self.task.is_overdue() and not self.task.completed:
            meta_label.setStyleSheet("font-size:11px;color:#f38ba8;")
        else:
            meta_label.setStyleSheet("font-size:11px;color:#6c7086;")
        info_layout.addWidget(meta_label)
        layout.addLayout(info_layout, 1)

        del_btn = QPushButton("x")
        del_btn.setFixedSize(24, 24)
        del_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        del_btn.setStyleSheet("QPushButton{background:transparent;color:#6c7086;border:none;font-size:14px;font-weight:bold;}QPushButton:hover{color:#f38ba8;}")
        del_btn.clicked.connect(lambda: self.deleted.emit(self.index))
        layout.addWidget(del_btn)


# ==================== 主窗口 ====================
class MainWindow(QMainWindow):
    EDGE_MARGIN = 5
    pomo_tick_signal = pyqtSignal()  # 番茄钟每秒更新信号

    def __init__(self):
        super().__init__()
        self.settings = Settings()
        self.storage = MarkdownStorage(self.settings.get_data_dir())
        self.is_pinned = self.settings.window_stay_on_top
        self.is_compact = False  # 简化模式
        self.sidebar_collapsed = False  # 侧边栏折叠状态
        self._drag_pos = None
        self._hidden_edge = None
        self._is_edge_hidden = False
        self._resize_edge = None  # 缩放方向
        self._resize_start_geo = None

        # 番茄钟状态（由主窗口管理，对话框只是控制面板）
        self.pomo_focus_min = self.settings.pomodoro_focus
        self.pomo_break_min = self.settings.pomodoro_break
        self.pomo_remaining = self.pomo_focus_min * 60
        self.pomo_is_focus = True
        self.pomo_running = False
        self.pomo_timer = QTimer(self)
        self.pomo_timer.setInterval(1000)
        self.pomo_timer.timeout.connect(self._pomo_tick)

        # 提醒定时器
        self.reminder_timer = QTimer(self)
        self.reminder_timer.setInterval(60000)  # 每分钟检查一次
        self.reminder_timer.timeout.connect(self._check_reminders)

        self.storage.load()
        self._setup_window()
        self._setup_ui()
        self._setup_tray()
        self._setup_edge_timer()

        # 启动提醒定时器
        self.reminder_timer.start()

        self.setGeometry(
            self.settings.window_x, self.settings.window_y,
            self.settings.window_w, self.settings.window_h
        )

        # 如果默认置顶，则应用置顶
        if self.is_pinned:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            self._update_pin_style()

        self._refresh_task_list()

    def _setup_window(self):
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(400, 300)
        self.setWindowIcon(QIcon(get_icon_path()))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)

    # ==================== 主界面 UI ====================
    def _setup_ui(self):
        central = QWidget()
        central.setMouseTracking(True)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 完整模式容器
        self.full_container = QFrame()
        self.full_container.setObjectName("container")
        self.full_container.setMouseTracking(True)
        self.full_container.setStyleSheet("""
            QFrame#container {
                background-color: rgba(30, 30, 46, 240);
                border-radius: 12px;
                border: 1px solid #45475a;
            }
        """)
        container_layout = QVBoxLayout(self.full_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        self._setup_titlebar(container_layout)

        content_widget = QWidget()
        content_widget.setMouseTracking(True)
        content_layout = QHBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self._setup_sidebar(content_layout)
        self._setup_main_area(content_layout)
        container_layout.addWidget(content_widget, 1)

        self._setup_bottom_bar(container_layout)
        main_layout.addWidget(self.full_container)

        # 简化模式容器（初始隐藏）
        self._setup_compact_container(main_layout)

    def _setup_titlebar(self, parent_layout):
        titlebar = QWidget()
        titlebar.setFixedHeight(42)
        titlebar.setStyleSheet("background: transparent;")
        titlebar.setMouseTracking(True)
        tb_layout = QHBoxLayout(titlebar)
        tb_layout.setContentsMargins(12, 6, 12, 6)
        tb_layout.setSpacing(8)

        # 侧边栏折叠按钮
        self.sidebar_toggle_btn = QPushButton()
        self.sidebar_toggle_btn.setFixedSize(28, 28)
        self.sidebar_toggle_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.sidebar_toggle_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        self.sidebar_toggle_btn.clicked.connect(self._toggle_sidebar)
        self._update_sidebar_icon()
        tb_layout.addWidget(self.sidebar_toggle_btn)

        self.stats_label = QLabel("待: 0 | 完: 0 | 共: 0")
        self.stats_label.setStyleSheet("color: #6c7086; font-size: 11px;")
        tb_layout.addWidget(self.stats_label)

        # 番茄钟状态栏标签（点击暂停/恢复）
        self.pomo_status_btn = QPushButton("")
        self.pomo_status_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pomo_status_btn.setVisible(False)
        self.pomo_status_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8; color: #1e1e2e; border: none;
                border-radius: 4px; padding: 3px 8px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover { background-color: #f9e2af; }
        """)
        self.pomo_status_btn.setToolTip("点击暂停/继续")
        self.pomo_status_btn.clicked.connect(self._pomo_toggle_from_bar)
        tb_layout.addWidget(self.pomo_status_btn)

        tb_layout.addStretch()

        # 番茄钟按钮
        self.pomodoro_btn = QPushButton()
        self.pomodoro_btn.setFixedSize(28, 28)
        self.pomodoro_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pomodoro_btn.setStyleSheet("QPushButton{background:#f38ba8;border:none;border-radius:14px;}QPushButton:hover{background:#eba0ac;}")
        self.pomodoro_btn.clicked.connect(self._show_pomodoro)
        self._update_pomodoro_icon()
        tb_layout.addWidget(self.pomodoro_btn)

        # 简化按钮
        self.compact_btn = QPushButton()
        self.compact_btn.setFixedSize(28, 28)
        self.compact_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.compact_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        self.compact_btn.clicked.connect(self._toggle_compact)
        self._update_compact_icon()
        tb_layout.addWidget(self.compact_btn)

        # 设置按钮
        settings_btn = QPushButton()
        settings_btn.setFixedSize(28, 28)
        settings_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        settings_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        settings_icon = get_resource_icon("setting.png")
        if settings_icon:
            settings_btn.setIcon(settings_icon)
            settings_btn.setIconSize(QSize(18, 18))
        else:
            settings_btn.setText("设置")
        settings_btn.clicked.connect(self._show_settings)
        tb_layout.addWidget(settings_btn)

        min_btn = QPushButton()
        min_btn.setFixedSize(28, 28)
        min_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        min_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#f9e2af;}")
        min_icon = get_resource_icon("minimize.png")
        if min_icon:
            min_btn.setIcon(min_icon)
            min_btn.setIconSize(QSize(16, 16))
        else:
            min_btn.setText("-")
        min_btn.clicked.connect(self._minimize_to_tray)
        tb_layout.addWidget(min_btn)

        close_btn = QPushButton()
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        close_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#f38ba8;}")
        close_icon = get_resource_icon("close.png")
        if close_icon:
            close_btn.setIcon(close_icon)
            close_btn.setIconSize(QSize(16, 16))
        else:
            close_btn.setText("x")
        close_btn.clicked.connect(self.close)
        tb_layout.addWidget(close_btn)

        parent_layout.addWidget(titlebar)
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sep)

    def _setup_sidebar(self, parent_layout):
        sidebar = QWidget()
        sidebar.setFixedWidth(140)
        sidebar.setStyleSheet("background: transparent;")
        sidebar.setMouseTracking(True)
        self.sidebar_widget = sidebar
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(8, 8, 0, 8)
        sb_layout.setSpacing(4)

        cat_title = QLabel("分类")
        cat_title.setStyleSheet("color: #a6adc8; font-size: 11px; font-weight: bold; padding: 4px;")
        sb_layout.addWidget(cat_title)

        self.category_list = QListWidget()
        self.category_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { color: #cdd6f4; padding: 6px 10px; border-radius: 6px; font-size: 13px; }
            QListWidget::item:selected { background-color: #313244; color: #89b4fa; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 150); }
        """)
        self.category_list.currentItemChanged.connect(self._on_category_changed)
        self.category_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.category_list.customContextMenuRequested.connect(self._show_category_context_menu)
        sb_layout.addWidget(self.category_list, 1)

        add_cat_btn = QPushButton("+ 添加分类")
        add_cat_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        add_cat_btn.setStyleSheet("QPushButton{background:transparent;color:#6c7086;border:1px dashed #45475a;border-radius:6px;padding:6px;font-size:12px;}QPushButton:hover{color:#89b4fa;border-color:#89b4fa;}")
        add_cat_btn.clicked.connect(self._add_category)
        sb_layout.addWidget(add_cat_btn)

        sep_label = QLabel("筛选")
        sep_label.setStyleSheet("color: #a6adc8; font-size: 11px; font-weight: bold; padding: 4px; margin-top: 8px;")
        sb_layout.addWidget(sep_label)

        self.status_combo = QComboBox()
        self.status_combo.addItems(["全部", "待完成", "已完成"])
        self.status_combo.setStyleSheet("""
            QComboBox { background-color: #313244; color: #cdd6f4; border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 12px; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #313244; color: #cdd6f4; selection-background-color: #45475a; }
        """)
        self.status_combo.currentTextChanged.connect(self._on_filter_changed)
        sb_layout.addWidget(self.status_combo)

        vsep = QFrame()
        vsep.setFixedWidth(1)
        vsep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sidebar)
        parent_layout.addWidget(vsep)
        self._refresh_categories()

    def _update_sidebar_icon(self):
        """更新侧边栏折叠图标"""
        icon = get_resource_icon("hide-sidebar-horiz.png" if not self.sidebar_collapsed else "show-sidebar-horiz.png")
        if icon:
            self.sidebar_toggle_btn.setIcon(icon)
            self.sidebar_toggle_btn.setIconSize(QSize(20, 20))
        else:
            self.sidebar_toggle_btn.setText("<" if not self.sidebar_collapsed else ">")

    def _update_compact_icon(self):
        """更新简化/展开图标"""
        icon = get_resource_icon("Simplification-Expand.png")
        if icon:
            self.compact_btn.setIcon(icon)
            self.compact_btn.setIconSize(QSize(20, 20))
        else:
            self.compact_btn.setText("简化" if not self.is_compact else "展开")

    def _update_pomodoro_icon(self):
        """更新番茄钟图标"""
        icon = get_resource_icon("tomato.png")
        if icon:
            self.pomodoro_btn.setIcon(icon)
            self.pomodoro_btn.setIconSize(QSize(20, 20))
        else:
            self.pomodoro_btn.setText("番茄钟")

    def _toggle_sidebar(self):
        """切换侧边栏折叠状态"""
        self.sidebar_collapsed = not self.sidebar_collapsed
        if self.sidebar_collapsed:
            self.sidebar_widget.setFixedWidth(0)
            self.sidebar_widget.hide()
        else:
            self.sidebar_widget.setFixedWidth(140)
            self.sidebar_widget.show()
        self._update_sidebar_icon()

    def _setup_main_area(self, parent_layout):
        main_area = QWidget()
        main_area.setStyleSheet("background: transparent;")
        main_area.setMouseTracking(True)
        ma_layout = QVBoxLayout(main_area)
        ma_layout.setContentsMargins(0, 0, 0, 0)
        ma_layout.setSpacing(0)
        self.task_list = QListWidget()
        self.task_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border-bottom: 1px solid rgba(69, 71, 90, 80); padding: 2px; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 100); }
        """)
        self.task_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        ma_layout.addWidget(self.task_list)
        parent_layout.addWidget(main_area, 1)

    def _setup_bottom_bar(self, parent_layout):
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sep)

        bottom = QWidget()
        bottom.setFixedHeight(50)
        bottom.setStyleSheet("background: transparent;")
        bt_layout = QHBoxLayout(bottom)
        bt_layout.setContentsMargins(12, 8, 12, 8)
        bt_layout.setSpacing(8)

        self.quick_input = QLineEdit()
        self.quick_input.setPlaceholderText("快速添加任务 (回车确认)...")
        self.quick_input.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:8px;padding:8px 12px;font-size:13px;}QLineEdit:focus{border-color:#89b4fa;}")
        self.quick_input.returnPressed.connect(self._quick_add_task)
        bt_layout.addWidget(self.quick_input, 1)

        quick_add_btn = QPushButton("+")
        quick_add_btn.setFixedSize(36, 36)
        quick_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        quick_add_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;border:none;border-radius:18px;font-size:20px;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        quick_add_btn.clicked.connect(self._quick_add_task)
        bt_layout.addWidget(quick_add_btn)

        detail_add_btn = QPushButton("详细添加")
        detail_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        detail_add_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:8px;padding:8px 12px;font-size:12px;}QPushButton:hover{background:#585b70;}")
        detail_add_btn.clicked.connect(self._show_add_dialog)
        bt_layout.addWidget(detail_add_btn)
        parent_layout.addWidget(bottom)

    # ==================== 简化模式 UI ====================
    def _setup_compact_container(self, parent_layout):
        """简化模式：纵向卡片状，显示未完成任务列表"""
        self.compact_container = QFrame()
        self.compact_container.setObjectName("compact_container")
        self.compact_container.setStyleSheet("""
            QFrame#compact_container {
                background-color: rgba(30, 30, 46, 245);
                border-radius: 12px;
                border: 1px solid #45475a;
            }
        """)
        self.compact_container.setMouseTracking(True)
        cl = QVBoxLayout(self.compact_container)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        # 顶部标题栏
        title_bar = QWidget()
        title_bar.setStyleSheet("background: transparent;")
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(8)

        self.compact_title = QLabel("")
        self.compact_title.setStyleSheet("color: #f38ba8; font-size: 11px; font-weight: bold;")
        self.compact_title.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.compact_title.setToolTip("点击暂停/继续")
        self.compact_title.mousePressEvent = lambda e: self._pomo_toggle_from_bar()
        tb_layout.addWidget(self.compact_title)

        self.compact_stats = QLabel("待: 0")
        self.compact_stats.setStyleSheet("color: #a6adc8; font-size: 11px;")
        tb_layout.addWidget(self.compact_stats)

        tb_layout.addStretch()

        expand_btn = QPushButton()
        expand_btn.setFixedSize(22, 22)
        expand_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        expand_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:11px;}QPushButton:hover{background:#585b70;}")
        expand_icon = get_resource_icon("Simplification-Expand.png")
        if expand_icon:
            expand_btn.setIcon(expand_icon)
            expand_btn.setIconSize(QSize(14, 14))
        else:
            expand_btn.setText("展开")
        expand_btn.clicked.connect(self._toggle_compact)
        tb_layout.addWidget(expand_btn)

        compact_close = QPushButton()
        compact_close.setFixedSize(22, 22)
        compact_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        compact_close.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:11px;}QPushButton:hover{background:#f38ba8;}")
        close_icon = get_resource_icon("close.png")
        if close_icon:
            compact_close.setIcon(close_icon)
            compact_close.setIconSize(QSize(12, 12))
        else:
            compact_close.setText("x")
        compact_close.clicked.connect(self.close)
        tb_layout.addWidget(compact_close)

        cl.addWidget(title_bar)

        # 分隔线
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        cl.addWidget(sep)

        # 任务列表区域
        self.compact_task_list = QListWidget()
        self.compact_task_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border-bottom: 1px solid rgba(69, 71, 90, 80); padding: 2px; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 100); }
        """)
        self.compact_task_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        cl.addWidget(self.compact_task_list, 1)

        # 底部快速添加区域
        bottom_widget = QWidget()
        bottom_widget.setStyleSheet("background: transparent;")
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(6)

        self.compact_input = QLineEdit()
        self.compact_input.setPlaceholderText("快速添加 (回车确认)...")
        self.compact_input.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:6px;padding:6px 10px;font-size:12px;}QLineEdit:focus{border-color:#89b4fa;}")
        self.compact_input.returnPressed.connect(self._compact_quick_add)
        bottom_layout.addWidget(self.compact_input, 1)

        compact_add_btn = QPushButton()
        compact_add_btn.setFixedSize(28, 28)
        compact_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        compact_add_btn.setStyleSheet("QPushButton{background:#89b4fa;border:none;border-radius:14px;}QPushButton:hover{background:#74c7ec;}")
        add_icon = get_resource_icon("add.png")
        if add_icon:
            compact_add_btn.setIcon(add_icon)
            compact_add_btn.setIconSize(QSize(16, 16))
        else:
            compact_add_btn.setText("+")
        compact_add_btn.clicked.connect(self._compact_quick_add)
        bottom_layout.addWidget(compact_add_btn)

        cl.addWidget(bottom_widget)

        self.compact_container.setVisible(False)
        parent_layout.addWidget(self.compact_container)

    def _toggle_compact(self):
        """切换简化/完整模式"""
        if self.is_compact:
            # 从简化切换到正常
            # 先保存当前简化模式的尺寸
            compact_geo = self.geometry()
            # 隐藏简化容器，显示完整容器
            self.compact_container.hide()
            self.full_container.show()
            # 恢复窗口大小
            self.setMinimumSize(400, 300)
            self.setMaximumSize(16777215, 16777215)
            # 如果有保存的正常模式尺寸就恢复，否则用当前尺寸
            if hasattr(self, '_full_geo') and self._full_geo.width() > 280:
                self.resize(self._full_geo.width(), self._full_geo.height())
            else:
                self.resize(700, 500)
            self.is_compact = False
            self._update_compact_icon()
        else:
            # 从正常切换到简化
            # 先保存当前正常模式的尺寸
            self._full_geo = self.geometry()
            # 隐藏完整容器，显示简化容器
            self.full_container.hide()
            self.compact_container.show()
            # 设置固定大小
            self.setFixedSize(280, 420)
            self._refresh_compact_tasks()
            self._update_compact_info()
            self.is_compact = True
            self._update_compact_icon()

    def _refresh_compact_tasks(self):
        """刷新简化模式的任务列表"""
        self.compact_task_list.clear()
        # 只显示未完成的任务
        pending_tasks = [(i, t) for i, t in enumerate(self.storage.tasks) if not t.completed]
        # 最多显示5个任务
        for real_idx, task in pending_tasks[:5]:
            item = QListWidgetItem()
            widget = self._create_compact_task_item(real_idx, task)
            item.setSizeHint(QSize(0, 50))
            self.compact_task_list.addItem(item)
            self.compact_task_list.setItemWidget(item, widget)

    def _create_compact_task_item(self, index, task):
        """创建简化模式的任务项组件"""
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)

        # 任务内容和元信息行
        info_layout = QHBoxLayout()
        info_layout.setSpacing(6)

        # 完成按钮
        check_btn = QPushButton()
        check_btn.setFixedSize(18, 18)
        check_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        check_btn.setStyleSheet("QPushButton{background:transparent;border:2px solid #585b70;border-radius:9px;}QPushButton:hover{border-color:#89b4fa;}")
        check_btn.clicked.connect(lambda: self._toggle_task(index))
        info_layout.addWidget(check_btn)

        # 任务内容
        content_label = QLabel(task.content)
        content_label.setStyleSheet("font-size:12px;color:#cdd6f4;")
        info_layout.addWidget(content_label, 1)

        layout.addLayout(info_layout)

        # 元信息行
        meta_parts = [f"[{task.category}]", task.type_display()]
        if task.due_date:
            meta_parts.append(task.due_date)
        if task.is_overdue() and not task.completed:
            meta_parts.append("已过期!")

        meta_label = QLabel("  ".join(meta_parts))
        if task.is_overdue() and not task.completed:
            meta_label.setStyleSheet("font-size:10px;color:#f38ba8;padding-left:24px;")
        else:
            meta_label.setStyleSheet("font-size:10px;color:#6c7086;padding-left:24px;")
        layout.addWidget(meta_label)

        return widget

    def _compact_quick_add(self):
        """简化模式快速添加任务（默认截止日任务，截止时间当天下午6点）"""
        content = self.compact_input.text().strip()
        if not content:
            return
        # 默认截止日任务，截止时间当天下午6点
        today = date.today()
        due_date = today.isoformat()
        task = Task(
            content=content,
            category="工作",
            task_type="deadline",
            due_date=due_date,
        )
        self.storage.add_task(task)
        self.storage.save()
        self.compact_input.clear()
        self._refresh_compact_tasks()
        self._refresh_task_list()

    def _update_compact_info(self):
        _, _, pending = self.storage.get_stats()
        self.compact_stats.setText(f"待: {pending}")
        if self.pomo_running:
            m, s = divmod(max(0, self.pomo_remaining), 60)
            phase = "专注" if self.pomo_is_focus else "休息"
            self.compact_title.setText(f"🍅 {phase} {m:02d}:{s:02d}")
        else:
            self.compact_title.setText("🍅 番茄钟")

    # ==================== 提醒功能 ====================
    def _check_reminders(self):
        """检查任务提醒"""
        now = datetime.now()
        for task in self.storage.tasks:
            if task.completed or task.reminder_shown:
                continue
            reminder_time = task.get_reminder_time()
            if reminder_time and now >= reminder_time:
                self._show_reminder(task)
                task.reminder_shown = True
                self.storage.save()

    def _show_reminder(self, task):
        """显示任务提醒"""
        title = "任务提醒"
        if task.task_type == "deadline" and task.due_date:
            message = f"任务「{task.content}」即将到期！\n截止日期: {task.due_date}"
        else:
            message = f"任务「{task.content}」提醒时间到了！"
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 10000)
        # 同时闪烁窗口提醒
        if not self.isVisible():
            self._show_from_tray()

    # ==================== 系统托盘 ====================
    def _setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(create_tray_icon())
        self.tray_icon.setToolTip(APP_NAME)
        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu { background-color: #1e1e2e; color: #cdd6f4; border: 1px solid #45475a; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #313244; }
        """)
        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self._show_from_tray)
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _setup_edge_timer(self):
        self.edge_timer = QTimer(self)
        self.edge_timer.setInterval(100)
        self.edge_timer.timeout.connect(self._check_edge_hover)
        self.edge_timer.start()

    # ==================== 番茄钟核心逻辑 (主窗口管理) ====================
    def pomo_start(self):
        self.pomo_running = True
        self.pomo_timer.start()
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()

    def pomo_pause(self):
        self.pomo_running = False
        self.pomo_timer.stop()
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()

    def pomo_reset(self):
        self.pomo_timer.stop()
        self.pomo_running = False
        self.pomo_is_focus = True
        self.pomo_remaining = self.pomo_focus_min * 60
        self._update_pomo_bar()

    def _pomo_tick(self):
        self.pomo_remaining -= 1
        if self.pomo_remaining <= 0:
            self.pomo_timer.stop()
            self.pomo_running = False
            if self.pomo_is_focus:
                self._pomo_notify("专注结束", "休息一下吧!")
                self.pomo_is_focus = False
                self.pomo_remaining = self.pomo_break_min * 60
            else:
                self._pomo_notify("休息结束", "开始新一轮专注!")
                self.pomo_is_focus = True
                self.pomo_remaining = self.pomo_focus_min * 60
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()
        self.pomo_tick_signal.emit()

    def _pomo_notify(self, title, message):
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 5000)

    def _update_pomo_bar(self):
        """更新标题栏番茄钟状态"""
        if self.pomo_running or self.pomo_remaining < self.pomo_focus_min * 60:
            m, s = divmod(max(0, self.pomo_remaining), 60)
            phase = "专注" if self.pomo_is_focus else "休息"
            if self.pomo_running:
                self.pomo_status_btn.setText(f"{phase} {m:02d}:{s:02d} ||")
                self.pomo_status_btn.setToolTip("点击暂停")
            else:
                self.pomo_status_btn.setText(f"{phase} {m:02d}:{s:02d} >")
                self.pomo_status_btn.setToolTip("点击继续")
            self.pomo_status_btn.setVisible(True)
        else:
            self.pomo_status_btn.setVisible(False)

    def _pomo_toggle_from_bar(self):
        """从状态栏切换番茄钟暂停/继续"""
        if self.pomo_running:
            self.pomo_pause()
        else:
            self.pomo_start()
        self.pomo_tick_signal.emit()

    def _show_pomodoro(self):
        dialog = PomodoroDialog(self, self)
        dialog.exec()

    # ==================== 分类管理 ====================
    def _refresh_categories(self):
        self.category_list.blockSignals(True)
        current_text = ""
        if self.category_list.currentItem():
            current_text = self.category_list.currentItem().text()
        self.category_list.clear()
        self.category_list.addItem("全部")
        for cat in self.storage.categories:
            self.category_list.addItem(cat)
        found = False
        for i in range(self.category_list.count()):
            if self.category_list.item(i).text() == current_text:
                self.category_list.setCurrentRow(i)
                found = True
                break
        if not found:
            self.category_list.setCurrentRow(0)
        self.category_list.blockSignals(False)

    def _add_category(self):
        dialog = AddCategoryDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = dialog.get_name()
            if name and name not in self.storage.categories:
                self.storage.categories.append(name)
                self._refresh_categories()
                self.storage.save()

    def _show_category_context_menu(self, pos):
        """显示分类右键菜单"""
        item = self.category_list.itemAt(pos)
        if not item:
            return
        cat_name = item.text()
        # 不能删除"全部"
        if cat_name == "全部":
            return
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #1e1e2e; color: #cdd6f4; border: 1px solid #45475a; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #313244; }
        """)
        delete_action = menu.addAction("删除分类")
        delete_action.triggered.connect(lambda: self._delete_category(cat_name))
        menu.exec(self.category_list.mapToGlobal(pos))

    def _delete_category(self, name):
        """删除分类"""
        if name not in self.storage.categories:
            return
        # 确保删除后至少保留一个分类
        if len(self.storage.categories) <= 1:
            QMessageBox.warning(self, "警告", "至少需要保留一个分类！")
            return
        # 检查是否有任务使用该分类
        tasks_in_cat = [t for t in self.storage.tasks if t.category == name]
        if tasks_in_cat:
            reply = QMessageBox.question(
                self, "确认删除",
                f"分类「{name}」下有 {len(tasks_in_cat)} 个任务，\n删除后这些任务将移动到「工作」分类。\n确定要删除吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            # 将任务移动到默认分类
            for task in tasks_in_cat:
                task.category = "工作"
        self.storage.categories.remove(name)
        self._refresh_categories()
        self.storage.save()
        self._refresh_task_list()

    def _on_category_changed(self):
        self._refresh_task_list()

    def _on_filter_changed(self):
        self._refresh_task_list()

    # ==================== 任务管理 ====================
    def _refresh_task_list(self):
        self.task_list.clear()
        category = "全部"
        if self.category_list.currentItem():
            category = self.category_list.currentItem().text()
        status = self.status_combo.currentText()
        if status == "全部":
            status = None
        filtered = self.storage.get_filtered_tasks(category, status)
        for real_idx, task in filtered:
            item = QListWidgetItem()
            widget = TaskItemWidget(real_idx, task)
            widget.toggled.connect(self._toggle_task)
            widget.deleted.connect(self._delete_task)
            widget.edited.connect(self._edit_task)
            item.setSizeHint(QSize(0, 54))
            self.task_list.addItem(item)
            self.task_list.setItemWidget(item, widget)
        total, completed, pending = self.storage.get_stats()
        self.stats_label.setText(f"待: {pending} | 完: {completed} | 共: {total}")

    def _quick_add_task(self):
        content = self.quick_input.text().strip()
        if not content:
            return
        category = "工作"
        if self.category_list.currentItem():
            cat = self.category_list.currentItem().text()
            if cat != "全部":
                category = cat
        task = Task(content=content, category=category)
        self.storage.add_task(task)
        self.storage.save()
        self.quick_input.clear()
        self._refresh_task_list()

    def _show_add_dialog(self):
        dialog = TaskDialog(self.storage.categories, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            task = dialog.get_task_data()
            if task:
                self.storage.add_task(task)
                self.storage.save()
                self._refresh_task_list()

    def _toggle_task(self, index):
        if 0 <= index < len(self.storage.tasks):
            self.storage.tasks[index].completed = not self.storage.tasks[index].completed
            self.storage.save()
            self._refresh_task_list()
            if self.is_compact:
                self._refresh_compact_tasks()

    def _delete_task(self, index):
        if 0 <= index < len(self.storage.tasks):
            self.storage.remove_task(index)
            self.storage.save()
            self._refresh_task_list()
            if self.is_compact:
                self._refresh_compact_tasks()

    def _edit_task(self, index):
        """编辑任务"""
        if 0 <= index < len(self.storage.tasks):
            task = self.storage.tasks[index]
            dialog = TaskDialog(self.storage.categories, task, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                updated_task = dialog.get_task_data()
                if updated_task:
                    task.content = updated_task.content
                    task.category = updated_task.category
                    task.task_type = updated_task.task_type
                    task.due_date = updated_task.due_date
                    task.due_time = updated_task.due_time
                    task.weekday = updated_task.weekday
                    task.reminder_minutes = updated_task.reminder_minutes
                    task.reminder_shown = False
                    self.storage.save()
                    self._refresh_task_list()
                    if self.is_compact:
                        self._refresh_compact_tasks()

    # ==================== 窗口置顶（修复闪烁） ====================
    def _toggle_pin(self):
        self.is_pinned = not self.is_pinned
        self.settings.window_stay_on_top = self.is_pinned
        self.settings.save()
        # 保存当前位置，避免闪烁
        geo = self.geometry()
        visible = self.isVisible()
        # 使用更高效的方式切换置顶标志，减少闪烁
        if self.is_pinned:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
        # 立即恢复几何状态
        self.setGeometry(geo)
        if visible:
            self.show()
            # 立即激活窗口，减少闪烁时间
            self.activateWindow()
            self.raise_()

    def _update_pin_style(self):
        if hasattr(self, 'pin_btn'):
            if self.is_pinned:
                self.pin_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;border:none;border-radius:4px;padding:4px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#94e2d5;}")
            else:
                self.pin_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:4px;padding:4px 10px;font-size:11px;}QPushButton:hover{background:#585b70;}")

    def _toggle_autostart(self):
        self.settings.auto_start = not self.settings.auto_start
        self._update_autostart_style()
        self._apply_autostart()
        self.settings.save()

    def _update_autostart_style(self):
        if hasattr(self, 'autostart_btn'):
            if self.settings.auto_start:
                self.autostart_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;border:none;border-radius:4px;padding:4px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#94e2d5;}")
            else:
                self.autostart_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:4px;padding:4px 10px;font-size:11px;}QPushButton:hover{background:#585b70;}")

    def _show_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 应用设置更改
            self._apply_settings()

    def _apply_settings(self):
        # 应用自启动设置
        self._apply_autostart()
        # 应用置顶设置（如果当前状态与设置不同）
        if self.is_pinned != self.settings.window_stay_on_top:
            self.is_pinned = self.settings.window_stay_on_top
            geo = self.geometry()
            if self.is_pinned:
                self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            else:
                self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
            self.setGeometry(geo)
            self.show()
            self.activateWindow()
            self.raise_()
        # 应用番茄钟设置
        self.pomo_focus_min = self.settings.pomodoro_focus
        self.pomo_break_min = self.settings.pomodoro_break
        # 如果番茄钟未运行，重置时间
        if not self.pomo_running and self.pomo_is_focus:
            self.pomo_remaining = self.pomo_focus_min * 60

    def _apply_autostart(self):
        app_path = os.path.abspath(__file__)
        system = platform.system()
        if system == "Windows":
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
                if self.settings.auto_start:
                    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{sys.executable}" "{app_path}"')
                else:
                    try:
                        winreg.DeleteValue(key, APP_NAME)
                    except FileNotFoundError:
                        pass
                winreg.CloseKey(key)
            except Exception as e:
                print(f"设置自启动失败: {e}")
        elif system == "Linux":
            autostart_dir = os.path.expanduser("~/.config/autostart")
            desktop_file = os.path.join(autostart_dir, "my-todo.desktop")
            if self.settings.auto_start:
                try:
                    os.makedirs(autostart_dir, exist_ok=True)
                    with open(desktop_file, "w") as f:
                        f.write(f"[Desktop Entry]\nName={APP_NAME}\nType=Application\nExec={sys.executable} {app_path}\nHidden=false\nNoDisplay=false\nX-GNOME-Autostart-enabled=true\n")
                except Exception:
                    pass
            else:
                try:
                    if os.path.exists(desktop_file):
                        os.remove(desktop_file)
                except Exception:
                    pass

    def _minimize_to_tray(self):
        self.hide()

    def _show_from_tray(self):
        self._is_edge_hidden = False
        self._hidden_edge = None
        self.show()
        self.activateWindow()
        self.raise_()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_from_tray()

    def _quit_app(self):
        self._save_state()
        self.tray_icon.hide()
        QApplication.instance().quit()

    # ==================== 贴边隐藏 ====================
    def _check_edge_hover(self):
        if not self._is_edge_hidden:
            return
        cursor_pos = QCursor.pos()
        geo = self.geometry()
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        should_show = False
        if self._hidden_edge == "top":
            should_show = cursor_pos.y() <= screen_geo.top() + 3 and geo.left() <= cursor_pos.x() <= geo.right()
        elif self._hidden_edge == "left":
            should_show = cursor_pos.x() <= screen_geo.left() + 3 and geo.top() <= cursor_pos.y() <= geo.bottom()
        elif self._hidden_edge == "right":
            should_show = cursor_pos.x() >= screen_geo.right() - 3 and geo.top() <= cursor_pos.y() <= geo.bottom()
        if should_show:
            self._slide_in()

    def _slide_out(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        if self._hidden_edge == "top":
            self.move(geo.x(), screen_geo.top() - geo.height() + 3)
        elif self._hidden_edge == "left":
            self.move(screen_geo.left() - geo.width() + 3, geo.y())
        elif self._hidden_edge == "right":
            self.move(screen_geo.right() - 3, geo.y())
        self._is_edge_hidden = True

    def _slide_in(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        if self._hidden_edge == "top":
            self.move(geo.x(), screen_geo.top())
        elif self._hidden_edge == "left":
            self.move(screen_geo.left(), geo.y())
        elif self._hidden_edge == "right":
            self.move(screen_geo.right() - geo.width(), geo.y())
        self._is_edge_hidden = False
        self.show()
        self.activateWindow()

    def _check_edge_snap(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        margin = self.EDGE_MARGIN
        if geo.top() <= screen_geo.top() + margin:
            self._hidden_edge = "top"
            QTimer.singleShot(500, self._slide_out)
        elif geo.left() <= screen_geo.left() + margin:
            self._hidden_edge = "left"
            QTimer.singleShot(500, self._slide_out)
        elif geo.right() >= screen_geo.right() - margin:
            self._hidden_edge = "right"
            QTimer.singleShot(500, self._slide_out)
        else:
            self._hidden_edge = None
            self._is_edge_hidden = False

    # ==================== 窗口拖动与缩放 ====================
    def _get_resize_edge(self, pos):
        """根据鼠标位置判断缩放方向"""
        if self.is_compact:
            return None
        rect = self.rect()
        m = RESIZE_MARGIN
        x, y = pos.x(), pos.y()
        edge = ""
        if y < m:
            edge += "top"
        elif y > rect.height() - m:
            edge += "bottom"
        if x < m:
            edge += "left"
        elif x > rect.width() - m:
            edge += "right"
        return edge if edge else None

    def _update_cursor_shape(self, edge):
        cursor_map = {
            "top": Qt.CursorShape.SizeVerCursor,
            "bottom": Qt.CursorShape.SizeVerCursor,
            "left": Qt.CursorShape.SizeHorCursor,
            "right": Qt.CursorShape.SizeHorCursor,
            "topleft": Qt.CursorShape.SizeFDiagCursor,
            "bottomright": Qt.CursorShape.SizeFDiagCursor,
            "topright": Qt.CursorShape.SizeBDiagCursor,
            "bottomleft": Qt.CursorShape.SizeBDiagCursor,
        }
        if edge and edge in cursor_map:
            self.setCursor(cursor_map[edge])
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._get_resize_edge(event.position().toPoint())
            if edge:
                self._resize_edge = edge
                self._resize_start_geo = self.geometry()
                self._resize_start_pos = event.globalPosition().toPoint()
            else:
                self._drag_pos = event.globalPosition().toPoint() - self.pos()
                self._resize_edge = None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_edge and event.buttons() & Qt.MouseButton.LeftButton:
            # 缩放逻辑
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            geo = QRect(self._resize_start_geo)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()

            if "right" in self._resize_edge:
                geo.setRight(self._resize_start_geo.right() + delta.x())
            if "bottom" in self._resize_edge:
                geo.setBottom(self._resize_start_geo.bottom() + delta.y())
            if "left" in self._resize_edge:
                new_left = self._resize_start_geo.left() + delta.x()
                if self._resize_start_geo.right() - new_left >= min_w:
                    geo.setLeft(new_left)
            if "top" in self._resize_edge:
                new_top = self._resize_start_geo.top() + delta.y()
                if self._resize_start_geo.bottom() - new_top >= min_h:
                    geo.setTop(new_top)

            if geo.width() >= min_w and geo.height() >= min_h:
                self.setGeometry(geo)
        elif self._drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        else:
            # 悬停时更新光标
            edge = self._get_resize_edge(event.position().toPoint())
            self._update_cursor_shape(edge)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._drag_pos and not self._resize_edge:
                self._check_edge_snap()
            self._drag_pos = None
            self._resize_edge = None
            self._resize_start_geo = None
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if self._hidden_edge and not self._is_edge_hidden:
            QTimer.singleShot(300, self._delayed_hide_check)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().leaveEvent(event)

    def _delayed_hide_check(self):
        if self._hidden_edge and not self._is_edge_hidden:
            cursor_pos = QCursor.pos()
            geo = self.geometry()
            if not geo.contains(cursor_pos):
                self._slide_out()

    # ==================== 窗口事件 ====================
    def _save_state(self):
        geo = self.geometry()
        # 只有在窗口可见且不在贴边隐藏状态时才保存位置
        if not self._is_edge_hidden and geo.x() >= 0 and geo.y() >= 0:
            self.settings.window_x = geo.x()
            self.settings.window_y = geo.y()
        if not self.is_compact:
            self.settings.window_w = geo.width()
            self.settings.window_h = geo.height()
        self.settings.pomodoro_focus = self.pomo_focus_min
        self.settings.pomodoro_break = self.pomo_break_min
        self.settings.save()
        self.storage.save()

    def closeEvent(self, event):
        self._save_state()
        if self.settings.close_to_tray:
            self.hide()
            event.ignore()
        else:
            event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 简化模式下调整 compact_container 宽度
        if self.is_compact and self.compact_container.isVisible():
            self.compact_container.setGeometry(0, 0, self.width(), 36)


# ==================== 程序入口 ====================
def main():
    from PyQt6.QtCore import QLockFile
    app_dir = get_app_dir()
    lockfile = QLockFile(os.path.join(app_dir, "single_instance.lock"))
    if not lockfile.tryLock(100):
        QMessageBox.warning(None, "警告", "程序已在运行中！")
        return
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont()
    system = platform.system()
    if system == "Windows":
        font.setFamily("Microsoft YaHei")
    else:
        font.setFamily("Noto Sans CJK SC")
    font.setPointSize(10)
    app.setFont(font)
    window = MainWindow()
    window.show()
    ret = app.exec()
    lockfile.unlock()
    sys.exit(ret)


if __name__ == "__main__":
    main()

"""
My Todo - 桌面待办事项管理软件
支持 Windows / Ubuntu
技术栈: Python 3 + PyQt6
数据存储: 本地 Markdown 文件 (todo_data.md)
"""

import sys
import os
import json
import platform
from datetime import datetime, date, timedelta
from threading import Timer

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QListWidget, QListWidgetItem,
    QComboBox, QCheckBox, QSystemTrayIcon, QMenu, QDialog,
    QDateEdit, QRadioButton, QButtonGroup, QGroupBox,
    QSpinBox, QMessageBox, QSizePolicy, QFrame, QSplitter,
    QAbstractItemView, QScrollArea, QTimeEdit
)
from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QSize, QDate, QRect, pyqtSignal, QEvent, QTime
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QColor, QPainter, QFont, QAction, QCursor,
    QPen, QBrush
)


# ==================== 常量定义 ====================
APP_NAME = "My Todo"
DATA_FILE = "todo_data.md"
SETTINGS_FILE = "todo_settings.json"
DEFAULT_CATEGORIES = ["工作", "学习", "生活"]
POMODORO_FOCUS_DEFAULT = 25
POMODORO_BREAK_DEFAULT = 5

# 循环类型定义
REPEAT_TYPES = {
    "daily": "每日循环",
    "weekday": "每工作日",
    "weekly": "每周循环",
}
RESIZE_MARGIN = 10  # 窗口边缘拖拽缩放检测距离（增大以提高可操作性）


# ==================== 工具函数 ====================
def get_app_dir():
    """获取exe所在目录（用于数据存储，打包后不同于_MEIPASS）"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_icon_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ico_path = os.path.join(base_dir, "app.ico")
    if os.path.exists(ico_path):
        return ico_path
    png_path = os.path.join(base_dir, "app.png")
    if os.path.exists(png_path):
        return png_path
    return None

def get_resource_dir():
    """获取ResourceLibrary目录（打包后在_MEIPASS，未打包在原目录）"""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def get_resource_icon(name):
    """从ResourceLibrary加载图标"""
    resource_dir = os.path.join(get_resource_dir(), "ResourceLibrary")
    icon_path = os.path.join(resource_dir, name)
    if os.path.exists(icon_path):
        return QIcon(icon_path)
    return None

def create_tray_icon():
    """创建系统托盘图标"""
    icon = get_resource_icon("app.png")
    if icon:
        return icon

    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QBrush(QColor("#4FC3F7")))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 12, 12)
    painter.setPen(QPen(QColor("white"), 3))
    font = QFont("Arial", 28, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(QRect(4, 4, 56, 56), Qt.AlignmentFlag.AlignCenter, "T")
    painter.end()
    return QIcon(pixmap)


# ==================== 数据模型 ====================
# 提醒时间选项（分钟）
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


class Task:
    """任务数据模型"""
    def __init__(self, content="", category="工作", task_type="deadline",
                 due_date="", due_time="18:00", completed=False, created_date="",
                 weekday=0, reminder_minutes=0):
        self.content = content
        self.category = category
        self.task_type = task_type
        self.due_date = due_date
        self.due_time = due_time
        self.completed = completed
        self.created_date = created_date or date.today().isoformat()
        self.weekday = weekday
        self.reminder_minutes = reminder_minutes
        self.reminder_shown = False

    def to_md_line(self):
        """转为 Markdown 行"""
        status = "x" if self.completed else " "
        due_str = f" | 截止: {self.due_date} {self.due_time}" if self.due_date else ""
        reminder_str = f" | 提醒: {self.reminder_minutes}" if self.reminder_minutes > 0 else ""
        weekday_str = f" | 星期: {self.weekday}" if self.task_type == "weekly" else ""
        return (f"- [{status}] {self.content} "
                f"<!-- category:{self.category} | type:{self.task_type}"
                f"{due_str} | created:{self.created_date}{reminder_str}{weekday_str} -->")

    @staticmethod
    def from_md_line(line):
        """从 Markdown 行解析"""
        line = line.strip()
        if not line.startswith("- ["):
            return None
        try:
            completed = line[3] == "x"
            if "<!--" in line and "-->" in line:
                content = line[6:line.index("<!--")].strip()
                meta = line[line.index("<!--") + 4:line.index("-->")].strip()
                meta_dict = {}
                for part in meta.split("|"):
                    part = part.strip()
                    if ":" in part:
                        key, val = part.split(":", 1)
                        meta_dict[key.strip()] = val.strip()
                due_str = meta_dict.get("截止", "")
                due_date = ""
                due_time = "18:00"
                if due_str:
                    parts = due_str.strip().split()
                    due_date = parts[0] if len(parts) > 0 else ""
                    due_time = parts[1] if len(parts) > 1 else "18:00"
                weekday_str = meta_dict.get("星期", "0")
                return Task(
                    content=content,
                    category=meta_dict.get("category", "工作"),
                    task_type=meta_dict.get("type", "deadline"),
                    due_date=due_date,
                    due_time=due_time,
                    completed=completed,
                    created_date=meta_dict.get("created", date.today().isoformat()),
                    weekday=int(weekday_str) if weekday_str else 0,
                    reminder_minutes=int(meta_dict.get("提醒", "0")),
                )
            else:
                content = line[6:].strip()
                return Task(content=content, completed=completed)
        except Exception:
            return None

    def is_overdue(self):
        """检查是否已过期"""
        if self.task_type == "deadline" and self.due_date:
            try:
                due_dt = datetime.strptime(f"{self.due_date} {self.due_time}", "%Y-%m-%d %H:%M")
                return datetime.now() > due_dt
            except ValueError:
                return False
        return False

    def is_today(self):
        """检查是否为今日任务"""
        if self.due_date:
            try:
                return date.fromisoformat(self.due_date) == date.today()
            except ValueError:
                return False
        if self.task_type == "daily" or self.task_type == "weekday":
            return True
        if self.task_type == "weekly":
            return date.today().weekday() == self.weekday
        return False

    def is_repeating(self):
        """是否为循环任务"""
        return self.task_type in REPEAT_TYPES

    def type_display(self):
        """任务类型显示文字"""
        return REPEAT_TYPES.get(self.task_type, "截止日期")

    def get_due_datetime(self):
        """获取截止时间的datetime对象"""
        if self.task_type == "deadline" and self.due_date:
            try:
                return datetime.strptime(f"{self.due_date} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "daily":
            today = date.today()
            try:
                return datetime.strptime(f"{today.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "weekly":
            today = date.today()
            days_ahead = self.weekday - today.weekday()
            if days_ahead < 0:
                days_ahead += 7
            target_date = today + timedelta(days=days_ahead)
            try:
                return datetime.strptime(f"{target_date.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
            except ValueError:
                return None
        elif self.task_type == "weekday":
            today = date.today()
            if today.weekday() < 5:
                try:
                    return datetime.strptime(f"{today.isoformat()} {self.due_time}", "%Y-%m-%d %H:%M")
                except ValueError:
                    return None
        return None

    def get_reminder_time(self):
        """获取提醒时间（datetime对象），返回None表示无需提醒"""
        if self.reminder_minutes <= 0 or self.completed:
            return None
        due_dt = self.get_due_datetime()
        if due_dt:
            reminder_dt = due_dt - timedelta(minutes=self.reminder_minutes)
            if reminder_dt > datetime.now():
                return reminder_dt
        return None


# ==================== Markdown 文件读写 ====================
class MarkdownStorage:
    """Markdown 文件存储管理"""

    def __init__(self, data_dir=None):
        self.base_dir = data_dir or get_app_dir()
        self.file_path = os.path.join(self.base_dir, DATA_FILE)
        self.categories = list(DEFAULT_CATEGORIES)
        self.tasks = []

    def set_data_dir(self, data_dir):
        """设置数据目录并更新文件路径"""
        self.base_dir = data_dir
        self.file_path = os.path.join(self.base_dir, DATA_FILE)

    def load(self):
        """从 Markdown 文件加载数据"""
        self.tasks = []
        self.categories = list(DEFAULT_CATEGORIES)
        if not os.path.exists(self.file_path):
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            return

        current_section = ""
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("## 分类列表"):
                current_section = "categories"
                continue
            elif stripped.startswith("## 任务列表"):
                current_section = "tasks"
                continue
            elif stripped.startswith("## "):
                current_section = ""
                continue

            if current_section == "categories" and stripped.startswith("- "):
                cat = stripped[2:].strip()
                if cat and cat not in self.categories:
                    self.categories.append(cat)
            elif current_section == "tasks" and stripped.startswith("- ["):
                task = Task.from_md_line(stripped)
                if task:
                    self.tasks.append(task)

        self._reset_repeating_tasks()

    def _reset_repeating_tasks(self):
        """重置循环型任务"""
        today = date.today()
        today_str = today.isoformat()
        for task in self.tasks:
            if not task.is_repeating():
                continue
            if task.created_date == today_str:
                continue
            # 根据循环类型判断是否需要重置
            should_reset = False
            if task.task_type == "daily":
                should_reset = True
            elif task.task_type == "weekday":
                should_reset = today.weekday() < 5  # 周一~周五
            elif task.task_type == "weekly":
                try:
                    created = date.fromisoformat(task.created_date)
                    should_reset = (today - created).days >= 7
                except ValueError:
                    should_reset = True
            elif task.task_type == "monthly":
                try:
                    created = date.fromisoformat(task.created_date)
                    should_reset = (today.month != created.month or today.year != created.year)
                except ValueError:
                    should_reset = True

            if should_reset:
                task.completed = False
                task.created_date = today_str

    def save(self):
        """保存到 Markdown 文件"""
        lines = []
        lines.append(f"# {APP_NAME} 数据文件\n")
        lines.append(f"> 最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append("")
        lines.append("## 分类列表\n")
        for cat in self.categories:
            lines.append(f"- {cat}")
        lines.append("")
        lines.append("## 任务列表\n")
        for task in self.tasks:
            lines.append(task.to_md_line())
        lines.append("")

        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except Exception as e:
            print(f"保存失败: {e}")

    def add_task(self, task):
        self.tasks.append(task)

    def remove_task(self, index):
        if 0 <= index < len(self.tasks):
            self.tasks.pop(index)

    def get_filtered_tasks(self, category=None, status=None):
        result = []
        for i, task in enumerate(self.tasks):
            if category and category != "全部" and task.category != category:
                continue
            if status == "待完成" and task.completed:
                continue
            if status == "已完成" and not task.completed:
                continue
            result.append((i, task))
        return result

    def get_stats(self):
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t.completed)
        pending = total - completed
        return total, completed, pending


# ==================== 设置管理 ====================
class Settings:
    def __init__(self, app_dir=None):
        self.app_dir = app_dir or get_app_dir()
        self.file_path = os.path.join(self.app_dir, SETTINGS_FILE)
        self.auto_start = False
        self.window_stay_on_top = False
        self.close_to_tray = True
        self.pomodoro_focus = POMODORO_FOCUS_DEFAULT
        self.pomodoro_break = POMODORO_BREAK_DEFAULT
        self.window_x = 100
        self.window_y = 100
        self.window_w = 700
        self.window_h = 500
        self.data_dir = ""
        self.load()

    def load(self):
        if not os.path.exists(self.file_path):
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.auto_start = data.get("auto_start", False)
            self.window_stay_on_top = data.get("window_stay_on_top", False)
            self.close_to_tray = data.get("close_to_tray", True)
            self.pomodoro_focus = data.get("pomodoro_focus", POMODORO_FOCUS_DEFAULT)
            self.pomodoro_break = data.get("pomodoro_break", POMODORO_BREAK_DEFAULT)
            self.window_x = data.get("window_x", 100)
            self.window_y = data.get("window_y", 100)
            self.window_w = data.get("window_w", 700)
            self.window_h = data.get("window_h", 500)
            self.data_dir = data.get("data_dir", "")
            if self.window_x < 0 or self.window_y < 0:
                self.window_x = 100
                self.window_y = 100
        except Exception:
            pass

    def save(self):
        data = {
            "auto_start": self.auto_start,
            "window_stay_on_top": self.window_stay_on_top,
            "close_to_tray": self.close_to_tray,
            "pomodoro_focus": self.pomodoro_focus,
            "pomodoro_break": self.pomodoro_break,
            "window_x": self.window_x,
            "window_y": self.window_y,
            "window_w": self.window_w,
            "window_h": self.window_h,
            "data_dir": self.data_dir,
        }
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_data_dir(self):
        """获取实际的数据存储目录"""
        if self.data_dir and os.path.isdir(self.data_dir):
            return self.data_dir
        return self.app_dir


# ==================== 设置对话框 ====================
class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("设置")
        self.setFixedSize(400, 340)
        self.setStyleSheet("""
            QDialog { background-color: #1e1e2e; color: #cdd6f4; }
            QLabel { color: #cdd6f4; font-size: 13px; }
            QComboBox {
                background-color: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px; padding: 4px 8px; font-size: 12px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #313244; color: #cdd6f4; selection-background-color: #45475a; }
        """)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        layout.addWidget(QLabel("<b>基础设置</b>"))

        auto_layout = QHBoxLayout()
        auto_layout.addWidget(QLabel("开机自启:"))
        auto_layout.addStretch()
        self.auto_check = QCheckBox()
        self.auto_check.setChecked(self.settings.auto_start)
        auto_layout.addWidget(self.auto_check)
        layout.addLayout(auto_layout)

        pin_layout = QHBoxLayout()
        pin_layout.addWidget(QLabel("默认置顶:"))
        pin_layout.addStretch()
        self.pin_check = QCheckBox()
        self.pin_check.setChecked(self.settings.window_stay_on_top)
        pin_layout.addWidget(self.pin_check)
        layout.addLayout(pin_layout)

        close_layout = QHBoxLayout()
        close_layout.addWidget(QLabel("关闭按钮:"))
        close_layout.addStretch()
        self.close_combo = QComboBox()
        self.close_combo.addItems(["最小化到托盘", "直接退出"])
        self.close_combo.setCurrentIndex(0 if self.settings.close_to_tray else 1)
        self.close_combo.setFixedWidth(120)
        close_layout.addWidget(self.close_combo)
        layout.addLayout(close_layout)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        layout.addWidget(sep)

        layout.addWidget(QLabel("<b>数据存储</b>"))

        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("存储位置:"))
        dir_layout.addStretch()
        self.data_dir_label = QLabel(self.settings.data_dir if self.settings.data_dir else "默认（程序目录）")
        self.data_dir_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        self.data_dir_label.setMinimumWidth(180)
        dir_layout.addWidget(self.data_dir_label)
        layout.addLayout(dir_layout)

        change_btn = QPushButton("更改存储目录")
        change_btn.setFixedHeight(28)
        change_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 6px;
                padding: 0px 16px;
                font-size: 12px;
                min-width: 100px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        change_btn.clicked.connect(self._change_data_dir)
        layout.addWidget(change_btn)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("保存")
        ok_btn.setFixedHeight(32)
        ok_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                padding: 0px 24px;
                font-size: 13px;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover { background-color: #74c7ec; }
        """)
        ok_btn.clicked.connect(self._save)
        btn_layout.addWidget(ok_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 6px;
                padding: 0px 24px;
                font-size: 13px;
                min-width: 80px;
            }
            QPushButton:hover { background-color: #585b70; }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def _change_data_dir(self):
        from PyQt6.QtWidgets import QFileDialog
        dir_path = QFileDialog.getExistingDirectory(self, "选择数据存储目录", self.settings.get_data_dir())
        if dir_path:
            self.settings.data_dir = dir_path
            self.data_dir_label.setText(dir_path)
            self.data_dir_label.setStyleSheet("color: #89b4fa; font-size: 12px;")

    def _save(self):
        self.settings.auto_start = self.auto_check.isChecked()
        self.settings.window_stay_on_top = self.pin_check.isChecked()
        self.settings.close_to_tray = (self.close_combo.currentIndex() == 0)
        self.settings.save()
        self.accept()


# ==================== 任务对话框（复用） ====================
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

BTN_CANCEL_STYLE = "QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}"
BTN_OK_STYLE = "QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}"

WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

class TaskDialog(QDialog):
    """统一的添加/编辑任务对话框"""
    def __init__(self, categories, task=None, parent=None):
        super().__init__(parent)
        self.task = task
        self.is_edit = task is not None
        self.setWindowTitle("编辑任务" if self.is_edit else "添加任务")
        self.setFixedSize(320, 360)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(12, 8, 12, 8)

        self.content_edit = QLineEdit()
        self.content_edit.setPlaceholderText("请输入任务内容")
        if self.is_edit:
            self.content_edit.setText(task.content)
        self.content_edit.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:6px;padding:4px 8px;font-size:13px;}QLineEdit:focus{border-color:#89b4fa;}")
        layout.addWidget(self.content_edit)

        cat_layout = QHBoxLayout()
        cat_layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(categories)
        if self.is_edit and task.category in categories:
            self.category_combo.setCurrentText(task.category)
        cat_layout.addWidget(self.category_combo, 1)
        layout.addLayout(cat_layout)

        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("类型:"))
        self.type_group = QButtonGroup(self)
        self.repeat_radio = QRadioButton("循环任务")
        self.deadline_radio = QRadioButton("截止日期")
        self.deadline_radio.setChecked(True)
        if self.is_edit and task.task_type in REPEAT_TYPES:
            self.repeat_radio.setChecked(True)
            self.deadline_radio.setChecked(False)
        self.type_group.addButton(self.repeat_radio)
        self.type_group.addButton(self.deadline_radio)
        type_layout.addWidget(self.repeat_radio)
        type_layout.addWidget(self.deadline_radio)
        layout.addLayout(type_layout)

        self.repeat_layout = QHBoxLayout()
        self.repeat_layout.addWidget(QLabel("方式:"))
        self.repeat_combo = QComboBox()
        for key, label in REPEAT_TYPES.items():
            self.repeat_combo.addItem(label, key)
        if self.is_edit and task.task_type in REPEAT_TYPES:
            self.repeat_combo.setCurrentIndex(self.repeat_combo.findData(task.task_type))
        self.repeat_layout.addWidget(self.repeat_combo, 1)
        layout.addLayout(self.repeat_layout)

        self.weekday_layout = QHBoxLayout()
        self.weekday_layout.addWidget(QLabel("星期:"))
        self.weekday_combo = QComboBox()
        for i, name in enumerate(WEEKDAY_NAMES):
            self.weekday_combo.addItem(name, i)
        if self.is_edit and task.task_type == "weekly":
            self.weekday_combo.setCurrentIndex(self.weekday_combo.findData(task.weekday))
        self.weekday_layout.addWidget(self.weekday_combo, 1)
        layout.addLayout(self.weekday_layout)

        self.date_layout = QHBoxLayout()
        self.date_label = QLabel("截止日期:")
        self.date_layout.addWidget(self.date_label)
        self.date_edit = QDateEdit()
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        if self.is_edit and task.due_date:
            try:
                self.date_edit.setDate(QDate.fromString(task.due_date, "yyyy-MM-dd"))
            except:
                pass
        self.date_layout.addWidget(self.date_edit, 1)

        self.time_label = QLabel("时间:")
        self.time_edit = QTimeEdit(QTime(18, 0))
        self.time_edit.setDisplayFormat("HH:mm")
        if self.is_edit and task.due_time:
            try:
                parts = task.due_time.split(":")
                self.time_edit.setTime(QTime(int(parts[0]), int(parts[1])))
            except:
                pass
        self.date_layout.addWidget(self.time_label)
        self.date_layout.addWidget(self.time_edit)
        layout.addLayout(self.date_layout)

        reminder_layout = QHBoxLayout()
        reminder_layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for minutes, label in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(label, minutes)
        if self.is_edit:
            self.reminder_combo.setCurrentIndex(self.reminder_combo.findData(task.reminder_minutes))
        reminder_layout.addWidget(self.reminder_combo, 1)
        layout.addLayout(reminder_layout)

        self._update_type_ui()
        self.repeat_radio.toggled.connect(self._update_type_ui)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(BTN_CANCEL_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("保存" if self.is_edit else "添加")
        ok_btn.setStyleSheet(BTN_OK_STYLE)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _update_type_ui(self):
        is_repeat = self.repeat_radio.isChecked()
        self.repeat_combo.setVisible(is_repeat)
        for i in range(self.repeat_layout.count()):
            w = self.repeat_layout.itemAt(i).widget()
            if w:
                w.setVisible(is_repeat)
        show_weekday = is_repeat and self.repeat_combo.currentData() == "weekly"
        for i in range(self.weekday_layout.count()):
            w = self.weekday_layout.itemAt(i).widget()
            if w:
                w.setVisible(show_weekday)
        self.date_edit.setVisible(not is_repeat)
        self.date_label.setVisible(not is_repeat)
        self.time_label.setVisible(not is_repeat)
        self.time_edit.setVisible(not is_repeat)

    def get_task_data(self):
        content = self.content_edit.text().strip()
        if not content:
            return None
        task_type = "deadline"
        due_date = ""
        due_time = "18:00"
        weekday = 0
        if self.repeat_radio.isChecked():
            task_type = self.repeat_combo.currentData()
            due_time = self.time_edit.time().toString("HH:mm")
            if task_type == "weekly":
                weekday = self.weekday_combo.currentData()
        else:
            due_date = self.date_edit.date().toString("yyyy-MM-dd")
            due_time = self.time_edit.time().toString("HH:mm")
        reminder_minutes = self.reminder_combo.currentData()
        return Task(
            content=content,
            category=self.category_combo.currentText(),
            task_type=task_type,
            due_date=due_date,
            due_time=due_time,
            weekday=weekday,
            reminder_minutes=reminder_minutes,
        )



# ==================== 添加分类对话框 ====================
class AddCategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加分类")
        self.setFixedSize(300, 150)
        self.setStyleSheet(DIALOG_STYLE)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addWidget(QLabel("分类名称:"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("请输入分类名称...")
        layout.addWidget(self.name_edit)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(BTN_CANCEL_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet(BTN_OK_STYLE)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def get_name(self):
        return self.name_edit.text().strip()


# ==================== 番茄时钟对话框 ====================
class PomodoroDialog(QDialog):
    """番茄时钟设置/控制对话框"""
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setWindowTitle("番茄时钟")
        self.setFixedSize(360, 400)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self._setup_ui()
        self._sync_from_main()

    def _setup_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #1e1e2e; color: #cdd6f4; }
            QLabel { color: #cdd6f4; }
            QSpinBox {
                background-color: #313244; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 14px;
            }
            QPushButton { font-size: 13px; border-radius: 6px; padding: 10px 20px; font-weight: bold; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        self.status_label = QLabel("专注时间")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f38ba8;")
        layout.addWidget(self.status_label)

        self.time_label = QLabel("25:00")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #89b4fa;")
        layout.addWidget(self.time_label)

        settings_group = QGroupBox("自定义时间 (分钟)")
        settings_group.setStyleSheet("""
            QGroupBox { color: #a6adc8; border: 1px solid #45475a; border-radius: 8px;
                        margin-top: 10px; padding-top: 15px; font-size: 12px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
        """)
        settings_layout = QHBoxLayout(settings_group)
        settings_layout.addWidget(QLabel("专注:"))
        self.focus_spin = QSpinBox()
        self.focus_spin.setRange(1, 120)
        settings_layout.addWidget(self.focus_spin)
        settings_layout.addWidget(QLabel("休息:"))
        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        settings_layout.addWidget(self.break_spin)
        layout.addWidget(settings_group)

        btn_layout = QHBoxLayout()
        self.start_btn = QPushButton("开始")
        self.start_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;}QPushButton:hover{background:#94e2d5;}")
        self.start_btn.clicked.connect(self._toggle_timer)
        btn_layout.addWidget(self.start_btn)
        self.reset_btn = QPushButton("重置")
        self.reset_btn.setStyleSheet("QPushButton{background:#f38ba8;color:#1e1e2e;}QPushButton:hover{background:#eba0ac;}")
        self.reset_btn.clicked.connect(self._reset)
        btn_layout.addWidget(self.reset_btn)
        layout.addLayout(btn_layout)

    def _sync_from_main(self):
        """从主窗口同步番茄钟状态"""
        mw = self.main_window
        self.focus_spin.setValue(mw.pomo_focus_min)
        self.break_spin.setValue(mw.pomo_break_min)
        self._update_display()

    def _update_display(self):
        mw = self.main_window
        self.time_label.setText(self._format_time(mw.pomo_remaining))
        if mw.pomo_is_focus:
            self.status_label.setText("专注时间")
            self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f38ba8;")
            self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #89b4fa;")
        else:
            self.status_label.setText("休息时间")
            self.status_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #a6e3a1;")
            self.time_label.setStyleSheet("font-size: 52px; font-weight: bold; color: #a6e3a1;")
        if mw.pomo_running:
            self.start_btn.setText("暂停")
            self.focus_spin.setEnabled(False)
            self.break_spin.setEnabled(False)
        else:
            self.start_btn.setText("继续" if mw.pomo_remaining < mw.pomo_focus_min * 60 else "开始")
            self.focus_spin.setEnabled(True)
            self.break_spin.setEnabled(True)

    def _format_time(self, seconds):
        m, s = divmod(max(0, seconds), 60)
        return f"{m:02d}:{s:02d}"

    def _toggle_timer(self):
        mw = self.main_window
        if mw.pomo_running:
            mw.pomo_pause()
        else:
            # 如果是全新开始，应用自定义设置
            if mw.pomo_remaining == mw.pomo_focus_min * 60 and mw.pomo_is_focus:
                mw.pomo_focus_min = self.focus_spin.value()
                mw.pomo_break_min = self.break_spin.value()
                mw.pomo_remaining = mw.pomo_focus_min * 60
            mw.pomo_start()
            self.close()

    def _reset(self):
        mw = self.main_window
        mw.pomo_focus_min = self.focus_spin.value()
        mw.pomo_break_min = self.break_spin.value()
        mw.pomo_reset()
        self._update_display()

    def showEvent(self, event):
        """每次显示时同步状态"""
        self._sync_from_main()
        # 连接主窗口的更新信号
        self.main_window.pomo_tick_signal.connect(self._on_tick)
        super().showEvent(event)

    def hideEvent(self, event):
        try:
            self.main_window.pomo_tick_signal.disconnect(self._on_tick)
        except (TypeError, RuntimeError):
            pass
        # 保存自定义时间
        self.main_window.settings.pomodoro_focus = self.focus_spin.value()
        self.main_window.settings.pomodoro_break = self.break_spin.value()
        super().hideEvent(event)

    def _on_tick(self):
        self._update_display()

    def closeEvent(self, event):
        # 不停止计时器，只关闭对话框
        try:
            self.main_window.pomo_tick_signal.disconnect(self._on_tick)
        except (TypeError, RuntimeError):
            pass
        self.main_window.settings.pomodoro_focus = self.focus_spin.value()
        self.main_window.settings.pomodoro_break = self.break_spin.value()
        event.accept()


# ==================== 任务项组件 ====================
class TaskItemWidget(QWidget):
    toggled = pyqtSignal(int)
    deleted = pyqtSignal(int)
    edited = pyqtSignal(int)

    def __init__(self, index, task, parent=None):
        super().__init__(parent)
        self.index = index
        self.task = task
        self._setup_ui()

    def mouseDoubleClickEvent(self, event):
        self.edited.emit(self.index)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        # 完成按钮
        self.check_btn = QPushButton()
        self.check_btn.setFixedSize(24, 24)
        self.check_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        if self.task.completed:
            self.check_btn.setStyleSheet("QPushButton{background-color:#a6e3a1;border:2px solid #a6e3a1;border-radius:12px;}")
        else:
            self.check_btn.setStyleSheet("QPushButton{background:transparent;border:2px solid #585b70;border-radius:12px;}QPushButton:hover{border-color:#89b4fa;}")
        self.check_btn.clicked.connect(lambda: self.toggled.emit(self.index))
        layout.addWidget(self.check_btn)

        # 内容区域
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        self.content_label = QLabel(self.task.content)
        self.content_label.setWordWrap(True)
        if self.task.completed:
            self.content_label.setStyleSheet("font-size:14px;color:#6c7086;text-decoration:line-through;")
        elif self.task.is_today():
            self.content_label.setStyleSheet("font-size:14px;color:#f9e2af;font-weight:bold;")
        elif self.task.is_overdue():
            self.content_label.setStyleSheet("font-size:14px;color:#f38ba8;")
        else:
            self.content_label.setStyleSheet("font-size:14px;color:#cdd6f4;")
        info_layout.addWidget(self.content_label)

        meta_parts = [f"[{self.task.category}]", self.task.type_display()]
        if self.task.due_date:
            meta_parts.append(self.task.due_date)
        if self.task.is_overdue() and not self.task.completed:
            meta_parts.append("已过期!")
        meta_label = QLabel("  ".join(meta_parts))
        if self.task.is_overdue() and not self.task.completed:
            meta_label.setStyleSheet("font-size:11px;color:#f38ba8;")
        else:
            meta_label.setStyleSheet("font-size:11px;color:#6c7086;")
        info_layout.addWidget(meta_label)
        layout.addLayout(info_layout, 1)

        del_btn = QPushButton("x")
        del_btn.setFixedSize(24, 24)
        del_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        del_btn.setStyleSheet("QPushButton{background:transparent;color:#6c7086;border:none;font-size:14px;font-weight:bold;}QPushButton:hover{color:#f38ba8;}")
        del_btn.clicked.connect(lambda: self.deleted.emit(self.index))
        layout.addWidget(del_btn)


# ==================== 主窗口 ====================
class MainWindow(QMainWindow):
    EDGE_MARGIN = 5
    pomo_tick_signal = pyqtSignal()  # 番茄钟每秒更新信号

    def __init__(self):
        super().__init__()
        self.settings = Settings()
        self.storage = MarkdownStorage(self.settings.get_data_dir())
        self.is_pinned = self.settings.window_stay_on_top
        self.is_compact = False  # 简化模式
        self.sidebar_collapsed = False  # 侧边栏折叠状态
        self._drag_pos = None
        self._hidden_edge = None
        self._is_edge_hidden = False
        self._resize_edge = None  # 缩放方向
        self._resize_start_geo = None

        # 番茄钟状态（由主窗口管理，对话框只是控制面板）
        self.pomo_focus_min = self.settings.pomodoro_focus
        self.pomo_break_min = self.settings.pomodoro_break
        self.pomo_remaining = self.pomo_focus_min * 60
        self.pomo_is_focus = True
        self.pomo_running = False
        self.pomo_timer = QTimer(self)
        self.pomo_timer.setInterval(1000)
        self.pomo_timer.timeout.connect(self._pomo_tick)

        # 提醒定时器
        self.reminder_timer = QTimer(self)
        self.reminder_timer.setInterval(60000)  # 每分钟检查一次
        self.reminder_timer.timeout.connect(self._check_reminders)

        self.storage.load()
        self._setup_window()
        self._setup_ui()
        self._setup_tray()
        self._setup_edge_timer()

        # 启动提醒定时器
        self.reminder_timer.start()

        self.setGeometry(
            self.settings.window_x, self.settings.window_y,
            self.settings.window_w, self.settings.window_h
        )

        # 如果默认置顶，则应用置顶
        if self.is_pinned:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            self._update_pin_style()

        self._refresh_task_list()

    def _setup_window(self):
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(400, 300)
        self.setWindowIcon(QIcon(get_icon_path()))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)

    # ==================== 主界面 UI ====================
    def _setup_ui(self):
        central = QWidget()
        central.setMouseTracking(True)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 完整模式容器
        self.full_container = QFrame()
        self.full_container.setObjectName("container")
        self.full_container.setMouseTracking(True)
        self.full_container.setStyleSheet("""
            QFrame#container {
                background-color: rgba(30, 30, 46, 240);
                border-radius: 12px;
                border: 1px solid #45475a;
            }
        """)
        container_layout = QVBoxLayout(self.full_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        self._setup_titlebar(container_layout)

        content_widget = QWidget()
        content_widget.setMouseTracking(True)
        content_layout = QHBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self._setup_sidebar(content_layout)
        self._setup_main_area(content_layout)
        container_layout.addWidget(content_widget, 1)

        self._setup_bottom_bar(container_layout)
        main_layout.addWidget(self.full_container)

        # 简化模式容器（初始隐藏）
        self._setup_compact_container(main_layout)

    def _setup_titlebar(self, parent_layout):
        titlebar = QWidget()
        titlebar.setFixedHeight(42)
        titlebar.setStyleSheet("background: transparent;")
        titlebar.setMouseTracking(True)
        tb_layout = QHBoxLayout(titlebar)
        tb_layout.setContentsMargins(12, 6, 12, 6)
        tb_layout.setSpacing(8)

        # 侧边栏折叠按钮
        self.sidebar_toggle_btn = QPushButton()
        self.sidebar_toggle_btn.setFixedSize(28, 28)
        self.sidebar_toggle_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.sidebar_toggle_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        self.sidebar_toggle_btn.clicked.connect(self._toggle_sidebar)
        self._update_sidebar_icon()
        tb_layout.addWidget(self.sidebar_toggle_btn)

        self.stats_label = QLabel("待: 0 | 完: 0 | 共: 0")
        self.stats_label.setStyleSheet("color: #6c7086; font-size: 11px;")
        tb_layout.addWidget(self.stats_label)

        # 番茄钟状态栏标签（点击暂停/恢复）
        self.pomo_status_btn = QPushButton("")
        self.pomo_status_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pomo_status_btn.setVisible(False)
        self.pomo_status_btn.setStyleSheet("""
            QPushButton {
                background-color: #f38ba8; color: #1e1e2e; border: none;
                border-radius: 4px; padding: 3px 8px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover { background-color: #f9e2af; }
        """)
        self.pomo_status_btn.setToolTip("点击暂停/继续")
        self.pomo_status_btn.clicked.connect(self._pomo_toggle_from_bar)
        tb_layout.addWidget(self.pomo_status_btn)

        tb_layout.addStretch()

        # 番茄钟按钮
        self.pomodoro_btn = QPushButton()
        self.pomodoro_btn.setFixedSize(28, 28)
        self.pomodoro_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pomodoro_btn.setStyleSheet("QPushButton{background:#f38ba8;border:none;border-radius:14px;}QPushButton:hover{background:#eba0ac;}")
        self.pomodoro_btn.clicked.connect(self._show_pomodoro)
        self._update_pomodoro_icon()
        tb_layout.addWidget(self.pomodoro_btn)

        # 简化按钮
        self.compact_btn = QPushButton()
        self.compact_btn.setFixedSize(28, 28)
        self.compact_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.compact_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        self.compact_btn.clicked.connect(self._toggle_compact)
        self._update_compact_icon()
        tb_layout.addWidget(self.compact_btn)

        # 设置按钮
        settings_btn = QPushButton()
        settings_btn.setFixedSize(28, 28)
        settings_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        settings_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#585b70;}")
        settings_icon = get_resource_icon("setting.png")
        if settings_icon:
            settings_btn.setIcon(settings_icon)
            settings_btn.setIconSize(QSize(18, 18))
        else:
            settings_btn.setText("设置")
        settings_btn.clicked.connect(self._show_settings)
        tb_layout.addWidget(settings_btn)

        min_btn = QPushButton()
        min_btn.setFixedSize(28, 28)
        min_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        min_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#f9e2af;}")
        min_icon = get_resource_icon("minimize.png")
        if min_icon:
            min_btn.setIcon(min_icon)
            min_btn.setIconSize(QSize(16, 16))
        else:
            min_btn.setText("-")
        min_btn.clicked.connect(self._minimize_to_tray)
        tb_layout.addWidget(min_btn)

        close_btn = QPushButton()
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        close_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:14px;}QPushButton:hover{background:#f38ba8;}")
        close_icon = get_resource_icon("close.png")
        if close_icon:
            close_btn.setIcon(close_icon)
            close_btn.setIconSize(QSize(16, 16))
        else:
            close_btn.setText("x")
        close_btn.clicked.connect(self.close)
        tb_layout.addWidget(close_btn)

        parent_layout.addWidget(titlebar)
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sep)

    def _setup_sidebar(self, parent_layout):
        sidebar = QWidget()
        sidebar.setFixedWidth(140)
        sidebar.setStyleSheet("background: transparent;")
        sidebar.setMouseTracking(True)
        self.sidebar_widget = sidebar
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(8, 8, 0, 8)
        sb_layout.setSpacing(4)

        cat_title = QLabel("分类")
        cat_title.setStyleSheet("color: #a6adc8; font-size: 11px; font-weight: bold; padding: 4px;")
        sb_layout.addWidget(cat_title)

        self.category_list = QListWidget()
        self.category_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { color: #cdd6f4; padding: 6px 10px; border-radius: 6px; font-size: 13px; }
            QListWidget::item:selected { background-color: #313244; color: #89b4fa; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 150); }
        """)
        self.category_list.currentItemChanged.connect(self._on_category_changed)
        self.category_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.category_list.customContextMenuRequested.connect(self._show_category_context_menu)
        sb_layout.addWidget(self.category_list, 1)

        add_cat_btn = QPushButton("+ 添加分类")
        add_cat_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        add_cat_btn.setStyleSheet("QPushButton{background:transparent;color:#6c7086;border:1px dashed #45475a;border-radius:6px;padding:6px;font-size:12px;}QPushButton:hover{color:#89b4fa;border-color:#89b4fa;}")
        add_cat_btn.clicked.connect(self._add_category)
        sb_layout.addWidget(add_cat_btn)

        sep_label = QLabel("筛选")
        sep_label.setStyleSheet("color: #a6adc8; font-size: 11px; font-weight: bold; padding: 4px; margin-top: 8px;")
        sb_layout.addWidget(sep_label)

        self.status_combo = QComboBox()
        self.status_combo.addItems(["全部", "待完成", "已完成"])
        self.status_combo.setStyleSheet("""
            QComboBox { background-color: #313244; color: #cdd6f4; border: 1px solid #45475a; border-radius: 6px; padding: 6px; font-size: 12px; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #313244; color: #cdd6f4; selection-background-color: #45475a; }
        """)
        self.status_combo.currentTextChanged.connect(self._on_filter_changed)
        sb_layout.addWidget(self.status_combo)

        vsep = QFrame()
        vsep.setFixedWidth(1)
        vsep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sidebar)
        parent_layout.addWidget(vsep)
        self._refresh_categories()

    def _update_sidebar_icon(self):
        """更新侧边栏折叠图标"""
        icon = get_resource_icon("hide-sidebar-horiz.png" if not self.sidebar_collapsed else "show-sidebar-horiz.png")
        if icon:
            self.sidebar_toggle_btn.setIcon(icon)
            self.sidebar_toggle_btn.setIconSize(QSize(20, 20))
        else:
            self.sidebar_toggle_btn.setText("<" if not self.sidebar_collapsed else ">")

    def _update_compact_icon(self):
        """更新简化/展开图标"""
        icon = get_resource_icon("Simplification-Expand.png")
        if icon:
            self.compact_btn.setIcon(icon)
            self.compact_btn.setIconSize(QSize(20, 20))
        else:
            self.compact_btn.setText("简化" if not self.is_compact else "展开")

    def _update_pomodoro_icon(self):
        """更新番茄钟图标"""
        icon = get_resource_icon("tomato.png")
        if icon:
            self.pomodoro_btn.setIcon(icon)
            self.pomodoro_btn.setIconSize(QSize(20, 20))
        else:
            self.pomodoro_btn.setText("番茄钟")

    def _toggle_sidebar(self):
        """切换侧边栏折叠状态"""
        self.sidebar_collapsed = not self.sidebar_collapsed
        if self.sidebar_collapsed:
            self.sidebar_widget.setFixedWidth(0)
            self.sidebar_widget.hide()
        else:
            self.sidebar_widget.setFixedWidth(140)
            self.sidebar_widget.show()
        self._update_sidebar_icon()

    def _setup_main_area(self, parent_layout):
        main_area = QWidget()
        main_area.setStyleSheet("background: transparent;")
        main_area.setMouseTracking(True)
        ma_layout = QVBoxLayout(main_area)
        ma_layout.setContentsMargins(0, 0, 0, 0)
        ma_layout.setSpacing(0)
        self.task_list = QListWidget()
        self.task_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border-bottom: 1px solid rgba(69, 71, 90, 80); padding: 2px; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 100); }
        """)
        self.task_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        ma_layout.addWidget(self.task_list)
        parent_layout.addWidget(main_area, 1)

    def _setup_bottom_bar(self, parent_layout):
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        parent_layout.addWidget(sep)

        bottom = QWidget()
        bottom.setFixedHeight(50)
        bottom.setStyleSheet("background: transparent;")
        bt_layout = QHBoxLayout(bottom)
        bt_layout.setContentsMargins(12, 8, 12, 8)
        bt_layout.setSpacing(8)

        self.quick_input = QLineEdit()
        self.quick_input.setPlaceholderText("快速添加任务 (回车确认)...")
        self.quick_input.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:8px;padding:8px 12px;font-size:13px;}QLineEdit:focus{border-color:#89b4fa;}")
        self.quick_input.returnPressed.connect(self._quick_add_task)
        bt_layout.addWidget(self.quick_input, 1)

        quick_add_btn = QPushButton("+")
        quick_add_btn.setFixedSize(36, 36)
        quick_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        quick_add_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;border:none;border-radius:18px;font-size:20px;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        quick_add_btn.clicked.connect(self._quick_add_task)
        bt_layout.addWidget(quick_add_btn)

        detail_add_btn = QPushButton("详细添加")
        detail_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        detail_add_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:8px;padding:8px 12px;font-size:12px;}QPushButton:hover{background:#585b70;}")
        detail_add_btn.clicked.connect(self._show_add_dialog)
        bt_layout.addWidget(detail_add_btn)
        parent_layout.addWidget(bottom)

    # ==================== 简化模式 UI ====================
    def _setup_compact_container(self, parent_layout):
        """简化模式：纵向卡片状，显示未完成任务列表"""
        self.compact_container = QFrame()
        self.compact_container.setObjectName("compact_container")
        self.compact_container.setStyleSheet("""
            QFrame#compact_container {
                background-color: rgba(30, 30, 46, 245);
                border-radius: 12px;
                border: 1px solid #45475a;
            }
        """)
        self.compact_container.setMouseTracking(True)
        cl = QVBoxLayout(self.compact_container)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        # 顶部标题栏
        title_bar = QWidget()
        title_bar.setStyleSheet("background: transparent;")
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(8)

        self.compact_title = QLabel("")
        self.compact_title.setStyleSheet("color: #f38ba8; font-size: 11px; font-weight: bold;")
        self.compact_title.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.compact_title.setToolTip("点击暂停/继续")
        self.compact_title.mousePressEvent = lambda e: self._pomo_toggle_from_bar()
        tb_layout.addWidget(self.compact_title)

        self.compact_stats = QLabel("待: 0")
        self.compact_stats.setStyleSheet("color: #a6adc8; font-size: 11px;")
        tb_layout.addWidget(self.compact_stats)

        tb_layout.addStretch()

        expand_btn = QPushButton()
        expand_btn.setFixedSize(22, 22)
        expand_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        expand_btn.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:11px;}QPushButton:hover{background:#585b70;}")
        expand_icon = get_resource_icon("Simplification-Expand.png")
        if expand_icon:
            expand_btn.setIcon(expand_icon)
            expand_btn.setIconSize(QSize(14, 14))
        else:
            expand_btn.setText("展开")
        expand_btn.clicked.connect(self._toggle_compact)
        tb_layout.addWidget(expand_btn)

        compact_close = QPushButton()
        compact_close.setFixedSize(22, 22)
        compact_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        compact_close.setStyleSheet("QPushButton{background:#45475a;border:none;border-radius:11px;}QPushButton:hover{background:#f38ba8;}")
        close_icon = get_resource_icon("close.png")
        if close_icon:
            compact_close.setIcon(close_icon)
            compact_close.setIconSize(QSize(12, 12))
        else:
            compact_close.setText("x")
        compact_close.clicked.connect(self.close)
        tb_layout.addWidget(compact_close)

        cl.addWidget(title_bar)

        # 分隔线
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #45475a;")
        cl.addWidget(sep)

        # 任务列表区域
        self.compact_task_list = QListWidget()
        self.compact_task_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { background: transparent; border-bottom: 1px solid rgba(69, 71, 90, 80); padding: 2px; }
            QListWidget::item:hover { background-color: rgba(49, 50, 68, 100); }
        """)
        self.compact_task_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        cl.addWidget(self.compact_task_list, 1)

        # 底部快速添加区域
        bottom_widget = QWidget()
        bottom_widget.setStyleSheet("background: transparent;")
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(6)

        self.compact_input = QLineEdit()
        self.compact_input.setPlaceholderText("快速添加 (回车确认)...")
        self.compact_input.setStyleSheet("QLineEdit{background-color:#313244;color:#cdd6f4;border:1px solid #45475a;border-radius:6px;padding:6px 10px;font-size:12px;}QLineEdit:focus{border-color:#89b4fa;}")
        self.compact_input.returnPressed.connect(self._compact_quick_add)
        bottom_layout.addWidget(self.compact_input, 1)

        compact_add_btn = QPushButton()
        compact_add_btn.setFixedSize(28, 28)
        compact_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        compact_add_btn.setStyleSheet("QPushButton{background:#89b4fa;border:none;border-radius:14px;}QPushButton:hover{background:#74c7ec;}")
        add_icon = get_resource_icon("add.png")
        if add_icon:
            compact_add_btn.setIcon(add_icon)
            compact_add_btn.setIconSize(QSize(16, 16))
        else:
            compact_add_btn.setText("+")
        compact_add_btn.clicked.connect(self._compact_quick_add)
        bottom_layout.addWidget(compact_add_btn)

        cl.addWidget(bottom_widget)

        self.compact_container.setVisible(False)
        parent_layout.addWidget(self.compact_container)

    def _toggle_compact(self):
        """切换简化/完整模式"""
        if self.is_compact:
            # 从简化切换到正常
            # 先保存当前简化模式的尺寸
            compact_geo = self.geometry()
            # 隐藏简化容器，显示完整容器
            self.compact_container.hide()
            self.full_container.show()
            # 恢复窗口大小
            self.setMinimumSize(400, 300)
            self.setMaximumSize(16777215, 16777215)
            # 如果有保存的正常模式尺寸就恢复，否则用当前尺寸
            if hasattr(self, '_full_geo') and self._full_geo.width() > 280:
                self.resize(self._full_geo.width(), self._full_geo.height())
            else:
                self.resize(700, 500)
            self.is_compact = False
            self._update_compact_icon()
        else:
            # 从正常切换到简化
            # 先保存当前正常模式的尺寸
            self._full_geo = self.geometry()
            # 隐藏完整容器，显示简化容器
            self.full_container.hide()
            self.compact_container.show()
            # 设置固定大小
            self.setFixedSize(280, 420)
            self._refresh_compact_tasks()
            self._update_compact_info()
            self.is_compact = True
            self._update_compact_icon()

    def _refresh_compact_tasks(self):
        """刷新简化模式的任务列表"""
        self.compact_task_list.clear()
        # 只显示未完成的任务
        pending_tasks = [(i, t) for i, t in enumerate(self.storage.tasks) if not t.completed]
        # 最多显示5个任务
        for real_idx, task in pending_tasks[:5]:
            item = QListWidgetItem()
            widget = self._create_compact_task_item(real_idx, task)
            item.setSizeHint(QSize(0, 50))
            self.compact_task_list.addItem(item)
            self.compact_task_list.setItemWidget(item, widget)

    def _create_compact_task_item(self, index, task):
        """创建简化模式的任务项组件"""
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)

        # 任务内容和元信息行
        info_layout = QHBoxLayout()
        info_layout.setSpacing(6)

        # 完成按钮
        check_btn = QPushButton()
        check_btn.setFixedSize(18, 18)
        check_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        check_btn.setStyleSheet("QPushButton{background:transparent;border:2px solid #585b70;border-radius:9px;}QPushButton:hover{border-color:#89b4fa;}")
        check_btn.clicked.connect(lambda: self._toggle_task(index))
        info_layout.addWidget(check_btn)

        # 任务内容
        content_label = QLabel(task.content)
        content_label.setStyleSheet("font-size:12px;color:#cdd6f4;")
        info_layout.addWidget(content_label, 1)

        layout.addLayout(info_layout)

        # 元信息行
        meta_parts = [f"[{task.category}]", task.type_display()]
        if task.due_date:
            meta_parts.append(task.due_date)
        if task.is_overdue() and not task.completed:
            meta_parts.append("已过期!")

        meta_label = QLabel("  ".join(meta_parts))
        if task.is_overdue() and not task.completed:
            meta_label.setStyleSheet("font-size:10px;color:#f38ba8;padding-left:24px;")
        else:
            meta_label.setStyleSheet("font-size:10px;color:#6c7086;padding-left:24px;")
        layout.addWidget(meta_label)

        return widget

    def _compact_quick_add(self):
        """简化模式快速添加任务（默认截止日任务，截止时间当天下午6点）"""
        content = self.compact_input.text().strip()
        if not content:
            return
        # 默认截止日任务，截止时间当天下午6点
        today = date.today()
        due_date = today.isoformat()
        task = Task(
            content=content,
            category="工作",
            task_type="deadline",
            due_date=due_date,
        )
        self.storage.add_task(task)
        self.storage.save()
        self.compact_input.clear()
        self._refresh_compact_tasks()
        self._refresh_task_list()

    def _update_compact_info(self):
        _, _, pending = self.storage.get_stats()
        self.compact_stats.setText(f"待: {pending}")
        if self.pomo_running:
            m, s = divmod(max(0, self.pomo_remaining), 60)
            phase = "专注" if self.pomo_is_focus else "休息"
            self.compact_title.setText(f"🍅 {phase} {m:02d}:{s:02d}")
        else:
            self.compact_title.setText("🍅 番茄钟")

    # ==================== 提醒功能 ====================
    def _check_reminders(self):
        """检查任务提醒"""
        now = datetime.now()
        for task in self.storage.tasks:
            if task.completed or task.reminder_shown:
                continue
            reminder_time = task.get_reminder_time()
            if reminder_time and now >= reminder_time:
                self._show_reminder(task)
                task.reminder_shown = True
                self.storage.save()

    def _show_reminder(self, task):
        """显示任务提醒"""
        title = "任务提醒"
        if task.task_type == "deadline" and task.due_date:
            message = f"任务「{task.content}」即将到期！\n截止日期: {task.due_date}"
        else:
            message = f"任务「{task.content}」提醒时间到了！"
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 10000)
        # 同时闪烁窗口提醒
        if not self.isVisible():
            self._show_from_tray()

    # ==================== 系统托盘 ====================
    def _setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(create_tray_icon())
        self.tray_icon.setToolTip(APP_NAME)
        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu { background-color: #1e1e2e; color: #cdd6f4; border: 1px solid #45475a; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #313244; }
        """)
        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self._show_from_tray)
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _setup_edge_timer(self):
        self.edge_timer = QTimer(self)
        self.edge_timer.setInterval(100)
        self.edge_timer.timeout.connect(self._check_edge_hover)
        self.edge_timer.start()

    # ==================== 番茄钟核心逻辑 (主窗口管理) ====================
    def pomo_start(self):
        self.pomo_running = True
        self.pomo_timer.start()
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()

    def pomo_pause(self):
        self.pomo_running = False
        self.pomo_timer.stop()
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()

    def pomo_reset(self):
        self.pomo_timer.stop()
        self.pomo_running = False
        self.pomo_is_focus = True
        self.pomo_remaining = self.pomo_focus_min * 60
        self._update_pomo_bar()

    def _pomo_tick(self):
        self.pomo_remaining -= 1
        if self.pomo_remaining <= 0:
            self.pomo_timer.stop()
            self.pomo_running = False
            if self.pomo_is_focus:
                self._pomo_notify("专注结束", "休息一下吧!")
                self.pomo_is_focus = False
                self.pomo_remaining = self.pomo_break_min * 60
            else:
                self._pomo_notify("休息结束", "开始新一轮专注!")
                self.pomo_is_focus = True
                self.pomo_remaining = self.pomo_focus_min * 60
        self._update_pomo_bar()
        if self.is_compact:
            self._update_compact_info()
        self.pomo_tick_signal.emit()

    def _pomo_notify(self, title, message):
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 5000)

    def _update_pomo_bar(self):
        """更新标题栏番茄钟状态"""
        if self.pomo_running or self.pomo_remaining < self.pomo_focus_min * 60:
            m, s = divmod(max(0, self.pomo_remaining), 60)
            phase = "专注" if self.pomo_is_focus else "休息"
            if self.pomo_running:
                self.pomo_status_btn.setText(f"{phase} {m:02d}:{s:02d} ||")
                self.pomo_status_btn.setToolTip("点击暂停")
            else:
                self.pomo_status_btn.setText(f"{phase} {m:02d}:{s:02d} >")
                self.pomo_status_btn.setToolTip("点击继续")
            self.pomo_status_btn.setVisible(True)
        else:
            self.pomo_status_btn.setVisible(False)

    def _pomo_toggle_from_bar(self):
        """从状态栏切换番茄钟暂停/继续"""
        if self.pomo_running:
            self.pomo_pause()
        else:
            self.pomo_start()
        self.pomo_tick_signal.emit()

    def _show_pomodoro(self):
        dialog = PomodoroDialog(self, self)
        dialog.exec()

    # ==================== 分类管理 ====================
    def _refresh_categories(self):
        self.category_list.blockSignals(True)
        current_text = ""
        if self.category_list.currentItem():
            current_text = self.category_list.currentItem().text()
        self.category_list.clear()
        self.category_list.addItem("全部")
        for cat in self.storage.categories:
            self.category_list.addItem(cat)
        found = False
        for i in range(self.category_list.count()):
            if self.category_list.item(i).text() == current_text:
                self.category_list.setCurrentRow(i)
                found = True
                break
        if not found:
            self.category_list.setCurrentRow(0)
        self.category_list.blockSignals(False)

    def _add_category(self):
        dialog = AddCategoryDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = dialog.get_name()
            if name and name not in self.storage.categories:
                self.storage.categories.append(name)
                self._refresh_categories()
                self.storage.save()

    def _show_category_context_menu(self, pos):
        """显示分类右键菜单"""
        item = self.category_list.itemAt(pos)
        if not item:
            return
        cat_name = item.text()
        # 不能删除"全部"
        if cat_name == "全部":
            return
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #1e1e2e; color: #cdd6f4; border: 1px solid #45475a; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #313244; }
        """)
        delete_action = menu.addAction("删除分类")
        delete_action.triggered.connect(lambda: self._delete_category(cat_name))
        menu.exec(self.category_list.mapToGlobal(pos))

    def _delete_category(self, name):
        """删除分类"""
        if name not in self.storage.categories:
            return
        # 确保删除后至少保留一个分类
        if len(self.storage.categories) <= 1:
            QMessageBox.warning(self, "警告", "至少需要保留一个分类！")
            return
        # 检查是否有任务使用该分类
        tasks_in_cat = [t for t in self.storage.tasks if t.category == name]
        if tasks_in_cat:
            reply = QMessageBox.question(
                self, "确认删除",
                f"分类「{name}」下有 {len(tasks_in_cat)} 个任务，\n删除后这些任务将移动到「工作」分类。\n确定要删除吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            # 将任务移动到默认分类
            for task in tasks_in_cat:
                task.category = "工作"
        self.storage.categories.remove(name)
        self._refresh_categories()
        self.storage.save()
        self._refresh_task_list()

    def _on_category_changed(self):
        self._refresh_task_list()

    def _on_filter_changed(self):
        self._refresh_task_list()

    # ==================== 任务管理 ====================
    def _refresh_task_list(self):
        self.task_list.clear()
        category = "全部"
        if self.category_list.currentItem():
            category = self.category_list.currentItem().text()
        status = self.status_combo.currentText()
        if status == "全部":
            status = None
        filtered = self.storage.get_filtered_tasks(category, status)
        for real_idx, task in filtered:
            item = QListWidgetItem()
            widget = TaskItemWidget(real_idx, task)
            widget.toggled.connect(self._toggle_task)
            widget.deleted.connect(self._delete_task)
            widget.edited.connect(self._edit_task)
            item.setSizeHint(QSize(0, 54))
            self.task_list.addItem(item)
            self.task_list.setItemWidget(item, widget)
        total, completed, pending = self.storage.get_stats()
        self.stats_label.setText(f"待: {pending} | 完: {completed} | 共: {total}")

    def _quick_add_task(self):
        content = self.quick_input.text().strip()
        if not content:
            return
        category = "工作"
        if self.category_list.currentItem():
            cat = self.category_list.currentItem().text()
            if cat != "全部":
                category = cat
        task = Task(content=content, category=category)
        self.storage.add_task(task)
        self.storage.save()
        self.quick_input.clear()
        self._refresh_task_list()

    def _show_add_dialog(self):
        dialog = TaskDialog(self.storage.categories, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            task = dialog.get_task_data()
            if task:
                self.storage.add_task(task)
                self.storage.save()
                self._refresh_task_list()

    def _toggle_task(self, index):
        if 0 <= index < len(self.storage.tasks):
            self.storage.tasks[index].completed = not self.storage.tasks[index].completed
            self.storage.save()
            self._refresh_task_list()
            if self.is_compact:
                self._refresh_compact_tasks()

    def _delete_task(self, index):
        if 0 <= index < len(self.storage.tasks):
            self.storage.remove_task(index)
            self.storage.save()
            self._refresh_task_list()
            if self.is_compact:
                self._refresh_compact_tasks()

    def _edit_task(self, index):
        """编辑任务"""
        if 0 <= index < len(self.storage.tasks):
            task = self.storage.tasks[index]
            dialog = TaskDialog(self.storage.categories, task, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                updated_task = dialog.get_task_data()
                if updated_task:
                    task.content = updated_task.content
                    task.category = updated_task.category
                    task.task_type = updated_task.task_type
                    task.due_date = updated_task.due_date
                    task.due_time = updated_task.due_time
                    task.weekday = updated_task.weekday
                    task.reminder_minutes = updated_task.reminder_minutes
                    task.reminder_shown = False
                    self.storage.save()
                    self._refresh_task_list()
                    if self.is_compact:
                        self._refresh_compact_tasks()

    # ==================== 窗口置顶（修复闪烁） ====================
    def _toggle_pin(self):
        self.is_pinned = not self.is_pinned
        self.settings.window_stay_on_top = self.is_pinned
        self.settings.save()
        # 保存当前位置，避免闪烁
        geo = self.geometry()
        visible = self.isVisible()
        # 使用更高效的方式切换置顶标志，减少闪烁
        if self.is_pinned:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
        # 立即恢复几何状态
        self.setGeometry(geo)
        if visible:
            self.show()
            # 立即激活窗口，减少闪烁时间
            self.activateWindow()
            self.raise_()

    def _update_pin_style(self):
        if hasattr(self, 'pin_btn'):
            if self.is_pinned:
                self.pin_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;border:none;border-radius:4px;padding:4px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#94e2d5;}")
            else:
                self.pin_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:4px;padding:4px 10px;font-size:11px;}QPushButton:hover{background:#585b70;}")

    def _toggle_autostart(self):
        self.settings.auto_start = not self.settings.auto_start
        self._update_autostart_style()
        self._apply_autostart()
        self.settings.save()

    def _update_autostart_style(self):
        if hasattr(self, 'autostart_btn'):
            if self.settings.auto_start:
                self.autostart_btn.setStyleSheet("QPushButton{background:#a6e3a1;color:#1e1e2e;border:none;border-radius:4px;padding:4px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#94e2d5;}")
            else:
                self.autostart_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;border:none;border-radius:4px;padding:4px 10px;font-size:11px;}QPushButton:hover{background:#585b70;}")

    def _show_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # 应用设置更改
            self._apply_settings()

    def _apply_settings(self):
        # 应用自启动设置
        self._apply_autostart()
        # 应用置顶设置（如果当前状态与设置不同）
        if self.is_pinned != self.settings.window_stay_on_top:
            self.is_pinned = self.settings.window_stay_on_top
            geo = self.geometry()
            if self.is_pinned:
                self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            else:
                self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
            self.setGeometry(geo)
            self.show()
            self.activateWindow()
            self.raise_()
        # 应用番茄钟设置
        self.pomo_focus_min = self.settings.pomodoro_focus
        self.pomo_break_min = self.settings.pomodoro_break
        # 如果番茄钟未运行，重置时间
        if not self.pomo_running and self.pomo_is_focus:
            self.pomo_remaining = self.pomo_focus_min * 60

    def _apply_autostart(self):
        app_path = os.path.abspath(__file__)
        system = platform.system()
        if system == "Windows":
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
                if self.settings.auto_start:
                    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{sys.executable}" "{app_path}"')
                else:
                    try:
                        winreg.DeleteValue(key, APP_NAME)
                    except FileNotFoundError:
                        pass
                winreg.CloseKey(key)
            except Exception as e:
                print(f"设置自启动失败: {e}")
        elif system == "Linux":
            autostart_dir = os.path.expanduser("~/.config/autostart")
            desktop_file = os.path.join(autostart_dir, "my-todo.desktop")
            if self.settings.auto_start:
                try:
                    os.makedirs(autostart_dir, exist_ok=True)
                    with open(desktop_file, "w") as f:
                        f.write(f"[Desktop Entry]\nName={APP_NAME}\nType=Application\nExec={sys.executable} {app_path}\nHidden=false\nNoDisplay=false\nX-GNOME-Autostart-enabled=true\n")
                except Exception:
                    pass
            else:
                try:
                    if os.path.exists(desktop_file):
                        os.remove(desktop_file)
                except Exception:
                    pass

    def _minimize_to_tray(self):
        self.hide()

    def _show_from_tray(self):
        self._is_edge_hidden = False
        self._hidden_edge = None
        self.show()
        self.activateWindow()
        self.raise_()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_from_tray()

    def _quit_app(self):
        self._save_state()
        self.tray_icon.hide()
        QApplication.instance().quit()

    # ==================== 贴边隐藏 ====================
    def _check_edge_hover(self):
        if not self._is_edge_hidden:
            return
        cursor_pos = QCursor.pos()
        geo = self.geometry()
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        should_show = False
        if self._hidden_edge == "top":
            should_show = cursor_pos.y() <= screen_geo.top() + 3 and geo.left() <= cursor_pos.x() <= geo.right()
        elif self._hidden_edge == "left":
            should_show = cursor_pos.x() <= screen_geo.left() + 3 and geo.top() <= cursor_pos.y() <= geo.bottom()
        elif self._hidden_edge == "right":
            should_show = cursor_pos.x() >= screen_geo.right() - 3 and geo.top() <= cursor_pos.y() <= geo.bottom()
        if should_show:
            self._slide_in()

    def _slide_out(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        if self._hidden_edge == "top":
            self.move(geo.x(), screen_geo.top() - geo.height() + 3)
        elif self._hidden_edge == "left":
            self.move(screen_geo.left() - geo.width() + 3, geo.y())
        elif self._hidden_edge == "right":
            self.move(screen_geo.right() - 3, geo.y())
        self._is_edge_hidden = True

    def _slide_in(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        if self._hidden_edge == "top":
            self.move(geo.x(), screen_geo.top())
        elif self._hidden_edge == "left":
            self.move(screen_geo.left(), geo.y())
        elif self._hidden_edge == "right":
            self.move(screen_geo.right() - geo.width(), geo.y())
        self._is_edge_hidden = False
        self.show()
        self.activateWindow()

    def _check_edge_snap(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        screen_geo = screen.availableGeometry()
        geo = self.geometry()
        margin = self.EDGE_MARGIN
        if geo.top() <= screen_geo.top() + margin:
            self._hidden_edge = "top"
            QTimer.singleShot(500, self._slide_out)
        elif geo.left() <= screen_geo.left() + margin:
            self._hidden_edge = "left"
            QTimer.singleShot(500, self._slide_out)
        elif geo.right() >= screen_geo.right() - margin:
            self._hidden_edge = "right"
            QTimer.singleShot(500, self._slide_out)
        else:
            self._hidden_edge = None
            self._is_edge_hidden = False

    # ==================== 窗口拖动与缩放 ====================
    def _get_resize_edge(self, pos):
        """根据鼠标位置判断缩放方向"""
        if self.is_compact:
            return None
        rect = self.rect()
        m = RESIZE_MARGIN
        x, y = pos.x(), pos.y()
        edge = ""
        if y < m:
            edge += "top"
        elif y > rect.height() - m:
            edge += "bottom"
        if x < m:
            edge += "left"
        elif x > rect.width() - m:
            edge += "right"
        return edge if edge else None

    def _update_cursor_shape(self, edge):
        cursor_map = {
            "top": Qt.CursorShape.SizeVerCursor,
            "bottom": Qt.CursorShape.SizeVerCursor,
            "left": Qt.CursorShape.SizeHorCursor,
            "right": Qt.CursorShape.SizeHorCursor,
            "topleft": Qt.CursorShape.SizeFDiagCursor,
            "bottomright": Qt.CursorShape.SizeFDiagCursor,
            "topright": Qt.CursorShape.SizeBDiagCursor,
            "bottomleft": Qt.CursorShape.SizeBDiagCursor,
        }
        if edge and edge in cursor_map:
            self.setCursor(cursor_map[edge])
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._get_resize_edge(event.position().toPoint())
            if edge:
                self._resize_edge = edge
                self._resize_start_geo = self.geometry()
                self._resize_start_pos = event.globalPosition().toPoint()
            else:
                self._drag_pos = event.globalPosition().toPoint() - self.pos()
                self._resize_edge = None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_edge and event.buttons() & Qt.MouseButton.LeftButton:
            # 缩放逻辑
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            geo = QRect(self._resize_start_geo)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()

            if "right" in self._resize_edge:
                geo.setRight(self._resize_start_geo.right() + delta.x())
            if "bottom" in self._resize_edge:
                geo.setBottom(self._resize_start_geo.bottom() + delta.y())
            if "left" in self._resize_edge:
                new_left = self._resize_start_geo.left() + delta.x()
                if self._resize_start_geo.right() - new_left >= min_w:
                    geo.setLeft(new_left)
            if "top" in self._resize_edge:
                new_top = self._resize_start_geo.top() + delta.y()
                if self._resize_start_geo.bottom() - new_top >= min_h:
                    geo.setTop(new_top)

            if geo.width() >= min_w and geo.height() >= min_h:
                self.setGeometry(geo)
        elif self._drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        else:
            # 悬停时更新光标
            edge = self._get_resize_edge(event.position().toPoint())
            self._update_cursor_shape(edge)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._drag_pos and not self._resize_edge:
                self._check_edge_snap()
            self._drag_pos = None
            self._resize_edge = None
            self._resize_start_geo = None
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if self._hidden_edge and not self._is_edge_hidden:
            QTimer.singleShot(300, self._delayed_hide_check)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().leaveEvent(event)

    def _delayed_hide_check(self):
        if self._hidden_edge and not self._is_edge_hidden:
            cursor_pos = QCursor.pos()
            geo = self.geometry()
            if not geo.contains(cursor_pos):
                self._slide_out()

    # ==================== 窗口事件 ====================
    def _save_state(self):
        geo = self.geometry()
        # 只有在窗口可见且不在贴边隐藏状态时才保存位置
        if not self._is_edge_hidden and geo.x() >= 0 and geo.y() >= 0:
            self.settings.window_x = geo.x()
            self.settings.window_y = geo.y()
        if not self.is_compact:
            self.settings.window_w = geo.width()
            self.settings.window_h = geo.height()
        self.settings.pomodoro_focus = self.pomo_focus_min
        self.settings.pomodoro_break = self.pomo_break_min
        self.settings.save()
        self.storage.save()

    def closeEvent(self, event):
        self._save_state()
        if self.settings.close_to_tray:
            self.hide()
            event.ignore()
        else:
            event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 简化模式下调整 compact_container 宽度
        if self.is_compact and self.compact_container.isVisible():
            self.compact_container.setGeometry(0, 0, self.width(), 36)


# ==================== 程序入口 ====================
def main():
    from PyQt6.QtCore import QLockFile
    app_dir = get_app_dir()
    lockfile = QLockFile(os.path.join(app_dir, "single_instance.lock"))
    if not lockfile.tryLock(100):
        QMessageBox.warning(None, "警告", "程序已在运行中！")
        return
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont()
    system = platform.system()
    if system == "Windows":
        font.setFamily("Microsoft YaHei")
    else:
        font.setFamily("Noto Sans CJK SC")
    font.setPointSize(10)
    app.setFont(font)
    window = MainWindow()
    window.show()
    ret = app.exec()
    lockfile.unlock()
    sys.exit(ret)


if __name__ == "__main__":
    main()
