"""
数据模型
"""
import os
import json
import re
import sys
from datetime import datetime, date, timedelta

SETTINGS_FILE = "todo_settings.json"
DATA_FILE = "todo_data.md"
POMODORO_FOCUS_DEFAULT = 25
POMODORO_BREAK_DEFAULT = 5


class Task:
    def __init__(self, title, category="默认", deadline=None, repeat=None, reminder=0, description="", completed=False, created_time=None):
        self.id = None
        self.title = title
        self.category = category
        self.deadline = deadline
        self.repeat = repeat
        self.reminder = reminder
        self.description = description
        self.completed = completed
        self.created_time = created_time or datetime.now()

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "repeat": self.repeat,
            "reminder": self.reminder,
            "description": self.description,
            "completed": self.completed,
            "created_time": self.created_time.isoformat() if self.created_time else None,
        }

    @classmethod
    def from_dict(cls, d):
        task = cls(
            title=d.get("title", ""),
            category=d.get("category", "默认"),
            deadline=datetime.fromisoformat(d["deadline"]).date() if d.get("deadline") else None,
            repeat=d.get("repeat"),
            reminder=d.get("reminder", 0),
            description=d.get("description", ""),
            completed=d.get("completed", False),
            created_time=datetime.fromisoparse(d["created_time"]) if d.get("created_time") else datetime.now()
        )
        task.id = d.get("id")
        return task

    def is_due_today(self):
        if not self.deadline:
            return False
        return self.deadline == date.today()

    def is_overdue(self):
        if not self.deadline or self.completed:
            return False
        return self.deadline < date.today()

    def days_until_due(self):
        if not self.deadline:
            return None
        return (self.deadline - date.today()).days

    def to_markdown(self):
        status = "x" if self.completed else " "
        deadline_str = self.deadline.strftime("%Y-%m-%d") if self.deadline else ""
        repeat_str = f" 🔁{self.repeat}" if self.repeat else ""
        reminder_str = f" ⏰{self.reminder}分钟" if self.reminder else ""
        return f"- [{status}] {self.title} ({self.category}){repeat_str}{reminder_str} @{deadline_str}"

    @staticmethod
    def from_markdown(line):
        match = re.match(r"- \[([ x])\] (.+?) \((.+?)\)(?: 🔁(\w+))?(?: ⏰(\d+)分钟)? @(\d{4}-\d{2}-\d{2})", line)
        if not match:
            return None
        status, title, category, repeat, reminder, deadline_str = match.groups()
        task = Task(
            title=title,
            category=category,
            deadline=datetime.strptime(deadline_str, "%Y-%m-%d").date(),
            repeat=repeat,
            reminder=int(reminder) if reminder else 0,
            completed=(status == "x")
        )
        return task


class MarkdownStorage:
    def __init__(self, app_dir=None):
        self.app_dir = app_dir or get_app_dir()
        self.data_path = os.path.join(self.app_dir, DATA_FILE)

    def load(self):
        tasks = []
        if not os.path.exists(self.data_path):
            return tasks
        try:
            with open(self.data_path, "r", encoding="utf-8") as f:
                in_tasks = False
                for line in f:
                    line = line.rstrip()
                    if line == "## 任务":
                        in_tasks = True
                        continue
                    if in_tasks and line.startswith("- ["):
                        task = Task.from_markdown(line)
                        if task:
                            tasks.append(task)
        except Exception as e:
            print(f"加载任务失败: {e}")
        next_id = 1
        for task in tasks:
            task.id = next_id
            next_id += 1
        return tasks

    def save(self, tasks):
        try:
            categories = sorted(set(t.category for t in tasks))
            with open(self.data_path, "w", encoding="utf-8") as f:
                f.write("# My Todo 数据\n\n")
                f.write("## 分类\n")
                for cat in categories:
                    f.write(f"- {cat}\n")
                f.write("\n## 任务\n")
                for task in tasks:
                    f.write(task.to_markdown() + "\n")
        except Exception as e:
            print(f"保存任务失败: {e}")


def get_app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
        except Exception as e:
            print(f"保存设置失败: {e}")

    def get_data_dir(self):
        if self.data_dir:
            return self.data_dir
        return self.app_dir
