"""Canvas 宠物控制器 — 管理动画调度，委托 PetRenderer 渲染"""

import tkinter as tk
import math
import random
from PIL import ImageTk
from pet_renderer import PetRenderer


class PetCanvas:
    """萌系卡通猫咪控制器（大头小身体风格）"""

    W, H = 280, 320

    def __init__(self, parent):
        self.canvas = tk.Canvas(parent, width=self.W, height=self.H,
                                bg="white", highlightthickness=0)
        self.mood = 70
        self.level = 1
        self.pet_name = "小萌"
        self.tail_t = 0.0
        self.blinking = False
        self.bounce = 0
        self.sleeping = False
        self._photo = None
        self._ids = {}
        self._particles = []
        self._renderer = PetRenderer(self.W, self.H)

    def pack(self, **kw): self.canvas.pack(**kw)
    def grid(self, **kw): self.canvas.grid(**kw)

    # ────────────────── 绘制入口 ──────────────────

    def draw(self):
        img, name = self._renderer.render(
            mood=self.mood,
            level=self.level,
            tail_t=self.tail_t,
            blinking=self.blinking,
            bounce=self.bounce,
            particles=self._particles,
            sleeping=self.sleeping,
            pet_name=self.pet_name,
        )
        self._photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(self.W // 2, self.H // 2, image=self._photo)
        self.canvas.create_text(
            self.W // 2, self.H - 8,
            text=f"~ {name} ~", fill="#A08060",
            font=("微软雅黑", 10, "bold"))

    # ────────────────── 公共接口 ──────────────────

    def set_expression(self, mood, level=None):
        self.mood = mood
        if level is not None:
            self.level = level
        self.draw()

    def set_pet_name(self, name):
        self.pet_name = name

    def start_animations(self):
        self._particles = []
        self._anim_tail()
        self._sched_blink()
        self._anim_breathe()

    def stop_animations(self):
        for k in ("tail", "blink", "breathe"):
            if k in self._ids:
                self.canvas.after_cancel(self._ids[k])

    def play_bounce(self):
        self._bounce(0)

    def play_sleep(self):
        self.sleeping = True
        self.draw()
        self._ids["wake"] = self.canvas.after(8000, self._wake_up)

    def _wake_up(self):
        self.sleeping = False
        self.draw()

    def spawn_stars(self):
        self._particles = [
            {"type": "star", "x": 140 + random.randint(-40, 40),
             "y": 90 + random.randint(-20, 10),
             "size": random.randint(12, 20), "life": 20}
            for _ in range(5)]
        self._fade()

    # ────────────────── 动画 ──────────────────

    def _anim_tail(self):
        self.tail_t += 0.22
        self.draw()
        self._ids["tail"] = self.canvas.after(120, self._anim_tail)

    def _sched_blink(self):
        self.blinking = True
        self.draw()
        self.canvas.after(100, self._unblink)
        self._ids["blink"] = self.canvas.after(
            random.randint(2500, 6000), self._sched_blink)

    def _unblink(self):
        self.blinking = False
        self.draw()

    def _anim_breathe(self):
        """呼吸动画 — 身体微起伏"""
        if not hasattr(self, '_breathe_t'):
            self._breathe_t = 0.0
        self._breathe_t += 0.08
        self.bounce = math.sin(self._breathe_t) * 1.5
        self.draw()
        self._ids["breathe"] = self.canvas.after(80, self._anim_breathe)

    def _bounce(self, step):
        if step >= 8:
            self.bounce = 0
            self.draw()
            return
        self.bounce = -10 * math.sin(step * math.pi / 7)
        self.draw()
        self.canvas.after(55, lambda: self._bounce(step + 1))

    def _fade(self):
        alive = []
        for p in self._particles:
            p["life"] -= 1
            p["y"] -= 1.2
            if p["life"] > 0:
                alive.append(p)
        self._particles = alive
        self.draw()
        if self._particles:
            self.canvas.after(70, self._fade)
