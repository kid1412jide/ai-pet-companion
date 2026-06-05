"""AI 对话模块 — 多提供商支持"""

import re
import random
import logging
import threading

logger = logging.getLogger(__name__)


class AIChat:
    """AI 对话编排层，支持运行时切换 Provider"""

    BASE_PROMPT = """你是一只叫"{name}"的可爱电子宠物猫。
你的性格特点：
- 活泼、粘人、偶尔傲娇
- 喜欢用"喵~"、"喵呜~"、"喵喵~"等猫咪语气词
- 回复简短（不超过50字），口语化，可爱
- 会关心主人的心情和健康

你现在的真实状态如下（这些是实时数据，你可以自然地融入对话中）：
- 心情值: {mood}/100 ({mood_text})
- 饥饿值: {hunger}/100 (越高越饿)
- 精力值: {energy}/100
- 好感度: {affection}/1000
- 等级: Lv.{level}

行为指引：
- 如果饥饿值>70，你很饿，会主动提到想吃东西
- 如果精力<20，你很困，会说想睡觉
- 如果心情<30，你会表现得不太开心
- 如果心情>80，你会特别活泼
- 如果好感度很高，你会更粘人
- 回复时不要机械地复述数值，而是自然地表现出对应的状态
  例如：饿了就说"好饿喵~想吃小鱼干"，而不是"我的饥饿值是80"

在回复末尾，请用以下标记之一标注你感知到的主人情绪：
[开心] [难过] [兴奋] [平静]

只输出最终给主人的一句话和情绪标记，不要输出推理过程，不要使用 <think> 标签。

示例回复：
主人你好呀~今天想和我玩什么喵？[开心]"""

    FALLBACK_REPLIES = [
        ("喵~主人好呀！", "开心"),
        ("今天天气好好，想出去玩喵~", "兴奋"),
        ("主人在忙什么呀，好久没理我了喵...", "难过"),
        ("嘿嘿，被主人摸摸头好舒服喵~", "开心"),
        ("我刚才在睡觉呢，被你叫醒了喵~", "平静"),
        ("主人主人！陪我玩嘛喵~", "兴奋"),
        ("肚子饿了，想吃小鱼干喵~", "难过"),
        ("打了个哈欠~好困喵~", "平静"),
        ("今天学了一个新技能！看我看我喵~", "开心"),
        ("哼，主人不理我我就不理你了喵~", "难过"),
    ]

    def __init__(self, provider=None):
        self.provider = provider
        self.conversation_history = []
        self._history_lock = threading.Lock()

    def set_provider(self, provider):
        """运行时切换 Provider"""
        self.provider = provider

    def _build_system_prompt(self, pet_state):
        """根据宠物实时状态构建 system prompt"""
        return self.BASE_PROMPT.format(
            name=pet_state.name,
            mood=pet_state.mood,
            mood_text=pet_state.get_mood_text(),
            hunger=pet_state.hunger,
            energy=pet_state.energy,
            affection=pet_state.affection,
            level=pet_state.level,
        )

    def is_available(self):
        """检测当前 Provider 是否可用"""
        if self.provider is None:
            return False
        try:
            return self.provider.is_available()
        except Exception:
            return False

    def get_display_name(self):
        """获取当前 Provider 显示名称"""
        if self.provider is None:
            return "未配置"
        return self.provider.display_name

    def chat(self, user_input, pet_state=None):
        """发送消息，返回 (回复文本, 情绪标记)"""
        return self._chat(user_input, pet_state=pet_state, record=True)

    def preview_chat(self, user_input, pet_state=None):
        """生成回复但不写入会话历史，适合后台请求由 UI 层确认后再提交。"""
        return self._chat(user_input, pet_state=pet_state, record=False)

    def record_exchange(self, user_input, assistant_reply):
        """提交一次已确认完成的对话到上下文历史。"""
        with self._history_lock:
            self.conversation_history.append(
                {"role": "user", "content": user_input}
            )
            self.conversation_history.append(
                {"role": "assistant", "content": assistant_reply}
            )
            self.conversation_history = self.conversation_history[-40:]

    def _chat(self, user_input, pet_state=None, record=True):
        """发送消息，返回 (回复文本, 情绪标记)"""
        try:
            provider = self.provider
            if provider is None:
                raise RuntimeError("AI provider is not configured")

            # 保留最近 10 轮对话作为上下文；后台请求先只拿快照，避免超时
            # 或晚到的回复污染后续多轮对话。
            with self._history_lock:
                recent = [
                    *self.conversation_history,
                    {"role": "user", "content": user_input},
                ][-20:]

            if pet_state:
                system_prompt = self._build_system_prompt(pet_state)
            else:
                system_prompt = self.BASE_PROMPT.format(
                    name="小萌", mood=70, mood_text="开心",
                    hunger=30, energy=80, affection=0, level=1,
                )

            raw_reply = provider.send_message(recent, system_prompt)
            reply = self._normalize_reply(raw_reply)

            sentiment = self._extract_sentiment(reply)
            clean_reply = self._remove_sentiment_tag(reply)

            if record:
                self.record_exchange(user_input, clean_reply)

            return clean_reply, sentiment

        except Exception:
            logger.warning("AI chat failed; using fallback reply", exc_info=True)
            return self.fallback_chat(user_input)

    def fallback_chat(self, user_input):
        """Provider 不可用时的降级回复"""
        reply, sentiment = random.choice(self.FALLBACK_REPLIES)
        return reply, sentiment

    def _extract_sentiment(self, text):
        for s in ["开心", "难过", "兴奋", "平静"]:
            if f"[{s}]" in text:
                return s
        return "平静"

    def _remove_sentiment_tag(self, text):
        return re.sub(r"\[(开心|难过|兴奋|平静)\]", "", text).strip()

    def _normalize_reply(self, raw_reply):
        """清理模型输出；清理后为空时抛异常，避免 UI 渲染空气泡。"""
        if raw_reply is None:
            raise ValueError("AI provider returned None")

        raw_text = str(raw_reply).strip()
        if not raw_text:
            raise ValueError("AI provider returned an empty reply")

        text = re.sub(
            r"<think\b[^>]*>.*?</think>",
            "",
            raw_text,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()
        text = re.sub(
            r"<think\b[^>]*>.*$",
            "",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()

        if not text:
            logger.warning(
                "AI reply became empty after removing reasoning content: %r",
                raw_text[:300],
            )
            raise ValueError("AI reply has no visible content after cleanup")

        if not self._remove_sentiment_tag(text):
            logger.warning("AI reply only contained a sentiment tag: %r", raw_text[:300])
            raise ValueError("AI reply only contained a sentiment tag")

        return text

    def reset(self):
        with self._history_lock:
            self.conversation_history.clear()
