# AI 萌宠伴侣

一个基于 Python 和 customtkinter 的桌面电子宠物应用。你可以喂食、玩耍、休息，也可以通过 AI 聊天和语音与宠物互动。宠物状态会随时间和互动变化，并影响表情、动画和 AI 回复。

## 运行方式

```bash
pip install -r requirements.txt
python3 main.py
```

## AI 设置

应用支持以下 AI 提供商：

- Ollama 本地模型
- 云端 OpenAI 兼容接口（硅基流动、阿里百炼、智谱等）
- Anthropic Claude
- Google Gemini
- 小米 MiMo

启动后通过菜单栏 `AI > AI 模型设置` 配置提供商、API 地址、API key 和模型。

### 云端预设

OpenAI 兼容接口内置了几个国内可直连的平台预设：

| 预设 | 模型 | 说明 |
|------|------|------|
| 硅基流动 Qwen3 8B | `Qwen/Qwen3-8B` | 中文能力稳定，默认云端体验 |
| 硅基流动 Qwen2.5 7B | `Qwen/Qwen2.5-7B-Instruct` | 轻量中文模型 |
| 硅基流动 DeepSeek R1 Qwen 7B | `deepseek-ai/DeepSeek-R1-Distill-Qwen-7B` | 推理型开源模型 |
| 阿里百炼 Qwen Turbo | `qwen-turbo` | 通常有新用户免费额度 |
| 智谱 GLM Flash | `glm-4-flash` | 中文短对话友好 |

### MiMo 模型

小米 MiMo 提供商支持以下模型（需在 [MiMo 平台](https://platform.xiaomimimo.com) 申请 API Key）：

| 模型 | 说明 |
|------|------|
| `mimo-v2-flash` | 轻量快速（默认） |
| `mimo-v2.5-pro` | 高级推理 |
| `mimo-v2.5` | 多模态，支持音频输入 |
| `mimo-v2-pro` | 高级版 |
| `mimo-v2-omni` | 多模态全能 |

API 文档：https://platform.xiaomimimo.com/docs/zh-CN/quick-start/model

这些平台通常提供免费额度或免费模型，但仍需要用户在对应平台官网申请自己的 API Key。项目不会内置公共 API Key，避免密钥泄露和额度滥用。

### 配置文件位置

AI 配置会保存到用户配置目录：

- macOS: `~/Library/Application Support/aipet/ai_config.json`
- Windows: `%APPDATA%/aipet/ai_config.json`
- Linux: `~/.config/aipet/ai_config.json`

如果项目根目录存在旧版 `ai_config.json`，应用仍会读取它；再次保存时会迁移到用户配置目录。

## 语音输入与输出

应用使用 MiMo 语音 API 实现语音交互（需配置 MiMo API Key）：

- **语音输入**：点击聊天输入框旁边的 🎙 按钮，录入语音后通过 MiMo `mimo-v2.5-asr` 模型识别为文字，自动填入输入框。
- **语音输出**：顶部栏 `朗读回复` 开关可开启或关闭。宠物回复通过 MiMo `mimo-v2.5-tts` 模型合成语音播放。
- 语音输出默认音色为「冰糖」（中文女声），可选茉莉、苏打、白桦等音色。
- TTS API 失败时自动降级为 macOS `say` 命令或 `pyttsx3`。

### 可用音色

| 音色 | 性别 | 语言 |
|------|------|------|
| 冰糖 | 女 | 中文（默认） |
| 茉莉 | 女 | 中文 |
| 苏打 | 男 | 中文 |
| 白桦 | 男 | 中文 |
| Mia | 女 | 英文 |
| Chloe | 女 | 英文 |
| Milo | 男 | 英文 |
| Dean | 男 | 英文 |

### 录音依赖

语音录音依赖 `SpeechRecognition` 和 `PyAudio`：

```bash
pip install PyAudio
```

macOS 如果 PyAudio 安装失败，可以先安装 PortAudio：

```bash
brew install portaudio
pip install PyAudio
```

## 桌面宠物模式

通过菜单栏 `视图 > 桌面宠物模式`（或快捷键 `Ctrl+M`）切换到迷你桌面宠物模式：

- 无边框、置顶显示
- 左键拖拽移动位置
- 右键菜单：喂食 / 玩耍 / 休息 / 聊天 / 返回完整模式 / 退出
- 双击宠物返回完整模式

## 存档

宠物状态和聊天记录会保存到项目内的 `saves/<日期>/` 目录。`saves/` 已在 `.gitignore` 中排除。

- 支持手动存档（`存档 > 保存存档` 或 `Ctrl+S`）
- 支持加载存档（`存档 > 加载存档` 或 `Ctrl+O`）
- 支持导出对话记录和宠物状态
- 支持查看存档目录信息
- 每 5 分钟自动静默存档

## 项目结构

- `main.py`: 应用入口和 UI 编排
- `pet_state.py`: 宠物状态模型（心情、饥饿、精力、好感、等级）
- `pet_canvas.py`: Canvas 动画调度（尾巴摇摆、眨眼、呼吸、弹跳、星星特效）
- `pet_renderer.py`: PIL 宠物渲染和精灵图支持
- `ai_chat.py`: AI 对话编排（情绪识别、上下文管理、降级回复）
- `ai_providers.py`: 多 Provider 抽象和实现（Ollama / OpenAI 兼容 / Claude / Gemini / MiMo）
- `voice_io.py`: MiMo 语音识别 (ASR) 和语音合成 (TTS)
- `config.py`: AI 配置持久化
- `ai_settings_dialog.py`: AI 模型设置对话框
- `mini_pet_window.py`: 桌面宠物迷你窗口
- `assets/app_icon.png` / `assets/app_icon.ico` / `assets/app_icon.icns`: 应用窗口和打包图标
- `file_manager.py`: 存档和聊天记录读写工具
- `os_operations.py`: 存档路径、目录信息和存档文件列表
- `generate_doc.py`: Word 文档生成脚本（独立工具）
