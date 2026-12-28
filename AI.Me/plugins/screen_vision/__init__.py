"""One primary-display snapshot per invocation. No background listener."""
from pathlib import Path
import uuid

FOLDER = Path(__file__).resolve().parents[2] / "ScreenCaptures"

def parse(text):
    line = text.lower().strip().rstrip(".!?")
    if line in ("capture screen", "take a screenshot", "capture primary screen"):
        return "primary"

def snapshot():
    from PIL import ImageGrab
    return ImageGrab.grab(all_screens=False)

def save(image):
    FOLDER.mkdir(exist_ok=True)
    path = FOLDER / (uuid.uuid4().hex + ".png")
    with path.open("xb") as output:
        image.save(output, format="PNG")
    return path

def execute(command):
    with snapshot() as image:
        return f"Saved locally in {save(image)}. Nothing sent."

def preview(parent, attach, image):
    import tkinter as tk
    from tkinter import messagebox
    from PIL import ImageTk
    thumb = image.copy()
    thumb.thumbnail((min(900, parent.winfo_screenwidth()-100),
                     min(510, parent.winfo_screenheight()-220)))
    panel = tk.Toplevel(parent, bg="#101724")
    panel.title("Screen Vision  /  Primary display")
    panel.transient(parent)
    panel.photo = ImageTk.PhotoImage(thumb)
    tk.Label(panel, image=panel.photo, bd=0).pack(padx=14, pady=14)
    tk.Label(panel, text="Attach saves a PNG in Skydive / ScreenCaptures. Send shares its path with this Codex chat.",
             bg="#101724", fg="#edf3fa", wraplength=620).pack(padx=14)
    def accept():
        try:
            attach(save(image))
        except OSError as exc:
            messagebox.showerror("Screen Vision", str(exc), parent=panel)
            return
        panel.destroy()
    tk.Button(panel, text="Attach to draft", command=accept, bg="#79edcd",
              relief="flat", padx=14, pady=6).pack(side="right", padx=14, pady=14)
    tk.Button(panel, text="Discard", command=panel.destroy).pack(side="right")
    panel.grab_set()
    panel.focus_set()
    parent.wait_window(panel)
    image.close()

