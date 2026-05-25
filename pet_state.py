"""宠物状态管理模块"""

import random
from datetime import datetime


class PetState:
    """宠物状态数据类"""

    def __init__(self, name="小萌"):
        self.name = name
        self.mood = 70          # 心情 0-100
        self.hunger = 30        # 饥饿 0-100（越高越饿）
        self.affection = 0      # 好感度 0-1000
        self.energy = 80        # 精力 0-100
        self.level = 1          # 等级
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def feed(self):
        """喂食"""
        self.hunger = max(0, self.hunger - 25)
        self.mood = min(100, self.mood + 5)
        self.affection += 5
        self._update_level()
        return f"{self.name}吃得很满足喵~"

    def play(self):
        """玩耍"""
        if self.energy < 10:
            return f"{self.name}太累了，先休息一下吧喵..."
        self.mood = min(100, self.mood + 15)
        self.energy = max(0, self.energy - 20)
        self.hunger = min(100, self.hunger + 10)
        self.affection += 10
        self._update_level()
        return f"{self.name}玩得好开心喵！"

    def rest(self):
        """休息"""
        self.energy = min(100, self.energy + 35)
        self.hunger = min(100, self.hunger + 5)
        self.mood = min(100, self.mood + 5)
        self.affection += 3
        self._update_level()
        return f"{self.name}睡了一个好觉喵~"

    def chat_effect(self, sentiment):
        """对话情绪影响"""
        effects = {
            "开心": (10, 5),
            "兴奋": (15, 8),
            "难过": (-5, 3),
            "平静": (3, 2),
        }
        mood_delta, aff_delta = effects.get(sentiment, (3, 2))
        self.mood = max(0, min(100, self.mood + mood_delta))
        self.affection += aff_delta
        self._update_level()

    def decay(self):
        """定时衰减（每60秒调用）"""
        self.hunger = min(100, self.hunger + 2)
        self.mood = max(0, self.mood - 1)
        self.energy = max(0, self.energy - 1)

    def _update_level(self):
        self.level = self.affection // 100 + 1

    def get_mood_text(self):
        if self.mood >= 80:
            return "超开心"
        elif self.mood >= 60:
            return "开心"
        elif self.mood >= 40:
            return "一般"
        elif self.mood >= 20:
            return "难过"
        else:
            return "生气"

    def get_mood_emoji(self):
        if self.mood >= 80:
            return "(*^▽^*)"
        elif self.mood >= 60:
            return "(^_^)"
        elif self.mood >= 40:
            return "(-_-)"
        elif self.mood >= 20:
            return "(T_T)"
        else:
            return "(>_<)"

    def get_status_summary(self):
        return (
            f"名字: {self.name} | 等级: Lv.{self.level}\n"
            f"心情: {self.mood} ({self.get_mood_text()}) {self.get_mood_emoji()}\n"
            f"饥饿: {self.hunger} | 精力: {self.energy}\n"
            f"好感度: {self.affection}"
        )

    def to_dict(self):
        return {
            "name": self.name,
            "mood": self.mood,
            "hunger": self.hunger,
            "affection": self.affection,
            "energy": self.energy,
            "level": self.level,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data):
        defaults = cls()
        pet = cls(data.get("name", defaults.name))
        pet.mood = data.get("mood", defaults.mood)
        pet.hunger = data.get("hunger", defaults.hunger)
        pet.affection = data.get("affection", defaults.affection)
        pet.energy = data.get("energy", defaults.energy)
        pet.level = data.get("level", defaults.level)
        pet.created_at = data.get("created_at", defaults.created_at)
        return pet
