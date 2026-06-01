# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Application

```bash
pip install -r requirements.txt
python main.py
```

No test suite exists. No linter or formatter is configured.

## Architecture

A desktop virtual pet (cat) application built with Python + customtkinter. The pet has stats (mood, hunger, energy, affection, level) that decay over time, and users interact via buttons and an AI-powered chat.

### Module Dependency Flow

```
main.py (PetApp)
  ├── pet_state.py      (PetState — pure data model, no UI)
  ├── pet_canvas.py     (PetCanvas — tk.Canvas wrapper, animation scheduler)
  │     └── pet_renderer.py  (PetRenderer — PIL image generation, sprite support)
  ├── ai_chat.py        (AIChat — thin orchestrator, delegates to provider)
  │     └── ai_providers.py  (AIProvider ABC + 4 implementations + factory)
  ├── config.py         (AppConfig — JSON persistence for AI settings)
  ├── ai_settings_dialog.py (AISettingsDialog — customtkinter/tkinter settings UI)
  ├── file_manager.py   (FileManager — text/binary I/O, seek/tell operations)
  └── os_operations.py  (OSOperations — save directory management)
```

### Key Design Decisions

- **AI Provider abstraction**: `ai_providers.py` defines an `AIProvider` ABC with `is_available()`, `send_message()`, `list_models()`, and `display_name`. Four concrete implementations (Ollama, OpenAI-compatible, Anthropic, Gemini) use lazy imports so missing SDKs degrade gracefully. The factory function `create_provider(config)` instantiates the correct one from `AppConfig`.

- **Rendering pipeline**: `PetCanvas` owns animation state (tail angle, blink, bounce, breathing) and a `PetRenderer` instance. On each frame tick, `PetCanvas.draw()` calls `renderer.render(...)` which returns a PIL Image. The renderer tries sprite images first (`assets/pet/` directory), falling back to procedural drawing with 4x supersampling. Sprite filenames map to mood thresholds: `excited.png`, `happy.png`, `normal.png`, `sad.png`, `angry.png`, `sleep.png`, `pet.png`.

- **Chat architecture**: `AIChat.chat()` appends to conversation history (last 10 rounds sent as context), calls the provider, strips `<think>` tags, extracts a sentiment tag (`[开心]`/`[难过]`/`[兴奋]`/`[平静]`) from the response, and returns `(clean_reply, sentiment)`. When no provider is available, `fallback_chat()` picks a random canned reply.

- **UI stack**: Uses `customtkinter` for modern look (CTk, CTkFrame, CTkButton, CTkTextbox, CTkProgressbar). The chat display accesses `._textbox` (underlying tkinter Text widget) directly for tag-based bubble styling. `tk.Menu` is kept since customtkinter doesn't replace menus.

- **Config persistence**: `ai_config.json` (stored next to `__main__`) holds the active provider name and per-provider settings (base_url, api_key, model). `AppConfig.load()` fills missing keys from `DEFAULT_CONFIG`.

- **Save system**: Saves go to `saves/<YYYY-MM-DD>/` relative to the project root. Pet state is serialized via `pickle` (`PetState.to_dict()` → pickle → `.dat`). Chat history is text-based (one line per message with timestamp).

### Threading Pattern

AI calls and connection tests run in daemon threads. UI updates are dispatched back to the main thread via `self.root.after(0, callback)`. The send button and input are disabled during AI processing.

### Language

All UI strings and comments are in Chinese (Simplified). The system prompt for the AI pet character is also Chinese — the cat responds in cute cat-speak with "喵~" expressions.
