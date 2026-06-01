# AI 萌宠伴侣 升级计划

## Context

当前项目是一个基于 tkinter 的桌面宠物应用，存在三个核心问题：
1. **UI 粗糙** — 手工绘制的 Canvas 组件（圆角框、按钮、进度条）虽然能用，但与现代桌面应用风格差距明显
2. **宠物绘图简单** — 全部靠 PIL 几何图元程序化绘制，细节有限，动画只有尾巴摇摆、眨眼和弹跳
3. **AI 模型单一** — 硬编码为 Ollama 本地模型 `gemma4:e4b`，在没有 Ollama 的设备上无法使用 AI 功能

## 方案概述

- **UI**: 使用 `customtkinter` 替换原生 tkinter 组件，获得原生圆角、暗色模式、现代外观
- **宠物绘图**: 增强程序化绘制（毛皮纹理、渐变、软阴影），新增呼吸/耳朵抖动/睡觉动画，支持加载自定义精灵图
- **AI 多模型**: 抽象 Provider 层，支持 Ollama / OpenAI 兼容 / Anthropic / Gemini，带设置界面和配置持久化

---

## 新建文件

### 1. `requirements.txt`
```
customtkinter>=5.2.0
Pillow>=10.0.0
ollama>=0.1.0
openai>=1.0.0
anthropic>=0.25.0
google-genai>=0.3.0
```

### 2. `config.py` (~80 行)
- `AppConfig` 类，加载/保存 `ai_config.json`
- 配置结构：当前选择的 provider + 各 provider 的 base_url / api_key / model
- 默认配置自动创建

### 3. `ai_providers.py` (~250 行)
抽象基类 `AIProvider` + 四个实现：

| Provider | SDK | 关键点 |
|----------|-----|--------|
| `OllamaProvider` | `ollama` | 无需 API key，`list_models()` 动态查询本地模型 |
| `OpenAICompatibleProvider` | `openai` | 通过 base_url 覆盖支持 DeepSeek/Moonshot/Qwen 等 |
| `AnthropicProvider` | `anthropic` | system prompt 作为独立参数传递 |
| `GeminiProvider` | `google.genai` | 消息格式转换为 contents/parts |

每个 Provider 实现 `is_available()`, `send_message(messages, system_prompt) -> str`, `list_models() -> list[str]`。
统一异常 `AIProviderError`。SDK 均延迟导入，未安装时优雅降级。

### 4. `ai_settings_dialog.py` (~200 行)
`CTkToplevel` 弹窗：
- Provider 下拉选择
- 动态表单（Ollama 显示 base_url；OpenAI/Anthropic/Gemini 显示 API key 输入框）
- 模型下拉 + 刷新按钮
- 测试连接按钮
- 保存/取消

### 5. `pet_renderer.py` (~400 行)
增强版宠物渲染引擎 `PetRenderer`：
- **增强绘制**: 高斯模糊阴影、毛皮纹理叠加、身体渐变着色、耳内渐变、铃铛项圈(Lv.2+)
- **新动画状态**: 呼吸（身体微起伏）、耳朵抽动、睡觉（闭眼+Z字粒子）、进食表情
- **精灵图模式**: 可选加载 `assets/pet/` 下的图片/GIF 作为宠物外观
- 超采样从 S=3 提升到 S=4

---

## 修改文件

### 6. `ai_chat.py` — 重写为薄编排层
- 构造函数接收 `AIProvider` 实例
- 删除硬编码的 `ollama` 导入和 `MODEL` 常量
- `chat()` 方法改为调用 `self.provider.send_message()`
- 保留不变：`_build_system_prompt()`, `_extract_sentiment()`, `_remove_sentiment_tag()`, `FALLBACK_REPLIES`
- 新增 `set_provider()` 支持运行时切换

### 7. `pet_canvas.py` — 重构为渲染控制器
- 内部创建 `PetRenderer` 实例，`draw()` 委托给 renderer
- 保持公共 API 不变（`draw()`, `spawn_stars()`, `set_pet_name()`）
- 动画调度（tail/blink/bounce）保留在 PetCanvas
- 新增 `_anim_breathe()`, `_anim_ear_twitch()` 动画

### 8. `os_operations.py` — 存档路径改为程序所在目录
- `SAVE_ROOT` 从硬编码 `D:\PetSave` 改为 `os.path.join(os.path.dirname(os.path.abspath(__file__)), "saves")`

### 9. `main.py` — UI 现代化 + 集成
**组件替换**:
| 旧 | 新 |
|----|-----|
| `tk.Tk()` | `ctk.CTk()` |
| `RoundedFrame(tk.Canvas)` | `ctk.CTkFrame(corner_radius=12)` |
| `StyledButton(tk.Canvas)` | `ctk.CTkButton(corner_radius=8)` |
| `ProgressStrip(tk.Canvas)` | 自定义 `CTkProgressWithLabel` |
| `tk.Label` | `ctk.CTkLabel` |
| `tk.Frame` | `ctk.CTkFrame` |
| `tk.Entry` | `ctk.CTkEntry` |
| `ScrolledText` | `CTkTextbox` + `CTkScrollbar` |

**新增集成**:
- 加载 `AppConfig`，根据配置创建 Provider 和 AIChat
- 菜单栏新增「AI 设置」打开 `AISettingsDialog`
- 状态栏显示当前 provider 名称和模型
- 删除 `RoundedFrame`、`StyledButton`、`ProgressStrip` 三个自定义类

**保留不变**: `tk.Menu`（customtkinter 不替换菜单）、`messagebox`

---

## 不修改的文件
- `pet_state.py` — 纯数据模型，无 UI 耦合
- `file_manager.py` — 文件 I/O 工具
- `generate_doc.py` — 独立脚本

---

## 实施顺序

1. **`requirements.txt`** — 建立依赖
2. **`os_operations.py`** — 存档路径修正
3. **`config.py`** — 配置持久化基础
4. **`ai_providers.py`** — 多 Provider 核心
5. **`ai_chat.py`** — 接入 Provider 抽象
6. **`ai_settings_dialog.py`** — 设置 UI
7. **`main.py` AI 部分集成** — 菜单、状态栏、初始化
8. **`pet_renderer.py`** — 增强渲染引擎
9. **`pet_canvas.py`** — 接入新渲染器
10. **`main.py` UI 全面迁移** — customtkinter 组件替换

---

## 验证方式

1. **AI 多模型**: 启动应用 → 菜单打开 AI 设置 → 选择不同 provider → 输入 API key → 测试连接 → 发送聊天消息验证回复
2. **宠物绘图**: 启动应用 → 观察宠物细节（毛皮纹理、软阴影）→ 触发喂食/玩耍/休息观察表情变化 → 等待呼吸动画
3. **UI 现代化**: 启动应用 → 确认圆角卡片、现代按钮样式 → 检查聊天区域样式 → 验证所有交互功能正常
4. **回归**: 保存/加载存档、导出对话记录、重命名宠物等功能不受影响
