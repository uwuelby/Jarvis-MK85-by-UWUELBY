import os, json, time, math, random, threading, platform, locale, socket
import tkinter as tk
import tkinter.simpledialog as simpledialog
from collections import deque
from PIL import Image, ImageTk, ImageDraw
import sys
from pathlib import Path
try:
    import pystray
except Exception:
    pystray = None


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR   = get_base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"

SYSTEM_NAME = "J.A.R.V.I.S MK85"
MODEL_BADGE = "UWUELBY © 2026"

# Amber holographic HUD theme inspired by the Mark-series Jarvis interface.
COLORS = {
    "bg_primary":   "#030201",
    "bg_secondary": "#0b0703",
    "bg_card":      "#130b04",
    "accent_blue":  "#ffb13b",
    "accent_cyan":  "#ffd47a",
    "accent_red":   "#ff4d21",
    "accent_green": "#ffcc66",
    "accent_orange":"#ff8a1f",
    "text_primary": "#ffe3ae",
    "text_dim":     "#8c5b25",
    "border":       "#4a2a0c",
    "sonar_ring":   "#241203",
}

C_BG      = COLORS["bg_primary"]
C_PANEL   = COLORS["bg_secondary"]
C_PANEL2  = COLORS["bg_card"]
C_ACC     = COLORS["accent_blue"]
C_ACC2    = COLORS["accent_cyan"]
C_PRI     = COLORS["accent_blue"]
C_TEXT    = COLORS["text_primary"]
C_SUBTLE  = COLORS["text_dim"]
C_MID     = COLORS["border"]
C_DIM     = COLORS["border"]
C_DIMMER  = "#080401"
C_GREEN   = COLORS["accent_green"]
C_RED     = COLORS["accent_red"]
C_BLUE    = COLORS["accent_blue"]
C_BLUE_DARK = COLORS["sonar_ring"]
C_GLOBE   = C_BLUE_DARK
C_ICON_BG   = COLORS["bg_card"]
C_ICON_ACC  = COLORS["accent_blue"]
C_KEY_BG    = COLORS["bg_card"]
C_KEY_FG    = COLORS["accent_cyan"]
C_BLUE_SUB  = "#3d5875"
C_MUTED   = COLORS["text_dim"]
C_SUBTLE  = COLORS["text_dim"]


class JarvisUI:
    def __init__(self, face_path, size=None):
        self.root = tk.Tk()
        self.root.title("J.A.R.V.I.S MK85 — UWUELBY © 2026")
        self.root.resizable(False, False)
        # speech mute / UI state
        self.muted = False
        self.speaking = False
        self.bottom_buttons = {}
        self.typing_queue = deque()
        self.is_typing = False
        self._auth_event = threading.Event()
        self._auth_locked = False
        self._voice_auth_requested = False
        self._jarvis_state = "ONLINE"
        self.status_text = "ONLINE"
        self.last_key = ""
        self.key_history = []
        self._face_scale_cache = None
        self._has_face = False
        self.camera_active = False
        self.body_font = ("Segoe UI", 10)
        self.tray_icon = None
        self._tray_thread = None
        self._tray_visible = False
        self.on_text_command = None
        # API key readiness for setup flow
        self._api_key_ready = self._api_keys_exist()

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        W  = min(sw, 1080)
        H  = min(int(sh * 0.85), 760)

        self.W = W
        self.H = H
        self.root.geometry(f"{self.W}x{self.H}")
        self.root.configure(bg=C_BG)
        try:
            self.root.iconphoto(False, ImageTk.PhotoImage(self._make_tray_image(32)))
        except Exception:
            pass

        self.tick = 0
        self.last_t = time.time()
        self.target_scale = 1.0
        self.scale = 1.0
        self.halo_a = 32.0
        self.target_halo = 32.0
        self.rings_spin = [0.0, 120.0, 240.0]
        self.pulse_r = []
        self.scan_angle = 0.0
        self.scan2_angle = 90.0
        self.speak_phase = 0.0
        self.speak_intensity = 0.0
        self.ring_segments = 28
        self.status_blink = False
        self.key_fade_target = 0.0
        self.key_fade = 0.0
        self.active_menu = ""
        self.menu_buttons = {}

        self.bg = tk.Canvas(self.root, width=self.W, height=self.H,
                            bg=C_BG, highlightthickness=0)
        self.bg.place(x=0, y=0, width=self.W, height=self.H)

        self.FACE_SZ = min(220, int(self.W * 0.36))
        self.FCX = self.W // 2
        self.FCY = self.H // 2 - 20

        self._create_top_menu()
        self._build_dashboard()
        self._animate()
        self.root.after(200, self._setup_system_tray)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_window)

    def _create_top_menu(self):
        menu_bar = tk.Menu(self.root, bg=C_PANEL, fg=C_TEXT, activebackground=C_ACC, activeforeground=C_BG)
        app_menu = tk.Menu(menu_bar, tearoff=0, bg=C_PANEL, fg=C_TEXT, activebackground=C_ACC, activeforeground=C_BG)
        app_menu.add_command(label="Все функции", command=self._show_all_functions)
        app_menu.add_command(label="Операции Kali", command=self._show_kali_menu)
        app_menu.add_separator()
        app_menu.add_command(label="Настройки", command=self._show_settings)
        app_menu.add_separator()
        app_menu.add_command(label="Выход", command=self._exit_from_tray)
        menu_bar.add_cascade(label="Жарвис", menu=app_menu)

        help_menu = tk.Menu(menu_bar, tearoff=0, bg=C_PANEL, fg=C_TEXT, activebackground=C_ACC, activeforeground=C_BG)
        help_menu.add_command(label="О программе", command=lambda: self.write_log("СИСТЕМА: J.A.R.V.I.S MK85 от UWUELBY © 2026 активен."))
        menu_bar.add_cascade(label="Помощь", menu=help_menu)
        self.root.config(menu=menu_bar)

    def _show_auth_message(self, message: str, color: str):
        if hasattr(self, '_auth_label'):
            self._auth_label.configure(text=message, fg=color)

    def _make_tray_image(self, size: int = 64):
        image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((0, 0, size - 1, size - 1), fill=C_ACC)
        draw.ellipse((8, 8, size - 9, size - 9), outline=C_BG, width=3)

        # Draw a bold J for Jarvis in the tray icon
        j_color = C_BG
        j_width = max(3, size // 12)
        x0 = size * 0.35
        y0 = size * 0.25
        x1 = size * 0.35
        y1 = size * 0.7
        draw.line((x0, y0, x1, y1), fill=j_color, width=j_width)
        draw.arc((size * 0.35, size * 0.55, size * 0.75, size * 0.95), start=180, end=270, fill=j_color, width=j_width)
        draw.line((x0, y0, x0 + size * 0.18, y0), fill=j_color, width=j_width)
        return image

    def _show_window(self, icon=None, item=None):
        try:
            self.root.deiconify()
            try:
                self.root.state("normal")
            except Exception:
                pass
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(700, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
            self._tray_visible = False
            self.write_log("СИСТЕМА: Жарвис восстановлен из трея.")
        except Exception:
            pass

    def _exit_from_tray(self, icon=None, item=None):
        try:
            if self.tray_icon:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.root.quit()
        except Exception:
            pass

    def _on_close_window(self):
        try:
            self.root.withdraw()
            self._tray_visible = True
            if pystray is not None:
                self.write_log("СИСТЕМА: J.A.R.V.I.S свернут в трей. Скажите 'Жарвис' или откройте трей, чтобы продолжить.")
            else:
                self.write_log("СИСТЕМА: J.A.R.V.I.S работает в фоне. Скажите 'Жарвис', чтобы открыть окно.")
        except Exception:
            pass

    def start_background_mode(self):
        try:
            self.root.after(900, self._on_close_window)
            self.write_log("СИСТЕМА: Фоновый режим включен. Скажите 'Жарвис', чтобы открыть окно.")
        except Exception:
            pass

    def _setup_system_tray(self):
        if pystray is None:
            return
        if self.tray_icon is not None:
            return

        menu = pystray.Menu(
            pystray.MenuItem("Открыть Jarvis", self._show_window),
            pystray.MenuItem("Выйти", self._exit_from_tray),
        )
        self.tray_icon = pystray.Icon("jarvis", self._make_tray_image(), "J.A.R.V.I.S MK85", menu)
        try:
            self.tray_icon.visible = True
        except Exception:
            pass

        def run_tray():
            try:
                self.tray_icon.run()
            except Exception as e:
                print(f"[JARVIS] [TRAY] Tray icon failed: {e}")

        self._tray_thread = threading.Thread(target=run_tray, daemon=True, name="TrayThread")
        self._tray_thread.start()

    def lock_for_auth(self, message: str = None):
        self._auth_locked = False
        self._auth_event.set()
        try:
            self._input_entry.configure(state="normal", fg=C_TEXT)
            self._input_var.set("")
            self._input_entry.focus_set()
        except Exception:
            pass
        if self.auth_frame.winfo_ismapped():
            self.auth_frame.place_forget()
        self.set_state("LISTENING")

    def _complete_auth(self, success: bool, method: str):
        # Allow any single successful method (camera, voice, or pin) to unlock
        method = method.lower()
        if method == "camera":
            if success:
                self._show_auth_message("Face verified. Authorized.", C_GREEN)
            else:
                self._show_auth_message("Face mismatch or no face detected. Try again.", C_RED)
                return

        if method == "voice":
            if success:
                self._show_auth_message("Voice verified. Authorized.", C_GREEN)
            else:
                self._show_auth_message("Voice unlock failed. Try again.", C_RED)
                return

        if method == "pin":
            if success:
                self._show_auth_message("PIN accepted. Authorized.", C_GREEN)
            else:
                self._show_auth_message("PIN incorrect. Try again.", C_RED)
                return

        # If we reach here and success is True, finalize auth
        if success:
            self._auth_locked = False
            self._auth_event.set()
            try:
                self._input_entry.configure(state="normal", fg=C_TEXT)
                self._input_var.set("")
                self._input_entry.focus_set()
            except Exception:
                pass
            self.auth_frame.place_forget()
            self.set_state("LISTENING")
            self.write_log(f"СИСТЕМА: Авторизация через {method}. Жарвис онлайн.")
        else:
            self._show_auth_message("Authorization failed. Try again.", C_RED)

    def is_authorized(self) -> bool:
        return not self._auth_locked

    def wait_for_authorization(self):
        self._auth_event.wait()

    def is_auth_locked(self) -> bool:
        return self._auth_locked

    def accept_voice_phrase(self, phrase: str) -> bool:
        phrase = re.sub(r"[^a-z0-9\s]", "", phrase.lower()).strip()
        keywords = ["activate", "start", "open", "wake", "unlock", "turn on", "activate", "boot"]
        if "jarvis" in phrase:
            if any(k in phrase for k in keywords):
                return True
            # allow short wake phrases like 'hey jarvis' or just 'jarvis'
            if phrase in ("jarvis", "hey jarvis", "ok jarvis", "okay jarvis"):
                return True
        return False

    def _on_quick_action(self, label: str):
        self.write_log(f"СИСТЕМА: Быстрое действие — {label}.")
        self.set_state("PROCESSING")
        self.root.after(400, lambda: self.set_state("LISTENING"))

    def _on_menu_button(self, category: str):
        self.active_menu = category
        for name, btn in self.menu_buttons.items():
            btn.configure(bg=C_PANEL, fg=C_TEXT)
        if category in self.menu_buttons:
            self.menu_buttons[category].configure(bg="#1b4d6f", fg=C_ACC)
        if hasattr(self, 'menu_status'):
            self.menu_status.configure(text=f"Модуль {category} готов", fg=C_GREEN)
        self.write_log(f"СИСТЕМА: Выбран модуль {category}.")
        if category == "CORE" and hasattr(self, 'on_text_command') and self.on_text_command:
            threading.Thread(
                target=self.on_text_command,
                args=("Jarvis capability status",),
                daemon=True
            ).start()

    def _build_dashboard(self):
        padding = 20
        right_w = 300
        panel_h = self.H - 170
        chat_w = max(320, min(380, int(self.W * 0.36)))
        center_x = padding * 2 + chat_w
        center_w = self.W - chat_w - right_w - padding * 4
        if center_w < 240:
            chat_w = max(300, chat_w - (240 - center_w))
            center_x = padding * 2 + chat_w
            center_w = self.W - chat_w - right_w - padding * 4
        chat_h = panel_h
        self.center_panel = None
        self.center_canvas = None
        self.HUD_CX = center_x + center_w // 2
        self.HUD_CY = int(self.H * 0.42)
        self.HUD_R = max(95, min(int(center_w * 0.46), int(panel_h * 0.34)))

        self.chat_panel = tk.Frame(self.root, bg=C_PANEL, highlightbackground=C_MID, highlightthickness=1)
        self.chat_panel.place(x=padding, y=24, width=chat_w, height=chat_h)
        self._build_chat_panel(chat_w, chat_h)

        self.right_panel = tk.Frame(self.root, bg=C_PANEL, highlightbackground=C_MID, highlightthickness=1)
        self.right_panel.place(x=self.W - right_w - padding, y=24, width=right_w, height=panel_h)
        self._build_info_panel(right_w, panel_h)

        self.bottom_frame = tk.Frame(self.root, bg=C_PANEL2, highlightbackground=C_MID, highlightthickness=1)
        self.bottom_frame.place(x=padding, y=self.H - 118, width=self.W - padding * 2, height=100)
        self._create_bottom_buttons()

    def _build_chat_panel(self, width: int, height: int):
        tk.Label(
            self.chat_panel,
            text="ЧАТ J.A.R.V.I.S MK85",
            fg=C_ACC,
            bg=C_PANEL,
            font=("Orbitron", 12, "bold")
        ).place(x=16, y=12)

        self.status_summary = tk.Label(
            self.chat_panel,
            text=f"Статус: {self.status_text}",
            fg=C_GREEN,
            bg=C_PANEL,
            font=("Segoe UI", 9, "bold")
        )
        self.status_summary.place(x=width - 150, y=15)

        self.log_frame = tk.Frame(self.chat_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.log_frame.place(x=16, y=44, width=width - 32, height=height - 98)

        self.log_text = tk.Text(
            self.log_frame,
            fg=C_TEXT, bg=C_BG,
            insertbackground=C_ACC,
            borderwidth=0,
            wrap="word",
            font=self.body_font,
            padx=10, pady=8,
            relief="flat",
            exportselection=True
        )
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")
        self.log_text.tag_config("you", foreground="#ffe3ae")
        self.log_text.tag_config("ai", foreground=C_ACC)
        self.log_text.tag_config("sys", foreground=C_ACC2)
        self.log_text.tag_config("err", foreground=C_RED)

        self._log_menu = tk.Menu(self.root, tearoff=0)
        self._log_menu.add_command(label="Copy", command=self._copy_log_selection)
        self._log_menu.add_command(label="Paste", command=self._paste_into_input)
        self._log_menu.add_separator()
        self._log_menu.add_command(label="Select All", command=self._select_all_log)
        self.log_text.bind("<Button-3>", self._show_log_context_menu)
        self.log_text.bind("<Control-c>", self._copy_log_selection)
        self.log_text.bind("<Control-a>", self._select_all_log)

        self._build_input_bar(self.chat_panel, width - 32, height - 42)
        self.write_log("СИСТЕМА: Чат включен. Введите команду ниже.")

    def _build_info_panel(self, width: int, height: int):
        tk.Label(
            self.right_panel,
            text="ИНФОРМАЦИЯ О СИСТЕМЕ",
            fg=C_ACC,
            bg=C_PANEL,
            font=("Orbitron", 12, "bold")
        ).place(x=16, y=12)

        tk.Label(
            self.right_panel,
            text="Состояние компьютера, погода по местоположению и быстрые сведения.",
            fg=C_SUBTLE,
            bg=C_PANEL,
            font=("Segoe UI", 8),
            wraplength=width - 32,
            justify="left"
        ).place(x=16, y=38)

        def card(y: int, title: str, h: int = 88):
            frame = tk.Frame(self.right_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
            frame.place(x=16, y=y, width=width - 32, height=h)
            tk.Label(frame, text=title, fg=C_ACC, bg=C_BG,
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(8, 3))
            return frame

        sys_card = card(74, "КОМПЬЮТЕР", 112)
        self.cpu_label = tk.Label(sys_card, text="Процессор: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9, "bold"))
        self.cpu_label.pack(anchor="w", padx=10)
        self.ram_label = tk.Label(sys_card, text="Память: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9, "bold"))
        self.ram_label.pack(anchor="w", padx=10)
        self.disk_label = tk.Label(sys_card, text="Диск: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9, "bold"))
        self.disk_label.pack(anchor="w", padx=10)
        self.uptime_label = tk.Label(sys_card, text="Время работы: --:--", fg=C_ACC2, bg=C_BG, font=("Segoe UI", 8))
        self.uptime_label.pack(anchor="w", padx=10, pady=(2, 0))

        host_card = card(196, "КОМПЬЮТЕР", 98)
        self.os_label = tk.Label(host_card, text=f"ОС: {platform.system()} {platform.release()}", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9))
        self.os_label.pack(anchor="w", padx=10)
        self.host_label = tk.Label(host_card, text=f"Имя ПК: {socket.gethostname()}", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9))
        self.host_label.pack(anchor="w", padx=10)
        self.battery_label = tk.Label(host_card, text="Батарея: --", fg=C_ACC2, bg=C_BG, font=("Segoe UI", 8))
        self.battery_label.pack(anchor="w", padx=10, pady=(2, 0))

        weather_card = card(304, "ПОГОДА", 104)
        self.location_value = tk.Label(weather_card, text="Местоположение: определяется...", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9), wraplength=width - 54, justify="left")
        self.location_value.pack(anchor="w", padx=10)
        self.weather_value = tk.Label(weather_card, text="Погода: загрузка...", fg=C_ACC2, bg=C_BG, font=("Segoe UI", 9), wraplength=width - 54, justify="left")
        self.weather_value.pack(anchor="w", padx=10, pady=(2, 0))
        self.weather_hint = tk.Label(weather_card, text="Определяется по публичному IP, если доступен интернет.", fg=C_SUBTLE, bg=C_BG, font=("Segoe UI", 8), wraplength=width - 54, justify="left")
        self.weather_hint.pack(anchor="w", padx=10, pady=(3, 0))

        net_card = card(420, "СЕТЬ", 72)
        self.network_label = tk.Label(net_card, text="Трафик: --", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9))
        self.network_label.pack(anchor="w", padx=10)
        self.connection_label = tk.Label(net_card, text="Соединения: --", fg=C_ACC2, bg=C_BG, font=("Segoe UI", 8))
        self.connection_label.pack(anchor="w", padx=10, pady=(2, 0))

        extra_card = card(504, "БЫСТРЫЙ СТАТУС", max(54, height - 520))
        self.quick_status_label = tk.Label(
            extra_card,
            text="Kali: готов при настройке SSH/WSL\nЯдро возможностей: доступно\nПредиктивная аналитика: доступна",
            fg=C_TEXT,
            bg=C_BG,
            font=("Segoe UI", 8),
            wraplength=width - 54,
            justify="left"
        )
        self.quick_status_label.pack(anchor="w", padx=10)

        self._refresh_system_stats()
        self._refresh_weather_location()

    def _build_left_panel(self):
        tk.Label(
            self.left_panel,
            text="МЕНЮ",
            bg=C_PANEL,
            fg=C_ACC,
            font=("Orbitron", 13, "bold")
        ).pack(anchor="nw", padx=16, pady=(16, 6))

        menu_frame = tk.Frame(self.left_panel, bg=C_PANEL, highlightbackground=C_MID, highlightthickness=1)
        menu_frame.pack(fill="x", padx=14, pady=(0, 10))

        menu_bar = tk.Frame(menu_frame, bg=C_PANEL)
        menu_bar.pack(fill="x", padx=12, pady=(10, 10))

        MENU_CATEGORIES = [
            ("HOME", "Главная"),
            ("CORE", "Ядро"),
            ("KALI", "Kali"),
            ("VISION", "Зрение"),
            ("LOG", "Журнал"),
            ("SETTINGS", "Настройки"),
        ]

        for key, label in MENU_CATEGORIES:
            btn = tk.Button(
                menu_bar,
                text=label,
                bg=C_PANEL2,
                fg=C_TEXT,
                activebackground=C_ACC,
                activeforeground=C_BG,
                relief="flat",
                cursor="hand2",
                font=("Segoe UI", 9, "bold"),
                command=lambda c=key: self._on_menu_button(c)
            )
            btn.pack(side="left", padx=4, pady=2, expand=True, fill="x")
            self.menu_buttons[key] = btn

        self.menu_status = tk.Label(
            self.left_panel,
            text="МЕНЮ: выбрана главная",
            fg=C_GREEN,
            bg=C_PANEL,
            font=("Segoe UI", 9)
        )
        self.menu_status.pack(anchor="w", padx=18, pady=(0, 10))

        self._on_menu_button("HOME")

        tk.Label(
            self.left_panel,
            text="СИСТЕМНАЯ СТАТИСТИКА",
            bg=C_PANEL,
            font=("Orbitron", 13, "bold")
        ).pack(anchor="nw", padx=16, pady=(8, 6))

        self.stats_frame = tk.Frame(self.left_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.stats_frame.pack(fill="x", padx=14, pady=8)

        self.cpu_label = tk.Label(self.stats_frame, text="Процессор: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10, "bold"))
        self.cpu_label.pack(anchor="w", padx=12, pady=(10, 2))
        self.ram_label = tk.Label(self.stats_frame, text="Память: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10, "bold"))
        self.ram_label.pack(anchor="w", padx=12, pady=2)
        self.disk_label = tk.Label(self.stats_frame, text="Диск: --%", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10, "bold"))
        self.disk_label.pack(anchor="w", padx=12, pady=2)
        self.uptime_label = tk.Label(self.stats_frame, text="Время работы: --:--:--", fg=C_ACC2, bg=C_BG, font=("Segoe UI", 9))
        self.uptime_label.pack(anchor="w", padx=12, pady=(6, 12))

        self.weather_frame = tk.Frame(self.left_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.weather_frame.pack(fill="x", padx=14, pady=8)
        tk.Label(self.weather_frame, text="ПОГОДА", fg=C_ACC, bg=C_BG, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
        self.weather_value = tk.Label(self.weather_frame, text="Clear · 24°C · 12 km/h", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10))
        self.weather_value.pack(anchor="w", padx=12, pady=(0, 10))

        self.camera_frame = tk.Frame(self.left_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.camera_frame.pack(fill="x", padx=14, pady=8)
        tk.Label(self.camera_frame, text="КАМЕРА", fg=C_ACC, bg=C_BG, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        self.camera_status = tk.Label(self.camera_frame, text="Камера ожидает — нажмите Камера для запуска.", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 9), wraplength=248, justify="left")
        self.camera_status.pack(anchor="w", padx=12, pady=(0, 8))

        self.uptime_card = tk.Frame(self.left_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.uptime_card.pack(fill="x", padx=14, pady=8)
        tk.Label(self.uptime_card, text="ВРЕМЯ РАБОТЫ", fg=C_ACC, bg=C_BG, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        self.uptime_detail = tk.Label(self.uptime_card, text="-- days, -- hours", fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10))
        self.uptime_detail.pack(anchor="w", padx=12, pady=(0, 10))

        self._refresh_system_stats()

    def _build_center_panel(self, width: int, height: int):
        tk.Label(
            self.center_panel,
            text="J.A.R.V.I.S MK85",
            fg=C_ACC,
            bg=C_BG,
            font=("Orbitron", 32, "bold")
        ).pack(pady=(28, 6))

        self.center_status_label = tk.Label(
            self.center_panel,
            text=self.status_text,
            fg=C_ACC2,
            bg=C_BG,
            font=("Segoe UI", 14, "bold")
        )
        self.center_status_label.pack()

        self.center_subtitle = tk.Label(
            self.center_panel,
            text="Янтарное ядро анализа угроз · адаптивные системы онлайн.",
            fg=C_SUBTLE,
            bg=C_BG,
            font=("Segoe UI", 10),
            wraplength=360,
            justify="center"
        )
        self.center_subtitle.pack(pady=(8, 0))

        self.sonar_info = tk.Label(
            self.center_panel,
            text="Network activity elevated. Monitoring authorized surfaces.",
            fg=C_GREEN,
            bg=C_BG,
            font=("Segoe UI", 10)
        )
        self.sonar_info.pack(pady=(10, 0))

        self.center_canvas_width = max(320, width - 40)
        self.center_canvas_height = min(400, height - 240)
        self.center_canvas = tk.Canvas(
            self.center_panel,
            width=self.center_canvas_width,
            height=self.center_canvas_height,
            bg="#020100",
            highlightthickness=0
        )
        self.center_canvas.pack(pady=(18, 0))

    def _refresh_system_stats(self):
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=0.2)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage('/').percent
            uptime = time.time() - psutil.boot_time()
            hours = int(uptime // 3600)
            minutes = int((uptime % 3600) // 60)
            days = int(hours // 24)
            if hasattr(self, "cpu_label"):
                self.cpu_label.configure(text=f"Процессор: {cpu:.0f}%")
            if hasattr(self, "ram_label"):
                self.ram_label.configure(text=f"Память: {ram:.0f}%")
            if hasattr(self, "disk_label"):
                self.disk_label.configure(text=f"Диск: {disk:.0f}%")
            if hasattr(self, "uptime_label"):
                self.uptime_label.configure(text=f"Время работы: {days}д {hours % 24:02d}ч {minutes:02d}м")
            if hasattr(self, "uptime_detail"):
                self.uptime_detail.configure(text=f"{days} days, {hours % 24} hours")
            if hasattr(self, "battery_label"):
                battery = psutil.sensors_battery()
                if battery:
                    plugged = "заряжается" if battery.power_plugged else "от батареи"
                    self.battery_label.configure(text=f"Батарея: {battery.percent:.0f}% ({plugged})")
                else:
                    self.battery_label.configure(text="Батарея: питание от сети / ПК")
            if hasattr(self, "network_label"):
                net = psutil.net_io_counters()
                up_mb = net.bytes_sent / 1024 / 1024
                down_mb = net.bytes_recv / 1024 / 1024
                self.network_label.configure(text=f"Трафик: ↑{up_mb:.1f}МБ ↓{down_mb:.1f}МБ")
            if hasattr(self, "connection_label"):
                try:
                    conns = [c for c in psutil.net_connections(kind="inet") if c.status == "ESTABLISHED"]
                    self.connection_label.configure(text=f"Соединения: {len(conns)} активных")
                except Exception:
                    self.connection_label.configure(text="Соединения: недоступно")
        except Exception:
            pass
        self.root.after(4000, self._refresh_system_stats)

    def _refresh_weather_location(self):
        def worker():
            location = "Местоположение: недоступно"
            weather = "Погода: недоступно"
            try:
                import requests
                geo = requests.get(
                    "http://ip-api.com/json/?fields=status,country,regionName,city,query",
                    timeout=4
                ).json()
                if geo.get("status") == "success":
                    city = geo.get("city") or geo.get("regionName") or geo.get("country") or ""
                    country = geo.get("country") or ""
                    ip = geo.get("query") or ""
                    location = f"Местоположение: {city}, {country}" if city else f"Местоположение: {country}"
                    if ip:
                        location += f" ({ip})"
                    if city:
                        wttr = requests.get(
                            f"https://wttr.in/{city}?format=%l:+%C,+%t,+wind+%w",
                            timeout=5
                        )
                        if wttr.ok and wttr.text.strip():
                            weather = "Погода: " + wttr.text.strip()
                else:
                    country = locale.getdefaultlocale()[0] or platform.system()
                    location = f"Местоположение: {country}"
            except Exception:
                location = "Местоположение: офлайн / неизвестно"
                weather = "Погода: подключите интернет для прогноза"

            def apply():
                if hasattr(self, "location_value"):
                    self.location_value.configure(text=location)
                if hasattr(self, "weather_value"):
                    self.weather_value.configure(text=weather)

            try:
                self.root.after(0, apply)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True, name="WeatherLocation").start()
        self.root.after(30 * 60 * 1000, self._refresh_weather_location)

    def _build_right_panel(self, width: int, height: int):
        tk.Label(
            self.right_panel,
            text="ЖУРНАЛ СООБЩЕНИЙ",
            fg=C_ACC,
            bg=C_PANEL,
            font=("Orbitron", 12, "bold")
        ).place(x=16, y=16)

        self.log_frame = tk.Frame(self.right_panel, bg=C_BG, highlightbackground=C_MID, highlightthickness=1)
        self.log_frame.place(x=16, y=52, width=width-32, height=height-120)

        self.log_text = tk.Text(
            self.log_frame,
            fg=C_TEXT, bg=C_BG,
            insertbackground=C_ACC,
            borderwidth=0,
            wrap="word",
            font=self.body_font,
            padx=10, pady=8,
            relief="flat",
            exportselection=True
        )
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")
        self.log_text.tag_config("you", foreground="#dce8ff")
        self.log_text.tag_config("ai", foreground=C_ACC)
        self.log_text.tag_config("sys", foreground=C_ACC2)
        self.log_text.tag_config("err", foreground=C_RED)

        self._log_menu = tk.Menu(self.root, tearoff=0)
        self._log_menu.add_command(label="Copy", command=self._copy_log_selection)
        self._log_menu.add_command(label="Paste", command=self._paste_into_input)
        self._log_menu.add_separator()
        self._log_menu.add_command(label="Select All", command=self._select_all_log)
        self.log_text.bind("<Button-3>", self._show_log_context_menu)
        self.log_text.bind("<Control-c>", self._copy_log_selection)
        self.log_text.bind("<Control-a>", self._select_all_log)

        self._build_input_bar(self.right_panel, width-32, height-52)

    def _build_input_bar(self, parent, width: int, y: int):
        self._input_var = tk.StringVar()
        send_w = 58

        self._input_entry = tk.Entry(
            parent,
            textvariable=self._input_var,
            fg=C_TEXT, bg=C_PANEL2,
            insertbackground=C_ACC,
            borderwidth=0,
            font=self.body_font,
            highlightthickness=0,
            relief="flat",
            justify="left",
            insertwidth=2,
            bd=0,
            state="normal"
        )
        self._input_entry.place(x=16, y=y, width=width - send_w - 28, height=34)
        self._input_entry.bind("<Return>", self._on_input_submit)
        self._input_entry.bind("<KP_Enter>", self._on_input_submit)
        self._input_entry.bind("<Button-3>", self._show_input_context_menu)
        self._input_entry.bind("<Control-v>", self._paste_into_input)
        self._input_entry.bind("<Control-a>", self._select_all_input)
        self._input_entry.focus_set()
        self._input_entry.configure(highlightbackground=C_MID, highlightcolor=C_ACC)

        send_btn = tk.Button(
            parent,
            text="ОК",
            fg=C_BG,
            bg=C_ACC,
            activeforeground=C_BG,
            activebackground=C_ACC2,
            font=("Segoe UI Semibold", 9),
            relief="flat",
            cursor="hand2",
            command=self._on_input_submit
        )
        send_btn.place(x=width - send_w, y=y, width=send_w, height=34)

        if hasattr(parent, 'bind'):
            self._input_entry.configure(state="normal")

        self._input_menu = tk.Menu(self.root, tearoff=0)
        self._input_menu.add_command(label="Paste", command=self._paste_into_input)
        self._input_menu.add_command(label="Select All", command=self._select_all_input)

    def _show_log_context_menu(self, event):
        try:
            self._log_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._log_menu.grab_release()
        return "break"

    def _show_input_context_menu(self, event):
        try:
            self._input_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._input_menu.grab_release()
        return "break"

    def _copy_log_selection(self, event=None):
        try:
            selection = self.log_text.selection_get()
            self.root.clipboard_clear()
            self.root.clipboard_append(selection)
        except Exception:
            pass
        return "break"

    def _paste_into_input(self, event=None):
        try:
            content = self.root.clipboard_get()
            if content is not None and self._input_entry:
                self._input_entry.insert(tk.INSERT, content)
        except Exception:
            pass
        return "break"

    def _select_all_log(self, event=None):
        try:
            self.log_text.tag_add("sel", "1.0", "end")
        except Exception:
            pass
        return "break"

    def _select_all_input(self, event=None):
        try:
            self._input_entry.select_range(0, tk.END)
            self._input_entry.icursor(tk.END)
        except Exception:
            pass
        return "break"

    def _toggle_camera(self):
        self.camera_active = not getattr(self, 'camera_active', False)
        state = "active" if self.camera_active else "idle"
        if hasattr(self, "camera_status"):
            ru_state = "активна" if state == "active" else "ожидает"
            self.camera_status.configure(text=f"Камера {ru_state}.")
        self.write_log(f"СИСТЕМА: Камера {'активна' if state == 'active' else 'ожидает'}.")

    def _toggle_mic(self):
        self._toggle_mute()

    def _toggle_mute(self):
        # flip mute state
        self.muted = not getattr(self, 'muted', False)
        # update UI state and visuals
        try:
            if self.muted:
                self.set_state("MUTED")
            else:
                # return to listening if appropriate
                self.set_state("LISTENING")
        except Exception:
            pass
        # update mic button visual if present
        mic_btn = self.bottom_buttons.get('микрофон') if hasattr(self, 'bottom_buttons') else None
        if mic_btn:
            new_color = C_MUTED if self.muted else C_ACC
            mic_btn.config(bg=new_color)
            mic_btn.bind("<Leave>", lambda e, b=mic_btn, c=new_color: b.config(bg=c))
        # log
        self.write_log(f"СИСТЕМА: Микрофон {'выключен' if self.muted else 'включен'}.")

    def _show_type_input(self):
        if hasattr(self, "_input_entry") and self._input_entry:
            try:
                self._input_entry.focus_set()
                self.write_log("СИСТЕМА: Поле ввода готово.")
                return
            except Exception:
                pass
        text = simpledialog.askstring("J.A.R.V.I.S MK85", "Команда:", parent=self.root)
        if not text:
            return
        self.write_log(f"Вы: {text}")
        if self.on_text_command:
            threading.Thread(
                target=self.on_text_command,
                args=(text,),
                daemon=True
            ).start()

    def _show_settings(self):
        settings_win = tk.Toplevel(self.root)
        settings_win.title("Настройки")
        settings_win.geometry("460x360")
        settings_win.configure(bg=C_BG)
        settings_win.resizable(False, False)

        tk.Label(settings_win, text="НАСТРОЙКИ СИСТЕМЫ", fg=C_ACC, bg=C_BG,
                 font=("Orbitron", 14, "bold")).pack(pady=(18, 6))
        tk.Label(settings_win, text="Поведение Жарвиса, API-доступ и слово активации.", fg=C_SUBTLE, bg=C_BG,
                 font=("Segoe UI", 10)).pack(pady=(0, 10))

        tk.Label(settings_win, text="Микрофон: {}".format("выключен" if self.muted else "активен"),
                 fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10)).pack(anchor="w", padx=24, pady=4)
        tk.Label(settings_win, text="Блокировка: {}".format("включена" if getattr(self, '_is_locked', False) else "снята"),
                 fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10)).pack(anchor="w", padx=24, pady=4)
        tk.Label(settings_win, text="Голосовая авторизация: {}".format("включена" if self._voice_auth_requested else "ожидает"),
                 fg=C_TEXT, bg=C_BG, font=("Segoe UI", 10)).pack(anchor="w", padx=24, pady=4)

        tk.Label(settings_win, text="Ключ Gemini API", fg=C_TEXT, bg=C_BG,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=24, pady=(14, 4))
        config_data = self._load_config()
        self._settings_gemini_entry = tk.Entry(settings_win, width=44,
                                               fg=C_TEXT, bg=C_PANEL, insertbackground=C_TEXT,
                                               borderwidth=0, font=("Segoe UI", 10), show="*")
        self._settings_gemini_entry.insert(0, config_data.get("gemini_api_key", ""))
        self._settings_gemini_entry.pack(padx=24, pady=(0, 8))

        tk.Label(settings_win, text="Слово активации", fg=C_TEXT, bg=C_BG,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 4))
        self._settings_wake_word_entry = tk.Entry(settings_win, width=44,
                                                  fg=C_TEXT, bg=C_PANEL, insertbackground=C_TEXT,
                                                  borderwidth=0, font=("Segoe UI", 10))
        self._settings_wake_word_entry.insert(0, config_data.get("wake_word", "жарвис"))
        self._settings_wake_word_entry.pack(padx=24, pady=(0, 8))

        tk.Label(settings_win, text="Операционная система", fg=C_TEXT, bg=C_BG,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 4))
        self._settings_os_var = tk.StringVar(value=config_data.get("os_system", self._detect_os()))
        os_menu = tk.OptionMenu(settings_win, self._settings_os_var, "windows", "mac", "linux")
        os_menu.configure(bg=C_PANEL, fg=C_TEXT, borderwidth=0, highlightthickness=0)
        os_menu.pack(anchor="w", padx=24, pady=(0, 12))

        save_frame = tk.Frame(settings_win, bg=C_BG)
        save_frame.pack(fill="x", padx=24, pady=(8, 0))

        self._settings_status = tk.Label(save_frame, text="", fg=C_GREEN, bg=C_BG, font=("Segoe UI", 10))
        self._settings_status.pack(side="left")

        tk.Button(save_frame, text="Сохранить",
                  fg=C_BG, bg=C_ACC, relief="flat", cursor="hand2",
                  command=self._save_settings).pack(side="right")

        tk.Button(settings_win, text="Закрыть",
                  fg=C_BG, bg=C_ACC, relief="flat", cursor="hand2",
                  command=settings_win.destroy).pack(pady=(16, 10))

    def _save_settings(self):
        gemini_key = self._settings_gemini_entry.get().strip()
        wake_word = self._settings_wake_word_entry.get().strip() or "жарвис"
        os_system = self._settings_os_var.get().strip() or self._detect_os()

        config = {
            "gemini_api_key": gemini_key,
            "os_system": os_system,
            "wake_word": wake_word,
        }
        self._save_config(config)
        self._settings_status.configure(text="Настройки сохранены.")
        self._api_key_ready = bool(gemini_key)

    def _create_bottom_buttons(self):
        btn_frame = tk.Frame(self.bottom_frame, bg=C_PANEL2)
        btn_frame.place(relx=0.5, rely=0.5, anchor="center")

        BUTTONS = [
            ("📷", "Камера", self._toggle_camera),
            ("🎤", "Микрофон", self._toggle_mic),
            ("⌨️", "Ввод", self._show_type_input),
            ("📚", "Функции", self._show_all_functions),
            ("🔒", "Замок", self.lock_jarvis),
            ("🔴", "KALI", self._show_kali_menu),
            ("⚙️", "Настройки", self._show_settings),
        ]

        for icon, label, cmd in BUTTONS:
            container = tk.Frame(btn_frame, bg=C_PANEL2)
            container.pack(side="left", padx=8)

            # default color logic
            default_color = COLORS["accent_red"] if label == "KALI" else (
                    COLORS["accent_orange"] if label == "Замок" else COLORS["bg_card"])

            # for the Mic button, reflect muted state
            if label == "Микрофон":
                color = C_MUTED if self.muted else C_ACC
            else:
                color = default_color

            btn = tk.Button(container, text=icon,
                            font=("Segoe UI", 18),
                            bg=color, fg=C_TEXT,
                            relief="flat", cursor="hand2",
                            width=3, height=1,
                            command=cmd)
            btn.pack()
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=C_ACC))
            btn.bind("<Leave>", lambda e, b=btn, c=color: b.config(bg=c))

            tk.Label(container, text=label,
                     font=("Segoe UI", 7),
                     bg=C_PANEL2,
                     fg=C_SUBTLE).pack()

            # store reference for later updates
            self.bottom_buttons[label.lower()] = btn

    def lock_jarvis(self):
        self._is_locked = True
        self._auth_locked = True
        self._pin_attempts = 0
        self.set_state("LOCKED")
        self._show_lock_screen()

    def _show_lock_screen(self):
        if hasattr(self, '_lock_frame') and self._lock_frame.winfo_exists():
            self._lock_frame.destroy()

        self._lock_frame = tk.Frame(self.root, bg=C_BG)
        self._lock_frame.place(relx=0, rely=0, relwidth=1, relheight=1)

        tk.Label(self._lock_frame, text="🔒", font=("Segoe UI", 72),
                 bg=C_BG, fg=C_ACC).pack(pady=(80, 20))

        tk.Label(self._lock_frame, text="J.A.R.V.I.S MK85  LOCKED",
                 font=("Orbitron", 24, "bold"),
                 bg=C_BG, fg=C_ACC).pack(pady=10)

        tk.Label(self._lock_frame, text="Enter PIN to unlock",
                 font=("Segoe UI", 12),
                 bg=C_BG, fg=C_SUBTLE).pack(pady=5)

        self._pin_var = tk.StringVar()
        pin_display = tk.Entry(self._lock_frame, textvariable=self._pin_var,
                               font=("Consolas", 24), width=8, justify="center",
                               bg=C_PANEL2, fg=C_ACC2,
                               show="●", bd=0, insertbackground=C_ACC2)
        pin_display.pack(pady=20)
        pin_display.focus_set()

        pad_frame = tk.Frame(self._lock_frame, bg=C_BG)
        pad_frame.pack(pady=10)
        buttons = [['1','2','3'], ['4','5','6'], ['7','8','9'], ['⌫','0','✓']]
        for row in buttons:
            row_frame = tk.Frame(pad_frame, bg=C_BG)
            row_frame.pack(pady=3)
            for btn in row:
                color = COLORS["accent_green"] if btn == '✓' else COLORS["accent_red"] if btn == '⌫' else COLORS["bg_card"]
                tk.Button(row_frame, text=btn, width=4, height=2,
                          font=("Consolas", 16, "bold"),
                          bg=color, fg=C_TEXT,
                          relief="flat", cursor="hand2",
                          command=lambda b=btn: self._pin_press(b)
                         ).pack(side="left", padx=5)

        pin_display.bind("<Return>", lambda e: self._check_pin())
        pin_display.bind("<BackSpace>", lambda e: self._pin_var.set(self._pin_var.get()[:-1]))

        self._pin_error_label = tk.Label(self._lock_frame, text="",
                                         font=("Segoe UI", 11),
                                         bg=C_BG, fg=C_RED)
        self._pin_error_label.pack(pady=5)

    def _pin_press(self, btn):
        if btn == '⌫':
            self._pin_var.set(self._pin_var.get()[:-1])
        elif btn == '✓':
            self._check_pin()
        else:
            current = self._pin_var.get()
            if len(current) < 6:
                self._pin_var.set(current + btn)

    def _check_pin(self):
        PIN = getattr(self, '_custom_pin', '1337')
        entered = self._pin_var.get()
        if entered == PIN:
            self._is_locked = False
            self._auth_locked = False
            if hasattr(self, '_lock_frame'):
                self._lock_frame.destroy()
            self.set_state("LISTENING")
            self.write_log("СИСТЕМА: Жарвис разблокирован.")
        else:
            self._pin_attempts = getattr(self, '_pin_attempts', 0) + 1
            self._pin_var.set("")
            if self._pin_attempts >= 3:
                self._pin_error_label.config(text="⚠️ Too many attempts. Wait 30s.")
                self.root.after(30000, lambda: self._pin_error_label.config(text=""))
            else:
                remaining = 3 - self._pin_attempts
                self._pin_error_label.config(text=f"❌ Wrong PIN. {remaining} attempts left.")

    def unlock_jarvis(self, pin: str) -> bool:
        PIN = getattr(self, '_custom_pin', '1337')
        if pin == PIN:
            self._is_locked = False
            self._auth_locked = False
            if hasattr(self, '_lock_frame'):
                self._lock_frame.destroy()
            self.set_state("LISTENING")
            return True
        return False

    def _show_all_functions(self):
        menu_win = tk.Toplevel(self.root)
        menu_win.title("ВСЕ ФУНКЦИИ JARVIS MK37")
        menu_win.configure(bg=C_BG)
        menu_win.geometry("780x580")
        menu_win.resizable(True, True)

        tk.Label(menu_win, text="ВСЕ ФУНКЦИИ JARVIS MK37",
                 font=("Orbitron", 16, "bold"),
                 bg=C_BG, fg=C_ACC).pack(pady=(15, 6))
        tk.Label(menu_win, text="Обновлено: июнь 2026 — 70+ инструментов",
                 font=("Segoe UI", 9), bg=C_BG, fg=C_SUBTLE).pack()
        tk.Frame(menu_win, bg=C_ACC, height=1).pack(fill="x", padx=20, pady=8)

        content_frame = tk.Frame(menu_win, bg=C_BG)
        content_frame.pack(padx=20, pady=8, fill="both", expand=True)

        scroll = tk.Scrollbar(content_frame)
        scroll.pack(side="right", fill="y")

        text = tk.Text(content_frame,
                       bg=C_PANEL2, fg=C_TEXT,
                       insertbackground=C_ACC,
                       wrap="word", relief="flat",
                       font=("Segoe UI", 10), padx=12, pady=12,
                       yscrollcommand=scroll.set)
        text.pack(fill="both", expand=True)
        scroll.config(command=text.yview)

        functions_doc = (
            "JARVIS MK37 — полный список возможностей\n\n"
            "=== ГОЛОС И ИНТЕРФЕЙС ===\n"
            "• Голос в реальном времени (Gemini Live), смена голоса, wake «Жарвис»\n"
            "• Камера, распознавание лица, блокировка PIN\n\n"
            "=== КОМПЬЮТЕР ===\n"
            "• open_app, computer_control, file_controller, desktop_control\n"
            "• process_manager, terminal_exec, computer_settings, autostart_manager\n\n"
            "=== ИНТЕРНЕТ И МЕДИА ===\n"
            "• browser_control, web_search, news_tracker, youtube_video\n"
            "• weather_report — реальная погода Open-Meteo (НОВОЕ)\n"
            "• flight_finder, music_recognition, send_message, reminder\n\n"
            "=== СЕТЬ И ЗАЩИТА (НОВОЕ) ===\n"
            "• network_guardian — скорость Wi-Fi, DNS, скан LAN, блок «нахлебников»\n"
            "• network_monitor — 24/7, ARP/DNS, новые устройства\n"
            "• security_monitor, cyber_threat_analysis, firewall_manager\n"
            "• intrusion_detect, live_monitor, packet_sniff\n\n"
            "=== KALI LINUX ===\n"
            "• kali_tool: nmap, hydra, sqlmap, nikto, gobuster, wfuzz, enum4linux\n"
            "• SSH на Kali VM (192.168.1.116) + авто-поиск IP в сети\n"
            "• osint_lookup, email_osint, username_hunt, google_dork, full_recon\n"
            "• shodan_scan, payload_gen, forensics, malware_analysis\n\n"
            "=== ПАМЯТЬ И ОБУЧЕНИЕ ===\n"
            "• save_memory, learning_companion, adaptive_learning\n"
            "• productivity_tracker, daily_planner, Dream Mode\n\n"
            "=== АНАЛИТИКА ===\n"
            "• predictive_analytics, project_inspector, finance_analysis\n"
            "• document_assistant, automation_manager, compute_core, capability_core\n\n"
            "=== УМНЫЙ ДОМ ===\n"
            "• gadget_control (MQTT), environment_automation, car_integration\n"
            "• vision_monitor, screen_process\n\n"
            "=== РАЗРАБОТКА ===\n"
            "• code_helper, dev_agent, auto_code, generate_script, engineering_design\n\n"
            "=== ПРИМЕРЫ ===\n"
            "«Какая погода в Ташкенте?» | «Проверь скорость интернета»\n"
            "«kali nmap -sV 192.168.1.1» | «Статус Kali»\n"
            "«Кто в моей сети?» | «Напомни завтра позвонить»"
        )
        text.insert("1.0", functions_doc)
        text.configure(state="disabled")

        tk.Button(menu_win, text="Закрыть",
                  fg=C_BG, bg=C_ACC, relief="flat", cursor="hand2",
                  font=("Segoe UI", 10, "bold"),
                  command=menu_win.destroy).pack(pady=(10, 14))

    def _show_kali_menu(self):
        menu_win = tk.Toplevel(self.root)
        menu_win.title("ОПЕРАЦИИ KALI LINUX")
        menu_win.configure(bg=C_BG)
        menu_win.geometry("700x420")
        menu_win.resizable(False, False)

        tk.Label(menu_win, text="🔴  ОПЕРАЦИИ KALI LINUX",
                 font=("Orbitron", 16, "bold"),
                 bg=C_BG, fg=C_RED).pack(pady=(15, 10))
        tk.Frame(menu_win, bg=C_RED, height=1).pack(fill="x", padx=20)

        grid_frame = tk.Frame(menu_win, bg=C_BG)
        grid_frame.pack(pady=15, padx=20, fill="both", expand=True)

        KALI_BUTTONS = [
            ("🗺️ NMAP",     "nmap",       "nmap",       "Target IP or hostname"),
            ("💧 HYDRA",    "hydra",      "hydra",      "Target IP:port (e.g. 192.168.1.1:22)"),
            ("💉 SQLMAP",   "sqlmap",     "sqlmap",     "Target URL (e.g. http://site.com/page?id=1)"),
            ("🕷️ NIKTO",    "nikto",      "nikto",      "Target URL or IP"),
            ("🔍 GOBUSTER", "gobuster",   "gobuster",   "Target URL"),
            ("👁️ OSINT",    "osint",      "osint_lookup","Цель: имя, email, домен, логин"),
            ("📡 RECON",    "recon",      "full_recon", "Цель: домен"),
            ("🔑 SHERLOCK", "sherlock",   "username_hunt","Юзернейм для поиска"),
            ("🌐 WHOIS",    "whois",      "terminal_exec","Доменное имя"),
            ("🛡️ DEFEND",   "firewall",   "firewall_manager","Действие: list_rules / block_ip / panic_mode"),
            ("📋 ENUM4LINUX","enum4linux", "kali_tool",  "IP-адрес для SMB"),
            ("🔎 DORK",     "dork",       "google_dork","Домен для доркинга"),
            ("🧱 FIREWALL", "fw_rules",   "firewall_manager","list_rules"),
            ("🕵️ IDS SCAN", "ids",        "intrusion_detect","Режим: scan"),
            ("💣 FUZZ",     "wfuzz",      "kali_tool",  "Цель: URL"),
            ("📦 PAYLOAD",  "payload",    "payload_gen","Тип: reverse_shell и т.д."),
            ("🔬 FULL SCAN","full_scan",  "full_recon", "Цель: домен"),
            ("✉️ EMAIL OSINT","email",    "email_osint","Email адрес"),
            ("📍 TRACK IP", "iptrack",    "terminal_exec","IP для трассировки"),
            ("❌ CLOSE",    "close",      None,          None),
        ]

        for i, (label, key, tool, hint) in enumerate(KALI_BUTTONS):
            row = i // 5
            col = i % 5
            is_close = tool is None

            def make_cmd(t=tool, h=hint, lb=label):
                def cmd():
                    menu_win.destroy()
                    if t is None:
                        return
                    self._kali_input_dialog(lb, t, h)
                return cmd

            color = C_RED if is_close else C_PANEL2
            btn = tk.Button(grid_frame, text=label,
                            font=("Segoe UI", 9, "bold"),
                            bg=color, fg=C_TEXT,
                            relief="flat", cursor="hand2",
                            width=12, height=2,
                            command=make_cmd())
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=C_ACC))
            btn.bind("<Leave>", lambda e, b=btn, c=color: b.config(bg=c))

    def _kali_input_dialog(self, operation: str, tool: str, hint: str):
        dialog = tk.Toplevel(self.root)
        dialog.title(f"JARVIS — {operation}")
        dialog.configure(bg=C_BG)
        dialog.geometry("480x280")
        dialog.resizable(False, False)

        tk.Label(dialog, text=f"⚡ {operation}",
                 font=("Orbitron", 14, "bold"),
                 bg=C_BG, fg=C_ACC2).pack(pady=(20, 5))

        tk.Label(dialog, text=f"Hint: {hint}",
                 font=("Segoe UI", 9),
                 bg=C_BG, fg=C_SUBTLE).pack()

        tk.Frame(dialog, bg=C_MID, height=1).pack(fill="x", padx=20, pady=10)

        tk.Label(dialog, text="Цель / Параметры:",
                 font=("Segoe UI", 10),
                 bg=C_BG, fg=C_TEXT).pack(anchor="w", padx=30)

        input_var = tk.StringVar()
        entry = tk.Entry(dialog, textvariable=input_var,
                         font=("Consolas", 12), width=38,
                         bg=C_PANEL2, fg=C_ACC2,
                         insertbackground=C_ACC2, bd=0)
        entry.pack(pady=8, padx=30)
        entry.focus_set()

        options_frame = tk.Frame(dialog, bg=C_BG)
        options_frame.pack(pady=5)

        tk.Label(options_frame, text="Опции (необязательно):",
                 font=("Segoe UI", 9),
                 bg=C_BG, fg=C_SUBTLE).pack(side="left")
        opts_var = tk.StringVar()
        tk.Entry(options_frame, textvariable=opts_var,
                 font=("Consolas", 10), width=20,
                 bg=C_PANEL2, fg=C_TEXT,
                 insertbackground=C_ACC2, bd=0).pack(side="left", padx=5)

        _KALI_DIRECT = {
            "nmap": lambda t, o: f"kali nmap -sV -sC {o} {t}".strip(),
            "hydra": lambda t, o: f"kali hydra {o} {t}".strip(),
            "sqlmap": lambda t, o: f"kali sqlmap -u {t} {o} --batch".strip(),
            "nikto": lambda t, o: f"kali nikto -h {t} {o}".strip(),
            "gobuster": lambda t, o: f"kali gobuster dir -u {t} {o}".strip(),
            "enum4linux": lambda t, o: f"kali enum4linux {o} {t}".strip(),
            "wfuzz": lambda t, o: f"kali wfuzz -c {o} {t}".strip(),
        }

        def execute():
            target = input_var.get().strip()
            options = opts_var.get().strip()
            if not target:
                return
            dialog.destroy()
            if tool == "terminal_exec":
                cmd = f"Jarvis, run terminal command: {operation.lower()} {target} {options}".strip()
            elif tool == "osint_lookup":
                cmd = f"Jarvis, run OSINT on {target} with depth standard"
            elif tool == "username_hunt":
                cmd = f"Jarvis, hunt username {target} on all platforms"
            elif tool == "full_recon":
                cmd = f"Jarvis, run full recon on domain {target}"
            elif tool == "google_dork":
                cmd = f"Jarvis, run google dork on {target} for all types"
            elif tool == "email_osint":
                cmd = f"Jarvis, run email OSINT on {target}"
            elif tool == "firewall_manager":
                cmd = f"Jarvis, firewall action {target}"
            elif tool == "intrusion_detect":
                cmd = f"Jarvis, run IDS scan"
            elif tool == "payload_gen":
                cmd = f"Jarvis, generate {target} payload"
            elif tool in _KALI_DIRECT:
                cmd = _KALI_DIRECT[tool](target, options)
            else:
                cmd = f"kali {tool} {target} {options}".strip()

            self.write_log(f"KALI CMD: {cmd}")
            if hasattr(self, 'on_text_command') and self.on_text_command:
                threading.Thread(
                    target=self.on_text_command,
                    args=(cmd,),
                    daemon=True,
                ).start()

        tk.Button(dialog, text="⚡  EXECUTE",
                  font=("Orbitron", 12, "bold"),
                  bg=C_ACC, fg=C_BG,
                  relief="flat", cursor="hand2",
                  command=execute, width=20, height=1).pack(pady=15)

        entry.bind("<Return>", lambda e: execute())

    def _on_input_submit(self, event=None):
        text = self._input_var.get().strip()
        if not text:
            return
        self._input_var.set("")
        self.set_state("PROCESSING")
        self.write_log(f"You: {text}")
        if hasattr(self, "on_text_command") and self.on_text_command:
            threading.Thread(
                target=self.on_text_command,
                args=(text,),
                daemon=True
            ).start()

    def set_state(self, state: str):
        self._jarvis_state = state
        if state == "MUTED":
            self.status_text = "MUTED"
            self.speaking    = False
        elif state == "SPEAKING":
            self.status_text = "SPEAKING"
            self.speaking    = True
        elif state == "THINKING":
            self.status_text = "THINKING"
            self.speaking    = False
        elif state == "LISTENING":
            self.status_text = "LISTENING"
            self.speaking    = False
        elif state == "PROCESSING":
            self.status_text = "PROCESSING"
            self.speaking    = False
        elif state == "LOCKED":
            self.status_text = "LOCKED"
            self.speaking    = False
        else:
            self.status_text = "ONLINE"
            self.speaking    = False
        self._update_status_summary()
        if hasattr(self, 'center_status_label'):
            self.center_status_label.configure(text=self.status_text)

    def _update_status_summary(self):
        if hasattr(self, 'status_summary'):
            mode_map = {
                "MUTED": "ЗВУК ВЫКЛ",
                "SPEAKING": "ГОВОРИТ",
                "THINKING": "ДУМАЕТ",
                "PROCESSING": "ОБРАБОТКА",
                "LISTENING": "СЛУШАЕТ",
                "ONLINE": "ОНЛАЙН",
                "LOCKED": "ЗАБЛОКИРОВАН",
            }
            mode = "ЗВУК ВЫКЛ" if self.muted else mode_map.get(self.status_text, self.status_text)
            status_color = C_MUTED if self.muted else (C_ACC2 if self._jarvis_state in ["THINKING", "PROCESSING"] else C_GREEN if self._jarvis_state == "LISTENING" else C_PRI)
            self.status_summary.configure(text=f"Статус: {mode}", fg=status_color)

    def _on_global_keypress(self, event):
        key = getattr(event, 'keysym', '') or getattr(event, 'char', '')
        if not key:
            return
        key = str(key).upper()
        if key == 'SPACE':
            key = 'SPACE'
        elif key in ('RETURN', 'KP_ENTER'):
            key = 'ENTER'
        elif key == 'ESCAPE':
            key = 'ESC'
        elif key == 'BRACKETLEFT':
            key = '['
        elif key == 'BRACKETRIGHT':
            key = ']'
        self.last_key = key
        self.key_pressed = True
        self.key_fade_target = 255.0
        if key and key not in self.key_history:
            self.key_history.insert(0, key)
            self.key_history = self.key_history[:5]

    def _on_global_keyrelease(self, event):
        self.key_pressed = False
        self.key_fade_target = 0.0

    def _load_face(self, path):
        FW = self.FACE_SZ
        try:
            img  = Image.open(path).convert("RGBA").resize((FW, FW), Image.LANCZOS)
            mask = Image.new("L", (FW, FW), 0)
            ImageDraw.Draw(mask).ellipse((2, 2, FW - 2, FW - 2), fill=255)
            img.putalpha(mask)
            self._face_pil = img
            self._has_face = True
        except Exception:
            self._has_face = False

    @staticmethod
    def _ac(r, g, b, a):
        f = a / 255.0
        return f"#{int(r*f):02x}{int(g*f):02x}{int(b*f):02x}"

    def _get_language_label(self) -> str:
        try:
            loc = locale.getdefaultlocale()[0] or ""
            return loc.split("_")[0].upper() if loc else "RU"
        except Exception:
            return "RU"

    def _get_battery_status(self) -> str:
        try:
            import psutil
            battery = psutil.sensors_battery()
            if battery is None:
                return "AC"
            label = f"{int(battery.percent)}%"
            if battery.power_plugged:
                label += "⚡"
            return label
        except Exception:
            return "N/A"

    def _hud_motion_active(self) -> bool:
        return self._jarvis_state in ("SPEAKING", "THINKING", "PROCESSING") or self.is_typing

    def _animate(self):
        self.tick += 1
        t   = self.tick
        now = time.time()
        active_motion = self._hud_motion_active()

        if now - self.last_t > (0.14 if active_motion else 0.55):
            if self.speaking:
                self.target_scale = random.uniform(1.05, 1.11)
                self.target_halo  = random.uniform(138, 182)
            elif self._jarvis_state in ("THINKING", "PROCESSING") or self.is_typing:
                self.target_scale = random.uniform(1.025, 1.065)
                self.target_halo  = random.uniform(92, 136)
            elif self.muted:
                self.target_scale = random.uniform(0.998, 1.001)
                self.target_halo  = random.uniform(20, 32)
            else:
                self.target_scale = random.uniform(1.001, 1.007)
                self.target_halo  = random.uniform(50, 68)
            self.last_t = now

        sp = 0.35 if active_motion else 0.16
        self.scale  += (self.target_scale - self.scale) * sp
        self.halo_a += (self.target_halo  - self.halo_a) * sp

        ring_speeds = [1.2, -0.8, 1.9] if self.speaking else ([0.95, -0.62, 1.45] if active_motion else [0.5, -0.3, 0.82])
        for i, spd in enumerate(ring_speeds):
            self.rings_spin[i] = (self.rings_spin[i] + spd) % 360

        self.scan_angle  = (self.scan_angle  + (2.8 if self.speaking else 2.15 if active_motion else 1.2)) % 360
        self.scan2_angle = (self.scan2_angle + (-1.7 if self.speaking else -1.22 if active_motion else -0.68)) % 360
        self.speak_phase = (self.speak_phase + (6.4 if self.speaking else 3.8 if active_motion else 1.2)) % 360
        target_intensity = 1.0 if self.speaking else 0.62 if active_motion else 0.18
        self.speak_intensity += (target_intensity - self.speak_intensity) * 0.12

        self.key_fade += (self.key_fade_target - self.key_fade) * 0.18
        self.key_fade = max(0.0, min(255.0, self.key_fade))

        pspd  = 3.8 if self.speaking else 2.7 if active_motion else 1.8
        limit = self.FACE_SZ * 0.72
        new_p = [r + pspd for r in self.pulse_r if r + pspd < limit]
        if len(new_p) < 3 and random.random() < (0.06 if self.speaking else 0.044 if active_motion else 0.022):
            new_p.append(0.0)
        self.pulse_r = new_p

        if t % 40 == 0:
            self.status_blink = not self.status_blink

        self._draw()
        self.root.after(16, self._animate)

    def _draw(self):
        c    = self.bg
        W, H = self.W, self.H
        t    = self.tick
        c.delete("all")

        c.create_rectangle(0, 0, W, H, fill="#020100", outline="")
        cx = getattr(self, "HUD_CX", W // 2)
        cy = getattr(self, "HUD_CY", int(H * 0.45))
        r = getattr(self, "HUD_R", min(W, H) // 4)
        active_motion = self._hud_motion_active()
        r = int(r * max(0.98, min(1.08, self.scale)))
        frame = "#6f3b10"
        dim = "#2a1405"
        glow = "#ff9c2e"
        hot = "#ffd37a"

        # Outer cinematic HUD frame.
        c.create_line(70, 46, W * 0.58, 46, fill=frame, width=3)
        c.create_line(70, 50, W * 0.19, 50, fill="#c07a30", width=5)
        c.create_rectangle(W * 0.58, 34, W * 0.68, 55, outline=frame, fill="#1a0d03")
        c.create_rectangle(W * 0.68, 34, W * 0.76, 55, outline=frame, fill="#050200")
        c.create_line(36, H * 0.22, W * 0.25, H * 0.22, fill=frame, width=2)
        c.create_line(36, H * 0.22, 36, H * 0.68, fill=dim, width=1)
        c.create_line(W - 38, 36, W - 38, H * 0.72, fill=frame, width=2)
        c.create_line(W - 28, 78, W - 28, H * 0.58, fill=dim, width=1)
        c.create_line(46, H - 42, W * 0.49, H - 42, fill=frame, width=3)
        c.create_line(W * 0.58, H - 42, W - 90, H - 42, fill=frame, width=3)

        # Subtle black glass disc behind the energy core.
        for i in range(6, 0, -1):
            rr = int(r * 1.05 * i / 6)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline=self._ac(255, 160, 55, 10 + i * 8), width=1)
        for pulse in self.pulse_r:
            alpha = max(10, int(self.halo_a * (1.0 - pulse / max(1, self.FACE_SZ * 0.72))))
            rr = int(r * 0.18 + pulse)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline=self._ac(255, 185, 70, alpha), width=1)

        phase = self.scan_angle
        ring_specs = [
            (1.00, 3, 42, 22, self.rings_spin[0]),
            (0.86, 2, 30, 26, self.rings_spin[1]),
            (0.68, 2, 22, 30, self.rings_spin[2]),
            (0.48, 1, 16, 36, -phase * 2.3),
        ]
        for scale, width, extent, step, base in ring_specs:
            rr = int(r * scale)
            for a in range(0, 360, step):
                alpha = 72 + int(55 * math.sin(math.radians(a + t * 2)))
                c.create_arc(
                    cx - rr, cy - rr, cx + rr, cy + rr,
                    start=(base + a) % 360,
                    extent=extent,
                    outline=self._ac(255, 158, 45, max(36, alpha)),
                    width=width,
                    style="arc",
                )

        # Animated network traces. Deterministic math keeps it live without noisy flicker.
        trace_speed = 0.86 if active_motion else 0.5
        for i in range(150):
            a = math.radians((i * 29 + t * (trace_speed + (i % 6) * 0.05)) % 360)
            wobble = math.sin(math.radians(self.speak_phase + t * (2.4 if active_motion else 1.4) + i * 17))
            r1 = r * (0.16 + (i % 19) / 32)
            r2 = r * (0.38 + (i % 31) / 38)
            x1 = cx + math.cos(a) * r1 + math.sin(i) * 8
            y1 = cy + math.sin(a * 1.08) * r1 * 0.78
            x2 = cx + math.cos(a + wobble * 0.22) * r2
            y2 = cy + math.sin(a * 1.03 + wobble * 0.12) * r2 * 0.72
            color = hot if i % 17 == 0 else glow if i % 3 == 0 else "#8a4513"
            c.create_line(x1, y1, x2, y2, fill=color, width=1)
            if i % 11 == 0:
                c.create_oval(x2 - 1, y2 - 1, x2 + 1, y2 + 1, fill=hot, outline="")

        # Bright core swirl.
        core_r = max(20, int(r * (0.16 + self.speak_intensity * 0.035)))
        for i in range(12, 0, -1):
            rr = int(core_r * i / 12)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          fill=self._ac(255, 200, 105, 28 + i * 12), outline="")
        for i in range(52):
            a = math.radians(self.speak_phase * 2.2 + phase * 1.4 + i * 16)
            rr = core_r + i * 2.1
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a * 0.84) * rr * 0.42
            c.create_line(cx, cy, x, y, fill=self._ac(255, 218, 130, 130), width=1)

        scan_y = cy + math.sin(math.radians(self.scan2_angle * 2.2)) * r * (0.18 if active_motion else 0.12)
        c.create_line(cx - r * 0.78, scan_y, cx + r * 0.86, scan_y + 4,
                      fill=self._ac(255, 226, 150, 180), width=2)
        c.create_line(cx - r * 0.16, cy - r * 0.01, cx + r * 0.44, cy + r * 0.09,
                      fill="#fff0b8", width=2)

        # Status overlay: live, not a static image.
        if self.muted:
            stat = "ЗВУК ВЫКЛ"
            sc = C_MUTED
        elif self.speaking:
            stat = "ГОВОРИТ"
            sc = hot
        else:
            stat = {
                "LISTENING": "СЛУШАЕТ",
                "THINKING": "ДУМАЕТ",
                "PROCESSING": "ОБРАБОТКА",
                "ONLINE": "ОНЛАЙН",
                "LOCKED": "ЗАБЛОКИРОВАН",
            }.get(self.status_text, self.status_text)
            sc = C_GREEN if self._jarvis_state == "LISTENING" else C_ACC2

        c.create_text(cx, 86, text=SYSTEM_NAME, fill=hot,
                      font=("Courier", 18, "bold"))
        c.create_text(cx, 112, text=f"{MODEL_BADGE}  |  {stat}",
                      fill=sc, font=("Courier", 10, "bold"))
        c.create_text(W - 58, H - 70, text="ЖИВОЙ HUD MK85", fill=C_SUBTLE,
                      font=("Courier", 8, "bold"), anchor="e")

        # Mini radar in the lower-right corner.
        mr = 28
        mx = W - 70
        my = H - 88
        c.create_oval(mx - mr, my - mr, mx + mr, my + mr, outline=frame, width=1)
        c.create_oval(mx - 10, my - 10, mx + 10, my + 10, outline=glow, width=1)
        sweep = math.radians((t * 3.2) % 360)
        c.create_line(mx, my, mx + math.cos(sweep) * mr, my + math.sin(sweep) * mr,
                      fill=hot, width=1)

    def _draw_center_canvas(self):
        c = self.center_canvas
        cw = self.center_canvas_width
        ch = self.center_canvas_height
        t = self.tick
        c.delete("all")

        c.create_rectangle(0, 0, cw, ch, fill="#020100", outline="")

        # Thin amber HUD frame, matching the cinematic reference image.
        frame = "#6f3b10"
        glow = "#ff9c2e"
        hot = "#ffd37a"
        dim = "#2a1405"
        c.create_line(14, 18, cw * 0.42, 18, fill=frame, width=2)
        c.create_line(cw * 0.58, 18, cw - 18, 18, fill=frame, width=2)
        c.create_rectangle(cw * 0.43, 10, cw * 0.55, 24, outline=frame, fill="#1a0d03")
        c.create_rectangle(cw * 0.56, 10, cw * 0.70, 24, outline=frame, fill="#050200")
        c.create_line(18, ch * 0.20, 18, ch * 0.80, fill=dim, width=1)
        c.create_line(cw - 18, ch * 0.10, cw - 18, ch * 0.86, fill=frame, width=1)
        c.create_line(22, ch - 18, cw * 0.46, ch - 18, fill=frame, width=2)
        c.create_line(cw * 0.55, ch - 18, cw - 70, ch - 18, fill=frame, width=2)

        for x in range(0, cw, 28):
            c.create_rectangle(x, ch - 10, x + 5, ch - 9, fill=dim, outline="")
        for y in range(0, ch, 26):
            c.create_rectangle(cw - 8, y, cw - 6, y + 10, fill=dim, outline="")

        cx = cw // 2
        cy = int(ch * 0.48)
        base_r = int(min(cw, ch) * 0.34)
        phase = (t * 0.9) % 360

        # Outer translucent halo bands.
        for i, scale in enumerate([1.22, 1.07, 0.92, 0.76]):
            r = int(base_r * scale)
            color = self._ac(255, 150, 46, 32 + i * 18)
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=1)

        # Fragmented rotating rings.
        ring_specs = [
            (1.08, 2, 34, 16, phase),
            (0.94, 2, 26, 22, -phase * 1.35),
            (0.72, 1, 18, 28, phase * 1.9),
            (0.54, 1, 12, 34, -phase * 2.2),
        ]
        for scale, width, extent, step, start_base in ring_specs:
            r = int(base_r * scale)
            for a in range(0, 360, step):
                alpha = 70 + int(55 * math.sin(math.radians(a + t * 2)))
                c.create_arc(
                    cx - r, cy - r, cx + r, cy + r,
                    start=(start_base + a) % 360,
                    extent=extent,
                    outline=self._ac(255, 158, 45, max(36, alpha)),
                    width=width,
                    style="arc",
                )

        # Dense data traces, giving the central sphere the fiery network texture.
        for i in range(120):
            a = math.radians((i * 37 + t * (0.45 + (i % 5) * 0.05)) % 360)
            wobble = math.sin(math.radians(t * 2 + i * 17))
            r1 = base_r * (0.18 + (i % 17) / 24)
            r2 = base_r * (0.36 + (i % 23) / 26)
            x1 = cx + math.cos(a) * r1 + math.sin(i) * 5
            y1 = cy + math.sin(a * 1.12) * r1 * 0.82
            x2 = cx + math.cos(a + wobble * 0.18) * r2
            y2 = cy + math.sin(a * 1.06 + wobble * 0.12) * r2 * 0.78
            color = hot if i % 13 == 0 else glow if i % 3 == 0 else "#8a4513"
            c.create_line(x1, y1, x2, y2, fill=color, width=1)
            if i % 9 == 0:
                c.create_oval(x2 - 1, y2 - 1, x2 + 1, y2 + 1, fill=hot, outline="")

        # Bright asymmetric core swirl.
        core_r = max(18, int(base_r * 0.17))
        for i in range(10, 0, -1):
            r = int(core_r * i / 10)
            c.create_oval(cx - r, cy - r, cx + r, cy + r,
                          fill=self._ac(255, 195, 95, 35 + i * 13), outline="")
        for i in range(42):
            a = math.radians(phase * 2.7 + i * 19)
            r = core_r + i * 1.9
            x = cx + math.cos(a) * r
            y = cy + math.sin(a * 0.85) * r * 0.46
            c.create_line(cx, cy, x, y, fill=self._ac(255, 213, 120, 135), width=1)

        # Horizontal scan slash through the core.
        scan_y = cy + math.sin(math.radians(t * 2.5)) * base_r * 0.16
        c.create_line(cx - base_r * 0.72, scan_y, cx + base_r * 0.82, scan_y + 4,
                      fill=self._ac(255, 218, 130, 180), width=2)
        c.create_line(cx - base_r * 0.18, cy - base_r * 0.02,
                      cx + base_r * 0.42, cy + base_r * 0.10,
                      fill="#fff0b8", width=2)

        # Side brackets and telemetry marks around the sphere.
        left = cx - int(base_r * 1.18)
        right = cx + int(base_r * 1.18)
        top = cy - int(base_r * 0.92)
        bottom = cy + int(base_r * 0.92)
        c.create_line(left, top, left + 44, top, fill=frame, width=1)
        c.create_line(left, top, left, top + 48, fill=frame, width=1)
        c.create_line(right, top, right - 44, top, fill=frame, width=1)
        c.create_line(right, top, right, top + 48, fill=frame, width=1)
        c.create_line(left, bottom, left + 44, bottom, fill=frame, width=1)
        c.create_line(right, bottom, right - 44, bottom, fill=frame, width=1)

        status = "КОНТРОЛЬ УГРОЗ" if self._jarvis_state in ("PROCESSING", "THINKING") else "КОНТРОЛЬ СЕТИ"
        c.create_text(26, ch - 30, text=status, fill=C_SUBTLE, anchor="w",
                      font=("Courier", 8, "bold"))
        c.create_text(cw - 80, ch - 30, text="MK85 HUD", fill=C_SUBTLE, anchor="e",
                      font=("Courier", 8, "bold"))

        # Mini radar in the lower-right corner, like the small circular element in the reference.
        mr = 22
        mx = cw - 42
        my = ch - 44
        c.create_oval(mx - mr, my - mr, mx + mr, my + mr, outline=frame, width=1)
        c.create_oval(mx - 8, my - 8, mx + 8, my + 8, outline=glow, width=1)
        sweep = math.radians((t * 3.2) % 360)
        c.create_line(mx, my, mx + math.cos(sweep) * mr, my + math.sin(sweep) * mr,
                      fill=hot, width=1)
        for i in range(6):
            a = math.radians(i * 60 + t)
            px = mx + math.cos(a) * (10 + i % 3 * 4)
            py = my + math.sin(a) * (10 + i % 3 * 4)
            c.create_oval(px - 1, py - 1, px + 1, py + 1, fill=glow, outline="")

    def write_log(self, text: str):
        try:
            print(text, flush=True)
        except Exception:
            pass
        if not hasattr(self, "log_text") or self.log_text is None:
            return
        self.typing_queue.append(text)
        tl = text.lower()
        if tl.startswith("you:"):
            self.set_state("PROCESSING")
        elif tl.startswith("jarvis:") or tl.startswith("ai:"):
            self.set_state("SPEAKING")
        if not self.is_typing:
            self._start_typing()

    def _start_typing(self):
        if not self.typing_queue:
            self.is_typing = False
            if not self.speaking and not self.muted:
                self.set_state("LISTENING")
            return
        if not hasattr(self, "log_text") or self.log_text is None:
            self.root.after(50, self._start_typing)
            return
        self.is_typing = True
        text = self.typing_queue.popleft()
        tl   = text.lower()
        if tl.startswith("you:"):
            tag = "you"
        elif tl.startswith("jarvis:") or tl.startswith("ai:"):
            tag = "ai"
        elif tl.startswith("err:") or "error" in tl or "failed" in tl:
            tag = "err"
        else:
            tag = "sys"
        self.log_text.configure(state="normal")
        self._type_char(text, 0, tag)

    def _type_char(self, text, i, tag):
        if i < len(text):
            self.log_text.insert(tk.END, text[i], tag)
            self.log_text.see(tk.END)
            self.root.after(8, self._type_char, text, i + 1, tag)
        else:
            self.log_text.insert(tk.END, "\n")
            self.log_text.configure(state="disabled")
            self.root.after(25, self._start_typing)

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")

    def _api_keys_exist(self) -> bool:
        if not API_FILE.exists():
            return False
        try:
            data = json.loads(API_FILE.read_text(encoding="utf-8"))
            return bool(data.get("gemini_api_key")) and bool(data.get("os_system"))
        except Exception:
            return False

    def _load_config(self) -> dict:
        if not API_FILE.exists():
            return {
                "gemini_api_key": "",
                "os_system": self._detect_os(),
                "wake_word": "жарвис",
            }
        try:
            data = json.loads(API_FILE.read_text(encoding="utf-8"))
            return {
                "gemini_api_key": data.get("gemini_api_key", ""),
                "os_system": data.get("os_system", self._detect_os()),
                "wake_word": data.get("wake_word", "жарвис"),
            }
        except Exception:
            return {
                "gemini_api_key": "",
                "os_system": self._detect_os(),
                "wake_word": "жарвис",
            }

    def _save_config(self, config: dict) -> None:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(API_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def wait_for_api_key(self):
        while not self._api_key_ready:
            time.sleep(0.1)

    @staticmethod
    def _detect_os() -> str:
        s = platform.system().lower()
        if s == "darwin":
            return "mac"
        if s == "windows":
            return "windows"
        return "linux"

    def _show_setup_ui(self):
        detected = self._detect_os()

        self._selected_os = tk.StringVar(value=detected)

        self.setup_frame = tk.Frame(
            self.root, bg="#00080d",
            highlightbackground=C_PRI, highlightthickness=1
        )
        self.setup_frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            self.setup_frame,
            text="◈  INITIALISATION REQUIRED",
            fg=C_PRI, bg="#00080d",
            font=("Courier", 13, "bold")
        ).pack(pady=(18, 2))

        tk.Label(
            self.setup_frame,
            text="Configure J.A.R.V.I.S. before first boot.",
            fg=C_MID, bg="#00080d",
            font=("Courier", 9)
        ).pack(pady=(0, 14))

        tk.Label(
            self.setup_frame,
            text="GEMINI API KEY",
            fg=C_DIM, bg="#00080d",
            font=("Courier", 9)
        ).pack(pady=(0, 2))

        self.gemini_entry = tk.Entry(
            self.setup_frame, width=52,
            fg=C_TEXT, bg="#000d12",
            insertbackground=C_TEXT,
            borderwidth=0, font=("Courier", 10), show="*"
        )
        self.gemini_entry.pack(pady=(0, 18))

        sep_frame = tk.Frame(self.setup_frame, bg="#00080d")
        sep_frame.pack(fill="x", padx=24, pady=(0, 12))
        tk.Frame(sep_frame, bg=C_DIM, height=1).pack(fill="x")

        tk.Label(
            self.setup_frame,
            text="SELECT OPERATING SYSTEM",
            fg=C_DIM, bg="#00080d",
            font=("Courier", 9)
        ).pack(pady=(0, 4))

        detect_label = {
            "windows": "Windows",
            "mac":     "macOS",
            "linux":   "Linux",
        }.get(detected, detected.capitalize())

        tk.Label(
            self.setup_frame,
            text=f"AUTO-DETECTED: {detect_label}",
            fg=C_ACC2, bg="#00080d",
            font=("Courier", 8)
        ).pack(pady=(0, 8))

        os_btn_frame = tk.Frame(self.setup_frame, bg="#00080d")
        os_btn_frame.pack(pady=(0, 18))

        os_options = [
            ("windows", "⊞  WINDOWS"),
            ("mac",     "  macOS"),
            ("linux",   "🐧  LINUX"),
        ]

        self._os_buttons = {}
        for os_key, os_label in os_options:
            btn = tk.Button(
                os_btn_frame,
                text=os_label,
                width=13,
                font=("Courier", 10, "bold"),
                borderwidth=0,
                cursor="hand2",
                pady=7,
                command=lambda k=os_key: self._select_os(k)
            )
            btn.pack(side="left", padx=6)
            self._os_buttons[os_key] = btn

        self._select_os(detected)

        sep_frame2 = tk.Frame(self.setup_frame, bg="#00080d")
        sep_frame2.pack(fill="x", padx=24, pady=(0, 14))
        tk.Frame(sep_frame2, bg=C_DIM, height=1).pack(fill="x")

        tk.Button(
            self.setup_frame,
            text="▸  INITIALISE SYSTEMS",
            command=self._save_api_keys,
            bg=C_BG, fg=C_PRI,
            activebackground="#003344",
            font=("Courier", 10),
            borderwidth=0, pady=8
        ).pack(pady=(0, 18))

    def _select_os(self, os_key: str):
        self._selected_os.set(os_key)
        styles = {
            "windows": (C_PRI,    "#001a22"),
            "mac":     (C_ACC2,   "#1a1500"),
            "linux":   (C_GREEN,  "#001a0d"),
        }
        for key, btn in self._os_buttons.items():
            if key == os_key:
                fg, bg = styles[key]
                btn.configure(
                    fg=bg, bg=fg,
                    activeforeground=bg, activebackground=fg,
                    relief="flat"
                )
            else:
                btn.configure(
                    fg=C_DIM, bg="#000d12",
                    activeforeground=C_TEXT, activebackground="#001a22",
                    relief="flat"
                )

    def _save_api_keys(self):
        gemini = self.gemini_entry.get().strip()
        if not gemini:
            self.gemini_entry.configure(highlightthickness=1,
                                        highlightbackground=C_RED,
                                        highlightcolor=C_RED)
            return

        os_system = self._selected_os.get()

        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(API_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "gemini_api_key": gemini,
                    "os_system":      os_system,
                },
                f, indent=4
            )

        self.setup_frame.destroy()
        self._api_key_ready = True
        self.set_state("LISTENING")
        self.write_log(f"СИСТЕМА: Системы инициализированы. ОС → {os_system.upper()}. Жарвис онлайн.")