import os
import re
import subprocess
import sys
import tkinter as tk
import webbrowser

from gacha_random import choose_category, run_gacha

BG = "#1f1f1f"
PANEL_BG = "#212121"
BUTTON_BG = "#111"
WHITE = "#FFF"
ACTIVE = "#11d939"
CATEGORIES = {"ability": "Abilities", "item": "Items", "trait": "Traits", "skill": "Skills", "familiar": "Familiars"}
PRESETS = [
    ("Bronze", 0.1, 1.3, 3.3, "bronze.png"),
    ("Silver", 0.5, 2.3, 4.3, "silver.png"),
    ("Gold", 1.5, 3.3, 5.3, "gold.png"),
    ("Platinum", 2.5, 4.3, 6.3, "platinum.png"),
    ("Diamond", 3.5, 5.3, 7.3, "diamond.png"),
    ("Legendary", 4.5, 6.3, 8.3, "legendary.png"),
    ("Mythical", 5.5, 7.3, 9.3, "mythical.png"),
    ("Divine", 6.5, 8.3, 10.0, "divine.png"),
]
FILTER_LABELS = {"pgmode": "PG Mode", "classicfamiliar": "Classic Familiars", "scifi": "No Scifi"}
FONT_OPTIONS = ["Courier", "Arial", "Times New Roman", "Comic Sans MS", "Papyrus", "Wingdings"]

root = None
font_selection = None
original_stdout = sys.stdout
ui, images, category_buttons, preset_buttons, spinboxes, filter_buttons, font_widgets = {}, {}, {}, [], {}, {}, []
state = {
    "font": "Courier",
    "active_modes": set(CATEGORIES),
    "filters": {name: False for name in FILTER_LABELS},
    "logs_enabled": False,
    "log_frame": None,
    "settings_window": None,
}


def place(widget, x, y, **kwargs):
    widget.place(x=x, y=y, in_=widget.master, **kwargs)
    return widget


def fonted(widget, size):
    widget.config(font=(state["font"], size))
    font_widgets.append((widget, size))
    return widget


def load_image(name, filename):
    images[name] = tk.PhotoImage(file=os.path.join("images", filename))
    return images[name]


def image_button(name, filename, x, y, command):
    return place(tk.Button(root, image=load_image(name, filename), command=command, borderwidth=0, highlightthickness=0, activebackground=BG), x, y)


def prepare_gacha():
    result = run_gacha(state["active_modes"], spinboxes["min"].get(), spinboxes["avg"].get(), spinboxes["max"].get(), state["filters"])
    element, rarity, description, odds, tier, color, chosen_type = result
    ui["result"].config(text=f"{element} {rarity} ({round(odds, 2)}%)", fg=color)
    ui["header"].config(text=f"-{tier} {chosen_type}-", fg=color)
    ui["description"].config(text=description)


def select_mode(mode):
    active_modes = state["active_modes"]
    active_modes.remove(mode) if mode in active_modes else active_modes.add(mode)
    for name, button in category_buttons.items():
        button.config(fg=ACTIVE if name in active_modes else WHITE)


def set_spinbox(spinbox, value):
    spinbox.config(state="normal")
    spinbox.delete(0, "end")
    spinbox.insert(0, str(value))
    spinbox.config(state="readonly")


def select_preset(index):
    name, minimum, average, maximum, _ = PRESETS[index]
    for key, value in (("min", minimum), ("avg", average), ("max", maximum)):
        set_spinbox(spinboxes[key], value)
    ui["selected"].config(text="Selected: " + name)


def copy_description():
    match = re.search(r"\.([^\d]+)\d+", ui["result"].cget("text"))
    text = match.group(1)[:-1]
    rarity = ui["header"].cget("text").replace("-", "|")[1:]
    copied = f"[{text}]\n|Rarity: {rarity}\n{ui['description'].cget('text')}".strip()
    root.clipboard_clear()
    root.clipboard_append(copied)
    root.update()


class TextRedirector:
    def __init__(self, text_widget):
        self.text_widget = text_widget

    def write(self, message):
        self.text_widget.insert(tk.END, message)
        self.text_widget.see(tk.END)

    def flush(self):
        pass


def enable_logs():
    frame = tk.Frame(root, bg="black")
    frame.pack(side=tk.RIGHT, fill=tk.Y)
    log_text = tk.Text(frame, wrap=tk.NONE, height=668, width=74, bg=BG, fg="white", borderwidth=2)
    log_text.pack(fill=tk.BOTH, expand=True)
    state["log_frame"] = frame
    sys.stdout = TextRedirector(log_text)


def toggle_logs():
    state["logs_enabled"] = not state["logs_enabled"]
    root.geometry("1624x668" if state["logs_enabled"] else "1024x668")
    if state["logs_enabled"]:
        enable_logs()
    elif state["log_frame"]:
        state["log_frame"].destroy()
        state["log_frame"] = None
        sys.stdout = original_stdout


def toggle_filter(filter_name):
    state["filters"][filter_name] = not state["filters"][filter_name]
    update_filter_buttons()


def update_filter_buttons():
    for name, button in filter_buttons.items():
        button.config(text=f"{FILTER_LABELS[name]}: {'On' if state['filters'][name] else 'Off'}")


def update_font(*_):
    state["font"] = font_selection.get()
    for widget, size in font_widgets:
        widget.config(font=(state["font"], size))


def open_settings():
    window = state["settings_window"]
    if window and window.winfo_exists():
        window.lift()
        return

    window = state["settings_window"] = tk.Toplevel(root)
    window.title("Settings")
    window.geometry("280x400")
    window.configure(background=BG, highlightbackground="#646464", highlightthickness=3)
    window.resizable(False, False)

    place(fonted(tk.Button(window, text="Enable Logs", width=12, command=toggle_logs, background=BUTTON_BG, fg=WHITE), 12), 138, 40, anchor="center")
    menu = place(tk.OptionMenu(window, font_selection, *FONT_OPTIONS), 138, 100, anchor="center")
    menu.config(pady=10, padx=30, background=BG, activebackground=BG, foreground="white", activeforeground="white")

    for y, name in zip((160, 200, 240), FILTER_LABELS):
        filter_buttons[name] = place(fonted(tk.Button(window, width=24, command=lambda selected=name: toggle_filter(selected), background=BUTTON_BG, fg=WHITE), 12), 138, y, anchor="center")
    update_filter_buttons()


def open_file(path):
    path = os.path.abspath(path)
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def open_text():
    open_file(os.path.join("gachafiles", choose_category(state["active_modes"]) + ".txt"))


def open_patreon():
    webbrowser.open("https://www.patreon.com/BronzDeck")


def setup_ui():
    global root, font_selection
    root = tk.Tk()
    root.geometry("1024x668")
    root.title("Chaos Gacha")
    root.configure(background=BG, highlightbackground="#646464", highlightthickness=3)

    font_selection = tk.StringVar(value=state["font"])
    font_selection.trace_add("write", update_font)

    ui["result"] = place(fonted(tk.Label(root, text="Result will appear here", pady=30, bg=BG, fg=WHITE, wraplength=800), 24), 512, 60, anchor="center")
    ui["description"] = place(fonted(tk.Label(root, text="Description will appear here", pady=30, bg=BG, fg=WHITE, wraplength=800), 15), 512, 120, anchor="n")
    ui["header"] = place(fonted(tk.Label(root, pady=0, bg=BG, fg=WHITE, wraplength=800), 20), 512, 90, anchor="n")
    place(fonted(tk.Label(root, text="Options", pady=30, bg=BG, fg=WHITE, wraplength=800), 12), 16, 100, anchor="w")
    place(fonted(tk.Label(root, text="Edit", pady=30, bg=BG, fg=WHITE, wraplength=800), 12), 28, 210, anchor="w")
    place(fonted(tk.Label(root, text="Copy", bg=BG, fg=WHITE, wraplength=800), 12), 32, 320, anchor="w")

    image_button("option", "option.png", 20, 20, open_settings)
    image_button("edit", "edit.png", 20, 130, open_text)
    image_button("copy", "copy.png", 25, 240, copy_description)
    image_button("patreon", "patreon.png", 940, 20, open_patreon)

    holder_image = load_image("holder", "holder.png")
    place(tk.Label(root, image=holder_image, borderwidth=0, highlightthickness=0), 6, 350)
    place(tk.Label(root, image=holder_image, borderwidth=0, highlightthickness=0), 792, 350)
    place(fonted(tk.Label(root, text="Categories", bg=PANEL_BG, fg=WHITE), 14), 116, 375, anchor="center")
    place(fonted(tk.Label(root, text="Presets", bg=PANEL_BG, fg=WHITE), 14), 902, 375, anchor="center")

    button_image = load_image("button", "button.png")
    for y, (name, label) in zip(range(400, 600, 40), CATEGORIES.items()):
        category_buttons[name] = place(fonted(tk.Button(root, image=button_image, text=label, compound="center", command=lambda selected=name: select_mode(selected), background=BUTTON_BG, fg=ACTIVE, borderwidth=0), 12), 23, y)

    preset_positions = [(799, 410), (905, 410), (799, 460), (905, 460), (799, 510), (905, 510), (799, 560), (905, 560)]
    for index, ((name, _, _, _, filename), (x, y)) in enumerate(zip(PRESETS, preset_positions)):
        image = load_image("preset_" + str(index), filename)
        button = place(fonted(tk.Button(root, image=image, text=name, compound="center", command=lambda selected=index: select_preset(selected), bg=PANEL_BG, borderwidth=0, activebackground=BG), 11), x, y)
        preset_buttons.append(button)

    ui["selected"] = place(fonted(tk.Label(root, text="Current: Bronze", bg=PANEL_BG, fg=WHITE), 12), 800, 610)
    place(tk.Label(root, image=load_image("bottom", "downborder.png"), borderwidth=0, highlightthickness=0), 512, 632, anchor="center")
    place(fonted(tk.Button(root, text="Roll", width=12, command=prepare_gacha, background=BUTTON_BG, fg=WHITE), 30), 512, 500, anchor="center")

    spinbox_options = dict(from_=0.0, to=10.0, format="%.1f", increment=0.1, width=4, relief="sunken", repeatdelay=500, repeatinterval=100, bg=PANEL_BG, fg=BUTTON_BG, state="readonly")
    for key, label, label_x, box_x in (("min", "Minimum: ", 290, 370), ("avg", "Average: ", 440, 520), ("max", "Maximum: ", 590, 670)):
        place(tk.Label(root, text=label, background=PANEL_BG, fg=WHITE, font=18), label_x, 620)
        spinboxes[key] = place(fonted(tk.Spinbox(root, **spinbox_options), 12), box_x, 620)

    select_preset(0)


if __name__ == "__main__":
    setup_ui()
    root.mainloop()
