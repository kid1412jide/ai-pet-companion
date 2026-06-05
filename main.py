"""AI 萌宠伴侣 — 主程序

桌面电子宠物应用，整合宠物互动、AI 对话、语音交互和存档管理。
"""

import os, sys, io
import logging
import queue
import re

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog
from datetime import datetime
import threading

import customtkinter as ctk

from pet_state import PetState
from pet_canvas import PetCanvas
from ai_chat import AIChat
from config import AppConfig
from ai_providers import REQUEST_TIMEOUT, create_provider
from ai_settings_dialog import AISettingsDialog
from file_manager import FileManager
from os_operations import OSOperations
from mini_pet_window import MiniPetWindow
from voice_io import MiMoSpeechRecognizer, MiMoSpeechSpeaker, VoiceInputError

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aipet.log")
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    encoding="utf-8",
)
logger = logging.getLogger(__name__)


# ============================================================
#  配色方案
# ============================================================
class Theme:
    BG_MAIN = "#F5F0E8"
    BG_CARD = "#FFFFFF"
    BG_CHAT = "#FFFAF5"
    BG_INPUT = "#FFFFFF"
    BG_LOG = "#F0EDE8"

    ACCENT = "#FF8C42"
    ACCENT_HOVER = "#FF7020"
    ACCENT_LIGHT = "#FFE8D6"

    BTN_FEED = "#FFD93D"
    BTN_FEED_HOVER = "#FFC800"
    BTN_PLAY = "#FF6B6B"
    BTN_PLAY_HOVER = "#EE5A5A"
    BTN_REST = "#6BCB77"
    BTN_REST_HOVER = "#5AB868"
    BTN_SEND = "#FF8C42"
    BTN_SEND_HOVER = "#FF7020"

    TEXT_DARK = "#2C3E50"
    TEXT_MID = "#7F8C8D"
    TEXT_LIGHT = "#BDC3C7"
    TEXT_OWNER = "#2980B9"
    TEXT_PET = "#E67E22"
    TEXT_SYSTEM = "#95A5A6"
    TEXT_TIME = "#BDC3C7"

    MOOD_COLOR = "#FF6B6B"
    HUNGER_COLOR = "#FECA57"
    ENERGY_COLOR = "#48DBFB"
    AFFECTION_COLOR = "#FF9FF3"

    BORDER = "#E0D8CC"
    BORDER_LIGHT = "#EDE7DD"

    FONT_TITLE = ("微软雅黑", 16, "bold")
    FONT_SUBTITLE = ("微软雅黑", 12, "bold")
    FONT_BODY = ("微软雅黑", 11)
    FONT_SMALL = ("微软雅黑", 10)
    FONT_TINY = ("微软雅黑", 9)
    FONT_CHAT = ("微软雅黑", 11)
    FONT_CHAT_BOLD = ("微软雅黑", 11, "bold")
    FONT_MONO = ("Consolas", 10)
    FONT_BUTTON = ("微软雅黑", 11, "bold")


# ============================================================
#  Tooltip 悬浮提示
# ============================================================
class Tooltip:
    """鼠标悬浮时显示的简易提示框"""
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self._tip = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, event=None):
        if self._tip:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x - 80}+{y}")
        label = tk.Label(
            self._tip, text=self.text, font=("微软雅黑", 9),
            bg="#2C3E50", fg="white", padx=8, pady=3,
            relief="solid", borderwidth=0)
        label.pack()

    def _hide(self, event=None):
        if self._tip:
            self._tip.destroy()
            self._tip = None


# ============================================================
#  自定义带文字的进度条
# ============================================================
class CTkProgressWithLabel(ctk.CTkFrame):
    def __init__(self, parent, color="#FF6B6B", width=170, height=18, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self._bar = ctk.CTkProgressBar(
            self, width=width, height=height, corner_radius=6,
            progress_color=color, fg_color="#E8E2DA",
        )
        self._bar.grid(row=0, column=0, sticky="ew")
        self._bar.set(0.5)
        self._label = ctk.CTkLabel(
            self, text="50%", width=44, height=20, corner_radius=7,
            fg_color="#F8F5F0", font=("微软雅黑", 9, "bold"),
            text_color=Theme.TEXT_DARK,
        )
        self._label.grid(row=0, column=1, padx=(8, 0), sticky="e")
        self.grid_columnconfigure(0, weight=1)

    def set_value(self, val):
        v = int(round(max(0, min(100, val))))
        self._bar.set(v / 100)
        label_color = Theme.TEXT_MID if v == 0 else Theme.TEXT_DARK
        self._label.configure(
            text=f"{v}%",
            text_color=label_color,
            fg_color="#F8F5F0" if v == 0 else "#FFFDF8",
        )


# ============================================================
#  主应用
# ============================================================
class PetApp:
    TITLE = "AI 萌宠伴侣"
    WIN_W = 1000
    WIN_H = 780
    AI_REPLY_TIMEOUT = REQUEST_TIMEOUT + 5

    def __init__(self):
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title(self.TITLE)
        self.root.geometry(f"{self.WIN_W}x{self.WIN_H}")
        self.root.resizable(False, False)
        self._set_window_icon()

        # 配置 & AI
        self.app_config = AppConfig()
        self.provider = create_provider(self.app_config)
        self.ai = AIChat(provider=self.provider)

        # 模块
        self.pet = PetState()
        self.chat_history = []
        self._thinking = False
        self._think_start = 0
        self._ui_queue = queue.Queue()
        self._ai_request_id = 0
        self._active_ai_request_id = None
        self._ai_timeout_job = None
        self._mini_win = None
        self._voice_listening = False
        self._voice_output_enabled = tk.BooleanVar(value=True)
        # 语音模块使用当前 MiMo 提供商的 API 配置
        mimo_cfg = self.app_config.get_provider_config("mimo")
        mimo_key = mimo_cfg.get("api_key", "")
        mimo_url = mimo_cfg.get("base_url", "https://token-plan-cn.xiaomimimo.com/v1")
        self.speech_recognizer = MiMoSpeechRecognizer(
            base_url=mimo_url, api_key=mimo_key,
        )
        self.speech_speaker = MiMoSpeechSpeaker(
            base_url=mimo_url, api_key=mimo_key,
        )

        # UI
        self._build_menu()
        self._build_ui()

        self.pet_canvas.set_pet_name(self.pet.name)
        self.pet_canvas.draw()
        self.pet_canvas.start_animations()

        self._update_all_ui()
        self._poll_ui_queue()
        self._decay_timer()
        self._check_ai_status()
        self._auto_save_timer()

        OSOperations.create_save_dir()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ==========================================================
    #  菜单栏
    # ==========================================================

    def _build_menu(self):
        menubar = tk.Menu(self.root, font=Theme.FONT_SMALL)
        self._menubar = menubar
        self.root.config(menu=menubar)

        save_menu = tk.Menu(menubar, tearoff=0, font=Theme.FONT_SMALL)
        menubar.add_cascade(label=" 存档 ", menu=save_menu)
        save_menu.add_command(label="保存存档        Ctrl+S", command=self._save_game)
        save_menu.add_command(label="加载存档        Ctrl+O", command=self._load_game)
        save_menu.add_command(label="查看存档目录信息", command=self._show_save_info)
        save_menu.add_separator()
        save_menu.add_command(label="导出对话记录（文本）", command=self._export_txt)
        save_menu.add_command(label="导出宠物状态（二进制）", command=self._export_bin)

        ai_menu = tk.Menu(menubar, tearoff=0, font=Theme.FONT_SMALL)
        menubar.add_cascade(label=" AI ", menu=ai_menu)
        ai_menu.add_command(label="AI 模型设置", command=self._open_ai_settings)

        menubar.add_command(
            label=self._voice_menu_label(),
            command=self._toggle_voice_output,
        )
        self._voice_menu_index = menubar.index("end")

        view_menu = tk.Menu(menubar, tearoff=0, font=Theme.FONT_SMALL)
        menubar.add_cascade(label=" 视图 ", menu=view_menu)
        view_menu.add_command(label="桌面宠物模式    Ctrl+M", command=self._enter_mini_mode)

        pet_menu = tk.Menu(menubar, tearoff=0, font=Theme.FONT_SMALL)
        menubar.add_cascade(label=" 宠物 ", menu=pet_menu)
        pet_menu.add_command(label="重命名宠物", command=self._rename_pet)
        pet_menu.add_command(label="重置状态", command=self._reset_pet)

        help_menu = tk.Menu(menubar, tearoff=0, font=Theme.FONT_SMALL)
        menubar.add_cascade(label=" 帮助 ", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self._show_help)
        help_menu.add_command(label="关于", command=self._show_about)

        menubar.add_command(label=" 退出 ", command=self._on_close)

        self.root.bind("<Control-s>", lambda e: self._save_game())
        self.root.bind("<Control-o>", lambda e: self._load_game())
        self.root.bind("<Control-m>", lambda e: self._enter_mini_mode())

    def _resource_path(self, *parts):
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, *parts)

    def _set_window_icon(self):
        png_path = self._resource_path("assets", "app_icon.png")
        ico_path = self._resource_path("assets", "app_icon.ico")

        try:
            if os.path.exists(png_path):
                self._app_icon = tk.PhotoImage(file=png_path)
                self.root.iconphoto(True, self._app_icon)
        except Exception as exc:
            logger.warning("Failed to load PNG window icon: %s", exc)

        if sys.platform.startswith("win"):
            try:
                if os.path.exists(ico_path):
                    self.root.iconbitmap(ico_path)
            except Exception as exc:
                logger.warning("Failed to load ICO window icon: %s", exc)

    # ==========================================================
    #  主界面布局
    # ==========================================================

    def _build_ui(self):
        self._build_header()

        body = ctk.CTkFrame(self.root, fg_color=Theme.BG_MAIN, corner_radius=0)
        body.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 8))

        # 左侧
        left_wrap = ctk.CTkFrame(body, width=340, fg_color=Theme.BG_MAIN, corner_radius=0)
        left_wrap.pack(side=tk.LEFT, fill=tk.Y)
        left_wrap.pack_propagate(False)
        self._build_left_panel(left_wrap)

        ctk.CTkFrame(body, width=12, fg_color=Theme.BG_MAIN, corner_radius=0).pack(
            side=tk.LEFT, fill=tk.Y)

        # 右侧
        right_wrap = ctk.CTkFrame(body, fg_color=Theme.BG_MAIN, corner_radius=0)
        right_wrap.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._build_right_panel(right_wrap)

        self._build_status_bar()

    def _build_header(self):
        hdr = ctk.CTkFrame(self.root, height=52, corner_radius=0,
                           fg_color=Theme.ACCENT)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)

        ctk.CTkLabel(hdr, text="  AI 萌宠伴侣",
                     font=("微软雅黑", 17, "bold"),
                     text_color="white").pack(side=tk.LEFT, padx=(14, 0))

        ctk.CTkLabel(hdr, text="你的智能电子宠物伙伴",
                     font=("微软雅黑", 11),
                     text_color="#FFE0C0").pack(side=tk.LEFT, padx=14)

        self.ai_label = ctk.CTkLabel(hdr, text="AI: 检测中...",
                                     font=("微软雅黑", 13, "bold"),
                                     text_color="white")
        self.ai_label.pack(side=tk.RIGHT, padx=16)

        self.voice_output_switch = ctk.CTkSwitch(
            hdr, text="朗读回复", variable=self._voice_output_enabled,
            command=self._on_voice_output_switch,
            font=("微软雅黑", 11, "bold"),
            text_color="white",
            button_color="#FFFFFF",
            button_hover_color="#FFF4EA",
            progress_color="#2ECC71",
            fg_color="#D96C28",
            width=92,
        )
        self.voice_output_switch.pack(side=tk.RIGHT, padx=(0, 8))

    # ==========================================================
    #  左侧面板
    # ==========================================================

    def _build_left_panel(self, parent):
        card = ctk.CTkFrame(parent, corner_radius=14,
                            fg_color=Theme.BG_CARD,
                            border_width=1, border_color=Theme.BORDER)
        card.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.name_label = ctk.CTkLabel(card, text=self.pet.name,
                                       font=Theme.FONT_TITLE,
                                       text_color=Theme.ACCENT)
        self.name_label.pack(pady=(10, 2))

        self.level_label = ctk.CTkLabel(card, text="Lv.1",
                                        font=Theme.FONT_SUBTITLE,
                                        text_color="#8E7CC3")
        self.level_label.pack()

        self.pet_canvas = PetCanvas(card)
        self.pet_canvas.pack(pady=6)

        self.mood_text_label = ctk.CTkLabel(card, text="心情: 开心 (^_^)",
                                            font=Theme.FONT_BODY,
                                            text_color=Theme.TEXT_DARK)
        self.mood_text_label.pack(pady=(2, 4))

        # 分割线
        ctk.CTkFrame(card, height=1, fg_color=Theme.BORDER_LIGHT,
                     corner_radius=0).pack(fill=tk.X, padx=16, pady=2)

        # 状态条
        status_frame = ctk.CTkFrame(card, fg_color="transparent")
        status_frame.pack(fill=tk.X, padx=16, pady=4)

        ctk.CTkLabel(status_frame, text="宠物状态",
                     font=Theme.FONT_SMALL,
                     text_color=Theme.TEXT_MID).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        self.progress_bars = {}
        bar_cfg = [
            ("心情", "mood", Theme.MOOD_COLOR),
            ("饥饿", "hunger", Theme.HUNGER_COLOR),
            ("精力", "energy", Theme.ENERGY_COLOR),
            ("好感", "affection", Theme.AFFECTION_COLOR),
        ]
        for i, (label, key, color) in enumerate(bar_cfg):
            ctk.CTkLabel(status_frame, text=label,
                         font=Theme.FONT_TINY,
                         text_color=Theme.TEXT_MID, width=36,
                         anchor="w").grid(row=i + 1, column=0, sticky="w", pady=2)
            bar = CTkProgressWithLabel(status_frame, color=color, width=180, height=16)
            bar.grid(row=i + 1, column=1, padx=(6, 0), pady=2)
            self.progress_bars[key] = bar

        # 分割线
        ctk.CTkFrame(card, height=1, fg_color=Theme.BORDER_LIGHT,
                     corner_radius=0).pack(fill=tk.X, padx=16, pady=4)

        # 操作按钮
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill=tk.X, padx=16, pady=(4, 12))
        btn_frame.columnconfigure((0, 1, 2), weight=1)

        self.btn_feed = ctk.CTkButton(
            btn_frame, text="喂食", font=Theme.FONT_BUTTON,
            width=88, height=36, corner_radius=10,
            fg_color=Theme.BTN_FEED, hover_color=Theme.BTN_FEED_HOVER,
            text_color=Theme.TEXT_DARK, command=self._on_feed)
        self.btn_feed.grid(row=0, column=0, padx=5, pady=4)
        Tooltip(self.btn_feed, "降低饥饿值 +25，心情 +5，好感 +5")

        self.btn_play = ctk.CTkButton(
            btn_frame, text="玩耍", font=Theme.FONT_BUTTON,
            width=88, height=36, corner_radius=10,
            fg_color=Theme.BTN_PLAY, hover_color=Theme.BTN_PLAY_HOVER,
            text_color="white", command=self._on_play)
        self.btn_play.grid(row=0, column=1, padx=5, pady=4)
        Tooltip(self.btn_play, "心情 +15，精力 -20，好感 +10（精力不足时无法玩耍）")

        self.btn_rest = ctk.CTkButton(
            btn_frame, text="休息", font=Theme.FONT_BUTTON,
            width=88, height=36, corner_radius=10,
            fg_color=Theme.BTN_REST, hover_color=Theme.BTN_REST_HOVER,
            text_color="white", command=self._on_rest)
        self.btn_rest.grid(row=0, column=2, padx=5, pady=4)
        Tooltip(self.btn_rest, "精力 +35，心情 +5，好感 +3")

    # ==========================================================
    #  右侧面板
    # ==========================================================

    def _build_right_panel(self, parent):
        # 对话卡片
        chat_card = ctk.CTkFrame(parent, corner_radius=14,
                                 fg_color=Theme.BG_CARD,
                                 border_width=1, border_color=Theme.BORDER)
        chat_card.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        # 对话区标题
        chat_header = ctk.CTkFrame(chat_card, fg_color="transparent")
        chat_header.pack(fill=tk.X, padx=14, pady=(10, 0))
        ctk.CTkLabel(chat_header, text="与宠物对话",
                     font=Theme.FONT_SUBTITLE,
                     text_color=Theme.TEXT_DARK).pack(side=tk.LEFT)
        ctk.CTkLabel(chat_header, text="输入消息，按 Enter 发送",
                     font=Theme.FONT_TINY,
                     text_color=Theme.TEXT_LIGHT).pack(side=tk.RIGHT)

        ctk.CTkFrame(chat_card, height=1, fg_color=Theme.BORDER_LIGHT,
                     corner_radius=0).pack(fill=tk.X, padx=14, pady=4)

        # 聊天显示区
        chat_area = ctk.CTkFrame(chat_card, fg_color=Theme.BG_CHAT, corner_radius=10)
        chat_area.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 4))

        self.chat_display = ctk.CTkTextbox(
            chat_area, font=Theme.FONT_CHAT,
            fg_color=Theme.BG_CHAT, text_color=Theme.TEXT_DARK,
            corner_radius=0, wrap="word",
        )
        self.chat_display.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.chat_display.configure(state="disabled")

        # 聊天标签样式（CTkTextbox 底层仍是 tkinter Text，tag_configure 可用）
        self.chat_display._textbox.tag_configure(
            "owner_name", foreground=Theme.TEXT_OWNER, font=Theme.FONT_CHAT_BOLD)
        self.chat_display._textbox.tag_configure(
            "pet_name", foreground=Theme.TEXT_PET, font=Theme.FONT_CHAT_BOLD)
        self.chat_display._textbox.tag_configure(
            "system_text", foreground=Theme.TEXT_SYSTEM,
            font=("微软雅黑", 10, "italic"))
        self.chat_display._textbox.tag_configure(
            "time_tag", foreground=Theme.TEXT_TIME, font=Theme.FONT_TINY)
        self.chat_display._textbox.tag_configure(
            "msg_text", foreground=Theme.TEXT_DARK, font=Theme.FONT_CHAT)
        self.chat_display._textbox.tag_configure(
            "owner_bubble", background="#EBF5FB",
            lmargin1=20, lmargin2=20, rmargin=60, spacing1=2, spacing3=6)
        self.chat_display._textbox.tag_configure(
            "pet_bubble", background="#FFF3E6",
            lmargin1=60, lmargin2=60, rmargin=20, spacing1=2, spacing3=6)
        self.chat_display._textbox.tag_configure(
            "pet_typing", foreground="#B0A090",
            font=("微软雅黑", 11, "italic"),
            lmargin1=60, lmargin2=60, rmargin=20, spacing1=2, spacing3=6)
        self.chat_display._textbox.tag_configure(
            "system_bubble", background="#F0F0F0",
            justify="center", spacing1=4, spacing3=4,
            font=("微软雅黑", 10, "italic"), foreground=Theme.TEXT_SYSTEM)

        # 输入区
        input_bar = ctk.CTkFrame(chat_card, fg_color="transparent")
        input_bar.pack(fill=tk.X, padx=14, pady=(0, 12))

        self.input_entry = ctk.CTkEntry(
            input_bar, font=("微软雅黑", 12),
            placeholder_text="输入消息和小萌聊天...",
            placeholder_text_color=Theme.TEXT_LIGHT,
            height=38, corner_radius=10,
            border_width=1, border_color=Theme.BORDER,
            fg_color=Theme.BG_INPUT, text_color=Theme.TEXT_DARK,
        )
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.input_entry.bind("<Return>", lambda e: self._on_send())

        self.btn_voice = ctk.CTkButton(
            input_bar, text="🎙", font=("微软雅黑", 15, "bold"),
            width=42, height=38, corner_radius=10,
            fg_color="#8E7CC3", hover_color="#7A68AD",
            text_color="white", command=self._on_voice_input)
        self.btn_voice.pack(side=tk.RIGHT, padx=(0, 8))
        Tooltip(self.btn_voice, "语音输入：说完后自动填入输入框")

        self.btn_send = ctk.CTkButton(
            input_bar, text="发送", font=Theme.FONT_BUTTON,
            width=80, height=38, corner_radius=10,
            fg_color=Theme.BTN_SEND, hover_color=Theme.BTN_SEND_HOVER,
            text_color="white", command=self._on_send)
        self.btn_send.pack(side=tk.RIGHT)

        # 日志卡片
        log_card = ctk.CTkFrame(parent, height=140, corner_radius=14,
                                fg_color=Theme.BG_CARD,
                                border_width=1, border_color=Theme.BORDER)
        log_card.pack(fill=tk.X, pady=(0, 0))
        log_card.pack_propagate(False)

        log_header = ctk.CTkFrame(log_card, fg_color="transparent")
        log_header.pack(fill=tk.X, padx=14, pady=(8, 0))
        ctk.CTkLabel(log_header, text="系统日志",
                     font=Theme.FONT_SMALL,
                     text_color=Theme.TEXT_MID).pack(side=tk.LEFT)

        self.log_display = ctk.CTkTextbox(
            log_card, font=Theme.FONT_MONO,
            fg_color=Theme.BG_LOG, text_color=Theme.TEXT_DARK,
            height=80, corner_radius=8, wrap="word",
        )
        self.log_display.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 10))
        self.log_display.configure(state="disabled")
        self.log_display._textbox.tag_configure("info", foreground="#3498DB")
        self.log_display._textbox.tag_configure("warn", foreground="#F39C12")
        self.log_display._textbox.tag_configure("success", foreground="#27AE60")

    # ==========================================================
    #  状态栏
    # ==========================================================

    def _build_status_bar(self):
        bar = ctk.CTkFrame(self.root, height=28, corner_radius=0,
                           fg_color="#E8E2D8")
        bar.pack(side=tk.BOTTOM, fill=tk.X)
        bar.pack_propagate(False)

        self.status_label = ctk.CTkLabel(
            bar, text="就绪", font=Theme.FONT_TINY,
            text_color=Theme.TEXT_MID, anchor="w")
        self.status_label.pack(side=tk.LEFT, padx=14)

        self.time_label = ctk.CTkLabel(
            bar, text="", font=Theme.FONT_TINY,
            text_color=Theme.TEXT_LIGHT, anchor="e")
        self.time_label.pack(side=tk.RIGHT, padx=14)
        self._update_clock()

    def _update_clock(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.time_label.configure(text=now)
        self.root.after(1000, self._update_clock)

    def _poll_ui_queue(self):
        """主线程轮询后台线程结果，避免后台线程直接触碰 Tk。"""
        try:
            while True:
                event = self._ui_queue.get_nowait()
                kind = event[0]
                try:
                    if kind == "ai_response":
                        _, request_id, user_text, reply, sentiment = event
                        self._handle_ai_response(request_id, user_text, reply, sentiment)
                    elif kind == "ai_status":
                        _, text, color, log_tag = event
                        if not self._thinking:
                            self.ai_label.configure(text=f"AI: {text}", text_color=color)
                        self._log(f"AI状态: {text}", log_tag)
                    elif kind == "voice_text":
                        _, text = event
                        self._handle_voice_text(text)
                    elif kind == "voice_error":
                        _, message = event
                        self._handle_voice_error(message)
                    elif kind == "voice_done":
                        self._finish_voice_listening()
                except Exception:
                    logger.exception("Failed to process UI queue event: %s", kind)
        except queue.Empty:
            pass
        except tk.TclError:
            return

        self.root.after(100, self._poll_ui_queue)

    # ==========================================================
    #  核心交互
    # ==========================================================

    def _on_send(self):
        if self._thinking:
            return

        text = self.input_entry.get().strip()
        if not text:
            return

        self.input_entry.delete(0, tk.END)
        now = datetime.now().strftime("%H:%M:%S")

        self._append_chat_bubble(now, "主人", text, "owner")
        self.chat_history.append((now, "主人", text))

        if self._is_pet_status_query(text):
            self._handle_local_status_query(text)
            return

        self.btn_send.configure(text="发送中", state="disabled")
        self.input_entry.configure(state="disabled")

        # 显示正在输入气泡 + 启动思考计时器
        self._show_typing_bubble()
        self._thinking = True
        self._think_start = datetime.now()
        self._update_thinking_ui()

        self._ai_request_id += 1
        self._active_ai_request_id = self._ai_request_id
        pet_snapshot = PetState.from_dict(self.pet.to_dict())
        self._ai_timeout_job = self.root.after(
            self.AI_REPLY_TIMEOUT * 1000,
            self._handle_ai_timeout,
            self._active_ai_request_id,
        )

        threading.Thread(
            target=self._ai_reply,
            args=(self._active_ai_request_id, text, pet_snapshot),
            daemon=True,
        ).start()

    def _ai_reply(self, request_id, text, pet_snapshot):
        try:
            reply, sentiment = self.ai.preview_chat(text, pet_state=pet_snapshot)
        except Exception:
            logger.exception("Unhandled AI reply error")
            reply, sentiment = self.ai.fallback_chat(text)
        self._ui_queue.put(("ai_response", request_id, text, reply, sentiment))

    def _handle_ai_response(self, request_id, user_text, reply, sentiment):
        if request_id != self._active_ai_request_id:
            logger.info("Ignoring stale AI response: request_id=%s", request_id)
            return

        if not str(reply or "").strip():
            logger.warning("Received empty AI reply in UI handler; using fallback")
            reply, sentiment = self.ai.fallback_chat(user_text)

        if self._ai_timeout_job is not None:
            self.root.after_cancel(self._ai_timeout_job)
            self._ai_timeout_job = None

        self._remove_typing_bubble()
        # 停止思考计时，显示总耗时
        elapsed = 0
        if self._thinking:
            elapsed = int((datetime.now() - self._think_start).total_seconds())
        self._thinking = False
        self._active_ai_request_id = None

        now = datetime.now().strftime("%H:%M:%S")
        self._append_chat_bubble(now, self.pet.name, reply, "pet")
        self.chat_history.append((now, self.pet.name, reply))
        self.ai.record_exchange(user_text, reply)

        self.pet.chat_effect(sentiment)
        self._update_all_ui()

        if sentiment in ("开心", "兴奋"):
            self.pet_canvas.play_bounce()
            self.pet_canvas.spawn_stars()

        self._log(f"AI回复情绪: {sentiment}（耗时 {elapsed}秒）", "info")
        self._speak_pet_reply(reply)

        self.btn_send.configure(text="发送", state="normal")
        self.input_entry.configure(state="normal")
        self.input_entry.focus()

        # 延迟恢复 AI 状态标签，让用户看到耗时
        self.root.after(2000, self._check_ai_status)

    def _is_pet_status_query(self, text):
        """宠物自身状态查询走本地数据，避免推理模型返回空正文。"""
        compact = re.sub(r"[\s，。！？!?、,.]+", "", text)
        if not compact:
            return False

        owner_status_phrases = (
            "我心情",
            "我的心情",
            "我状态",
            "我的状态",
            "我饿",
            "我累",
            "我困",
        )
        if any(phrase in compact for phrase in owner_status_phrases):
            return False

        direct_phrases = (
            "饿不饿",
            "饿了吗",
            "饿吗",
            "肚子饿",
            "想吃",
            "困不困",
            "困了吗",
            "困吗",
            "累不累",
            "累了吗",
            "开心吗",
            "难过吗",
            "几级",
        )
        if any(phrase in compact for phrase in direct_phrases):
            return True

        pet_subjects = ("你", self.pet.name, "宠物", "小猫", "猫猫", "猫咪")
        status_words = ("状态", "情况", "心情", "饥饿", "精力", "体力", "好感", "等级")
        time_or_question = ("现在", "目前", "当前", "怎么样", "如何", "怎样", "多少", "多少级")
        return (
            any(subject in compact for subject in pet_subjects)
            and any(word in compact for word in status_words)
            and any(word in compact for word in time_or_question)
        )

    def _handle_local_status_query(self, user_text):
        reply, sentiment = self._build_pet_status_reply(user_text)
        now = datetime.now().strftime("%H:%M:%S")
        self._append_chat_bubble(now, self.pet.name, reply, "pet")
        self.chat_history.append((now, self.pet.name, reply))
        self.ai.record_exchange(user_text, reply)

        self._update_all_ui()
        self._log("本地状态回复（未调用 AI）", "info")
        self._speak_pet_reply(reply)
        self.input_entry.focus()

    def _build_pet_status_reply(self, text):
        compact = re.sub(r"[\s，。！？!?、,.]+", "", text)
        hunger_text = self._describe_hunger()
        energy_text = self._describe_energy()
        mood_text = f"{self.pet.get_mood_text()} {self.pet.get_mood_emoji()}"

        if any(word in compact for word in ("饿不饿", "饿了吗", "饿吗", "肚子饿", "想吃", "饥饿")):
            reply = f"我现在{hunger_text}，饥饿值 {self.pet.hunger}/100 喵~"
        elif any(word in compact for word in ("困不困", "困了吗", "困吗", "累不累", "累了吗", "精力", "体力")):
            reply = f"我现在{energy_text}，精力 {self.pet.energy}/100 喵~"
        elif any(word in compact for word in ("心情", "开心吗", "难过吗")):
            reply = f"我现在心情是{mood_text}，心情值 {self.pet.mood}/100 喵~"
        elif any(word in compact for word in ("好感", "等级", "几级")):
            reply = f"我现在 Lv.{self.pet.level}，好感度 {self.pet.affection}/1000，越来越亲近主人喵~"
        else:
            reply = (
                f"我现在心情{mood_text}，{hunger_text}，{energy_text}；"
                f"Lv.{self.pet.level}，好感 {self.pet.affection}/1000 喵~"
            )

        if self.pet.hunger >= 70 or self.pet.energy < 20 or self.pet.mood < 30:
            sentiment = "难过"
        elif self.pet.mood >= 80:
            sentiment = "开心"
        else:
            sentiment = "平静"
        return reply, sentiment

    def _describe_hunger(self):
        if self.pet.hunger >= 80:
            return "真的很饿，想吃小鱼干"
        if self.pet.hunger >= 60:
            return "有点饿了"
        if self.pet.hunger >= 30:
            return "还不太饿"
        return "肚子很满足"

    def _describe_energy(self):
        if self.pet.energy >= 80:
            return "精力满满"
        if self.pet.energy >= 50:
            return "还有精神"
        if self.pet.energy >= 20:
            return "有点累"
        return "很困，想睡一会儿"

    def _handle_ai_timeout(self, request_id):
        if request_id != self._active_ai_request_id or not self._thinking:
            return

        elapsed = int((datetime.now() - self._think_start).total_seconds())
        self._ai_timeout_job = None
        self._thinking = False
        self._active_ai_request_id = None
        self._remove_typing_bubble()
        self._append_system_message(
            f"AI 请求超过 {elapsed} 秒未返回，已恢复输入，可以重试。"
        )
        self._log(f"AI回复超时（{elapsed}秒），已恢复输入", "warn")
        self.ai_label.configure(text="AI: 本次回复超时", text_color="#FFD3B4")
        self.btn_send.configure(text="发送", state="normal")
        self.input_entry.configure(state="normal")
        self.input_entry.focus()
        self.root.after(2000, self._check_ai_status)

    def _update_thinking_ui(self):
        """每秒更新思考计时标签"""
        if not self._thinking:
            return
        elapsed = int((datetime.now() - self._think_start).total_seconds())
        dots = "." * (elapsed % 4)
        self.ai_label.configure(
            text=f"思考中{dots}（{elapsed}秒）",
            text_color="#FFD93D")
        self.root.after(1000, self._update_thinking_ui)

    def _show_typing_bubble(self):
        """在聊天区显示正在输入的占位气泡"""
        self._remove_typing_bubble()
        tb = self.chat_display._textbox
        self.chat_display.configure(state="normal")
        now = datetime.now().strftime("%H:%M:%S")
        tb.insert(tk.END, f"[{now}] ", "time_tag")
        tb.insert(tk.END, f"{self.pet.name}\n", "pet_name")
        tb.insert(tk.END, "  正在输入...\n\n", "pet_typing")
        tb.see(tk.END)
        self.chat_display.configure(state="disabled")

    def _remove_typing_bubble(self):
        """移除正在输入的占位气泡"""
        tb = self.chat_display._textbox
        self.chat_display.configure(state="normal")
        content = tb.get("1.0", tk.END)
        marker = "  正在输入...\n"
        idx = content.find(marker)
        if idx != None and idx >= 0:
            # 回退两行：时间戳行 + 名字行
            line_num = content[:idx].count("\n") + 1
            tb.delete(f"{line_num - 1}.0", f"{line_num + 3}.0")
        self.chat_display.configure(state="disabled")

    def _on_feed(self):
        self._pet_action(self.pet.feed())

    def _on_play(self):
        msg = self.pet.play()
        self._pet_action(msg)
        if "太累了" not in msg:
            self.pet_canvas.play_bounce()

    def _on_rest(self):
        self._pet_action(self.pet.rest())

    def _pet_action(self, msg):
        self._append_system_message(msg)
        self._update_all_ui()
        self._log(msg, "success")
        self._speak_pet_reply(msg)

    # ==========================================================
    #  语音输入 / 输出
    # ==========================================================

    def _toggle_voice_output(self):
        self._voice_output_enabled.set(not self._voice_output_enabled.get())
        self._apply_voice_output_state()

    def _on_voice_output_switch(self):
        self._apply_voice_output_state()

    def _apply_voice_output_state(self):
        enabled = bool(self._voice_output_enabled.get())
        self.speech_speaker.enabled = enabled
        self._refresh_voice_menu_label()
        state = "开启" if enabled else "关闭"
        self._log(f"语音朗读已{state}", "info")

    def _voice_menu_label(self):
        state = "开" if self._voice_output_enabled.get() else "关"
        return f" 朗读宠物回复: {state} "

    def _refresh_voice_menu_label(self):
        if hasattr(self, "_menubar") and hasattr(self, "_voice_menu_index"):
            self._menubar.entryconfigure(
                self._voice_menu_index,
                label=self._voice_menu_label(),
            )

    def _speak_pet_reply(self, text):
        if self._voice_output_enabled.get():
            self.speech_speaker.speak(text)

    def _on_voice_input(self):
        if self._voice_listening or self._thinking:
            return

        self._voice_listening = True
        self.btn_voice.configure(text="听", state="disabled")
        self.status_label.configure(text="正在听主人说话...")
        self._log("开始语音输入", "info")

        threading.Thread(target=self._listen_voice_once, daemon=True).start()

    def _listen_voice_once(self):
        try:
            text = self.speech_recognizer.listen_once()
            if text:
                self._ui_queue.put(("voice_text", text))
            else:
                self._ui_queue.put(("voice_error", "没有识别到有效内容。"))
        except VoiceInputError as exc:
            self._ui_queue.put(("voice_error", str(exc)))
        except Exception as exc:
            logger.exception("Voice input failed")
            self._ui_queue.put(("voice_error", f"语音输入失败: {exc}"))
        finally:
            self._ui_queue.put(("voice_done",))

    def _handle_voice_text(self, text):
        self.input_entry.configure(state="normal")
        self.input_entry.delete(0, tk.END)
        self.input_entry.insert(0, text)
        self.input_entry.focus()
        self._log(f"语音识别: {text}", "success")

    def _handle_voice_error(self, message):
        self._append_system_message(message)
        self._log(message, "warn")

    def _finish_voice_listening(self):
        self._voice_listening = False
        self.btn_voice.configure(text="🎙", state="normal")
        self._update_all_ui()

    def _append_system_message(self, msg):
        now = datetime.now().strftime("%H:%M:%S")
        self._append_chat_bubble(now, "系统", msg, "system")
        self.chat_history.append((now, "系统", msg))

    # ==========================================================
    #  聊天气泡渲染
    # ==========================================================

    def _append_chat_bubble(self, time_str, role, content, style):
        tb = self.chat_display._textbox
        self.chat_display.configure(state="normal")

        if style == "owner":
            tb.insert(tk.END, f"[{time_str}] ", "time_tag")
            tb.insert(tk.END, f"主人\n", "owner_name")
            tb.insert(tk.END, f"  {content}\n\n", "owner_bubble")
        elif style == "pet":
            tb.insert(tk.END, f"[{time_str}] ", "time_tag")
            tb.insert(tk.END, f"{self.pet.name}\n", "pet_name")
            tb.insert(tk.END, f"  {content}\n\n", "pet_bubble")
        elif style == "system":
            tb.insert(tk.END, f"—— {content} ——\n\n", "system_bubble")

        tb.see(tk.END)
        self.chat_display.configure(state="disabled")

    def _log(self, msg, tag="info"):
        now = datetime.now().strftime("%H:%M:%S")
        tb = self.log_display._textbox
        self.log_display.configure(state="normal")
        tb.insert(tk.END, f"[{now}] {msg}\n", tag)
        tb.see(tk.END)
        self.log_display.configure(state="disabled")

    # ==========================================================
    #  UI 状态更新
    # ==========================================================

    def _update_all_ui(self):
        self.progress_bars["mood"].set_value(self.pet.mood)
        self.progress_bars["hunger"].set_value(self.pet.hunger)
        self.progress_bars["energy"].set_value(self.pet.energy)
        self.progress_bars["affection"].set_value(min(100, self.pet.affection // 10))

        self.mood_text_label.configure(
            text=f"心情: {self.pet.get_mood_text()} {self.pet.get_mood_emoji()}")
        self.level_label.configure(text=f"Lv.{self.pet.level}")
        self.pet_canvas.set_expression(self.pet.mood, self.pet.level)

        self.status_label.configure(
            text=f"  {self.pet.name} | Lv.{self.pet.level} | "
                 f"心情 {self.pet.mood} | 饥饿 {self.pet.hunger} | "
                 f"精力 {self.pet.energy} | 好感 {self.pet.affection}")

    def _decay_timer(self):
        self.pet.decay()
        self._update_all_ui()
        self.root.after(60000, self._decay_timer)

    def _check_ai_status(self):
        def check():
            try:
                ok = self.ai.is_available()
                name = self.ai.get_display_name()
                if ok:
                    text = f"{name} 已连接"
                    color = "#A8E6CF"
                    log_tag = "success"
                else:
                    text = f"{name} 未连接"
                    color = "#FFD3B4"
                    log_tag = "warn"
            except Exception as exc:
                logger.exception("AI status check failed")
                text = f"状态检测失败: {exc}"
                color = "#FFD3B4"
                log_tag = "warn"
            self._ui_queue.put(("ai_status", text, color, log_tag))
        threading.Thread(target=check, daemon=True).start()

    # ==========================================================
    #  AI 设置
    # ==========================================================

    def _open_ai_settings(self):
        def on_save():
            self.app_config.load()
            new_provider = create_provider(self.app_config)
            self.ai.set_provider(new_provider)
            self.provider = new_provider
            self._check_ai_status()
        AISettingsDialog(self.root, self.app_config, on_save=on_save)

    # ==========================================================
    #  桌面宠物模式
    # ==========================================================

    def _enter_mini_mode(self):
        """切换到桌面宠物迷你模式"""
        if self._mini_win:
            # 已经在迷你模式，把窗口提到前面
            try:
                self._mini_win.win.lift()
                self._mini_win.win.focus_force()
            except Exception:
                pass
            return

        # 隐藏主窗口
        self.pet_canvas.stop_animations()
        self.root.withdraw()

        # 创建迷你窗口
        self._mini_win = MiniPetWindow(
            parent=self.root,
            pet_state=self.pet,
            on_restore=self._restore_from_mini,
            on_chat=self._mini_chat,
            on_exit=self._exit_from_mini,
        )

        self._log("已切换到桌面宠物模式", "info")

    def _restore_from_mini(self):
        """从迷你模式恢复到完整模式"""
        if self._mini_win:
            self._mini_win.destroy()
            self._mini_win = None

        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

        # 同步 UI
        self.name_label.configure(text=self.pet.name)
        self.pet_canvas.set_pet_name(self.pet.name)
        self._update_all_ui()
        self.pet_canvas.start_animations()

        self._log("已恢复完整模式", "info")

    def _mini_chat(self):
        """从迷你模式跳转到聊天"""
        self._restore_from_mini()
        self.input_entry.focus()

    def _exit_from_mini(self):
        """从迷你模式退出整个应用"""
        if self._mini_win:
            self._mini_win.destroy()
            self._mini_win = None
        self._on_close()

    # ==========================================================
    #  存档操作
    # ==========================================================

    def _auto_save_timer(self):
        """每5分钟自动静默存档"""
        self._silent_save()
        self.root.after(300000, self._auto_save_timer)

    def _silent_save(self):
        """静默存档（无弹窗，仅写文件）"""
        if not self.chat_history:
            return
        try:
            state_path = OSOperations.get_save_path("pet_state.dat")
            chat_path = OSOperations.get_save_path("chat_history.txt")
            FileManager.save_pet_state_bin(self.pet, state_path)
            FileManager.save_chat_history_txt(self.chat_history, chat_path)
        except Exception as exc:
            logger.warning("Silent save failed", exc_info=True)
            self._log(f"自动存档失败: {exc}", "warn")

    def _save_game(self):
        try:
            state_path = OSOperations.get_save_path("pet_state.dat")
            chat_path = OSOperations.get_save_path("chat_history.txt")
            FileManager.save_pet_state_bin(self.pet, state_path)
            FileManager.save_chat_history_txt(self.chat_history, chat_path)
            self._log(f"存档已保存: {state_path}", "success")
            messagebox.showinfo("保存成功", f"存档已保存到:\n{state_path}\n{chat_path}")
        except Exception as e:
            self._log(f"保存失败: {e}", "warn")
            messagebox.showerror("保存失败", str(e))

    def _load_game(self):
        path = filedialog.askopenfilename(
            title="选择存档文件",
            filetypes=[("存档文件", "*.dat"), ("所有文件", "*.*")],
            initialdir=OSOperations.SAVE_ROOT,
        )
        if not path:
            return
        try:
            self.pet = FileManager.load_pet_state_bin(path)
            self.name_label.configure(text=self.pet.name)
            self.pet_canvas.set_pet_name(self.pet.name)
            self._update_all_ui()
            self._log(f"存档已加载: {path}", "success")

            chat_path = os.path.join(os.path.dirname(path), "chat_history.txt")
            try:
                self.chat_history = FileManager.load_chat_history_txt(chat_path)
                self.chat_display.configure(state="normal")
                self.chat_display._textbox.delete("1.0", tk.END)
                self.chat_display.configure(state="disabled")
                for time_str, role, content in self.chat_history:
                    if role == "主人":
                        style = "owner"
                    elif role == "系统":
                        style = "system"
                    else:
                        style = "pet"
                    self._append_chat_bubble(time_str, role, content, style)
                self._log("对话历史已恢复", "info")
            except FileNotFoundError:
                pass
        except Exception as e:
            self._log(f"加载失败: {e}", "warn")
            messagebox.showerror("加载失败", str(e))

    def _export_txt(self):
        path = filedialog.asksaveasfilename(
            title="导出对话记录", defaultextension=".txt",
            filetypes=[("文本文件", "*.txt")],
        )
        if path:
            FileManager.save_chat_history_txt(self.chat_history, path)
            self._log(f"对话已导出: {path}", "success")

    def _export_bin(self):
        path = filedialog.asksaveasfilename(
            title="导出宠物状态", defaultextension=".dat",
            filetypes=[("数据文件", "*.dat")],
        )
        if path:
            FileManager.save_pet_state_bin(self.pet, path)
            self._log(f"状态已导出: {path}", "success")

    # ==========================================================
    #  存档信息
    # ==========================================================

    def _show_save_info(self):
        info = OSOperations.get_save_info()
        files = OSOperations.list_save_files()

        result = (
            "=" * 50 + "\n"
            "  存档目录信息\n"
            "=" * 50 + "\n\n"
            f"根目录: {info.get('root', 'N/A')}\n"
            f"目录存在: {'是' if info.get('exists') else '否'}\n"
            f"文件数量: {info.get('count', 0)}\n"
            f"总大小: {info.get('total_size', 0)} 字节\n\n"
        )

        if files:
            result += "文件列表:\n"
            for name, size, path in files:
                result += f"  {name}  ({size} bytes)\n"
        else:
            result += "(暂无存档文件)\n"

        self._show_result_window("存档目录信息", result)

    # ==========================================================
    #  宠物管理
    # ==========================================================

    def _rename_pet(self):
        name = simpledialog.askstring("重命名", "给宠物起个新名字:",
                                      parent=self.root, initialvalue=self.pet.name)
        if name and name.strip():
            self.pet.name = name.strip()
            self.name_label.configure(text=self.pet.name)
            self.pet_canvas.set_pet_name(self.pet.name)
            self.pet_canvas.draw()
            self._log(f"宠物已更名为: {self.pet.name}", "info")

    def _reset_pet(self):
        if messagebox.askyesno("确认", "确定要重置宠物状态吗？"):
            self.pet = PetState(self.pet.name)
            self._update_all_ui()
            self._log("宠物状态已重置", "warn")

    # ==========================================================
    #  辅助窗口
    # ==========================================================

    def _show_result_window(self, title, content):
        win = ctk.CTkToplevel(self.root)
        win.title(title)
        win.geometry("540x440")
        win.transient(self.root)

        hdr = ctk.CTkFrame(win, height=40, corner_radius=0, fg_color=Theme.ACCENT)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text=f"  {title}",
                     font=Theme.FONT_SUBTITLE,
                     text_color="white").pack(side=tk.LEFT, padx=10)

        text_box = ctk.CTkTextbox(win, font=Theme.FONT_MONO,
                                  fg_color="white", text_color=Theme.TEXT_DARK,
                                  corner_radius=10)
        text_box.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        text_box.insert("1.0", content)
        text_box.configure(state="disabled")

        ctk.CTkButton(win, text="关闭", font=Theme.FONT_BUTTON,
                      width=90, height=34, corner_radius=10,
                      fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER,
                      text_color="white",
                      command=win.destroy).pack(pady=(0, 14))

    def _show_help(self):
        messagebox.showinfo("使用说明",
            "AI 萌宠伴侣 使用说明\n\n"
            "1. 在输入框输入消息，按回车或点击[发送]与宠物对话\n"
            "   AI 会根据宠物的实时状态（心情/饥饿/精力等）来回复\n"
            "2. 点击[喂食/玩耍/休息]按钮与宠物互动\n"
            "3. 菜单栏 > AI > AI 模型设置 可切换不同 AI 提供商\n"
            "4. 点击 🎙 按钮进行语音输入（需配置 MiMo API Key）\n"
            "   语音识别使用 MiMo mimo-v2.5-asr 模型\n"
            "5. 顶部栏 > 朗读回复 开关可控制语音输出\n"
            "   语音合成使用 MiMo mimo-v2.5-tts 模型\n"
            "6. 菜单栏 > 视图 > 桌面宠物模式 可将宠物放到桌面上\n"
            "7. 菜单栏 > 存档 可保存、加载、导出和查看存档目录\n"
            "8. 宠物状态会每分钟自动衰减，记得常来看它！\n\n"
            "桌面宠物模式:\n"
            "  右键菜单可喂食/玩耍/休息/聊天\n"
            "  双击宠物返回完整模式\n"
            "  左键拖拽移动位置\n\n"
            "快捷键:\n"
            "  Ctrl+S  保存存档\n"
            "  Ctrl+O  加载存档\n"
            "  Ctrl+M  桌面宠物模式\n"
            "  Enter   发送消息"
        )

    def _show_about(self):
        messagebox.showinfo("关于",
            "AI 萌宠伴侣 v3.1\n\n"
            "桌面宠物、AI 对话、语音交互与存档管理\n\n"
            "技术栈:\n"
            "- Python + customtkinter 现代 UI\n"
            "- 多 AI 提供商支持:\n"
            "    Ollama (本地) / OpenAI 兼容 / Claude / Gemini\n"
            "    小米 MiMo (mimo-v2-flash/v2.5-pro/v2.5)\n"
            "- MiMo 语音输入 (mimo-v2.5-asr) 与语音合成 (mimo-v2.5-tts)\n"
            "- 增强版程序化宠物渲染\n"
            "- 自动存档与桌面宠物迷你模式\n\n"
            "AI 能感知宠物实时状态，给出符合实情的回复\n\n"
            "MiMo API: https://token-plan-cn.xiaomimimo.com"
        )

    # ==========================================================
    #  退出
    # ==========================================================

    def _on_close(self):
        if self._mini_win:
            self._mini_win.destroy()
            self._mini_win = None
        if self.chat_history:
            if messagebox.askyesno("退出", "是否保存存档后再退出？"):
                self._save_game()
        self.pet_canvas.stop_animations()
        self.root.destroy()

    def run(self):
        now = datetime.now().strftime("%H:%M:%S")
        greeting = f"喵~主人好！我是{self.pet.name}，今天也要一起开心哦！"
        self._append_chat_bubble(now, self.pet.name, greeting, "pet")
        self.chat_history.append((now, self.pet.name, greeting))
        self._log("AI 萌宠伴侣已启动", "success")
        self._log(f"AI 提供商: {self.ai.get_display_name()}", "info")
        self._log(f"存档目录: {OSOperations.SAVE_ROOT}", "info")
        render_mode = "图片精灵" if self.pet_canvas._renderer._has_sprites else "程序化绘制"
        self._log(f"宠物渲染: {render_mode}", "info")

        self.root.mainloop()


if __name__ == "__main__":
    app = PetApp()
    app.run()
