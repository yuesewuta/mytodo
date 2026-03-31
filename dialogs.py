"""
对话框组件
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QDateEdit, QRadioButton,
    QButtonGroup, QGroupBox, QSpinBox
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QFont
from constants import DIALOG_STYLE, REMINDER_OPTIONS, REPEAT_TYPES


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


class AddTaskDialog(QDialog):
    def __init__(self, categories, parent=None):
        super().__init__(parent)
        self.categories = categories
        self.setWindowTitle("添加任务")
        self.setFixedSize(360, 420)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("任务标题:"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("输入任务标题")
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(self.categories)
        self.category_combo.setEditable(True)
        layout.addWidget(self.category_combo)

        deadline_layout = QHBoxLayout()
        deadline_layout.addWidget(QLabel("截止日期:"))
        deadline_layout.addStretch()
        self.deadline_check = QCheckBox("设置截止日期")
        deadline_layout.addWidget(self.deadline_check)
        layout.addLayout(deadline_layout)

        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        self.deadline_edit.setDate(QDate.currentDate().addDays(1))
        self.deadline_edit.setEnabled(False)
        self.deadline_edit.dateChanged.connect(lambda: None)
        layout.addWidget(self.deadline_edit)

        self.deadline_check.stateChanged.connect(lambda s: self.deadline_edit.setEnabled(s > 0))

        layout.addWidget(QLabel("循环:"))
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["不循环"] + list(REPEAT_TYPES.values()))
        self.repeat_combo.setCurrentIndex(0)
        layout.addWidget(self.repeat_combo)

        layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for mins, text in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(text, mins)
        layout.addWidget(self.reminder_combo)

        layout.addWidget(QLabel("描述:"))
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("可选描述")
        layout.addWidget(self.desc_edit)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _on_ok(self):
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "请输入任务标题")
            return
        self.accept()

    def get_task_data(self):
        has_deadline = self.deadline_check.isChecked()
        deadline = self.deadline_edit.date().toPyDate() if has_deadline else None

        repeat_text = self.repeat_combo.currentText()
        repeat = None
        for k, v in REPEAT_TYPES.items():
            if v == repeat_text:
                repeat = k
                break

        reminder_index = self.reminder_combo.currentIndex()
        reminder = self.reminder_combo.itemData(reminder_index)

        return {
            "title": self.title_edit.text().strip(),
            "category": self.category_combo.currentText().strip() or "默认",
            "deadline": deadline,
            "repeat": repeat,
            "reminder": reminder,
            "description": self.desc_edit.text().strip(),
        }


class EditTaskDialog(QDialog):
    def __init__(self, task, categories, parent=None):
        super().__init__(parent)
        self.task = task
        self.categories = categories
        self.setWindowTitle("编辑任务")
        self.setFixedSize(360, 420)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()
        self._load_task()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("任务标题:"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("输入任务标题")
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(self.categories)
        self.category_combo.setEditable(True)
        layout.addWidget(self.category_combo)

        deadline_layout = QHBoxLayout()
        deadline_layout.addWidget(QLabel("截止日期:"))
        deadline_layout.addStretch()
        self.deadline_check = QCheckBox("设置截止日期")
        deadline_layout.addWidget(self.deadline_check)
        layout.addLayout(deadline_layout)

        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        self.deadline_edit.setDate(QDate.currentDate())
        self.deadline_edit.setEnabled(False)
        layout.addWidget(self.deadline_edit)

        self.deadline_check.stateChanged.connect(lambda s: self.deadline_edit.setEnabled(s > 0))

        layout.addWidget(QLabel("循环:"))
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["不循环"] + list(REPEAT_TYPES.values()))
        layout.addWidget(self.repeat_combo)

        layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for mins, text in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(text, mins)
        layout.addWidget(self.reminder_combo)

        layout.addWidget(QLabel("描述:"))
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("可选描述")
        layout.addWidget(self.desc_edit)

        self.completed_check = QCheckBox("已完成")
        layout.addWidget(self.completed_check)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("保存")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _load_task(self):
        self.title_edit.setText(self.task.title)
        idx = self.category_combo.findText(self.task.category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        else:
            self.category_combo.addItem(self.task.category)
            self.category_combo.setCurrentIndex(self.category_combo.count() - 1)

        if self.task.deadline:
            self.deadline_check.setChecked(True)
            self.deadline_edit.setDate(QDate(self.task.deadline.year, self.task.deadline.month, self.task.deadline.day))
            self.deadline_edit.setEnabled(True)

        if self.task.repeat:
            repeat_text = REPEAT_TYPES.get(self.task.repeat, "不循环")
            idx = self.repeat_combo.findText(repeat_text)
            if idx >= 0:
                self.repeat_combo.setCurrentIndex(idx)

        if self.task.reminder:
            for i in range(self.reminder_combo.count()):
                if self.reminder_combo.itemData(i) == self.task.reminder:
                    self.reminder_combo.setCurrentIndex(i)
                    break

        self.desc_edit.setText(self.task.description)
        self.completed_check.setChecked(self.task.completed)

    def _on_ok(self):
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "请输入任务标题")
            return
        self.accept()

    def get_task_data(self):
        has_deadline = self.deadline_check.isChecked()
        deadline = self.deadline_edit.date().toPyDate() if has_deadline else None

        repeat_text = self.repeat_combo.currentText()
        repeat = None
        for k, v in REPEAT_TYPES.items():
            if v == repeat_text:
                repeat = k
                break

        reminder_index = self.reminder_combo.currentIndex()
        reminder = self.reminder_combo.itemData(reminder_index)

        return {
            "title": self.title_edit.text().strip(),
            "category": self.category_combo.currentText().strip() or "默认",
            "deadline": deadline,
            "repeat": repeat,
            "reminder": reminder,
            "description": self.desc_edit.text().strip(),
            "completed": self.completed_check.isChecked(),
        }


class AddCategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加分类")
        self.setFixedSize(280, 120)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("分类名称:"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入分类名称")
        layout.addWidget(self.name_edit)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _on_ok(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入分类名称")
            return
        self.accept()

    def get_category_name(self):
        return self.name_edit.text().strip()


class PomodoroDialog(QDialog):
    def __init__(self, focus_min, break_min, parent=None):
        super().__init__(parent)
        self.focus_min = focus_min
        self.break_min = break_min
        self.is_focus = True
        self.remaining = focus_min * 60
        self.is_running = False
        self.setWindowTitle("番茄钟")
        self.setFixedSize(280, 200)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        self.mode_label = QLabel("专注时间")
        self.mode_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.mode_label)

        self.time_label = QLabel(f"{self.focus_min:02d}:00")
        self.time_label.setStyleSheet("font-size: 48px; font-weight: bold;")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.time_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.start_btn = QPushButton("开始")
        self.start_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;padding:8px 24px;border-radius:6px;}QPushButton:hover{background:#74c7ec;}")
        self.start_btn.clicked.connect(self._toggle)
        btn_layout.addWidget(self.start_btn)

        self.reset_btn = QPushButton("重置")
        self.reset_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;padding:8px 24px;border-radius:6px;}QPushButton:hover{background:#585b70;}")
        self.reset_btn.clicked.connect(self._reset)
        btn_layout.addWidget(self.reset_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.skip_btn = QPushButton("跳过")
        self.skip_btn.setStyleSheet("QPushButton{background:#313244;color:#cdd6f4;padding:6px 16px;border-radius:6px;}QPushButton:hover{background:#45475a;}")
        self.skip_btn.clicked.connect(self._skip)
        layout.addWidget(self.skip_btn)

    def _toggle(self):
        if self.is_running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.is_running = True
        self.start_btn.setText("暂停")
        self.timer_id = self.startTimer(1000)

    def _pause(self):
        self.is_running = False
        self.start_btn.setText("开始")
        if hasattr(self, 'timer_id'):
            self.killTimer(self.timer_id)

    def _reset(self):
        self._pause()
        self.is_focus = True
        self.remaining = self.focus_min * 60
        self._update_display()

    def _skip(self):
        self._pause()
        self.is_focus = not self.is_focus
        self.remaining = (self.focus_min if self.is_focus else self.break_min) * 60
        self._update_display()

    def _update_display(self):
        mins = self.remaining // 60
        secs = self.remaining % 60
        self.time_label.setText(f"{mins:02d}:{secs:02d}")
        self.mode_label.setText("专注时间" if self.is_focus else "休息时间")

    def timerEvent(self, event):
        if self.remaining > 0:
            self.remaining -= 1
            self._update_display()
        else:
            self._pause()
            self.is_focus = not self.is_focus
            self.remaining = (self.focus_min if self.is_focus else self.break_min) * 60
            self._update_display()

"""
对话框组件
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QDateEdit, QRadioButton,
    QButtonGroup, QGroupBox, QSpinBox
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QFont
from constants import DIALOG_STYLE, REMINDER_OPTIONS, REPEAT_TYPES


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


class AddTaskDialog(QDialog):
    def __init__(self, categories, parent=None):
        super().__init__(parent)
        self.categories = categories
        self.setWindowTitle("添加任务")
        self.setFixedSize(360, 420)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("任务标题:"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("输入任务标题")
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(self.categories)
        self.category_combo.setEditable(True)
        layout.addWidget(self.category_combo)

        deadline_layout = QHBoxLayout()
        deadline_layout.addWidget(QLabel("截止日期:"))
        deadline_layout.addStretch()
        self.deadline_check = QCheckBox("设置截止日期")
        deadline_layout.addWidget(self.deadline_check)
        layout.addLayout(deadline_layout)

        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        self.deadline_edit.setDate(QDate.currentDate().addDays(1))
        self.deadline_edit.setEnabled(False)
        self.deadline_edit.dateChanged.connect(lambda: None)
        layout.addWidget(self.deadline_edit)

        self.deadline_check.stateChanged.connect(lambda s: self.deadline_edit.setEnabled(s > 0))

        layout.addWidget(QLabel("循环:"))
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["不循环"] + list(REPEAT_TYPES.values()))
        self.repeat_combo.setCurrentIndex(0)
        layout.addWidget(self.repeat_combo)

        layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for mins, text in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(text, mins)
        layout.addWidget(self.reminder_combo)

        layout.addWidget(QLabel("描述:"))
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("可选描述")
        layout.addWidget(self.desc_edit)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _on_ok(self):
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "请输入任务标题")
            return
        self.accept()

    def get_task_data(self):
        has_deadline = self.deadline_check.isChecked()
        deadline = self.deadline_edit.date().toPyDate() if has_deadline else None

        repeat_text = self.repeat_combo.currentText()
        repeat = None
        for k, v in REPEAT_TYPES.items():
            if v == repeat_text:
                repeat = k
                break

        reminder_index = self.reminder_combo.currentIndex()
        reminder = self.reminder_combo.itemData(reminder_index)

        return {
            "title": self.title_edit.text().strip(),
            "category": self.category_combo.currentText().strip() or "默认",
            "deadline": deadline,
            "repeat": repeat,
            "reminder": reminder,
            "description": self.desc_edit.text().strip(),
        }


class EditTaskDialog(QDialog):
    def __init__(self, task, categories, parent=None):
        super().__init__(parent)
        self.task = task
        self.categories = categories
        self.setWindowTitle("编辑任务")
        self.setFixedSize(360, 420)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()
        self._load_task()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("任务标题:"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("输入任务标题")
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(self.categories)
        self.category_combo.setEditable(True)
        layout.addWidget(self.category_combo)

        deadline_layout = QHBoxLayout()
        deadline_layout.addWidget(QLabel("截止日期:"))
        deadline_layout.addStretch()
        self.deadline_check = QCheckBox("设置截止日期")
        deadline_layout.addWidget(self.deadline_check)
        layout.addLayout(deadline_layout)

        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        self.deadline_edit.setDate(QDate.currentDate())
        self.deadline_edit.setEnabled(False)
        layout.addWidget(self.deadline_edit)

        self.deadline_check.stateChanged.connect(lambda s: self.deadline_edit.setEnabled(s > 0))

        layout.addWidget(QLabel("循环:"))
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["不循环"] + list(REPEAT_TYPES.values()))
        layout.addWidget(self.repeat_combo)

        layout.addWidget(QLabel("提醒:"))
        self.reminder_combo = QComboBox()
        for mins, text in REMINDER_OPTIONS.items():
            self.reminder_combo.addItem(text, mins)
        layout.addWidget(self.reminder_combo)

        layout.addWidget(QLabel("描述:"))
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("可选描述")
        layout.addWidget(self.desc_edit)

        self.completed_check = QCheckBox("已完成")
        layout.addWidget(self.completed_check)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("保存")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _load_task(self):
        self.title_edit.setText(self.task.title)
        idx = self.category_combo.findText(self.task.category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        else:
            self.category_combo.addItem(self.task.category)
            self.category_combo.setCurrentIndex(self.category_combo.count() - 1)

        if self.task.deadline:
            self.deadline_check.setChecked(True)
            self.deadline_edit.setDate(QDate(self.task.deadline.year, self.task.deadline.month, self.task.deadline.day))
            self.deadline_edit.setEnabled(True)

        if self.task.repeat:
            repeat_text = REPEAT_TYPES.get(self.task.repeat, "不循环")
            idx = self.repeat_combo.findText(repeat_text)
            if idx >= 0:
                self.repeat_combo.setCurrentIndex(idx)

        if self.task.reminder:
            for i in range(self.reminder_combo.count()):
                if self.reminder_combo.itemData(i) == self.task.reminder:
                    self.reminder_combo.setCurrentIndex(i)
                    break

        self.desc_edit.setText(self.task.description)
        self.completed_check.setChecked(self.task.completed)

    def _on_ok(self):
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "请输入任务标题")
            return
        self.accept()

    def get_task_data(self):
        has_deadline = self.deadline_check.isChecked()
        deadline = self.deadline_edit.date().toPyDate() if has_deadline else None

        repeat_text = self.repeat_combo.currentText()
        repeat = None
        for k, v in REPEAT_TYPES.items():
            if v == repeat_text:
                repeat = k
                break

        reminder_index = self.reminder_combo.currentIndex()
        reminder = self.reminder_combo.itemData(reminder_index)

        return {
            "title": self.title_edit.text().strip(),
            "category": self.category_combo.currentText().strip() or "默认",
            "deadline": deadline,
            "repeat": repeat,
            "reminder": reminder,
            "description": self.desc_edit.text().strip(),
            "completed": self.completed_check.isChecked(),
        }


class AddCategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加分类")
        self.setFixedSize(280, 120)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("分类名称:"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入分类名称")
        layout.addWidget(self.name_edit)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;}QPushButton:hover{background:#585b70;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("添加")
        ok_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;}QPushButton:hover{background:#74c7ec;}")
        ok_btn.clicked.connect(self._on_ok)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _on_ok(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入分类名称")
            return
        self.accept()

    def get_category_name(self):
        return self.name_edit.text().strip()


class PomodoroDialog(QDialog):
    def __init__(self, focus_min, break_min, parent=None):
        super().__init__(parent)
        self.focus_min = focus_min
        self.break_min = break_min
        self.is_focus = True
        self.remaining = focus_min * 60
        self.is_running = False
        self.setWindowTitle("番茄钟")
        self.setFixedSize(280, 200)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        self.mode_label = QLabel("专注时间")
        self.mode_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.mode_label)

        self.time_label = QLabel(f"{self.focus_min:02d}:00")
        self.time_label.setStyleSheet("font-size: 48px; font-weight: bold;")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.time_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.start_btn = QPushButton("开始")
        self.start_btn.setStyleSheet("QPushButton{background:#89b4fa;color:#1e1e2e;font-weight:bold;padding:8px 24px;border-radius:6px;}QPushButton:hover{background:#74c7ec;}")
        self.start_btn.clicked.connect(self._toggle)
        btn_layout.addWidget(self.start_btn)

        self.reset_btn = QPushButton("重置")
        self.reset_btn.setStyleSheet("QPushButton{background:#45475a;color:#cdd6f4;padding:8px 24px;border-radius:6px;}QPushButton:hover{background:#585b70;}")
        self.reset_btn.clicked.connect(self._reset)
        btn_layout.addWidget(self.reset_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.skip_btn = QPushButton("跳过")
        self.skip_btn.setStyleSheet("QPushButton{background:#313244;color:#cdd6f4;padding:6px 16px;border-radius:6px;}QPushButton:hover{background:#45475a;}")
        self.skip_btn.clicked.connect(self._skip)
        layout.addWidget(self.skip_btn)

    def _toggle(self):
        if self.is_running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.is_running = True
        self.start_btn.setText("暂停")
        self.timer_id = self.startTimer(1000)

    def _pause(self):
        self.is_running = False
        self.start_btn.setText("开始")
        if hasattr(self, 'timer_id'):
            self.killTimer(self.timer_id)

    def _reset(self):
        self._pause()
        self.is_focus = True
        self.remaining = self.focus_min * 60
        self._update_display()

    def _skip(self):
        self._pause()
        self.is_focus = not self.is_focus
        self.remaining = (self.focus_min if self.is_focus else self.break_min) * 60
        self._update_display()

    def _update_display(self):
        mins = self.remaining // 60
        secs = self.remaining % 60
        self.time_label.setText(f"{mins:02d}:{secs:02d}")
        self.mode_label.setText("专注时间" if self.is_focus else "休息时间")

    def timerEvent(self, event):
        if self.remaining > 0:
            self.remaining -= 1
            self._update_display()
        else:
            self._pause()
            self.is_focus = not self.is_focus
            self.remaining = (self.focus_min if self.is_focus else self.break_min) * 60
            self._update_display()
