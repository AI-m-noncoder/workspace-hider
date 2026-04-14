"""Scenario editor and action editor dialogs — CustomTkinter redesign."""
from __future__ import annotations

import copy
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional
import uuid

import customtkinter as ctk

from models import ActionConfig, ActionType, ScenarioConfig, TriggerConfig, TriggerType

# ---------------------------------------------------------------------------
# Theme constants (mirror main_window.py)
# ---------------------------------------------------------------------------
GREEN       = "#2AB55B"
GREEN_DARK  = "#1F9249"
GREEN_LIGHT = "#E8F8EF"
BG          = "#F4F7F5"
CARD_BG     = "#FFFFFF"
CARD_BORDER = "#E2E8E4"
TEXT        = "#111827"
SUBTEXT     = "#6B7280"
RED         = "#EF4444"

ACTION_TYPES  = [a.value for a in ActionType]
TRIGGER_TYPES = [t.value for t in TriggerType]

_ACTION_LABELS = {
    "open_url":    "🌐  Open URL",
    "open_urls":   "🌐  Open Multiple URLs",
    "open_app":    "🖥  Launch App",
    "open_folder": "📁  Open Folder",
    "open_file":   "📄  Open File",
    "sleep":       "⏱  Sleep / Delay",
}
_ACTION_HINT = {
    "open_url":    "https://example.com",
    "open_urls":   "One URL per line",
    "open_app":    "Google Chrome   (or /path/to/App.app)",
    "open_folder": "~/Documents/Projects",
    "open_file":   "~/Notes/todo.txt",
    "sleep":       "Milliseconds  (e.g. 1000 = 1 second)",
}
_TRIGGER_HINTS = {
    "hotkey": "⌨  ctrl+alt+m  |  cmd+shift+w  |  ctrl+shift+d",
    "voice":  "🎤  открой работу  |  запусти почту",
    "clap":   "👏  single  |  double  |  triple",
}


def _action_summary(action: ActionConfig) -> str:
    label = _ACTION_LABELS.get(action.type.value, action.type.value)
    val   = action.value
    if isinstance(val, list):
        val = f"[{len(val)} URLs]"
    elif isinstance(val, str) and len(val) > 52:
        val = val[:49] + "…"
    return f"{label}:  {val}"


# ---------------------------------------------------------------------------
# Action editor
# ---------------------------------------------------------------------------

class ActionEditorDialog(ctk.CTkToplevel):
    def __init__(self, parent, action: Optional[ActionConfig] = None):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)
        self.title("Edit Action" if action else "Add Action")
        self.configure(fg_color=BG)

        self._result: Optional[ActionConfig] = None
        self._action = copy.deepcopy(action) if action else ActionConfig(
            type=ActionType.OPEN_URL, value=""
        )
        self._build()
        self._populate()
        self.wait_window()

    @property
    def result(self) -> Optional[ActionConfig]:
        return self._result

    def _build(self):
        pad = {"padx": 16, "pady": 6}

        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="both", expand=True, padx=16, pady=16)
        card.grid_columnconfigure(1, weight=1)

        # Type
        ctk.CTkLabel(card, text="Type", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(
            row=0, column=0, sticky="w", **pad)

        self._type_var = tk.StringVar()
        type_values = [f"{_ACTION_LABELS[t]}  [{t}]" for t in ACTION_TYPES]
        self._type_cb = ctk.CTkComboBox(
            card, variable=self._type_var, values=type_values,
            state="readonly", width=320,
            fg_color=CARD_BG, border_color=CARD_BORDER,
            button_color=GREEN, dropdown_hover_color=GREEN_LIGHT,
            command=self._on_type_change,
        )
        self._type_cb.grid(row=0, column=1, sticky="ew", **pad)

        # Value
        ctk.CTkLabel(card, text="Value", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(
            row=1, column=0, sticky="nw", **pad)

        self._value_text = ctk.CTkTextbox(card, width=320, height=60, corner_radius=8,
                                          border_width=1, border_color=CARD_BORDER,
                                          fg_color="#F9FAFB", text_color=TEXT,
                                          font=ctk.CTkFont(size=12))
        self._value_text.grid(row=1, column=1, sticky="ew", **pad)

        self._browse_btn = ctk.CTkButton(
            card, text="Browse…", width=90, height=28,
            fg_color=CARD_BG, hover_color=GREEN_LIGHT,
            text_color=TEXT, border_width=1, border_color=CARD_BORDER,
            corner_radius=8, font=ctk.CTkFont(size=12),
            command=self._browse,
        )
        self._browse_btn.grid(row=2, column=1, sticky="w", padx=16, pady=(0, 4))

        # Hint
        self._hint_var = tk.StringVar()
        ctk.CTkLabel(card, textvariable=self._hint_var,
                     font=ctk.CTkFont(size=11), text_color=SUBTEXT,
                     anchor="w", wraplength=320).grid(
            row=3, column=1, sticky="w", padx=16, pady=(0, 8))

        # Args
        ctk.CTkLabel(card, text="Args", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(
            row=4, column=0, sticky="w", **pad)
        self._args_var = tk.StringVar()
        ctk.CTkEntry(card, textvariable=self._args_var, width=320,
                     fg_color="#F9FAFB", border_color=CARD_BORDER,
                     text_color=TEXT, font=ctk.CTkFont(size=12)).grid(
            row=4, column=1, sticky="ew", **pad)

        # Fatal
        self._fatal_var = tk.BooleanVar()
        ctk.CTkCheckBox(card, text="Fatal — stop scenario on failure",
                        variable=self._fatal_var,
                        font=ctk.CTkFont(size=12), text_color=TEXT,
                        fg_color=GREEN, hover_color=GREEN_DARK).grid(
            row=5, column=1, sticky="w", **pad)

        # Delay after
        ctk.CTkLabel(card, text="Delay after (ms)", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(
            row=6, column=0, sticky="w", **pad)
        self._delay_var = tk.StringVar(value="")
        ctk.CTkEntry(card, textvariable=self._delay_var, width=100,
                     fg_color="#F9FAFB", border_color=CARD_BORDER,
                     text_color=TEXT, font=ctk.CTkFont(size=12),
                     placeholder_text="default").grid(
            row=6, column=1, sticky="w", **pad)

        # Buttons
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=7, column=0, columnspan=2, pady=(8, 12), padx=16, sticky="e")

        ctk.CTkButton(btn_row, text="Cancel", width=90, height=34,
                      fg_color=CARD_BG, hover_color=GREEN_LIGHT,
                      text_color=TEXT, border_width=1, border_color=CARD_BORDER,
                      corner_radius=8, font=ctk.CTkFont(size=12),
                      command=self.destroy).pack(side="left", padx=(0, 8))

        ctk.CTkButton(btn_row, text="Save", width=90, height=34,
                      fg_color=GREEN, hover_color=GREEN_DARK,
                      corner_radius=8, font=ctk.CTkFont(size=12, weight="bold"),
                      command=self._ok).pack(side="left")

    def _populate(self):
        self._type_var.set(self._action.type.value)
        self._update_type_ui(self._action.type.value)
        val = self._action.value
        if isinstance(val, list):
            self._value_text.delete("0.0", "end")
            self._value_text.insert("0.0", "\n".join(str(u) for u in val))
        else:
            self._value_text.delete("0.0", "end")
            self._value_text.insert("0.0", str(val) if val else "")
        self._args_var.set(" ".join(self._action.args))
        self._fatal_var.set(self._action.fatal)
        delay = self._action.delay_after_ms
        self._delay_var.set("" if delay is None else str(delay))

    def _on_type_change(self, choice: str):
        atype = choice.split("[")[-1].rstrip("]") if "[" in choice else choice
        self._update_type_ui(atype)

    def _update_type_ui(self, atype: str):
        self._hint_var.set(_ACTION_HINT.get(atype, ""))
        is_path = atype in ("open_folder", "open_file")
        self._browse_btn.configure(state="normal" if is_path else "disabled",
                                   fg_color=CARD_BG if is_path else "#F3F4F6")
        h = 80 if atype == "open_urls" else 40
        self._value_text.configure(height=h)

    def _browse(self):
        raw  = self._type_var.get()
        atype = raw.split("[")[-1].rstrip("]") if "[" in raw else raw
        if atype == "open_folder":
            path = filedialog.askdirectory(title="Select Folder")
        else:
            path = filedialog.askopenfilename(title="Select File")
        if path:
            self._value_text.delete("0.0", "end")
            self._value_text.insert("0.0", path)

    def _ok(self):
        raw   = self._type_var.get()
        atype_str = raw.split("[")[-1].rstrip("]") if "[" in raw else raw
        try:
            atype = ActionType(atype_str)
        except ValueError:
            messagebox.showerror("Error", f"Unknown action type: {atype_str}", parent=self)
            return

        raw_val = self._value_text.get("0.0", "end").strip()

        if atype == ActionType.OPEN_URLS:
            value = [u.strip() for u in raw_val.splitlines() if u.strip()]
        elif atype == ActionType.SLEEP:
            try:
                value = float(raw_val)
            except ValueError:
                messagebox.showerror("Error", "Sleep value must be a number (ms).", parent=self)
                return
        else:
            value = raw_val

        if not value and atype != ActionType.SLEEP:
            messagebox.showerror("Error", "Value cannot be empty.", parent=self)
            return

        args = self._args_var.get().split() if self._args_var.get().strip() else []
        delay_str = self._delay_var.get().strip()
        delay: Optional[int] = None
        if delay_str:
            try:
                delay = int(delay_str)
            except ValueError:
                messagebox.showerror("Error", "Delay must be an integer (ms).", parent=self)
                return

        self._result = ActionConfig(
            type=atype, value=value, args=args,
            fatal=self._fatal_var.get(), delay_after_ms=delay,
        )
        self.destroy()


# ---------------------------------------------------------------------------
# Scenario editor
# ---------------------------------------------------------------------------

class ScenarioEditorDialog(ctk.CTkToplevel):
    def __init__(self, parent, scenario: Optional[ScenarioConfig] = None):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()
        self.title("Edit Scenario" if scenario else "New Scenario")
        self.geometry("640x580")
        self.resizable(True, True)
        self.configure(fg_color=BG)

        self._result: Optional[ScenarioConfig] = None
        self._scenario = copy.deepcopy(scenario) if scenario else None
        self._actions: list[ActionConfig] = copy.deepcopy(scenario.actions) if scenario else []

        self._build()
        if scenario:
            self._populate(scenario)
        self.wait_window()

    @property
    def result(self) -> Optional[ScenarioConfig]:
        return self._result

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ── Details card ─────────────────────────────────────────────
        info = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12,
                            border_width=1, border_color=CARD_BORDER)
        info.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        info.grid_columnconfigure(1, weight=1)

        pad = {"padx": 14, "pady": 5}

        # Name
        ctk.CTkLabel(info, text="Name", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(row=0, column=0, sticky="w", **pad)
        self._name_var = tk.StringVar()
        ctk.CTkEntry(info, textvariable=self._name_var,
                     fg_color="#F9FAFB", border_color=CARD_BORDER,
                     text_color=TEXT, font=ctk.CTkFont(size=12),
                     placeholder_text="Morning Work Setup").grid(
            row=0, column=1, sticky="ew", **pad)

        # Enabled
        self._enabled_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(info, text="Enabled", variable=self._enabled_var,
                        font=ctk.CTkFont(size=12), text_color=TEXT,
                        fg_color=GREEN, hover_color=GREEN_DARK).grid(
            row=1, column=1, sticky="w", **pad)

        # Trigger type
        ctk.CTkLabel(info, text="Trigger type", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(row=2, column=0, sticky="w", **pad)
        self._trigger_type_var = tk.StringVar(value="hotkey")
        self._trigger_type_cb = ctk.CTkComboBox(
            info, variable=self._trigger_type_var, values=TRIGGER_TYPES,
            state="readonly", width=160,
            fg_color=CARD_BG, border_color=CARD_BORDER,
            button_color=GREEN, dropdown_hover_color=GREEN_LIGHT,
            command=self._on_trigger_type_change,
        )
        self._trigger_type_cb.grid(row=2, column=1, sticky="w", **pad)

        # Trigger value
        ctk.CTkLabel(info, text="Trigger value", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(row=3, column=0, sticky="w", **pad)

        trigger_row = ctk.CTkFrame(info, fg_color="transparent")
        trigger_row.grid(row=3, column=1, sticky="ew", **pad)
        trigger_row.grid_columnconfigure(0, weight=1)

        self._trigger_val_var = tk.StringVar()

        # Text entry — used for hotkey and voice
        self._trigger_val_entry = ctk.CTkEntry(
            trigger_row, textvariable=self._trigger_val_var,
            fg_color="#F9FAFB", border_color=CARD_BORDER,
            text_color=TEXT, font=ctk.CTkFont(size=12),
        )
        self._trigger_val_entry.grid(row=0, column=0, sticky="ew")

        # Dropdown — used for clap (single / double / triple)
        _CLAP_OPTIONS = ["single", "double", "triple"]
        self._clap_combo = ctk.CTkComboBox(
            trigger_row, variable=self._trigger_val_var,
            values=_CLAP_OPTIONS, state="readonly", width=160,
            fg_color=CARD_BG, border_color=CARD_BORDER,
            button_color=GREEN, dropdown_hover_color=GREEN_LIGHT,
        )
        # hidden by default; shown via _on_trigger_type_change
        self._clap_combo.grid(row=0, column=0, sticky="w")
        self._clap_combo.grid_remove()

        self._trigger_hint_var = tk.StringVar(value=_TRIGGER_HINTS["hotkey"])
        ctk.CTkLabel(info, textvariable=self._trigger_hint_var,
                     font=ctk.CTkFont(size=11), text_color=SUBTEXT, anchor="w").grid(
            row=4, column=1, sticky="w", padx=14, pady=(0, 4))

        # Delay
        ctk.CTkLabel(info, text="Delay (ms)", font=ctk.CTkFont(size=12),
                     text_color=SUBTEXT, anchor="w").grid(row=5, column=0, sticky="w", **pad)
        self._delay_var = tk.StringVar(value="500")
        ctk.CTkEntry(info, textvariable=self._delay_var, width=90,
                     fg_color="#F9FAFB", border_color=CARD_BORDER,
                     text_color=TEXT, font=ctk.CTkFont(size=12)).grid(
            row=5, column=1, sticky="w", **pad)

        # ── Actions card ─────────────────────────────────────────────
        act_card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12,
                                border_width=1, border_color=CARD_BORDER)
        act_card.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 8))
        act_card.grid_rowconfigure(1, weight=1)
        act_card.grid_columnconfigure(0, weight=1)

        act_header = ctk.CTkFrame(act_card, fg_color="transparent")
        act_header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 4))
        act_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(act_header, text="Actions",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=TEXT).grid(row=0, column=0, sticky="w")

        btn_col = ctk.CTkFrame(act_header, fg_color="transparent")
        btn_col.grid(row=0, column=1)
        for label, cmd in [("Add", self._add_action), ("Edit", self._edit_action),
                           ("Remove", self._remove_action),
                           ("↑", self._move_up), ("↓", self._move_down)]:
            ctk.CTkButton(btn_col, text=label,
                          fg_color=CARD_BG, hover_color=GREEN_LIGHT,
                          text_color=TEXT, border_width=1, border_color=CARD_BORDER,
                          corner_radius=8, width=52, height=28,
                          font=ctk.CTkFont(size=12),
                          command=cmd).pack(side="left", padx=2)

        self._actions_listbox = tk.Listbox(
            act_card, selectmode="single", activestyle="none",
            bg=CARD_BG, fg=TEXT, selectbackground=GREEN_LIGHT,
            selectforeground=TEXT, relief="flat", bd=0,
            font=("Helvetica", 12), highlightthickness=0,
        )
        self._actions_listbox.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 4))
        self._actions_listbox.bind("<Double-Button-1>", lambda _: self._edit_action())

        sb = tk.Scrollbar(act_card, orient="vertical",
                         command=self._actions_listbox.yview)
        sb.grid(row=1, column=1, sticky="ns", pady=4)
        self._actions_listbox.configure(yscrollcommand=sb.set)

        # ── Bottom buttons ────────────────────────────────────────────
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 16))

        ctk.CTkButton(bottom, text="Cancel", width=100, height=36,
                      fg_color=CARD_BG, hover_color=GREEN_LIGHT,
                      text_color=TEXT, border_width=1, border_color=CARD_BORDER,
                      corner_radius=10, font=ctk.CTkFont(size=13),
                      command=self.destroy).pack(side="right", padx=(8, 0))

        ctk.CTkButton(bottom, text="Save", width=100, height=36,
                      fg_color=GREEN, hover_color=GREEN_DARK,
                      corner_radius=10, font=ctk.CTkFont(size=13, weight="bold"),
                      command=self._save).pack(side="right")

    def _populate(self, scenario: ScenarioConfig):
        self._name_var.set(scenario.name)
        self._enabled_var.set(scenario.enabled)
        self._trigger_type_var.set(scenario.trigger.type.value)
        self._on_trigger_type_change(scenario.trigger.type.value)
        # Set value after type change so the right widget is already visible
        self._trigger_val_var.set(scenario.trigger.value)
        self._delay_var.set(str(scenario.delay_between_actions_ms))
        self._refresh_action_list()

    def _on_trigger_type_change(self, choice: str):
        self._trigger_hint_var.set(_TRIGGER_HINTS.get(choice, ""))
        if choice == "clap":
            self._trigger_val_entry.grid_remove()
            self._clap_combo.grid()
            # Set a default if the current value isn't a valid clap option
            if self._trigger_val_var.get() not in ("single", "double", "triple"):
                self._trigger_val_var.set("double")
        else:
            self._clap_combo.grid_remove()
            self._trigger_val_entry.grid()
            if not self._trigger_val_var.get():
                self._trigger_val_var.set("ctrl+alt+" if choice == "hotkey" else "")

    def _refresh_action_list(self):
        self._actions_listbox.delete(0, "end")
        for i, a in enumerate(self._actions):
            self._actions_listbox.insert("end", f"  {i+1}.  {_action_summary(a)}")

    def _add_action(self):
        dlg = ActionEditorDialog(self)
        if dlg.result:
            self._actions.append(dlg.result)
            self._refresh_action_list()
            self._actions_listbox.selection_set("end")

    def _edit_action(self):
        sel = self._actions_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        dlg = ActionEditorDialog(self, self._actions[idx])
        if dlg.result:
            self._actions[idx] = dlg.result
            self._refresh_action_list()
            self._actions_listbox.selection_set(idx)

    def _remove_action(self):
        sel = self._actions_listbox.curselection()
        if not sel:
            return
        if messagebox.askyesno("Remove", "Remove this action?", parent=self):
            del self._actions[sel[0]]
            self._refresh_action_list()

    def _move_up(self):
        sel = self._actions_listbox.curselection()
        if not sel or sel[0] == 0:
            return
        i = sel[0]
        self._actions[i-1], self._actions[i] = self._actions[i], self._actions[i-1]
        self._refresh_action_list()
        self._actions_listbox.selection_set(i-1)

    def _move_down(self):
        sel = self._actions_listbox.curselection()
        if not sel or sel[0] >= len(self._actions)-1:
            return
        i = sel[0]
        self._actions[i+1], self._actions[i] = self._actions[i], self._actions[i+1]
        self._refresh_action_list()
        self._actions_listbox.selection_set(i+1)

    def _save(self):
        name = self._name_var.get().strip()
        if not name:
            messagebox.showerror("Validation", "Name cannot be empty.", parent=self)
            return
        ttype_str = self._trigger_type_var.get()
        tval      = self._trigger_val_var.get().strip()
        if ttype_str == "hotkey" and not tval:
            messagebox.showerror("Validation", "Hotkey value cannot be empty.", parent=self)
            return
        if ttype_str == "clap" and tval not in ("single", "double", "triple"):
            messagebox.showerror("Validation",
                                 "Clap value must be: single, double, or triple.", parent=self)
            return
        try:
            ttype = TriggerType(ttype_str)
            delay = int(self._delay_var.get())
        except ValueError as e:
            messagebox.showerror("Validation", str(e), parent=self)
            return

        self._result = ScenarioConfig(
            id=self._scenario.id if self._scenario else str(uuid.uuid4())[:8],
            name=name,
            enabled=self._enabled_var.get(),
            trigger=TriggerConfig(type=ttype, value=tval),
            actions=list(self._actions),
            delay_between_actions_ms=delay,
        )
        self.destroy()
