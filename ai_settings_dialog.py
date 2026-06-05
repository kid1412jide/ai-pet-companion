"""AI 设置对话框 — 多提供商配置界面"""

import threading
import queue
import tkinter as tk
from tkinter import messagebox

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

from config import AppConfig, PROVIDER_NAMES, CLOUD_MODEL_PRESETS, CLOUD_PRESET_LABELS
from ai_providers import create_provider


class AISettingsDialog:
    """AI 提供商设置弹窗"""

    PROVIDERS = ["ollama", "openai_compatible", "anthropic", "gemini", "mimo"]
    PROVIER_LABELS = [PROVIDER_NAMES[k] for k in PROVIDERS]

    def __init__(self, parent, config: AppConfig, on_save=None):
        self.config = config
        self.on_save = on_save
        self._testing = False
        self._ui_queue = queue.Queue()

        if ctk:
            self._build_ctk(parent)
        else:
            self._build_tk(parent)

        self._load_current_config()
        self._poll_ui_queue()

    def _build_ctk(self, parent):
        self.win = ctk.CTkToplevel(parent)
        self.win.title("AI 设置")
        self.win.geometry("560x540")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()

        # 标题
        ctk.CTkLabel(self.win, text="AI 提供商设置",
                     font=("微软雅黑", 18, "bold")).pack(pady=(16, 8))

        # 提供商选择
        prov_frame = ctk.CTkFrame(self.win, fg_color="transparent")
        prov_frame.pack(fill=tk.X, padx=24, pady=(8, 4))
        ctk.CTkLabel(prov_frame, text="选择提供商:", font=("微软雅黑", 12)).pack(anchor="w")
        self.prov_var = tk.StringVar()
        self.prov_combo = ctk.CTkComboBox(
            prov_frame, values=self.PROVIER_LABELS,
            variable=self.prov_var, command=self._on_provider_change,
            font=("微软雅黑", 11), width=300,
        )
        self.prov_combo.pack(fill=tk.X, pady=(4, 0))
        self.prov_var.set(PROVIDER_NAMES.get(self.config.provider, PROVIDER_NAMES["openai_compatible"]))

        # 动态表单区域
        self.form_frame = ctk.CTkFrame(self.win)
        self.form_frame.pack(fill=tk.X, padx=24, pady=8)

        self._build_form_fields()

        # 测试连接
        test_frame = ctk.CTkFrame(self.win, fg_color="transparent")
        test_frame.pack(fill=tk.X, padx=24, pady=4)
        self.btn_test = ctk.CTkButton(
            test_frame, text="测试连接", font=("微软雅黑", 12),
            command=self._test_connection, width=120,
        )
        self.btn_test.pack(side=tk.LEFT)
        self.test_label = ctk.CTkLabel(test_frame, text="", font=("微软雅黑", 11))
        self.test_label.pack(side=tk.LEFT, padx=12)

        # 底部按钮
        btn_frame = ctk.CTkFrame(self.win, fg_color="transparent")
        btn_frame.pack(fill=tk.X, padx=24, pady=(16, 20))
        ctk.CTkButton(btn_frame, text="保存", font=("微软雅黑", 13, "bold"),
                      command=self._save, width=120, height=36).pack(side=tk.RIGHT, padx=(8, 0))
        ctk.CTkButton(btn_frame, text="取消", font=("微软雅黑", 13),
                      command=self.win.destroy, width=120, height=36,
                      fg_color="#95A5A6", hover_color="#7F8C8D").pack(side=tk.RIGHT)

    def _build_tk(self, parent):
        self.win = tk.Toplevel(parent)
        self.win.title("AI 设置")
        self.win.geometry("560x540")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.configure(bg="#FDF6EC")

        tk.Label(self.win, text="AI 提供商设置",
                 font=("微软雅黑", 18, "bold"), bg="#FDF6EC").pack(pady=(16, 8))

        prov_frame = tk.Frame(self.win, bg="#FDF6EC")
        prov_frame.pack(fill=tk.X, padx=24, pady=(8, 4))
        tk.Label(prov_frame, text="选择提供商:", font=("微软雅黑", 12),
                 bg="#FDF6EC").pack(anchor="w")
        self.prov_var = tk.StringVar()
        from tkinter import ttk
        self.prov_combo = ttk.Combobox(
            prov_frame, values=self.PROVIER_LABELS,
            textvariable=self.prov_var, state="readonly", width=30,
        )
        self.prov_combo.pack(fill=tk.X, pady=(4, 0))
        self.prov_combo.bind("<<ComboboxSelected>>", self._on_provider_change_tk)
        self.prov_var.set(PROVIDER_NAMES.get(self.config.provider, PROVIDER_NAMES["openai_compatible"]))

        self.form_frame = tk.Frame(self.win, bg="#FFFFFF", relief=tk.GROOVE, bd=1)
        self.form_frame.pack(fill=tk.X, padx=24, pady=8)

        self._build_form_fields_tk()

        test_frame = tk.Frame(self.win, bg="#FDF6EC")
        test_frame.pack(fill=tk.X, padx=24, pady=4)
        self.btn_test = tk.Button(test_frame, text="测试连接", font=("微软雅黑", 12),
                                  command=self._test_connection)
        self.btn_test.pack(side=tk.LEFT)
        self.test_label = tk.Label(test_frame, text="", font=("微软雅黑", 11), bg="#FDF6EC")
        self.test_label.pack(side=tk.LEFT, padx=12)

        btn_frame = tk.Frame(self.win, bg="#FDF6EC")
        btn_frame.pack(fill=tk.X, padx=24, pady=(16, 20))
        tk.Button(btn_frame, text="保存", font=("微软雅黑", 13, "bold"),
                  command=self._save, width=10).pack(side=tk.RIGHT, padx=(8, 0))
        tk.Button(btn_frame, text="取消", font=("微软雅黑", 13),
                  command=self.win.destroy, width=10).pack(side=tk.RIGHT)

    # ──── 表单字段构建 ────

    def _build_form_fields(self):
        """构建 customtkinter 表单字段"""
        for w in self.form_frame.winfo_children():
            w.destroy()

        self.fields = {}
        self.preset_var = None
        provider = self._current_provider_key()

        if provider == "ollama":
            self._add_field("base_url", "API 地址:", "http://localhost:11434")
            self._add_field("model", "模型:", "")
        elif provider == "openai_compatible":
            self._add_preset_selector()
            self._add_field("base_url", "API 地址:", "https://api.siliconflow.com/v1")
            self._add_field("api_key", "API 密钥:", "", show="*")
            self._add_field("model", "模型:", "")
        elif provider == "anthropic":
            self._add_field("api_key", "API 密钥:", "", show="*")
            self._add_field("model", "模型:", "")
        elif provider == "gemini":
            self._add_field("api_key", "API 密钥:", "", show="*")
            self._add_field("model", "模型:", "")
        elif provider == "mimo":
            self._add_field("api_key", "API 密钥:", "", show="*")
            self._add_field("model", "模型:", "mimo-v2-flash")

    def _build_form_fields_tk(self):
        """构建 tkinter 表单字段"""
        for w in self.form_frame.winfo_children():
            w.destroy()

        self.fields = {}
        self.preset_var = None
        provider = self._current_provider_key()

        if provider == "ollama":
            self._add_field_tk("base_url", "API 地址:", "http://localhost:11434")
            self._add_field_tk("model", "模型:", "")
        elif provider == "openai_compatible":
            self._add_preset_selector_tk()
            self._add_field_tk("base_url", "API 地址:", "https://api.siliconflow.com/v1")
            self._add_field_tk("api_key", "API 密钥:", "", show="*")
            self._add_field_tk("model", "模型:", "")
        elif provider == "anthropic":
            self._add_field_tk("api_key", "API 密钥:", "", show="*")
            self._add_field_tk("model", "模型:", "")
        elif provider == "gemini":
            self._add_field_tk("api_key", "API 密钥:", "", show="*")
            self._add_field_tk("model", "模型:", "")
        elif provider == "mimo":
            self._add_field_tk("api_key", "API 密钥:", "", show="*")
            self._add_field_tk("model", "模型:", "mimo-v2-flash")

    def _add_field(self, key, label, default, show=None):
        row = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        row.pack(fill=tk.X, padx=12, pady=4)
        ctk.CTkLabel(row, text=label, font=("微软雅黑", 11), width=80).pack(side=tk.LEFT)
        entry = ctk.CTkEntry(row, font=("微软雅黑", 11), show=show or "")
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))
        if default:
            entry.insert(0, default)
        self.fields[key] = entry

    def _add_preset_selector(self):
        row = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        row.pack(fill=tk.X, padx=12, pady=4)
        ctk.CTkLabel(row, text="云端预设:", font=("微软雅黑", 11), width=80).pack(side=tk.LEFT)
        self.preset_var = tk.StringVar(value="自定义")
        values = ["自定义"] + [preset["label"] for preset in CLOUD_MODEL_PRESETS.values()]
        combo = ctk.CTkComboBox(
            row, values=values, variable=self.preset_var,
            command=self._on_preset_change, font=("微软雅黑", 11),
        )
        combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))

    def _add_field_tk(self, key, label, default, show=None):
        row = tk.Frame(self.form_frame, bg="white")
        row.pack(fill=tk.X, padx=12, pady=4)
        tk.Label(row, text=label, font=("微软雅黑", 11), bg="white", width=10, anchor="w").pack(side=tk.LEFT)
        entry = tk.Entry(row, font=("微软雅黑", 11), show=show or "")
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        if default:
            entry.insert(0, default)
        self.fields[key] = entry

    def _add_preset_selector_tk(self):
        row = tk.Frame(self.form_frame, bg="white")
        row.pack(fill=tk.X, padx=12, pady=4)
        tk.Label(row, text="云端预设:", font=("微软雅黑", 11),
                 bg="white", width=10, anchor="w").pack(side=tk.LEFT)
        self.preset_var = tk.StringVar(value="自定义")
        values = ["自定义"] + [preset["label"] for preset in CLOUD_MODEL_PRESETS.values()]
        from tkinter import ttk
        combo = ttk.Combobox(
            row, values=values, textvariable=self.preset_var,
            state="readonly", width=30,
        )
        combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        combo.bind("<<ComboboxSelected>>", self._on_preset_change_tk)

    # ──── 事件处理 ────

    def _current_provider_key(self):
        label = self.prov_var.get()
        for k, v in PROVIDER_NAMES.items():
            if v == label:
                return k
        return "ollama"

    def _on_provider_change(self, value=None):
        self._build_form_fields()
        self._load_current_config()
        self.test_label.configure(text="")

    def _on_provider_change_tk(self, event=None):
        self._build_form_fields_tk()
        self._load_current_config()
        self.test_label.config(text="")

    def _on_preset_change(self, value=None):
        self._apply_selected_preset()
        self.test_label.configure(text="")

    def _on_preset_change_tk(self, event=None):
        self._apply_selected_preset()
        self.test_label.config(text="")

    def _poll_ui_queue(self):
        try:
            while True:
                event = self._ui_queue.get_nowait()
                kind = event[0]
                if kind == "test_result":
                    _, msg, color = event
                    if ctk:
                        self.test_label.configure(text=msg, text_color=color)
                        self.btn_test.configure(state="normal")
                    else:
                        self.test_label.config(text=msg, fg=color)
                        self.btn_test.config(state="normal")
        except queue.Empty:
            pass
        except tk.TclError:
            return

        try:
            if self.win.winfo_exists():
                self.win.after(100, self._poll_ui_queue)
        except tk.TclError:
            return

    def _selected_preset_key(self):
        if self.preset_var is None:
            return ""
        return CLOUD_PRESET_LABELS.get(self.preset_var.get(), "")

    def _apply_selected_preset(self):
        preset_key = self._selected_preset_key()
        if not preset_key:
            return
        preset = CLOUD_MODEL_PRESETS[preset_key]
        self._set_field("base_url", preset["base_url"])
        self._set_field("model", preset["model"])

    def _load_current_config(self):
        provider = self._current_provider_key()
        pcfg = self.config.get_provider_config(provider)
        if provider == "openai_compatible" and self.preset_var is not None:
            preset = CLOUD_MODEL_PRESETS.get(pcfg.get("preset", ""))
            self.preset_var.set(preset["label"] if preset else "自定义")
        for key, entry in self.fields.items():
            val = pcfg.get(key, "")
            self._set_field(key, val)

    def _get_field(self, key):
        entry = self.fields.get(key)
        if entry is None:
            return ""
        if ctk and isinstance(entry, ctk.CTkEntry):
            return entry.get().strip()
        return entry.get().strip()

    def _set_field(self, key, value):
        entry = self.fields.get(key)
        if entry is None:
            return
        entry.delete(0, tk.END)
        entry.insert(0, value or "")

    def _test_connection(self):
        if self._testing:
            return
        self._testing = True
        self.btn_test.configure(state="disabled") if ctk else self.btn_test.config(state="disabled")

        # 在主线程读取控件值（tkinter 控件不能跨线程访问）
        provider_key = self._current_provider_key()
        field_values = {key: self._get_field(key) for key in self.fields}

        def do_test():
            try:
                # 临时构建配置测试
                test_config = AppConfig()
                test_config._data["provider"] = provider_key
                for key, val in field_values.items():
                    test_config._data.setdefault(provider_key, {})[key] = val
                prov = create_provider(test_config)
                ok = prov.is_available()
                msg = "连接成功!" if ok else "连接失败"
                color = "#27AE60" if ok else "#E74C3C"
            except Exception as e:
                msg = f"错误: {e}"
                color = "#E74C3C"
            finally:
                self._testing = False

            self._ui_queue.put(("test_result", msg, color))

        threading.Thread(target=do_test, daemon=True).start()

    def _save(self):
        provider = self._current_provider_key()
        self.config.provider = provider
        for key in self.fields:
            self.config._data.setdefault(provider, {})[key] = self._get_field(key)
        if provider == "openai_compatible":
            self.config._data.setdefault(provider, {})["preset"] = self._selected_preset_key()
        self.config.save()
        messagebox.showinfo("保存成功", "AI 设置已保存")
        if self.on_save:
            self.on_save()
        self.win.destroy()
