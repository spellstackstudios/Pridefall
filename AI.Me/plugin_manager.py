"""Only explicitly registered, trusted Python modules run in Maistro."""
from pathlib import Path
import importlib
import json
import os
import tempfile

SETTINGS = Path(__file__).with_name("maistro-plugins.json")
REGISTRY = {
    "mouse_keyboard": ("Mouse & Keyboard", True,
        "Clicks from the client area's top left. Fill clicks and types without Enter.",
        ("Input click Window title at 100 80", "Input fill Window title at 100 80 : Hello")),
    "screen_vision": ("Screen Vision", True,
        "Saves a primary screen PNG locally. Use Ask about screen to review and share.",
        ("Capture screen", "Take a screenshot")),
    "desktop_control": ("Desktop Control", True,
        "Reads visible window titles and changes window state.",
        ("List windows", "Focus ChatGPT", "Minimize Maistro",
         "Maximize Maistro", "Restore Maistro")),
}

def settings():
    try:
        data = json.loads(SETTINGS.read_text(encoding="utf8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or any(type(v) is not bool for v in data.values()):
        raise ValueError("Invalid maistro-plugins.json. Expected true or false per plugin.")
    return data

def enabled(key):
    return settings().get(key, (REGISTRY if key in REGISTRY else COMPANION)[key][1])

def configure(key, value):
    if (key not in REGISTRY and key not in COMPANION) or type(value) is not bool:
        raise ValueError("Unknown plugin or invalid setting")
    data = settings()
    data[key] = value
    with tempfile.NamedTemporaryFile(dir=SETTINGS.parent, delete=False) as file:
        path = Path(file.name)
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf8")
        os.replace(path, SETTINGS)
    finally:
        path.unlink(missing_ok=True)

def dispatch(text):
    for key, (name, *_) in REGISTRY.items():
        try:
            plugin = importlib.import_module("plugins." + key)
            command = plugin.parse(text)
            if command is None:
                continue
            if not enabled(key):
                return name + " is disabled. Enable it in Plugin Center."
            return plugin.execute(command)
        except Exception as exc:
            return f"{name} error: {exc}. Request stopped locally."
    return None

def center(parent, insert):
    import tkinter as tk
    from tkinter import messagebox
    existing = parent.children.get("plugin_center")
    if existing:
        existing.deiconify()
        existing.lift()
        return
    panel = tk.Toplevel(parent, name="plugin_center", bg="#101724")
    panel.title("Maistro  /  Plugin Center")
    panel.transient(parent)
    panel.columnconfigure(0, weight=1)
    bg, card, fg, mint = "#101724", "#1c293b", "#edf3fa", "#79edcd"
    tk.Label(panel, text="Plugin Center", font=("Segoe UI", 17, "bold"),
             bg=bg, fg=fg).pack(anchor="w", padx=22, pady=(18, 4))
    tk.Label(panel, text="Local commands run before either assistant. Changes save immediately.",
             bg=bg, fg="#aac2d8").pack(anchor="w", padx=22, pady=(0, 10))

    def render(key):
        name, _, access, examples = REGISTRY[key]
        box = tk.Frame(panel, bg=card, padx=16, pady=14)
        box.pack(fill="x", padx=22, pady=8)
        top = tk.Frame(box, bg=card)
        top.pack(fill="x")
        tk.Label(top, text=name, font=("Segoe UI", 13, "bold"), bg=card, fg=fg).pack(side="left")
        def toggle():
            try:
                configure(key, not enabled(key))
                refresh()
            except (ValueError, OSError) as exc:
                messagebox.showerror(name, str(exc), parent=panel)
        switch = tk.Button(top, command=toggle, relief="flat", padx=12)
        switch.pack(side="right")
        def refresh():
            try:
                on = enabled(key)
                switch.configure(text="Enabled  ·  Disable" if on else "Disabled  ·  Enable",
                                 bg=mint if on else "#c2ccda", fg=bg)
            except (ValueError, OSError) as exc:
                switch.configure(text="Settings error", bg="#ffad98")
                messagebox.showerror(name, str(exc), parent=panel)
        refresh()
        tk.Label(box, text=access, bg=card, fg=fg).pack(anchor="w", pady=8)
        tk.Label(box, text="Select a command to draft it in Maistro", bg=card, fg=mint).pack(anchor="w")
        grid = tk.Frame(box, bg=card)
        grid.pack(anchor="w", pady=(6, 0))
        def choose(text):
            if insert(text):
                panel.destroy()
            else:
                messagebox.showinfo(name, "Stop listening and clear your draft first.", parent=panel)
        for i, text in enumerate(examples):
            tk.Button(grid, text=text, command=lambda t=text: choose(t), bg=bg, fg=fg,
                      relief="flat", padx=9, pady=5).grid(row=i//3, column=i%3, padx=3, pady=3, sticky="ew")
    for key in REGISTRY:
        render(key)
    tk.Button(panel, text="Done", command=panel.destroy, bg=mint, fg=bg,
              relief="flat", padx=22, pady=5).pack(anchor="e", padx=22, pady=14)



# Event-driven companion plugins have their own right-click menu.
COMPANION = {
    "barge": ("Voice interruption", False),
    "screen_context": ("Screen context in live voice", False),
    "workflows": ("Saved workflows", True),
    "providers": ("Model selection", True),
    
}

