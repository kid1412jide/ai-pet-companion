"""桌面宠物迷你窗口 — 无边框置顶小窗口，显示宠物并支持拖拽、右键菜单"""

import sys
import tkinter as tk
from PIL import ImageTk
from pet_renderer import PetRenderer


class MiniPetWindow:
    """桌面宠物迷你窗口

    功能：
    - 无边框、置顶显示
    - 透明/半透明背景（平台相关）
    - 左键拖拽移动
    - 右键菜单：喂食/玩耍/休息/聊天/返回完整模式/退出
    - 悬浮显示宠物状态
    - 双击返回完整模式
    - 独立动画循环（尾巴摇摆、眨眼、呼吸）
    """

    MINI_W = 180
    MINI_H = 200
    CANVAS_W = 180
    CANVAS_H = 160

    def __init__(self, parent, pet_state, on_restore, on_chat, on_exit):
        self.parent = parent
        self.pet = pet_state
        self.on_restore = on_restore
        self.on_chat = on_chat
        self.on_exit = on_exit
        self._photo = None
        self._tip_win = None
        self._decay_id = None

        # 动画状态
        self.tail_t = 0.0
        self.blinking = False
        self.bounce = 0
        self.sleeping = False
        self._breathe_t = 0.0

        # 拖拽状态
        self._drag_data = {"x": 0, "y": 0}

        # 动画 ID（用于取消）
        self._anim_ids = {}

        self._build_window()

    def _build_window(self):
        """构建迷你窗口"""
        self.win = tk.Toplevel(self.parent)
        self.win.withdraw()  # 先隐藏，配置完再显示
        self.win.title("")
        self.win.overrideredirect(True)  # 无边框
        self.win.wm_attributes("-topmost", True)  # 置顶

        # 窗口尺寸与位置（右下角）
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = sw - self.MINI_W - 30
        y = sh - self.MINI_H - 60
        self.win.geometry(f"{self.MINI_W}x{self.MINI_H}+{x}+{y}")

        # 背景透明处理
        bg_color = "#F0EDE8"
        if sys.platform == "darwin":
            self.win.configure(bg="#F0EDE8")
            self.win.wm_attributes("-alpha", 0.92)
        elif sys.platform == "win32":
            bg_color = "#010101"
            self.win.configure(bg=bg_color)
            self.win.wm_attributes("-transparentcolor", bg_color)
        else:
            bg_color = "#010101"
            self.win.configure(bg=bg_color)
            try:
                self.win.wm_attributes("-transparentcolor", bg_color)
            except Exception:
                pass

        # 状态栏（顶部半透明条）
        self._build_status_bar()

        # 画布
        self.canvas = tk.Canvas(
            self.win, width=self.CANVAS_W, height=self.CANVAS_H,
            bg=bg_color, highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # 绑定事件
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.restore_full())
        self.canvas.bind("<Button-3>", self._show_menu)
        self.canvas.bind("<Enter>", self._show_tip)
        self.canvas.bind("<Leave>", self._hide_tip)
        self.canvas.bind("<Motion>", self._show_tip)

        # 渲染器
        self._renderer = PetRenderer(self.CANVAS_W, self.CANVAS_H)

        # 首次绘制
        self._draw()

        # 启动动画
        self._start_animations()

        # 独立衰减计时器
        self._start_decay()

        # 窗口关闭处理
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)

        # 显示窗口
        self.win.deiconify()

    def _build_status_bar(self):
        """顶部迷你状态条"""
        bar = tk.Frame(self.win, bg="#4A4A4A", height=20)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        self._name_label = tk.Label(
            bar, text=f"🐱 {self.pet.name}",
            font=("微软雅黑", 9, "bold"),
            fg="white", bg="#4A4A4A",
        )
        self._name_label.pack(side=tk.LEFT, padx=6)

        self._level_label = tk.Label(
            bar, text=f"Lv.{self.pet.level}",
            font=("微软雅黑", 9),
            fg="#FFD93D", bg="#4A4A4A",
        )
        self._level_label.pack(side=tk.RIGHT, padx=6)

    # ────────────────── 绘制 ──────────────────

    def _draw(self):
        """绘制宠物到画布"""
        img, name = self._renderer.render(
            mood=self.pet.mood,
            level=self.pet.level,
            tail_t=self.tail_t,
            blinking=self.blinking,
            bounce=self.bounce,
            sleeping=self.sleeping,
            pet_name=self.pet.name,
        )
        self._photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(
            self.CANVAS_W // 2, self.CANVAS_H // 2,
            image=self._photo,
        )

    def update_state(self):
        """更新状态标签"""
        self._name_label.configure(text=f"🐱 {self.pet.name}")
        self._level_label.configure(text=f"Lv.{self.pet.level}")

    # ────────────────── 动画 ──────────────────

    def _start_animations(self):
        """启动所有动画"""
        self._anim_tail()
        self._sched_blink()
        self._anim_breathe()

    def stop_animations(self):
        """停止所有动画"""
        for key in ("tail", "blink", "breathe", "wake"):
            aid = self._anim_ids.get(key)
            if aid:
                self.canvas.after_cancel(aid)
        self._anim_ids.clear()

    def _anim_tail(self):
        self.tail_t += 0.22
        self._draw()
        self._anim_ids["tail"] = self.canvas.after(120, self._anim_tail)

    def _sched_blink(self):
        import random
        self.blinking = True
        self._draw()
        self.canvas.after(100, self._unblink)
        self._anim_ids["blink"] = self.canvas.after(
            random.randint(2500, 6000), self._sched_blink,
        )

    def _unblink(self):
        self.blinking = False
        self._draw()

    def _anim_breathe(self):
        import math
        self._breathe_t += 0.08
        self.bounce = math.sin(self._breathe_t) * 1.5
        self._draw()
        self._anim_ids["breathe"] = self.canvas.after(80, self._anim_breathe)

    def play_bounce(self):
        """触发弹跳动画"""
        self._do_bounce(0)

    def _do_bounce(self, step):
        import math
        if step >= 8:
            self.bounce = 0
            self._draw()
            return
        self.bounce = -10 * math.sin(step * math.pi / 7)
        self._draw()
        self.canvas.after(55, lambda: self._do_bounce(step + 1))

    def play_sleep(self):
        """播放睡眠动画"""
        self.sleeping = True
        self._draw()
        self._anim_ids["wake"] = self.canvas.after(8000, self._wake_up)

    def _wake_up(self):
        self.sleeping = False
        self._draw()

    # ────────────────── 衰减 ──────────────────

    def _start_decay(self):
        """独立衰减计时器（每60秒，首次延迟执行）"""
        self._decay_id = self.win.after(60000, self._do_decay)

    def _do_decay(self):
        self.pet.decay()
        self._draw()
        self.update_state()
        self._decay_id = self.win.after(60000, self._do_decay)

    def _stop_decay(self):
        if self._decay_id:
            self.win.after_cancel(self._decay_id)
            self._decay_id = None

    # ────────────────── 拖拽 ──────────────────

    def _on_press(self, event):
        gx, gy = self._get_pos()
        px, py = self.win.winfo_pointerxy()
        self._drag_data["x"] = px - gx
        self._drag_data["y"] = py - gy

    def _on_drag(self, event):
        px, py = self.win.winfo_pointerxy()
        new_x = px - self._drag_data["x"]
        new_y = py - self._drag_data["y"]
        self.win.geometry(f"+{new_x}+{new_y}")

    def _on_release(self, event):
        self._drag_data = {"x": 0, "y": 0}

    def _get_pos(self):
        geo = self.win.geometry()
        parts = geo.split("+")
        return int(parts[1]), int(parts[2])

    # ────────────────── 右键菜单 ──────────────────

    def _show_menu(self, event):
        menu = tk.Menu(self.win, tearoff=0, font=("微软雅黑", 10))

        stat_menu = tk.Menu(menu, tearoff=0, font=("微软雅黑", 9))
        stat_menu.add_command(
            label=f"心情: {self.pet.mood}  {self.pet.get_mood_text()}",
            state="disabled",
        )
        stat_menu.add_command(
            label=f"饥饿: {self.pet.hunger}", state="disabled",
        )
        stat_menu.add_command(
            label=f"精力: {self.pet.energy}", state="disabled",
        )
        stat_menu.add_command(
            label=f"好感: {self.pet.affection}  Lv.{self.pet.level}",
            state="disabled",
        )
        menu.add_cascade(label="📊 宠物状态", menu=stat_menu)
        menu.add_separator()

        menu.add_command(label="🍖 喂食", command=self._feed)
        menu.add_command(label="🎮 玩耍", command=self._play)
        menu.add_command(label="💤 休息", command=self._rest)
        menu.add_command(label="💬 聊天", command=self._chat)
        menu.add_separator()
        menu.add_command(label="🖥️ 返回完整模式", command=self.restore_full)
        menu.add_command(label="❌ 退出", command=self._exit_app)

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # ────────────────── 交互动作 ──────────────────

    def _feed(self):
        msg = self.pet.feed()
        self._draw()
        self.update_state()
        self.play_bounce()
        self._show_bubble(msg)

    def _play(self):
        msg = self.pet.play()
        self._draw()
        self.update_state()
        if "太累了" not in msg:
            self.play_bounce()
        self._show_bubble(msg)

    def _rest(self):
        msg = self.pet.rest()
        self._draw()
        self.update_state()
        self.play_sleep()
        self._show_bubble(msg)

    def _chat(self):
        """切换到完整模式进行聊天"""
        self.restore_full()
        if self.on_chat:
            self.on_chat()

    def _show_bubble(self, text):
        """显示短暂的提示气泡"""
        bubble = tk.Toplevel(self.win)
        bubble.overrideredirect(True)
        bubble.wm_attributes("-topmost", True)

        bx, by = self._get_pos()
        bubble.geometry(f"+{bx}+{by - 40}")

        label = tk.Label(
            bubble, text=f"  {text}  ",
            font=("微软雅黑", 9),
            bg="#FFF8E1", fg="#5D4037",
            relief="solid", borderwidth=1,
            padx=6, pady=2,
        )
        label.pack()

        bubble.after(2000, bubble.destroy)

    # ────────────────── 状态悬浮提示 ──────────────────

    def _show_tip(self, event=None):
        mood_text = self.pet.get_mood_text()
        mood_emoji = self.pet.get_mood_emoji()
        info = (
            f"心情: {self.pet.mood} {mood_text} {mood_emoji}\n"
            f"饥饿: {self.pet.hunger} | 精力: {self.pet.energy}\n"
            f"好感: {self.pet.affection} | Lv.{self.pet.level}"
        )

        if self._tip_win:
            # 已存在则更新内容和位置
            try:
                self._tip_label.configure(text=info)
                px, py = self.win.winfo_pointerxy()
                self._tip_win.geometry(f"+{px + 15}+{py - 60}")
            except Exception:
                self._tip_win = None
            else:
                return

        self._tip_win = tk.Toplevel(self.win)
        self._tip_win.overrideredirect(True)
        self._tip_win.wm_attributes("-topmost", True)

        px, py = self.win.winfo_pointerxy()
        self._tip_win.geometry(f"+{px + 15}+{py - 60}")

        self._tip_label = tk.Label(
            self._tip_win, text=info,
            font=("微软雅黑", 9),
            bg="#2C3E50", fg="white",
            padx=8, pady=4, justify="left",
            relief="solid", borderwidth=0,
        )
        self._tip_label.pack()

    def _hide_tip(self, event=None):
        if self._tip_win:
            self._tip_win.destroy()
            self._tip_win = None

    # ────────────────── 模式切换 ──────────────────

    def restore_full(self):
        """恢复完整模式"""
        self._hide_tip()
        self.stop_animations()
        self._stop_decay()
        if self.on_restore:
            self.on_restore()

    def _on_close(self):
        """关闭迷你窗口"""
        self._hide_tip()
        self.stop_animations()
        self._stop_decay()
        if self.on_exit:
            self.on_exit()

    def destroy(self):
        """销毁窗口"""
        self._hide_tip()
        self.stop_animations()
        self._stop_decay()
        try:
            self.win.destroy()
        except Exception:
            pass

    def _exit_app(self):
        """退出整个应用"""
        self._hide_tip()
        self.stop_animations()
        self._stop_decay()
        if self.on_exit:
            self.on_exit()
