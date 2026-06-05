"""语音输入与输出模块 — 基于 MiMo 语音 API。

语音输入：麦克风录音 + MiMo mimo-v2.5-asr 语音识别
语音输出：MiMo mimo-v2.5-tts 语音合成 + 系统音频播放

依赖：SpeechRecognition、PyAudio（麦克风录音）
TTS 播放：macOS 用 afplay，Windows 用 PowerShell，Linux 用 aplay
"""

import base64
import logging
import os
import platform
import queue
import subprocess
import tempfile
import threading

logger = logging.getLogger(__name__)


class VoiceInputError(RuntimeError):
    """语音输入不可用或识别失败。"""


class VoiceOutputError(RuntimeError):
    """语音输出不可用。"""


class MiMoSpeechRecognizer:
    """麦克风录音 + MiMo ASR 语音识别。

    使用 SpeechRecognition 采集麦克风音频，
    然后通过 MiMo mimo-v2.5-asr 模型进行语音转文字。
    """

    def __init__(self, base_url, api_key, language="zh", timeout=6, phrase_time_limit=10):
        self.base_url = base_url
        self.api_key = api_key
        self.language = language
        self.timeout = timeout
        self.phrase_time_limit = phrase_time_limit

    def listen_once(self):
        """录音并识别，返回识别文本。"""
        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise VoiceInputError(
                "缺少语音输入依赖：请先安装 SpeechRecognition 和 PyAudio。"
            ) from exc

        # 录音
        recognizer = sr.Recognizer()
        try:
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(
                    source,
                    timeout=self.timeout,
                    phrase_time_limit=self.phrase_time_limit,
                )
        except Exception as exc:
            raise VoiceInputError(f"无法使用麦克风：{exc}") from exc

        # 编码为 WAV base64
        try:
            wav_data = audio.get_wav_data()
            audio_b64 = base64.b64encode(wav_data).decode("utf-8")
        except Exception as exc:
            raise VoiceInputError(f"音频编码失败：{exc}") from exc

        # 调用 MiMo ASR API
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=30,
            )
            completion = client.chat.completions.create(
                model="mimo-v2.5-asr",
                messages=[{
                    "role": "user",
                    "content": [{
                        "type": "input_audio",
                        "input_audio": {
                            "data": f"data:audio/wav;base64,{audio_b64}",
                        },
                    }],
                }],
                extra_body={"asr_options": {"language": self.language}},
            )
            text = (completion.choices[0].message.content or "").strip()
            if not text:
                raise VoiceInputError("没有听清楚，再说一次试试。")
            return text

        except VoiceInputError:
            raise
        except Exception as exc:
            err_msg = str(exc).lower()
            if "flac" in err_msg or "bad cpu type" in err_msg:
                raise VoiceInputError(
                    "音频格式转换工具 FLAC 不可用或架构不兼容；"
                    "macOS 可运行 brew install flac 后重试。"
                ) from exc
            raise VoiceInputError(f"MiMo 语音识别失败：{exc}") from exc


class MiMoSpeechSpeaker:
    """MiMo TTS 语音合成 + 系统音频播放。

    通过 MiMo mimo-v2.5-tts 合成语音，使用系统命令播放 WAV。
    内置队列，朗读不阻塞 UI 线程。

    可用音色（voice 参数）：
      中文女声: 冰糖（默认）、茉莉
      中文男声: 苏打、白桦
      英文女声: Mia、Chloe
      英文男声: Milo、Dean
    """

    def __init__(self, base_url, api_key, voice="冰糖"):
        self.enabled = True
        self.base_url = base_url
        self.api_key = api_key
        self.voice = voice
        self._queue = queue.Queue()
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def speak(self, text):
        """将文本加入语音合成队列。"""
        clean = str(text or "").strip()
        if not self.enabled or not clean:
            return
        self._queue.put(clean)

    def _run(self):
        while True:
            text = self._queue.get()
            try:
                self._speak_now(text)
            except Exception:
                logger.exception("MiMo TTS failed")

    def _speak_now(self, text):
        """调用 MiMo TTS API 合成并播放。"""
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=30,
            )
            completion = client.chat.completions.create(
                model="mimo-v2.5-tts",
                messages=[
                    {
                        "role": "user",
                        "content": "用可爱活泼的语气朗读，像一只小猫咪在说话",
                    },
                    {
                        "role": "assistant",
                        "content": text,
                    },
                ],
                audio={"format": "wav", "voice": self.voice},
            )

            # 提取音频数据（base64 编码的 WAV）
            audio_b64 = completion.choices[0].message.audio.data
            audio_bytes = base64.b64decode(audio_b64)

            # 写入临时文件播放
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio_bytes)
                tmp_path = f.name

            try:
                self._play_audio(tmp_path)
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

        except VoiceOutputError:
            raise
        except Exception as exc:
            logger.warning("MiMo TTS API failed, falling back to system say: %s", exc)
            self._fallback_speak(text)

    @staticmethod
    def _play_audio(path):
        """使用系统命令播放 WAV 文件。"""
        system = platform.system()
        try:
            if system == "Darwin":
                subprocess.run(
                    ["afplay", path],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            elif system == "Windows":
                subprocess.run(
                    [
                        "powershell", "-c",
                        f"(New-Object Media.SoundPlayer '{path}').PlaySync()",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                subprocess.run(
                    ["aplay", path],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except FileNotFoundError:
            raise VoiceOutputError(
                "系统音频播放命令不可用。"
            )

    @staticmethod
    def _fallback_speak(text):
        """TTS API 失败时的降级方案：macOS 用 say，其他用 pyttsx3。"""
        if platform.system() == "Darwin":
            try:
                subprocess.run(
                    ["say", text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except FileNotFoundError:
                pass

        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
        except ImportError as exc:
            raise VoiceOutputError("语音输出不可用：MiMo TTS 失败且缺少 pyttsx3。") from exc
