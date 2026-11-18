"""Janela do assistente local para Windows."""

import json
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import winreg
import sounddevice as sd
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

import pystray
from PIL import Image, ImageDraw

from jarvis import MODEL_NAME, ask_ollama, system_prompt_for
from voice_input import VoiceInput


PROJECT_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = PROJECT_DIR / "assistant_settings.json"
OLLAMA_EXE = PROJECT_DIR / "ollama-runtime" / "ollama.exe"
OLLAMA_API = "http://127.0.0.1:11434"
ACCENTS = {
    "blue": {"label": "Azul", "color": "#078dbb", "active": "#05769e"},
    "purple": {"label": "Roxo", "color": "#805ad5", "active": "#6b46c1"},
    "red": {"label": "Vermelho", "color": "#d7475f", "active": "#bd334a"},
}


def load_settings():
    """Lê as preferências do app. O histórico de conversa não é salvo."""
    try:
        with SETTINGS_FILE.open("r", encoding="utf-8") as file:
            settings = json.load(file)
        return settings if isinstance(settings, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(settings):
    """Guarda preferências simples no próprio diretório do projeto."""
    with SETTINGS_FILE.open("w", encoding="utf-8") as file:
        json.dump(settings, file, ensure_ascii=False, indent=2)


def ask_assistant_name(root, current_name=""):
    """Pergunta o nome na primeira abertura ou permite trocá-lo depois."""
    name = simpledialog.askstring(
        "Nome do assistente",
        "Como você quer chamar seu assistente?",
        initialvalue=current_name or "Jarvis",
        parent=root,
    )
    if name is None:
        return current_name or "Jarvis"
    return " ".join(name.split())[:32] or current_name or "Jarvis"


def windows_uses_light_theme():
    """Lê a preferência de tema do Windows; usa claro se não estiver disponível."""
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return bool(value)
    except OSError:
        return True


def create_tray_image(color="#078dbb"):
    """Desenha o ícone da bandeja usando a cor de destaque atual."""
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((3, 3, 61, 61), fill=color)
    draw.ellipse((9, 9, 55, 55), outline="#8ce8ff", width=2)
    draw.text((23, 17), "A", fill="white", stroke_width=1)
    return image


class AssistantWindow:
    def __init__(self, root):
        self.root = root
        self.settings = load_settings()
        self.assistant_name = str(self.settings.get("assistant_name", "")).strip()
        if not self.assistant_name:
            self.assistant_name = ask_assistant_name(root)
            self.settings["assistant_name"] = self.assistant_name
            self._save_preferences()

        self.theme_choice = self.settings.get("theme", "system")
        if self.theme_choice not in {"system", "light", "dark"}:
            self.theme_choice = "system"
        self.accent_choice = self.settings.get("accent", "blue")
        if self.accent_choice not in ACCENTS:
            self.accent_choice = "blue"
        self.light_theme = self._resolve_light_theme()
        self.palette = self._make_palette(self.light_theme, self.accent_choice)
        self.events = queue.Queue()
        self.messages = [{
            "role": "system",
            "content": system_prompt_for(self.assistant_name),
        }]
        self.reply_parts = []
        self.backend_ready = False
        self.busy = False
        self.voice_busy = False
        self.is_recording = False
        self.selected_input_device = self.settings.get("input_device")
        self.voice_input = VoiceInput(self.selected_input_device)
        self.closing = False
        self.ollama_process = None
        self.tray_icon = None

        self._build_window()
        self._start_tray_icon()
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.root.after(100, self._process_events)
        self._append_message(
            self.assistant_name,
            f"Olá! Eu sou {self.assistant_name}. Pode me perguntar algo.",
            "assistant",
        )
        self.status_label.configure(text="Iniciando o modelo local…")
        threading.Thread(target=self._prepare_ollama, daemon=True).start()

    def _save_preferences(self):
        try:
            save_settings(self.settings)
        except OSError as error:
            messagebox.showerror(
                "Não consegui guardar as preferências",
                f"As mudanças continuam valendo nesta sessão, mas não foram salvas.\n\n{error}",
                parent=self.root,
            )

    def _resolve_light_theme(self):
        if self.theme_choice == "light":
            return True
        if self.theme_choice == "dark":
            return False
        return windows_uses_light_theme()

    @staticmethod
    def _make_palette(light, accent_name):
        accent = ACCENTS.get(accent_name, ACCENTS["blue"])
        if light:
            return {
                "window": "#f2f6f8",
                "panel": "#ffffff",
                "text": "#17242c",
                "muted": "#657781",
                "user": "#e3f5fa",
                "assistant": "#ffffff",
                "border": "#d1e0e6",
                "accent": accent["color"],
                "accent_active": accent["active"],
            }
        return {
            "window": "#171d23",
            "panel": "#202a32",
            "text": "#eaf4f7",
            "muted": "#a6b8c0",
            "user": "#153b4b",
            "assistant": "#202a32",
            "border": "#35464f",
            "accent": accent["color"],
            "accent_active": accent["active"],
        }

    def _build_window(self):
        self.root.title(self.assistant_name)
        self.root.geometry("860x680")
        self.root.minsize(620, 480)
        self.root.configure(bg=self.palette["window"])

        self.style = ttk.Style(self.root)
        self.style.theme_use("clam")
        self._configure_styles()

        outer = ttk.Frame(self.root, style="App.TFrame", padding=20)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="App.TFrame")
        header.pack(fill="x", pady=(0, 16))
        self.menu_button = ttk.Button(
            header,
            text="☰",
            width=3,
            command=self.toggle_sidebar,
        )
        self.menu_button.pack(side="left", padx=(0, 12))

        identity = ttk.Frame(header, style="App.TFrame")
        identity.pack(side="left", fill="x", expand=True)
        self.name_label = ttk.Label(
            identity,
            text=self.assistant_name,
            style="Title.TLabel",
        )
        self.name_label.pack(anchor="w")
        ttk.Label(
            identity,
            text="Assistente local · Qwen3",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        actions = ttk.Frame(header, style="App.TFrame")
        actions.pack(side="right")
        self.theme_button = ttk.Button(
            actions,
            text=self._theme_button_text(),
            command=self.toggle_theme,
        )
        self.theme_button.pack(side="right", padx=(8, 0))
        ttk.Button(actions, text="Nome", command=self.change_name).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(actions, text="Novo chat", command=self.new_conversation).pack(
            side="right"
        )

        content = ttk.Frame(outer, style="App.TFrame")
        content.pack(fill="both", expand=True)
        self.sidebar = ttk.Frame(content, style="Sidebar.TFrame", padding=14)
        self.sidebar.configure(width=178)
        self.sidebar.pack_propagate(False)
        self.sidebar.pack(side="left", fill="y", padx=(0, 12))
        self.sidebar_visible = True
        self._build_sidebar()

        self.chat_area = ttk.Frame(content, style="App.TFrame")
        self.chat_area.pack(side="left", fill="both", expand=True)
        chat_panel = ttk.Frame(self.chat_area, style="Panel.TFrame", padding=1)
        chat_panel.pack(fill="both", expand=True)
        self.transcript = ScrolledText(
            chat_panel,
            wrap="word",
            state="disabled",
            relief="flat",
            borderwidth=0,
            padx=18,
            pady=16,
            background=self.palette["panel"],
            foreground=self.palette["text"],
            insertbackground=self.palette["text"],
            font=("Segoe UI", 10),
            spacing1=3,
            spacing3=8,
        )
        self.transcript.pack(fill="both", expand=True)
        self._configure_transcript_tags()

        footer = ttk.Frame(self.chat_area, style="App.TFrame")
        footer.pack(fill="x", pady=(14, 0))
        self.input_var = tk.StringVar()
        self.input_entry = ttk.Entry(
            footer,
            textvariable=self.input_var,
            style="Chat.TEntry",
        )
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.input_entry.bind("<Return>", self.send_message)
        self.send_button = ttk.Button(
            footer,
            text="Enviar",
            style="Accent.TButton",
            command=self.send_message,
            state="disabled",
        )
        self.send_button.pack(side="right")
        self.mic_button = ttk.Button(
            footer,
            text="Falar",
            command=self.toggle_voice_recording,
        )
        self.mic_button.pack(side="right", padx=(0, 8))

        self.status_label = ttk.Label(
            self.chat_area,
            text="",
            style="Status.TLabel",
        )
        self.status_label.pack(anchor="w", pady=(10, 0))
        self._build_settings_page(content)

    def _configure_styles(self):
        style = self.style
        palette = self.palette
        style.configure(
            "App.TFrame",
            background=palette["window"],
        )
        style.configure(
            "Panel.TFrame",
            background=palette["panel"],
        )
        style.configure(
            "Sidebar.TFrame",
            background=palette["panel"],
        )
        style.configure(
            "Title.TLabel",
            background=palette["window"],
            foreground=palette["text"],
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=palette["window"],
            foreground=palette["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "Status.TLabel",
            background=palette["window"],
            foreground=palette["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "TButton",
            background=palette["panel"],
            foreground=palette["text"],
            bordercolor=palette["border"],
            padding=(11, 7),
            font=("Segoe UI", 9),
        )
        style.map(
            "TButton",
            background=[("active", palette["border"])],
        )
        style.configure(
            "Accent.TButton",
            background=palette["accent"],
            foreground="#ffffff",
            bordercolor=palette["accent"],
            padding=(16, 9),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Accent.TButton",
            background=[
                ("disabled", palette["border"]),
                ("active", palette["accent_active"]),
            ],
        )
        style.configure(
            "Chat.TEntry",
            fieldbackground=palette["panel"],
            foreground=palette["text"],
            insertcolor=palette["text"],
            bordercolor=palette["border"],
            padding=(10, 10),
            font=("Segoe UI", 10),
        )
        style.configure(
            "SidebarTitle.TLabel",
            background=palette["panel"],
            foreground=palette["text"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "SidebarHint.TLabel",
            background=palette["panel"],
            foreground=palette["muted"],
            font=("Segoe UI", 9),
        )
        style.configure("Sidebar.TSeparator", background=palette["border"])

        for key, details in ACCENTS.items():
            name = key.title()
            selected = key == self.accent_choice
            style.configure(
                f"{name}Color.TButton",
                background=details["color"],
                foreground="#ffffff",
                bordercolor=details["color"],
                borderwidth=3 if selected else 1,
                relief="sunken" if selected else "raised",
                padding=(10, 8),
                font=("Segoe UI", 9, "bold"),
            )
            style.map(
                f"{name}Color.TButton",
                background=[("active", details["active"])],
            )

        if hasattr(self, "theme_button"):
            self.theme_button.configure(text=self._theme_button_text())

    def _configure_transcript_tags(self):
        self.transcript.tag_configure(
            "user_name",
            foreground=self.palette["accent"],
            font=("Segoe UI", 10, "bold"),
            spacing1=10,
        )
        self.transcript.tag_configure(
            "assistant_name",
            foreground=self.palette["text"],
            font=("Segoe UI", 10, "bold"),
            spacing1=10,
        )
        self.transcript.tag_configure(
            "message_body",
            foreground=self.palette["text"],
            font=("Segoe UI", 10),
            lmargin1=4,
            lmargin2=4,
        )

    def _build_sidebar(self):
        ttk.Button(
            self.sidebar,
            text="Configurações",
            command=self.show_settings,
        ).pack(fill="x", pady=(0, 14))
        ttk.Label(
            self.sidebar,
            text="Aparência",
            style="SidebarTitle.TLabel",
        ).pack(anchor="w", pady=(2, 14))
        ttk.Label(
            self.sidebar,
            text="Cor de destaque",
            style="SidebarHint.TLabel",
        ).pack(anchor="w", pady=(0, 8))

        self.color_buttons = {}
        for key, details in ACCENTS.items():
            button = ttk.Button(
                self.sidebar,
                text=details["label"],
                style=f"{key.title()}Color.TButton",
                command=lambda color=key: self.set_accent(color),
            )
            button.pack(fill="x", pady=4)
            self.color_buttons[key] = button

        ttk.Separator(
            self.sidebar,
            orient="horizontal",
            style="Sidebar.TSeparator",
        ).pack(fill="x", pady=14)
        ttk.Button(
            self.sidebar,
            text="Seguir tema do Windows",
            command=self.follow_windows_theme,
        ).pack(fill="x")

    def _build_settings_page(self, parent):
        self.settings_page = ttk.Frame(parent, style="App.TFrame", padding=24)
        ttk.Label(
            self.settings_page, text="Configurações", style="Title.TLabel"
        ).pack(anchor="w", pady=(0, 22))
        ttk.Button(
            self.settings_page, text="Voltar ao chat", command=self.show_chat
        ).pack(anchor="w", pady=(0, 18))
        ttk.Label(
            self.settings_page,
            text="Dispositivo de entrada de áudio (Microfone)",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(0, 8))
        row = ttk.Frame(self.settings_page, style="App.TFrame")
        row.pack(fill="x")
        self.microphone_var = tk.StringVar()
        self.microphone_combo = ttk.Combobox(
            row, textvariable=self.microphone_var, state="readonly"
        )
        self.microphone_combo.pack(side="left", fill="x", expand=True)
        self.microphone_combo.bind("<<ComboboxSelected>>", self._select_microphone)
        ttk.Button(row, text="Atualizar lista", command=self.refresh_microphones).pack(
            side="left", padx=(8, 0)
        )
        self.microphone_status = ttk.Label(
            self.settings_page, text="", style="Status.TLabel"
        )
        self.microphone_status.pack(anchor="w", pady=(10, 16))
        self.test_microphone_button = ttk.Button(
            self.settings_page,
            text="Testar microfone",
            command=self.test_selected_microphone,
        )
        self.test_microphone_button.pack(anchor="w")
        self._microphone_options = {}
        self.refresh_microphones()

    def show_settings(self):
        self.chat_area.pack_forget()
        self.settings_page.pack(side="left", fill="both", expand=True)

    def show_chat(self):
        self.settings_page.pack_forget()
        self.chat_area.pack(side="left", fill="both", expand=True)

    def refresh_microphones(self):
        try:
            devices = self.voice_input.list_input_devices()
        except Exception as error:
            self.microphone_combo.configure(values=[])
            self.microphone_var.set("")
            self.microphone_status.configure(text=f"Não consegui listar microfones: {error}")
            return
        self._microphone_options = {}
        for index, device in devices:
            label = f"[{index}] {device['name']} ({device['max_input_channels']} canais)"
            self._microphone_options[label] = index
        labels = list(self._microphone_options)
        self.microphone_combo.configure(values=labels)
        selected = next(
            (label for label, index in self._microphone_options.items()
             if index == self.selected_input_device),
            None,
        )
        if selected:
            self.microphone_var.set(selected)
            self.microphone_status.configure(text=f"Selecionado: {selected}")
        elif labels:
            if self.selected_input_device is not None:
                self.microphone_var.set("")
                self.microphone_status.configure(
                    text="O microfone salvo não está disponível. Selecione outro."
                )
            else:
                default_index = sd.default.device[0]
                default_label = next(
                    (label for label, index in self._microphone_options.items()
                     if index == default_index), labels[0]
                )
                self.microphone_var.set(default_label)
                self.microphone_status.configure(text="Nenhum microfone salvo ainda.")
        else:
            self.microphone_var.set("")
            self.microphone_status.configure(text="Nenhum microfone de entrada foi encontrado.")

    def _select_microphone(self, _event=None):
        label = self.microphone_var.get()
        if label not in self._microphone_options:
            return
        self.selected_input_device = self._microphone_options[label]
        self.voice_input.device_index = self.selected_input_device
        self.settings["input_device"] = self.selected_input_device
        self._save_preferences()
        self.microphone_status.configure(text=f"Selecionado: {label}")

    def test_selected_microphone(self):
        device_index = self._microphone_options.get(self.microphone_var.get())
        if device_index is None:
            self.microphone_status.configure(text="Selecione um microfone disponível primeiro.")
            return
        self.test_microphone_button.configure(state="disabled")
        self.microphone_status.configure(text="Testando por menos de um segundo…")

        def work():
            try:
                level = self.voice_input.test_microphone(device_index)
                self.events.put(("mic_test_done", level))
            except Exception as error:
                self.events.put(("mic_test_error", str(error)))

        threading.Thread(target=work, daemon=True).start()

    def _theme_button_text(self):
        return "Modo escuro" if self.light_theme else "Modo claro"

    def _apply_appearance(self):
        self.light_theme = self._resolve_light_theme()
        self.palette = self._make_palette(self.light_theme, self.accent_choice)
        self.root.configure(bg=self.palette["window"])
        self._configure_styles()
        self.transcript.configure(
            background=self.palette["panel"],
            foreground=self.palette["text"],
            insertbackground=self.palette["text"],
        )
        self._configure_transcript_tags()

    def toggle_sidebar(self):
        if self.sidebar_visible:
            self.sidebar.pack_forget()
            self.sidebar_visible = False
        else:
            self.sidebar.pack(
                side="left",
                fill="y",
                padx=(0, 12),
                before=self.chat_area,
            )
            self.sidebar_visible = True

    def set_accent(self, accent_name):
        if accent_name not in ACCENTS:
            return
        self.accent_choice = accent_name
        self.settings["accent"] = accent_name
        self._apply_appearance()
        if self.tray_icon:
            self.tray_icon.icon = create_tray_image(self.palette["accent"])
        self._save_preferences()

    def toggle_theme(self):
        self.theme_choice = "dark" if self.light_theme else "light"
        self.settings["theme"] = self.theme_choice
        self._apply_appearance()
        self._save_preferences()

    def follow_windows_theme(self):
        self.theme_choice = "system"
        self.settings["theme"] = "system"
        self._apply_appearance()
        self._save_preferences()

    def _append_message(self, speaker, text, kind):
        self.transcript.configure(state="normal")
        tag = "user_name" if kind == "user" else "assistant_name"
        self.transcript.insert("end", f"{speaker}\n", tag)
        if text:
            self.transcript.insert("end", f"{text}\n\n", "message_body")
        self.transcript.configure(state="disabled")
        self.transcript.see("end")

    def _append_stream_chunk(self, chunk):
        self.transcript.configure(state="normal")
        self.transcript.insert("end", chunk, "message_body")
        self.transcript.configure(state="disabled")
        self.transcript.see("end")

    def send_message(self, _event=None):
        question = self.input_var.get().strip()
        if (
            not question
            or self.busy
            or self.voice_busy
            or self.is_recording
            or not self.backend_ready
        ):
            return "break"

        self.input_var.set("")
        self._append_message("Você", question, "user")
        self.messages.append({"role": "user", "content": question})
        self.transcript.configure(state="normal")
        self.transcript.insert("end", f"{self.assistant_name}\n", "assistant_name")
        self.transcript.configure(state="disabled")
        self.transcript.see("end")
        self.reply_parts = []
        self.busy = True
        self.send_button.configure(state="disabled")
        self.mic_button.configure(state="disabled")
        self.status_label.configure(text="Pensando…")

        conversation = [dict(message) for message in self.messages]

        def work():
            try:
                answer = ask_ollama(
                    conversation,
                    on_chunk=lambda part: self.events.put(("chunk", part)),
                )
                self.events.put(("reply_done", answer))
            except RuntimeError as error:
                self.events.put(("reply_error", str(error)))

        threading.Thread(target=work, daemon=True).start()
        return "break"

    def toggle_voice_recording(self):
        if self.busy or self.voice_busy:
            return
        if self.is_recording:
            self._stop_voice_recording()
            return

        try:
            self.voice_input.start_recording()
        except Exception as error:
            self.status_label.configure(text="Não consegui acessar o microfone")
            messagebox.showerror(
                "Problema com o microfone",
                "Confira se há um microfone conectado e se o Windows permite "
                f"que aplicativos de área de trabalho o acessem.\n\n{error}",
                parent=self.root,
            )
            return

        self.is_recording = True
        self.mic_button.configure(text="Parar", style="Accent.TButton")
        self.input_entry.configure(state="disabled")
        self.send_button.configure(state="disabled")
        self.status_label.configure(
            text="Gravando… clique em Parar quando terminar de falar"
        )

    def _stop_voice_recording(self):
        self.is_recording = False
        try:
            audio = self.voice_input.stop_recording()
        except Exception as error:
            self._restore_voice_controls()
            self.status_label.configure(text="Não consegui encerrar a gravação")
            messagebox.showerror(
                "Problema na gravação",
                str(error),
                parent=self.root,
            )
            return

        self.voice_busy = True
        self.mic_button.configure(
            text="Transcrevendo…",
            style="Accent.TButton",
            state="disabled",
        )
        self.status_label.configure(text="Convertendo sua fala em texto no computador…")

        def work():
            try:
                transcript = self.voice_input.transcribe(audio)
                self.events.put(("voice_done", transcript))
            except Exception as error:
                self.events.put(("voice_error", str(error)))

        threading.Thread(target=work, daemon=True).start()

    def _restore_voice_controls(self):
        self.voice_busy = False
        self.is_recording = False
        self.input_entry.configure(state="normal")
        self.mic_button.configure(text="Falar", style="TButton", state="normal")
        self.send_button.configure(
            state="normal" if self.backend_ready and not self.busy else "disabled"
        )

    def new_conversation(self):
        if self.busy or self.voice_busy or self.is_recording:
            return
        self.messages = [{
            "role": "system",
            "content": system_prompt_for(self.assistant_name),
        }]
        self.transcript.configure(state="normal")
        self.transcript.delete("1.0", "end")
        self.transcript.configure(state="disabled")
        self._append_message(
            self.assistant_name,
            f"Conversa limpa. O que você gostaria de fazer?",
            "assistant",
        )

    def change_name(self):
        new_name = ask_assistant_name(self.root, self.assistant_name)
        if new_name == self.assistant_name:
            return
        self.assistant_name = new_name
        self.settings["assistant_name"] = new_name
        self._save_preferences()
        self.root.title(new_name)
        self.name_label.configure(text=new_name)
        self.messages[0] = {
            "role": "system",
            "content": system_prompt_for(new_name),
        }
        if self.tray_icon:
            self.tray_icon.title = new_name

    def _start_tray_icon(self):
        menu = pystray.Menu(
            pystray.MenuItem(
                "Abrir assistente",
                lambda _icon, _item: self.events.put(("tray_open", None)),
                default=True,
            ),
            pystray.MenuItem(
                "Encerrar",
                lambda _icon, _item: self.events.put(("tray_quit", None)),
            ),
        )
        self.tray_icon = pystray.Icon(
            "assistente-local",
            create_tray_image(self.palette["accent"]),
            self.assistant_name,
            menu,
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def hide_to_tray(self):
        self.root.withdraw()

    def _show_window(self):
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.focus_force()
        self.input_entry.focus_set()

    def _quit(self):
        if self.closing:
            return
        self.closing = True
        if self.is_recording:
            try:
                self.voice_input.stop_recording()
            except Exception:
                pass
            self.is_recording = False
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        if self.ollama_process and self.ollama_process.poll() is None:
            try:
                self.ollama_process.terminate()
                self.ollama_process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    self.ollama_process.kill()
                except OSError:
                    pass
        self.root.destroy()

    def _server_models(self):
        request = urllib.request.Request(f"{OLLAMA_API}/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=1.5) as response:
            data = json.loads(response.read().decode("utf-8"))
        return [model.get("name", "") for model in data.get("models", [])]

    def _prepare_ollama(self):
        try:
            try:
                model_names = self._server_models()
            except (OSError, urllib.error.URLError):
                if not OLLAMA_EXE.exists():
                    raise RuntimeError(
                        "Não encontrei o Ollama portátil na pasta do projeto. "
                        "Confira se a pasta ollama-runtime está presente."
                    )
                environment = os.environ.copy()
                environment["USERPROFILE"] = str(PROJECT_DIR / "local-profile")
                environment["OLLAMA_MODELS"] = str(PROJECT_DIR / "models")
                self.ollama_process = subprocess.Popen(
                    [str(OLLAMA_EXE), "serve"],
                    cwd=str(PROJECT_DIR),
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )

                deadline = time.monotonic() + 40
                while time.monotonic() < deadline and not self.closing:
                    try:
                        model_names = self._server_models()
                        break
                    except (OSError, urllib.error.URLError):
                        time.sleep(0.5)
                else:
                    raise RuntimeError(
                        "O Ollama não respondeu. Confira se ele consegue iniciar."
                    )

            if MODEL_NAME not in model_names:
                raise RuntimeError(
                    f"Não encontrei o modelo {MODEL_NAME}. "
                    "Confira se a pasta models está presente no projeto."
                )
            self.events.put(("backend_ready", None))
        except (RuntimeError, OSError, urllib.error.URLError) as error:
            self.events.put(("backend_error", str(error)))

    def _process_events(self):
        if self.closing:
            return
        while True:
            try:
                event, value = self.events.get_nowait()
            except queue.Empty:
                break

            if event == "backend_ready":
                self.backend_ready = True
                if not self.busy and not self.voice_busy and not self.is_recording:
                    self.send_button.configure(state="normal")
                    self.status_label.configure(
                        text="Pronto · modelo local neste computador"
                    )
                if not self.is_recording and not self.voice_busy:
                    self.input_entry.focus_set()
            elif event == "backend_error":
                self.status_label.configure(text="O modelo local não iniciou")
                self._append_message(
                    self.assistant_name,
                    value,
                    "assistant",
                )
            elif event == "chunk":
                self.reply_parts.append(value)
                self._append_stream_chunk(value)
            elif event == "reply_done":
                self.messages.append({"role": "assistant", "content": value})
                self.transcript.configure(state="normal")
                self.transcript.insert("end", "\n\n")
                self.transcript.configure(state="disabled")
                self.transcript.see("end")
                self.busy = False
                self.send_button.configure(state="normal")
                self.mic_button.configure(state="normal")
                self.status_label.configure(text="Pronto · modelo local neste computador")
                self.input_entry.focus_set()
            elif event == "reply_error":
                if self.messages and self.messages[-1]["role"] == "user":
                    self.messages.pop()
                self._append_stream_chunk(f"\nNão consegui responder: {value}")
                self.transcript.configure(state="normal")
                self.transcript.insert("end", "\n\n")
                self.transcript.configure(state="disabled")
                self.busy = False
                self.send_button.configure(state="normal" if self.backend_ready else "disabled")
                self.mic_button.configure(state="normal")
                self.status_label.configure(text="Pronto para outra pergunta")
            elif event == "voice_done":
                self._restore_voice_controls()
                if value:
                    self.input_var.set(value)
                    if self.backend_ready:
                        self.send_message()
                    else:
                        self.status_label.configure(
                            text="Fala reconhecida; aguardando o modelo de conversa…"
                        )
                else:
                    self.status_label.configure(
                        text="Não reconheci fala. Tente novamente falando mais perto do microfone."
                    )
            elif event == "voice_error":
                self._restore_voice_controls()
                self.status_label.configure(text="Não consegui transcrever a gravação")
                messagebox.showerror(
                    "Problema na transcrição",
                    "O reconhecimento de voz local encontrou um erro:\n\n" + value,
                    parent=self.root,
                )
            elif event == "mic_test_done":
                self.test_microphone_button.configure(state="normal")
                if value > 0.002:
                    self.microphone_status.configure(
                        text=f"Sinal de áudio recebido (nível: {value:.4f})."
                    )
                else:
                    self.microphone_status.configure(
                        text="O dispositivo abriu, mas não detectei sinal. Confira o volume e fale perto do microfone."
                    )
            elif event == "mic_test_error":
                self.test_microphone_button.configure(state="normal")
                self.microphone_status.configure(
                    text="O microfone selecionado não pôde ser acessado. Escolha outro ou atualize a lista."
                )
                messagebox.showwarning(
                    "Microfone indisponível", value, parent=self.root
                )
            elif event == "tray_open":
                self._show_window()
            elif event == "tray_quit":
                self._quit()
                return

        self.root.after(100, self._process_events)


def main():
    root = tk.Tk()
    AssistantWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
