"""宠物增强渲染引擎 — 毛皮纹理、渐变着色、软阴影 + 图片精灵支持"""

import os
import math
import random
from PIL import Image, ImageDraw, ImageFilter


# 图片资源目录
ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "pet")

# 心情值到图片文件名的映射（从高到低匹配）
MOOD_SPRITES = [
    (80, "excited.png"),
    (60, "happy.png"),
    (40, "normal.png"),
    (20, "sad.png"),
    (-1, "angry.png"),
]


class PetRenderer:
    """增强版宠物程序化渲染 + 图片精灵支持

    图片加载逻辑：
    1. 检查 assets/pet/ 目录
    2. 根据 mood 值匹配对应图片（excited/happy/normal/sad/angry）
    3. sleeping 状态优先使用 sleep.png
    4. 如果只有一张 pet.png，所有状态都用它
    5. 没有图片时回退到程序化绘制
    """

    S = 4  # 超采样倍率

    # 配色
    BODY   = (255, 210, 160)
    BODY_L = (255, 230, 200)
    BODY_D = (230, 175, 120)
    EAR_P  = (255, 190, 200)
    NOSE   = (255, 130, 150)
    CHEEK  = (255, 170, 180, 70)
    EYE_B  = (50, 40, 35)
    HAIR   = (180, 150, 120)
    OUTLINE= (120, 90, 60, 120)
    BELL   = (255, 215, 0)
    BELL_R = (220, 180, 0)

    def __init__(self, w=280, h=320):
        self.w = w
        self.h = h
        self._fur_rng = random.Random(42)
        self._sprite_cache = {}  # 缓存加载过的图片
        self._has_sprites = self._scan_sprites()

    # ─── 图片精灵加载 ───

    def _scan_sprites(self):
        """扫描 assets/pet/ 目录，返回是否有可用图片"""
        if not os.path.isdir(ASSETS_DIR):
            return False
        for f in os.listdir(ASSETS_DIR):
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                return True
        return False

    def _load_sprite(self, filename):
        """加载并缓存一张精灵图，缩放到目标尺寸"""
        if filename in self._sprite_cache:
            return self._sprite_cache[filename]

        path = os.path.join(ASSETS_DIR, filename)
        if not os.path.exists(path):
            return None

        try:
            img = Image.open(path).convert("RGBA")
            # 等比缩放，适应 canvas 尺寸（留出底部名字空间）
            target_h = self.h - 24
            target_w = self.w
            ratio = min(target_w / img.width, target_h / img.height)
            new_w = int(img.width * ratio)
            new_h = int(img.height * ratio)
            img = img.resize((new_w, new_h), Image.LANCZOS)
            self._sprite_cache[filename] = img
            return img
        except Exception:
            return None

    def _get_sprite_for_state(self, mood, sleeping):
        """根据状态选择对应的图片文件"""
        if not self._has_sprites:
            return None

        # 睡眠优先
        if sleeping:
            img = self._load_sprite("sleep.png")
            if img:
                return img

        # 根据心情匹配
        for threshold, filename in MOOD_SPRITES:
            if mood > threshold:
                img = self._load_sprite(filename)
                if img:
                    return img

        # 兜底：通用 pet.png
        img = self._load_sprite("pet.png")
        if img:
            return img

        # 再兜底：任意一张图片
        if os.path.isdir(ASSETS_DIR):
            for f in sorted(os.listdir(ASSETS_DIR)):
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    img = self._load_sprite(f)
                    if img:
                        return img
        return None

    # ─── 渲染入口 ───

    def render(self, mood, level, tail_t, blinking, bounce,
               particles=None, sleeping=False, pet_name="小萌"):
        # 尝试使用精灵图
        sprite = self._get_sprite_for_state(mood, sleeping)

        if sprite is not None:
            return self._render_sprite(sprite, bounce, particles, pet_name)
        else:
            return self._render_procedural(mood, level, tail_t, blinking,
                                           bounce, particles, sleeping, pet_name)

    def _render_sprite(self, sprite, bounce, particles, pet_name):
        """使用精灵图渲染"""
        canvas = Image.new("RGBA", (self.w, self.h), (255, 255, 255, 0))

        # 居中放置，加上弹跳偏移
        x = (self.w - sprite.width) // 2
        y = (self.h - 24 - sprite.height) // 2 + int(bounce)

        # 粘贴精灵图（使用 alpha 通道合成）
        canvas.paste(sprite, (x, y), sprite)

        # 叠加粒子效果
        if particles:
            d = ImageDraw.Draw(canvas)
            self._stars(d, 1, particles)

        return canvas, pet_name

    def _render_procedural(self, mood, level, tail_t, blinking, bounce,
                           particles, sleeping, pet_name):
        """程序化绘制（原有逻辑）"""
        s = self.S
        w, h = self.w * s, self.h * s
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        d = ImageDraw.Draw(img)

        cx = w // 2
        by = h // 2 + 20 * s + int(bounce * s)

        self._shadow(d, cx, by, s)
        self._tail(d, cx, by, s, tail_t)
        self._body(d, cx, by, s)
        self._fur_texture(d, cx, by, s)
        self._paws(d, cx, by, s)
        self._head(d, cx, by, s)
        self._ears(d, cx, by, s)
        self._bell_collar(d, cx, by, s, level)
        self._face(d, cx, by, s, mood, blinking, sleeping)
        self._decor(d, cx, by, s, level)
        self._stars(d, s, particles)

        img = img.resize((self.w, self.h), Image.LANCZOS)
        return img, pet_name

    # ─── 基础图元 ───

    def _el(self, d, cx, cy, rx, ry, **kw):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)

    # ─── 阴影（高斯模糊）───

    def _shadow(self, d, cx, by, s):
        # 多层半透明椭圆模拟软阴影
        for i in range(3):
            alpha = 25 - i * 8
            spread = i * 3
            self._el(d, cx, by + 72 * s + spread * s,
                     (44 + spread) * s, (7 + spread) * s,
                     fill=(160, 150, 135, alpha))

    # ─── 尾巴 ───

    def _tail(self, d, cx, by, s, tail_t):
        bx = cx + 40 * s
        by2 = by + 20 * s
        pts = []
        for i in range(25):
            t = i / 24
            x = bx + t * 30 * s * math.cos(tail_t) + t * t * 8 * s
            y = by2 - t * 55 * s + t * t * 12 * s * math.sin(tail_t + 1)
            pts.append((x, y))
        for i in range(len(pts) - 1):
            w = max(1, int((7 - i * 0.25) * s))
            # 尾巴渐变：根部深色，尖端浅色
            blend = i / (len(pts) - 1)
            color = self._lerp_color(self.BODY_D, self.BODY, blend) + (255,)
            d.line([pts[i], pts[i + 1]], fill=color, width=w)
        # 尾巴尖端高光
        if len(pts) >= 2:
            self._el(d, pts[-1][0], pts[-1][1], 2 * s, 2 * s,
                     fill=self.BODY_L + (180,))

    # ─── 身体 + 渐变着色 ───

    def _body(self, d, cx, by, s):
        # 多层渐变：从上到下逐渐加深
        for i in range(5):
            t = i / 4
            alpha = int(255 * (1 - t * 0.15))
            color = self._lerp_color(self.BODY_L, self.BODY, t)
            yoff = 15 * s + i * 3 * s
            rx = int(42 * s * (1 - t * 0.05))
            ry = int(48 * s * (1 - t * 0.05))
            self._el(d, cx, by + yoff, rx, ry, fill=color + (alpha,))

        # 身体主体轮廓
        self._el(d, cx, by + 15 * s, 42 * s, 48 * s,
                 fill=None, outline=self.BODY_D + (180,), width=max(1, s))
        # 肚子
        self._el(d, cx, by + 25 * s, 26 * s, 30 * s, fill=self.BODY_L)
        # 胸口高光
        self._el(d, cx, by - 10 * s, 14 * s, 10 * s, fill=self.BODY_L + (220,))
        # 胸部亮斑
        self._el(d, cx - 6 * s, by - 12 * s, 5 * s, 4 * s,
                 fill=(255, 245, 230, 120))

    # ─── 毛皮纹理 ───

    def _fur_texture(self, d, cx, by, s):
        rng = self._fur_rng
        # 在身体和头部区域绘制短线条模拟毛皮
        for _ in range(60):
            angle = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0, 40) * s
            fx = cx + dist * math.cos(angle)
            fy = by + 15 * s + dist * 0.8 * math.sin(angle)
            # 只在身体椭圆内
            if ((fx - cx) / (42 * s)) ** 2 + ((fy - by - 15 * s) / (48 * s)) ** 2 > 0.85:
                continue
            length = rng.uniform(3, 7) * s
            angle2 = angle + rng.uniform(-0.5, 0.5)
            ex = fx + length * math.cos(angle2)
            ey = fy + length * math.sin(angle2)
            alpha = rng.randint(20, 50)
            d.line([(fx, fy), (ex, ey)],
                   fill=self.BODY_D + (alpha,), width=max(1, int(s * 0.6)))

    # ─── 爪子 ───

    def _paws(self, d, cx, by, s):
        for off in (-24, 24):
            px = cx + off * s
            py = by + 58 * s
            # 爪子渐变
            for i in range(3):
                t = i / 2
                c = self._lerp_color(self.BODY_L, self.BODY, t)
                self._el(d, px, py + i * s, (11 - i) * s, (8 - i) * s,
                         fill=c + (220,))
            # 爪子轮廓
            self._el(d, px, py, 11 * s, 8 * s,
                     fill=None, outline=self.BODY_D + (120,), width=max(1, s))
            # 肉垫
            self._el(d, px, py + 1 * s, 4.5 * s, 3.5 * s, fill=self.EAR_P)
            # 肉垫高光
            self._el(d, px - 1 * s, py, 2 * s, 1.5 * s, fill=(255, 220, 230, 150))
            # 三指
            for dx in (-3.5, 0, 3.5):
                self._el(d, px + dx * s, py - 3 * s, 1.8 * s, 1.8 * s,
                         fill=self.BODY_L)

    # ─── 头部 ───

    def _head(self, d, cx, by, s):
        hy = by - 48 * s
        # 头部渐变
        for i in range(4):
            t = i / 3
            c = self._lerp_color(self.BODY_L, self.BODY, t * 0.3)
            rx = int(50 * s - i * s)
            ry = int(44 * s - i * s)
            self._el(d, cx, hy + i * s, rx, ry, fill=c + (250,))
        # 头部轮廓
        self._el(d, cx, hy, 50 * s, 44 * s,
                 fill=None, outline=self.BODY_D + (150,), width=max(1, s))
        # 脸部浅色区
        self._el(d, cx, hy + 4 * s, 38 * s, 32 * s, fill=self.BODY_L)
        # 头顶高光
        self._el(d, cx - 12 * s, hy - 18 * s, 10 * s, 6 * s,
                 fill=(255, 248, 240, 100))

    # ─── 耳朵 ───

    def _ears(self, d, cx, by, s):
        hy = by - 48 * s
        for side in (-1, 1):
            ex = cx + side * 34 * s
            # 外耳
            outer = [
                (ex - 14 * s * side, hy - 26 * s),
                (ex + 10 * s * side, hy - 62 * s),
                (ex + 22 * s * side, hy - 22 * s),
            ]
            d.polygon(outer, fill=self.BODY, outline=self.BODY_D, width=max(1, s))
            # 内耳渐变（从粉到浅）
            inner_base = [
                (ex - 8 * s * side, hy - 28 * s),
                (ex + 8 * s * side, hy - 55 * s),
                (ex + 16 * s * side, hy - 25 * s),
            ]
            d.polygon(inner_base, fill=self.EAR_P)
            # 内耳浅色高光
            inner_hi = [
                (ex - 4 * s * side, hy - 32 * s),
                (ex + 4 * s * side, hy - 48 * s),
                (ex + 10 * s * side, hy - 30 * s),
            ]
            d.polygon(inner_hi, fill=(255, 210, 220, 120))
            # 耳尖高光
            tip_x = ex + 10 * s * side
            tip_y = hy - 62 * s
            self._el(d, tip_x, tip_y, 2 * s, 2 * s, fill=(255, 240, 240, 150))

    # ─── 铃铛项圈 ───

    def _bell_collar(self, d, cx, by, s, level):
        if level < 2:
            return
        collar_y = by - 2 * s
        # 项圈弧线
        d.arc([cx - 28 * s, collar_y - 6 * s, cx + 28 * s, collar_y + 10 * s],
              20, 160, fill=self.BELL_R, width=max(2, int(2 * s)))
        # 铃铛
        bell_x = cx
        bell_y = collar_y + 8 * s
        self._el(d, bell_x, bell_y, 5 * s, 5 * s, fill=self.BELL)
        self._el(d, bell_x, bell_y, 5 * s, 5 * s,
                 fill=None, outline=self.BELL_R, width=max(1, s))
        # 铃铛高光
        self._el(d, bell_x - 1.5 * s, bell_y - 1.5 * s, 2 * s, 2 * s,
                 fill=(255, 240, 180, 180))
        # 铃铛小孔
        self._el(d, bell_x, bell_y + 2 * s, 1 * s, 1 * s, fill=self.BELL_R)

    # ─── 表情 ───

    def _face(self, d, cx, by, s, mood, blinking, sleeping):
        hy = by - 48 * s

        # ── 眼睛 ──
        for side in (-1, 1):
            ex = cx + side * 17 * s
            ey = hy + 2 * s
            if sleeping:
                # 睡眠眼 — 弯弯闭眼
                d.arc([ex - 8 * s, ey - 3 * s, ex + 8 * s, ey + 5 * s],
                      200, 340, fill=self.EYE_B, width=max(2, int(2.5 * s)))
            elif blinking:
                d.line([(ex - 7 * s, ey), (ex + 7 * s, ey)],
                       fill=self.EYE_B, width=max(2, int(2.5 * s)))
            elif mood >= 60:
                # 弯弯开心眼
                d.arc([ex - 8 * s, ey - 7 * s, ex + 8 * s, ey + 4 * s],
                      200, 340, fill=self.EYE_B, width=max(2, int(3 * s)))
            elif mood >= 30:
                # 圆眼 + 高光
                self._el(d, ex, ey, 7 * s, 8 * s, fill=(255, 255, 255),
                         outline=self.EYE_B, width=max(1, s))
                self._el(d, ex + 1 * s, ey + 1 * s, 4.5 * s, 5.5 * s, fill=self.EYE_B)
                self._el(d, ex - 1.5 * s, ey - 2 * s, 2.2 * s, 2.2 * s, fill=(255, 255, 255))
                self._el(d, ex + 2 * s, ey + 1.5 * s, 1 * s, 1 * s, fill=(255, 255, 255))
            else:
                # 愤怒眼
                self._el(d, ex, ey, 7 * s, 8 * s, fill=(255, 255, 255),
                         outline=self.EYE_B, width=max(1, s))
                self._el(d, ex + 1 * s, ey + 1 * s, 4.5 * s, 5.5 * s, fill=self.EYE_B)
                self._el(d, ex - 1.5 * s, ey - 2 * s, 2.2 * s, 2.2 * s, fill=(255, 255, 255))
                # 怒眉
                d.line([(ex - 9 * s * side, ey - 13 * s), (ex + 5 * s * side, ey - 9 * s)],
                       fill=self.EYE_B, width=max(2, int(2 * s)))

        # ── 鼻子 ──
        ny = hy + 16 * s
        d.polygon([(cx - 3.5 * s, ny - 1 * s), (cx + 3.5 * s, ny - 1 * s),
                    (cx, ny + 3.5 * s)], fill=self.NOSE)
        # 鼻子高光
        self._el(d, cx, ny - 0.5 * s, 1.5 * s, 1 * s, fill=(255, 180, 190, 150))

        # ── 嘴巴 ──
        my = ny + 5 * s
        if sleeping:
            # 小小 "w" 嘴
            d.arc([cx - 5 * s, my - 1 * s, cx, my + 3 * s], 0, 180,
                  fill=self.EYE_B, width=max(1, int(1.5 * s)))
            d.arc([cx, my - 1 * s, cx + 5 * s, my + 3 * s], 0, 180,
                  fill=self.EYE_B, width=max(1, int(1.5 * s)))
        elif mood >= 80:
            d.arc([cx - 12 * s, my - 3 * s, cx + 12 * s, my + 9 * s], 0, 180,
                  fill=self.EYE_B, width=max(2, int(2 * s)))
            self._el(d, cx, my + 6 * s, 4 * s, 3 * s, fill=(255, 150, 150))
        elif mood >= 50:
            d.arc([cx - 8 * s, my - 2 * s, cx + 8 * s, my + 5 * s], 0, 180,
                  fill=self.EYE_B, width=max(2, int(2 * s)))
        elif mood >= 25:
            d.line([(cx - 6 * s, my + 1 * s), (cx + 6 * s, my + 1 * s)],
                   fill=self.EYE_B, width=max(2, int(2 * s)))
        else:
            d.arc([cx - 8 * s, my - 3 * s, cx + 8 * s, my + 5 * s], 180, 360,
                  fill=self.EYE_B, width=max(2, int(2 * s)))

        # ── 胡须 ──
        for side in (-1, 1):
            for dy in (-3, 0, 3):
                d.line([(cx + side * 14 * s, hy + 10 * s + dy * s),
                        (cx + side * 44 * s, hy + 8 * s + dy * s)],
                       fill=self.HAIR + (150,), width=max(1, s))

        # ── 腮红 ──
        for side in (-1, 1):
            self._el(d, cx + side * 30 * s, hy + 10 * s, 7 * s, 4.5 * s,
                     fill=self.CHEEK)

        # ── 睡眠 Z 字粒子 ──
        if sleeping:
            for i, (dx, dy, sz) in enumerate([(30, -20, 14), (40, -35, 11), (50, -50, 9)]):
                alpha = 200 - i * 50
                d.text((int(cx + dx * s), int(hy + dy * s)), "Z",
                       fill=(150, 130, 200, alpha))

    # ─── 等级装饰 ───

    def _decor(self, d, cx, by, s, level):
        hy = by - 48 * s
        if level >= 5:
            ty = hy - 52 * s
            d.polygon([
                (cx - 14 * s, ty + 10 * s), (cx - 10 * s, ty),
                (cx - 3 * s, ty + 7 * s), (cx + 3 * s, ty - 2 * s),
                (cx + 10 * s, ty + 7 * s), (cx + 14 * s, ty),
                (cx + 18 * s, ty + 10 * s),
            ], fill=(255, 215, 0), outline=(200, 170, 0), width=max(1, s))
            # 皇冠宝石
            self._el(d, cx + 2 * s, ty + 3 * s, 2 * s, 2 * s, fill=(255, 50, 50))
        elif level >= 3:
            by2 = hy - 38 * s
            for side in (-1, 1):
                d.polygon([
                    (cx + side * 2 * s, by2),
                    (cx + side * 18 * s, by2 - 8 * s),
                    (cx + side * 18 * s, by2 + 8 * s),
                ], fill=(255, 120, 180), outline=(220, 80, 140), width=max(1, s))
            self._el(d, cx, by2, 3.5 * s, 3.5 * s, fill=(220, 80, 140))

    # ─── 星星粒子 ───

    def _stars(self, d, s, particles):
        if not particles:
            return
        for p in particles:
            if p.get("type") == "star":
                alpha = int(255 * p["life"] / 20)
                d.text((int(p["x"] * s), int(p["y"] * s)), "★",
                       fill=(255, 200, 0, alpha))

    # ─── 工具方法 ───

    @staticmethod
    def _lerp_color(c1, c2, t):
        """线性插值两个 RGB 颜色"""
        t = max(0, min(1, t))
        return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
