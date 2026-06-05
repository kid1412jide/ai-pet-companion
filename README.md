# AI 萌宠伴侣

一个基于 Python 和 customtkinter 的桌面电子宠物应用。你可以喂食、玩耍、休息，也可以通过 AI 聊天和宠物互动。宠物状态会随时间和互动变化，并影响表情、动画和 AI 回复。

## 运行方式

```bash
pip install -r requirements.txt
python3 main.py
```

## AI 设置

应用默认使用云端 OpenAI 兼容接口，不再依赖本地 Ollama。仍然支持以下 AI 提供商：

- Ollama 本地模型
- 云端 OpenAI 兼容接口
- Anthropic Claude
- Google Gemini

启动后通过菜单栏 `AI > AI 模型设置` 配置提供商、API 地址、API key 和模型。

云端 OpenAI 兼容接口内置了几个国内可直连的平台预设：

- 硅基流动 Qwen3 8B
- 硅基流动 Qwen2.5 7B
- 硅基流动 DeepSeek R1 Qwen 7B
- 阿里百炼 Qwen Turbo
- 智谱 GLM Flash

这些平台通常提供免费额度或免费模型，但仍需要用户在对应平台官网申请自己的 API Key。项目不会内置公共 API Key，避免密钥泄露和额度滥用。

AI 配置会保存到用户配置目录：

- macOS: `~/Library/Application Support/aipet/ai_config.json`
- Windows: `%APPDATA%/aipet/ai_config.json`
- Linux: `~/.config/aipet/ai_config.json`

如果项目根目录存在旧版 `ai_config.json`，应用仍会读取它；再次保存时会迁移到用户配置目录。

## 存档

宠物状态和聊天记录会保存到项目内的 `saves/<日期>/` 目录。`saves/` 已在 `.gitignore` 中排除。

## 项目结构

- `main.py`: 应用入口和 UI 编排
- `pet_state.py`: 宠物状态模型
- `pet_canvas.py`: Canvas 动画调度
- `pet_renderer.py`: PIL 宠物渲染和精灵图支持
- `ai_chat.py`: AI 对话编排
- `ai_providers.py`: 多 Provider 抽象和实现
- `config.py`: AI 配置持久化
- `file_manager.py`: 文本、二进制和 seek/tell 文件操作
- `os_operations.py`: 存档目录和文件系统操作
