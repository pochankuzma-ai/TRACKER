import json
import re
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

APP_NAME = "CRISTA BINGO"
SETTINGS_FILE = Path(__file__).with_name("crista_bingo_settings.json")
TEAMS = [
    ("Красные", "#e34d4d"),
    ("Зелёные", "#45b96b"),
    ("Жёлтые", "#e5ca45"),
    ("Розовые", "#e58bc2"),
    ("Фиолетовые", "#b66ad8"),
    ("Бирюзовые", "#43bdb5"),
    ("Оранжевые", "#e99a3b"),
    ("Белые", "#eeeeee"),
]

# Matches only the specific Bingo event. Other chat, advertisements and player
# messages are ignored. Minecraft formatting codes are stripped before matching.
TEAM_PATTERN = re.compile(
    r"Команда\s+(Красные|Зел[её]ные|Ж[её]лтые|Розовые|Фиолетовые|Бирюзовые|Оранжевые|Белые)"
    r"\s+собрала\s+предмет\s*!",
    re.IGNORECASE
)
FORMAT_CODES = re.compile(r"§[0-9a-fk-or]", re.IGNORECASE)


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data):
    SETTINGS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def canonical_team(name):
    key = name.casefold().replace("ё", "е")
    for team, _ in TEAMS:
        if team.casefold().replace("ё", "е") == key:
            return team
    return None


class BingoTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("CRISTA BINGO")
        self.root.geometry("270x390+1050+80")
        self.root.minsize(245, 330)
        self.root.configure(bg="#171a20")
        self.root.attributes("-topmost", True)

        self.settings = load_settings()
        self.logs_dir = self.settings.get("logs_dir", "")
        self.scores = {team: 0 for team, _ in TEAMS}
        self.file_path = None
        self.file_handle = None
        self.file_identity = None
        self.running = True
        self.last_error = ""
        self.poll_interval_ms = 1000

        self._build_ui()
        self._start_monitoring()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#202630", padx=12, pady=10)
        header.pack(fill="x")
        title = tk.Label(
            header, text="CRISTA BINGO", bg="#202630", fg="#ffffff",
            font=("Segoe UI", 13, "bold")
        )
        title.pack(anchor="w")
        self.status = tk.Label(
            header, text="Папка не выбрана", bg="#202630", fg="#e7bd55",
            font=("Segoe UI", 8)
        )
        self.status.pack(anchor="w", pady=(3, 0))

        body = tk.Frame(self.root, bg="#171a20", padx=14, pady=12)
        body.pack(fill="both", expand=True)

        tk.Label(
            body, text="КОМАНДЫ", bg="#171a20", fg="#8f9baa",
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(0, 8))

        self.score_labels = {}
        for team, color in TEAMS:
            row = tk.Frame(body, bg="#252b35", padx=10, pady=7)
            row.pack(fill="x", pady=3)
            dot = tk.Label(row, text="●", fg=color, bg="#252b35",
                           font=("Segoe UI", 11))
            dot.pack(side="left")
            name = tk.Label(row, text=team, fg="#f0f2f5", bg="#252b35",
                            font=("Segoe UI", 10))
            name.pack(side="left", padx=(7, 0))
            score = tk.Label(row, text="0", fg="#ffffff", bg="#252b35",
                             font=("Segoe UI", 12, "bold"), width=3, anchor="e")
            score.pack(side="right")
            self.score_labels[team] = score

        footer = tk.Frame(self.root, bg="#171a20", padx=12, pady=8)
        footer.pack(fill="x")
        tk.Button(
            footer, text="Выбрать папку logs", command=self.choose_folder,
            bg="#315b91", fg="white", activebackground="#3b6ba8",
            activeforeground="white", relief="flat", padx=8, pady=6,
            font=("Segoe UI", 9, "bold")
        ).pack(fill="x")
        bottom = tk.Frame(footer, bg="#171a20")
        bottom.pack(fill="x", pady=(6, 0))
        tk.Button(
            bottom, text="Сбросить счёт", command=self.reset_scores,
            bg="#343b46", fg="#e7eaf0", activebackground="#414a58",
            activeforeground="white", relief="flat", padx=6, pady=4,
            font=("Segoe UI", 8)
        ).pack(side="left")
        tk.Button(
            bottom, text="Закрыть", command=self.close,
            bg="#343b46", fg="#e7eaf0", activebackground="#414a58",
            activeforeground="white", relief="flat", padx=10, pady=4,
            font=("Segoe UI", 8)
        ).pack(side="right")

        # Drag the compact overlay by its header.
        for widget in (header, title, self.status):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)

    def _drag_start(self, event):
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _drag_move(self, event):
        self.root.geometry(f"+{event.x_root-self._drag_x}+{event.y_root-self._drag_y}")

    def choose_folder(self):
        selected = filedialog.askdirectory(
            title="Выберите папку logs Minecraft",
            initialdir=self.logs_dir if Path(self.logs_dir).is_dir() else str(Path.home())
        )
        if not selected:
            return
        candidate = Path(selected) / "latest.log"
        if not candidate.is_file():
            messagebox.showerror(
                "Файл не найден",
                "В выбранной папке нет latest.log.\n\nВыберите именно папку logs, "
                "в которой находится latest.log."
            )
            return
        self.logs_dir = selected
        self.settings["logs_dir"] = selected
        save_settings(self.settings)
        self._open_log(start_at_end=True)
        self._set_status("Мониторинг активен", "#65d58a")

    def _open_log(self, start_at_end=True):
        self._close_handle()
        path = Path(self.logs_dir) / "latest.log"
        if not path.is_file():
            self.file_path = None
            self._set_status("Ожидается latest.log", "#e7bd55")
            return False
        try:
            self.file_handle = path.open("r", encoding="utf-8", errors="replace")
            if start_at_end:
                self.file_handle.seek(0, 2)
            self.file_path = path
            try:
                st = path.stat()
                self.file_identity = (st.st_dev, st.st_ino)
            except OSError:
                self.file_identity = None
            return True
        except OSError as exc:
            self._set_status("Не удалось открыть лог", "#ef7777")
            self.last_error = str(exc)
            return False

    def _close_handle(self):
        if self.file_handle:
            try:
                self.file_handle.close()
            except Exception:
                pass
        self.file_handle = None

    def _set_status(self, text, color):
        self.status.configure(text=text, fg=color)

    def _start_monitoring(self):
        if self.logs_dir and Path(self.logs_dir, "latest.log").is_file():
            self._open_log(start_at_end=True)
            self._set_status("Мониторинг активен", "#65d58a")
        self.root.after(self.poll_interval_ms, self._poll)

    def _poll(self):
        if not self.running:
            return
        if not self.logs_dir:
            self._set_status("Выберите папку logs", "#e7bd55")
        else:
            path = Path(self.logs_dir) / "latest.log"
            if not path.is_file():
                self._set_status("Ожидается latest.log", "#e7bd55")
            else:
                try:
                    # Reopen if Minecraft rotated/recreated latest.log or truncated it.
                    st = path.stat()
                    identity = (st.st_dev, st.st_ino)
                    if self.file_handle is None:
                        self._open_log(start_at_end=True)
                    elif self.file_identity and identity != self.file_identity:
                        self._open_log(start_at_end=True)
                    elif self.file_handle.tell() > st.st_size:
                        self._open_log(start_at_end=True)

                    if self.file_handle:
                        lines = self.file_handle.readlines()
                        changed = False
                        for line in lines:
                            clean = FORMAT_CODES.sub("", line)
                            match = TEAM_PATTERN.search(clean)
                            if match:
                                team = canonical_team(match.group(1))
                                if team:
                                    self.scores[team] += 1
                                    changed = True
                        if changed:
                            self._refresh_scores()
                        self._set_status("Мониторинг активен", "#65d58a")
                except (OSError, ValueError):
                    self._close_handle()
                    self._set_status("Повторное подключение к логу…", "#e7bd55")
        self.root.after(self.poll_interval_ms, self._poll)

    def _refresh_scores(self):
        for team, label in self.score_labels.items():
            label.configure(text=str(self.scores[team]))

    def reset_scores(self):
        if messagebox.askyesno("Сброс счёта", "Обнулить очки всех восьми команд?"):
            self.scores = {team: 0 for team, _ in TEAMS}
            self._refresh_scores()
            # Skip already-existing lines so old events are not counted again.
            if self.file_handle:
                try:
                    self.file_handle.seek(0, 2)
                except OSError:
                    pass

    def close(self):
        self.running = False
        self._close_handle()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = BingoTracker(root)
    root.mainloop()
