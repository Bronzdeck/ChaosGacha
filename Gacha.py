import math
import os
import re
import subprocess
import sys
import tkinter as tk
import webbrowser
from collections.abc import Callable
from tkinter import messagebox
from typing import Any, TypeVar

from gacha_file_reader import filter_block_status, read_description_tags
from gacha_random import RegexFilter, choose_category, run_gacha

BG = "#1f1f1f"
PANEL_BG = "#212121"
BUTTON_BG = "#111"
WHITE = "#FFF"
ACTIVE = "#11d939"
WARNING = "#ff8c00"
ERROR = "#ff0000"
RARITY_MIN = 0.0
RARITY_MAX = 10.0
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

WidgetT = TypeVar("WidgetT", bound=tk.Widget)
root: tk.Tk
font_selection: tk.StringVar
regex_filter: tk.StringVar
regex_mode_button: tk.Button
original_stdout = sys.stdout
ui: dict[str, tk.Label] = {}
images: dict[str, tk.PhotoImage] = {}
category_buttons: dict[str, tk.Button] = {}
category_status_labels: dict[str, tk.Label] = {}
spinboxes: dict[str, tk.Spinbox] = {}
spinbox_values: dict[str, float] = {}
filter_buttons: dict[str, tk.Button] = {}
category_regex_vars: dict[str, tk.StringVar] = {}
category_regex_buttons: dict[str, tk.Button] = {}
category_regex_whitelists: dict[str, bool] = {category: True for category in CATEGORIES}
font_widgets: list[tuple[tk.Widget, int]] = []
tooltip_texts: dict[tk.Widget, str] = {}
tooltip_windows: dict[tk.Widget, tk.Toplevel] = {}
selected_font = "Courier"
active_modes: set[str] = set(CATEGORIES)
filters = {name: False for name in FILTER_LABELS}
logs_enabled = False
log_frame: tk.Frame | None = None
settings_window: tk.Toplevel | None = None
regex_whitelist = True


def place(widget: WidgetT, x: int, y: int, **kwargs: Any) -> WidgetT:
    widget.place(x=x, y=y, in_=widget.master, **kwargs)
    return widget


def fonted(widget: WidgetT, size: int) -> WidgetT:
    widget.config(font=(selected_font, size))
    font_widgets.append((widget, size))
    return widget


def load_image(name: str, filename: str) -> tk.PhotoImage:
    images[name] = tk.PhotoImage(file=os.path.join("images", filename))
    return images[name]


def image_button(name: str, filename: str, x: int, y: int, command: Callable[[], None]) -> tk.Button:
    return place(tk.Button(root, image=load_image(name, filename), command=command, borderwidth=0, highlightthickness=0, activebackground=BG), x, y)


def show_tooltip(widget: tk.Widget) -> None:
    text = tooltip_texts.get(widget, "")
    if not text or widget in tooltip_windows:
        return
    window = tooltip_windows[widget] = tk.Toplevel(root)
    window.wm_overrideredirect(True)
    window.wm_geometry(f"+{widget.winfo_rootx() + 18}+{widget.winfo_rooty() + 18}")
    tk.Label(window, text=text, justify="left", bg="#ffffe0", relief="solid", borderwidth=1, wraplength=350).pack()


def hide_tooltip(widget: tk.Widget) -> None:
    window = tooltip_windows.pop(widget, None)
    if window:
        window.destroy()


def set_tooltip(widget: tk.Widget, text: str) -> None:
    if widget not in tooltip_texts:
        widget.bind("<Enter>", lambda _event, target=widget: show_tooltip(target))
        widget.bind("<Leave>", lambda _event, target=widget: hide_tooltip(target))
    tooltip_texts[widget] = text


def category_filter_values() -> dict[str, RegexFilter]:
    return {category: (variable.get(), category_regex_whitelists[category]) for category, variable in category_regex_vars.items()}


def update_category_status(*_: object) -> None:
    try:
        minimum, maximum = spinboxes["min"].get(), spinboxes["max"].get()
        for category, label in category_status_labels.items():
            category_filter, category_whitelist = category_filter_values()[category]
            status = filter_block_status(category, filters, minimum, maximum, regex_filter.get(), regex_whitelist, category_filter, category_whitelist)
            if category not in active_modes or status is None:
                label.config(text="")
                set_tooltip(label, "")
                continue
            severity, reason = status
            if severity == "all":
                label.config(text="!", fg=ERROR)
                set_tooltip(label, f"{CATEGORIES[category]} is unavailable because the {reason} excludes every entry.")
            else:
                label.config(text="!", fg=WARNING)
                set_tooltip(label, f"{CATEGORIES[category]} has entries, but the {reason} excludes every entry in the current rarity range.")
    except (KeyError, re.error, ValueError):
        for label in category_status_labels.values():
            label.config(text="")
            set_tooltip(label, "")


def prepare_gacha() -> None:
    normalize_rarities(False)
    try:
        result = run_gacha(active_modes, spinboxes["min"].get(), spinboxes["avg"].get(), spinboxes["max"].get(), filters, regex_filter.get(), regex_whitelist, category_filter_values())
    except (re.error, ValueError) as error:
        messagebox.showerror("Cannot roll", str(error))
        return
    element, rarity, description, odds, tier, color, chosen_type = result
    ui["result"].config(text=f"{element} {rarity} ({round(odds, 2)}%)", fg=color)
    ui["header"].config(text=f"-{tier} {chosen_type}-", fg=color)
    ui["description"].config(text=description)


def select_mode(mode: str) -> None:
    active_modes.remove(mode) if mode in active_modes else active_modes.add(mode)
    for name, button in category_buttons.items():
        button.config(fg=ACTIVE if name in active_modes else WHITE)
    update_category_status()


def set_spinbox(key: str, value: float) -> None:
    value = max(RARITY_MIN, min(RARITY_MAX, value))
    spinbox_values[key] = value
    spinboxes[key].delete(0, "end")
    spinboxes[key].insert(0, f"{value:.1f}")


def normalize_rarity(key: str, custom: bool = True, refresh: bool = True) -> None:
    previous = spinbox_values.get(key)
    try:
        value = float(spinboxes[key].get())
        if not math.isfinite(value):
            raise ValueError
    except ValueError:
        value = spinbox_values.get(key, RARITY_MIN)
    value = max(RARITY_MIN, min(RARITY_MAX, value))
    changed = previous is not None and value != previous
    set_spinbox(key, value)
    if custom and changed:
        ui["selected"].config(text="Selected: Custom")
    if refresh:
        update_category_status()


def normalize_rarities(custom: bool = True) -> None:
    for key in spinboxes:
        normalize_rarity(key, custom, False)
    update_category_status()


def select_preset(index: int) -> None:
    name, minimum, average, maximum, _ = PRESETS[index]
    for key, value in (("min", minimum), ("avg", average), ("max", maximum)):
        set_spinbox(key, value)
    ui["selected"].config(text="Selected: " + name)
    update_category_status()


def copy_description() -> None:
    match = re.search(r"\.([^\d]+)\d+", ui["result"].cget("text"))
    text = match.group(1)[:-1]
    rarity = ui["header"].cget("text").replace("-", "|")[1:]
    copied = f"[{text}]\n|Rarity: {rarity}\n{ui['description'].cget('text')}".strip()
    root.clipboard_clear()
    root.clipboard_append(copied)
    root.update()


class TextRedirector:
    def __init__(self, text_widget: tk.Text) -> None:
        self.text_widget: tk.Text = text_widget

    def write(self, message: str) -> None:
        self.text_widget.insert(tk.END, message)
        self.text_widget.see(tk.END)

    def flush(self) -> None:
        pass


def enable_logs() -> None:
    global log_frame
    log_frame = tk.Frame(root, bg="black")
    log_frame.pack(side=tk.RIGHT, fill=tk.Y)
    log_text = tk.Text(log_frame, wrap=tk.NONE, height=668, width=74, bg=BG, fg="white", borderwidth=2)
    log_text.pack(fill=tk.BOTH, expand=True)
    sys.stdout = TextRedirector(log_text)


def toggle_logs() -> None:
    global logs_enabled, log_frame
    logs_enabled = not logs_enabled
    root.geometry("1624x668" if logs_enabled else "1024x668")
    if logs_enabled:
        enable_logs()
    elif log_frame:
        log_frame.destroy()
        log_frame = None
        sys.stdout = original_stdout


def toggle_filter(filter_name: str) -> None:
    filters[filter_name] = not filters[filter_name]
    update_filter_buttons()
    update_category_status()


def update_filter_buttons() -> None:
    for name, button in filter_buttons.items():
        button.config(text=f"{FILTER_LABELS[name]}: {'On' if filters[name] else 'Off'}")


def update_regex_button(button: tk.Button, whitelist: bool, scope: str) -> None:
    button.config(text="W" if whitelist else "B")
    action = "keeps matching entries" if whitelist else "excludes matching entries"
    set_tooltip(button, f"{scope} filter is a {'whitelist' if whitelist else 'blacklist'}: it {action}.")


def toggle_regex_mode(category: str | None = None) -> None:
    global regex_whitelist
    if category is None:
        regex_whitelist = not regex_whitelist
        update_regex_button(regex_mode_button, regex_whitelist, "Global")
    else:
        category_regex_whitelists[category] = not category_regex_whitelists[category]
        update_regex_button(category_regex_buttons[category], category_regex_whitelists[category], CATEGORIES[category])
    update_category_status()


def update_font(*_: object) -> None:
    global selected_font
    selected_font = font_selection.get()
    for widget, size in font_widgets[:]:
        try:
            widget.config(font=(selected_font, size))
        except tk.TclError:
            font_widgets.remove((widget, size))


def category_tag_tooltip(category: str) -> str:
    try:
        tags = read_description_tags(category)
    except OSError as error:
        return f"Could not read tags from {category}.txt: {error}"
    return "Tags found at the start of descriptions: " + (", ".join(tags) if tags else "none")


def open_settings() -> None:
    global settings_window
    if settings_window and settings_window.winfo_exists():
        settings_window.lift()
        return

    filter_buttons.clear()
    category_regex_buttons.clear()
    settings_window = tk.Toplevel(root)
    settings_window.title("Settings")
    settings_window.geometry("420x640")
    settings_window.configure(background=BG, highlightbackground="#646464", highlightthickness=3)
    settings_window.resizable(False, False)

    place(fonted(tk.Button(settings_window, text="Enable Logs", width=12, command=toggle_logs, background=BUTTON_BG, fg=WHITE), 12), 210, 40, anchor="center")
    menu = place(tk.OptionMenu(settings_window, font_selection, *FONT_OPTIONS), 210, 100, anchor="center")
    menu.config(pady=10, padx=30, background=BG, activebackground=BG, foreground="white", activeforeground="white")
    for y, name in zip((160, 200, 240), FILTER_LABELS):
        filter_buttons[name] = place(fonted(tk.Button(settings_window, width=24, command=lambda selected=name: toggle_filter(selected), background=BUTTON_BG, fg=WHITE), 12), 210, y, anchor="center")

    place(fonted(tk.Label(settings_window, text="Per-category regex filters", bg=BG, fg=WHITE), 13), 210, 292, anchor="center")
    place(fonted(tk.Label(settings_window, text="Category", bg=BG, fg=WHITE), 9), 18, 320)
    place(fonted(tk.Label(settings_window, text="Regex", bg=BG, fg=WHITE), 9), 122, 320)
    place(fonted(tk.Label(settings_window, text="Mode", bg=BG, fg=WHITE), 9), 360, 320)
    for y, (category, label_text) in zip(range(350, 600, 50), CATEGORIES.items()):
        label = place(fonted(tk.Label(settings_window, text=label_text, bg=BG, fg=WHITE, cursor="question_arrow"), 10), 18, y + 3)
        set_tooltip(label, category_tag_tooltip(category))
        place(fonted(tk.Entry(settings_window, textvariable=category_regex_vars[category], width=29, bg=BG, fg=WHITE, insertbackground=WHITE), 10), 122, y)
        button = category_regex_buttons[category] = place(fonted(tk.Button(settings_window, width=2, padx=0, pady=0, command=lambda selected=category: toggle_regex_mode(selected), bg=BUTTON_BG, fg=WHITE), 8), 372, y - 2)
        update_regex_button(button, category_regex_whitelists[category], label_text)
    update_filter_buttons()


def open_file(path: str) -> None:
    path = os.path.abspath(path)
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def open_text() -> None:
    open_file(os.path.join("gachafiles", choose_category(active_modes) + ".txt"))


def open_patreon() -> None:
    webbrowser.open("https://www.patreon.com/BronzDeck")


def setup_ui() -> None:
    global root, font_selection, regex_filter, regex_mode_button
    root = tk.Tk()
    root.geometry("1024x668")
    root.title("Chaos Gacha")
    root.configure(background=BG, highlightbackground="#646464", highlightthickness=3)

    font_selection = tk.StringVar(value=selected_font)
    font_selection.trace_add("write", update_font)
    regex_filter = tk.StringVar()
    regex_filter.trace_add("write", update_category_status)
    for category in CATEGORIES:
        category_regex_vars[category] = tk.StringVar()
        category_regex_vars[category].trace_add("write", update_category_status)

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
        category_status_labels[name] = place(tk.Label(root, text="", bg=PANEL_BG, fg=WARNING, font=("TkDefaultFont", 12, "bold"), cursor="question_arrow"), 205, y + 7)

    place(fonted(tk.Label(root, text="Global regex filter", bg=PANEL_BG, fg=WHITE), 9), 23, 592)
    place(fonted(tk.Entry(root, textvariable=regex_filter, width=20, bg=BG, fg=WHITE, insertbackground=WHITE), 10), 23, 612)
    regex_mode_button = place(fonted(tk.Button(root, width=2, command=toggle_regex_mode, bg=BUTTON_BG, fg=WHITE, padx=0, pady=0), 8), 188, 609)
    update_regex_button(regex_mode_button, regex_whitelist, "Global")

    preset_positions = [(799, 410), (905, 410), (799, 460), (905, 460), (799, 510), (905, 510), (799, 560), (905, 560)]
    for index, ((name, _, _, _, filename), (x, y)) in enumerate(zip(PRESETS, preset_positions)):
        image = load_image("preset_" + str(index), filename)
        place(fonted(tk.Button(root, image=image, text=name, compound="center", command=lambda selected=index: select_preset(selected), bg=PANEL_BG, borderwidth=0, activebackground=BG), 11), x, y)

    ui["selected"] = place(fonted(tk.Label(root, text="Current: Bronze", bg=PANEL_BG, fg=WHITE), 12), 800, 610)
    place(tk.Label(root, image=load_image("bottom", "downborder.png"), borderwidth=0, highlightthickness=0), 512, 632, anchor="center")
    place(fonted(tk.Button(root, text="Roll", width=12, command=prepare_gacha, background=BUTTON_BG, fg=WHITE), 30), 512, 500, anchor="center")

    spinbox_options = dict(from_=RARITY_MIN, to=RARITY_MAX, format="%.1f", increment=0.1, width=4, relief="sunken", repeatdelay=500, repeatinterval=100, bg=WHITE, fg=BUTTON_BG, insertbackground=BUTTON_BG)
    for key, label, label_x, box_x in (("min", "Minimum: ", 290, 370), ("avg", "Average: ", 440, 520), ("max", "Maximum: ", 590, 670)):
        place(tk.Label(root, text=label, background=PANEL_BG, fg=WHITE, font=18), label_x, 620)
        spinboxes[key] = place(fonted(tk.Spinbox(root, command=lambda selected=key: normalize_rarity(selected), **spinbox_options), 12), box_x, 620)
        spinboxes[key].bind("<FocusOut>", lambda _event, selected=key: normalize_rarity(selected))
        spinboxes[key].bind("<Return>", lambda _event, selected=key: normalize_rarity(selected))

    select_preset(0)
    update_category_status()


if __name__ == "__main__":
    setup_ui()
    root.mainloop()
