"""Main window — redesigned with CustomTkinter for a modern look."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import TYPE_CHECKING

import customtkinter as ctk

from action_runner import ActionResult
from models import ScenarioConfig
from trigger_manager import PYNPUT_AVAILABLE

if TYPE_CHECKING:
    from app_controller import AppController

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")

GREEN       = "#2AB55B"
GREEN_DARK  = "#1F9249"
GREEN_LIGHT = "#E8F8EF"
BG          = "#F4F7F5"
SIDEBAR     = "#FFFFFF"
CARD_BG     = "#FFFFFF"
CARD_SEL    = "#E8F8EF"
CARD_BORDER = "#E2E8E4"
TEXT        = "#111827"
SUBTEXT     = "#6B7280"
RED         = "#EF4444"
RED_DARK    = "#DC2626"

TRIGGER_ICON = {"hotkey": "⌨", "voice": "🎤", "clap": "👏"}


# ---------------------------------------------------------------------------
# Reusable card widget
# ---------------------------------------------------------------------------

class ScenarioCard(ctk.CTkFrame):
    """A clickable card representing one scenario in the sidebar list."""

    def __init__(self, parent, scenario: ScenarioConfig, on_click, on_toggle, **kw):
        super().__init__(
            parent,
            fg_color=CARD_BG,
            corner_radius=12,
            border_width=1,
            border_color=CARD_BORDER,
            cursor="hand2",
            **kw,
        )
        self.scenario = scenario
        self._on_click  = on_click
        self._on_toggle = on_toggle
        self._selected  = False
        self._build()
        self._bind_click(self)

    def _build(self):
        s = self.scenario
        icon = TRIGGER_ICON.get(s.trigger.type.value, "◆")

        self.grid_columnconfigure(0, weight=1)

        # Name row
        name_row = ctk.CTkFrame(self, fg_color="transparent")
        name_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        name_row.grid_columnconfigure(0, weight=1)

        self._name_label = ctk.CTkLabel(
            name_row, text=s.name,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT, anchor="w",
        )
        self._name_label.grid(row=0, column=0, sticky="w")

        # Enabled dot
        dot_color = GREEN if s.enabled else "#D1D5DB"
        self._dot = ctk.CTkLabel(
            name_row, text="●", font=ctk.CTkFont(size=14),
            text_color=dot_color, width=20,
        )
        self._dot.grid(row=0, column=1, sticky="e")

        # Trigger row
        self._trigger_label = ctk.CTkLabel(
            self,
            text=f"{icon}  {s.trigger.value}",
            font=ctk.CTkFont(size=11),
            text_color=SUBTEXT, anchor="w",
        )
        self._trigger_label.grid(row=1, column=0, sticky="w", padx=12)

        # Actions count
        self._actions_label = ctk.CTkLabel(
            self,
            text=f"{len(s.actions)} action{'s' if len(s.actions) != 1 else ''}",
            font=ctk.CTkFont(size=11),
            text_color=SUBTEXT, anchor="w",
        )
        self._actions_label.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 10))

    def _bind_click(self, widget):
        widget.bind("<Button-1>", lambda _e: self._on_click(self.scenario))
        for child in widget.winfo_children():
            self._bind_click(child)

    def set_selected(self, selected: bool):
        self._selected = selected
        color = CARD_SEL if selected else CARD_BG
        border = GREEN if selected else CARD_BORDER
        self.configure(fg_color=color, border_color=border)

    def refresh(self, scenario: ScenarioConfig):
        self.scenario = scenario
        icon = TRIGGER_ICON.get(scenario.trigger.type.value, "◆")
        self._name_label.configure(text=scenario.name)
        self._trigger_label.configure(text=f"{icon}  {scenario.trigger.value}")
        self._actions_label.configure(
            text=f"{len(scenario.actions)} action{'s' if len(scenario.actions) != 1 else ''}"
        )
        dot_color = GREEN if scenario.enabled else "#D1D5DB"
        self._dot.configure(text_color=dot_color)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow:
    """Modern two-panel Workspace Launcher window."""

    def __init__(self, controller: "AppController") -> None:
        self.controller = controller
        self._cards: dict[str, ScenarioCard] = {}   # scenario_id → card
        self._selected_id: str | None = None

        self.root = ctk.CTk()
        self.root.title("Workspace Launcher")
        self.root.geometry("940x620")
        self.root.minsize(720, 480)
        self.root.configure(fg_color=BG)

        self._build_header()
        self._build_body()
        self._build_status_bar()

        controller.on_scenario_start    = self._cb_start
        controller.on_scenario_complete = self._cb_complete

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_cards()

        if not PYNPUT_AVAILABLE:
            self._set_status("pynput not installed — hotkeys disabled", color=RED)

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def run(self) -> None:
        self.root.mainloop()

    # ------------------------------------------------------------------
    # Header
    # ------------------------------------------------------------------

    def _build_header(self):
        hdr = ctk.CTkFrame(self.root, fg_color=GREEN, corner_radius=0, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        ctk.CTkLabel(
            hdr, text="  ◉  Workspace Launcher",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="white",
        ).pack(side="left", padx=20)

        # Hotkey badge
        badge_txt = "Hotkeys ON" if PYNPUT_AVAILABLE else "Hotkeys OFF"
        badge_fg  = "#1F9249"  if PYNPUT_AVAILABLE else RED_DARK
        ctk.CTkLabel(
            hdr, text=badge_txt,
            font=ctk.CTkFont(size=11),
            text_color="white",
            fg_color=badge_fg,
            corner_radius=8,
            padx=8, pady=2,
        ).pack(side="right", padx=16)

        # Reload button
        ctk.CTkButton(
            hdr, text="↺  Reload",
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color=GREEN_DARK,
            text_color="white",
            border_width=1, border_color="white",
            corner_radius=8,
            width=90, height=30,
            command=self._reload,
        ).pack(side="right", padx=4)

    # ------------------------------------------------------------------
    # Body (sidebar + detail)
    # ------------------------------------------------------------------

    def _build_body(self):
        body = ctk.CTkFrame(self.root, fg_color=BG, corner_radius=0)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._build_sidebar(body)
        self._build_detail(body)

    # ---- Sidebar -------------------------------------------------------

    def _build_sidebar(self, parent):
        sidebar = ctk.CTkFrame(
            parent, fg_color=SIDEBAR, corner_radius=0, width=300,
            border_width=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(1, weight=1)
        sidebar.grid_columnconfigure(0, weight=1)

        # Title + Add button
        top = ctk.CTkFrame(sidebar, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top, text="Scenarios",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=TEXT,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top, text="+ Add",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=GREEN, hover_color=GREEN_DARK,
            corner_radius=8, width=70, height=30,
            command=self._add,
        ).grid(row=0, column=1, sticky="e")

        # Scrollable card list
        self._card_scroll = ctk.CTkScrollableFrame(
            sidebar, fg_color="transparent", corner_radius=0,
        )
        self._card_scroll.grid(row=1, column=0, sticky="nsew", padx=8)
        self._card_scroll.grid_columnconfigure(0, weight=1)

    # ---- Detail panel --------------------------------------------------

    def _build_detail(self, parent):
        self._detail_panel = ctk.CTkFrame(parent, fg_color=BG, corner_radius=0)
        self._detail_panel.grid(row=0, column=1, sticky="nsew", padx=(0, 0))
        self._detail_panel.grid_rowconfigure(2, weight=1)
        self._detail_panel.grid_columnconfigure(0, weight=1)

        self._show_empty_detail()

    def _show_empty_detail(self):
        for w in self._detail_panel.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self._detail_panel,
            text="Select a scenario\nor click + Add to create one",
            font=ctk.CTkFont(size=14),
            text_color=SUBTEXT,
            justify="center",
        ).place(relx=0.5, rely=0.45, anchor="center")

    def _show_detail(self, scenario: ScenarioConfig):
        for w in self._detail_panel.winfo_children():
            w.destroy()

        p = self._detail_panel
        p.grid_rowconfigure(3, weight=1)
        p.grid_columnconfigure(0, weight=1)

        # ── Info card ────────────────────────────────────────────────
        info = ctk.CTkFrame(p, fg_color=CARD_BG, corner_radius=12,
                            border_width=1, border_color=CARD_BORDER)
        info.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 8))
        info.grid_columnconfigure(1, weight=1)

        icon = TRIGGER_ICON.get(scenario.trigger.type.value, "◆")
        rows = [
            ("Name",    scenario.name),
            ("Trigger", f"{icon}  {scenario.trigger.type.value}: {scenario.trigger.value}"),
            ("Delay",   f"{scenario.delay_between_actions_ms} ms between actions"),
            ("Status",  "Enabled ✓" if scenario.enabled else "Disabled ✗"),
        ]
        for i, (label, value) in enumerate(rows):
            ctk.CTkLabel(
                info, text=label,
                font=ctk.CTkFont(size=12), text_color=SUBTEXT, anchor="w",
            ).grid(row=i, column=0, sticky="w", padx=(16, 8), pady=4)
            ctk.CTkLabel(
                info, text=value,
                font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT, anchor="w",
            ).grid(row=i, column=1, sticky="w", padx=(0, 16), pady=4)

        # ── Action buttons ────────────────────────────────────────────
        btns = ctk.CTkFrame(p, fg_color="transparent")
        btns.grid(row=1, column=0, sticky="ew", padx=20, pady=4)

        ctk.CTkButton(
            btns, text="▶  Run Now",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=GREEN, hover_color=GREEN_DARK,
            corner_radius=10, height=36,
            command=lambda: self._run_now(scenario),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns, text="✎  Edit",
            font=ctk.CTkFont(size=13),
            fg_color=CARD_BG, hover_color=GREEN_LIGHT,
            text_color=TEXT, border_width=1, border_color=CARD_BORDER,
            corner_radius=10, height=36,
            command=lambda: self._edit(scenario),
        ).pack(side="left", padx=(0, 8))

        toggle_txt = "Disable" if scenario.enabled else "Enable"
        ctk.CTkButton(
            btns, text=f"◎  {toggle_txt}",
            font=ctk.CTkFont(size=13),
            fg_color=CARD_BG, hover_color=GREEN_LIGHT,
            text_color=TEXT, border_width=1, border_color=CARD_BORDER,
            corner_radius=10, height=36,
            command=lambda: self._toggle(scenario),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns, text="✕  Remove",
            font=ctk.CTkFont(size=13),
            fg_color=CARD_BG, hover_color="#FEE2E2",
            text_color=RED, border_width=1, border_color="#FECACA",
            corner_radius=10, height=36,
            command=lambda: self._remove(scenario),
        ).pack(side="right")

        # ── Actions list ──────────────────────────────────────────────
        ctk.CTkLabel(
            p, text="Actions",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=TEXT, anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=20, pady=(12, 4))

        actions_frame = ctk.CTkScrollableFrame(
            p, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        actions_frame.grid(row=3, column=0, sticky="nsew", padx=20, pady=(0, 20))
        actions_frame.grid_columnconfigure(0, weight=1)

        ACTION_ICONS = {
            "open_url": "🌐", "open_urls": "🌐🌐", "open_app": "🖥",
            "open_folder": "📁", "open_file": "📄", "sleep": "⏱",
        }

        if not scenario.actions:
            ctk.CTkLabel(
                actions_frame, text="No actions defined",
                font=ctk.CTkFont(size=12), text_color=SUBTEXT,
            ).grid(row=0, column=0, pady=16)
        else:
            for i, action in enumerate(scenario.actions):
                icon_a = ACTION_ICONS.get(action.type.value, "•")
                val = action.value
                if isinstance(val, list):
                    val = f"{len(val)} URLs"
                elif isinstance(val, str) and len(val) > 55:
                    val = val[:52] + "…"

                row_frame = ctk.CTkFrame(
                    actions_frame, fg_color="#F9FAFB" if i % 2 == 0 else CARD_BG,
                    corner_radius=8,
                )
                row_frame.grid(row=i, column=0, sticky="ew", padx=8, pady=2)
                row_frame.grid_columnconfigure(1, weight=1)

                ctk.CTkLabel(
                    row_frame, text=f"{i+1}",
                    font=ctk.CTkFont(size=11), text_color=SUBTEXT, width=24,
                ).grid(row=0, column=0, padx=(10, 4), pady=8)

                ctk.CTkLabel(
                    row_frame, text=f"{icon_a}  {action.type.value}",
                    font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT,
                    width=130, anchor="w",
                ).grid(row=0, column=1, sticky="w", pady=8)

                ctk.CTkLabel(
                    row_frame, text=str(val),
                    font=ctk.CTkFont(size=12), text_color=SUBTEXT, anchor="w",
                ).grid(row=0, column=2, sticky="w", padx=(0, 12), pady=8)

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------

    def _build_status_bar(self):
        bar = ctk.CTkFrame(self.root, fg_color=CARD_BG, corner_radius=0, height=32)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)

        self._status_var = tk.StringVar(value="Ready")
        self._status_label = ctk.CTkLabel(
            bar, textvariable=self._status_var,
            font=ctk.CTkFont(size=11), text_color=SUBTEXT, anchor="w",
        )
        self._status_label.pack(side="left", padx=16)

    def _set_status(self, msg: str, color: str = SUBTEXT):
        self._status_var.set(msg)
        self._status_label.configure(text_color=color)

    # ------------------------------------------------------------------
    # Card list management
    # ------------------------------------------------------------------

    def _refresh_cards(self):
        # Remove cards for deleted scenarios
        current_ids = {s.id for s in self.controller.scenarios}
        for sid in list(self._cards):
            if sid not in current_ids:
                self._cards[sid].destroy()
                del self._cards[sid]

        # Add or refresh cards
        for i, scenario in enumerate(self.controller.scenarios):
            if scenario.id in self._cards:
                self._cards[scenario.id].refresh(scenario)
                self._cards[scenario.id].grid(
                    row=i, column=0, sticky="ew", padx=4, pady=4
                )
            else:
                card = ScenarioCard(
                    self._card_scroll, scenario,
                    on_click=self._select,
                    on_toggle=self._toggle,
                )
                card.grid(row=i, column=0, sticky="ew", padx=4, pady=4)
                self._cards[scenario.id] = card

        # Restore selection
        if self._selected_id and self._selected_id in self._cards:
            self._cards[self._selected_id].set_selected(True)
        elif self._selected_id not in (self._cards or {}):
            self._selected_id = None
            self._show_empty_detail()

    def _select(self, scenario: ScenarioConfig):
        # Deselect old
        if self._selected_id and self._selected_id in self._cards:
            self._cards[self._selected_id].set_selected(False)
        self._selected_id = scenario.id
        self._cards[scenario.id].set_selected(True)
        self._show_detail(scenario)

    def _get_selected(self) -> ScenarioConfig | None:
        if not self._selected_id:
            return None
        for s in self.controller.scenarios:
            if s.id == self._selected_id:
                return s
        return None

    # ------------------------------------------------------------------
    # CRUD actions
    # ------------------------------------------------------------------

    def _add(self):
        from gui.scenario_editor import ScenarioEditorDialog
        dlg = ScenarioEditorDialog(self.root)
        if dlg.result:
            self.controller.add_scenario(dlg.result)
            self._refresh_cards()
            self._select(dlg.result)
            self._set_status(f"Scenario '{dlg.result.name}' added.", color=GREEN)

    def _edit(self, scenario: ScenarioConfig):
        from gui.scenario_editor import ScenarioEditorDialog
        dlg = ScenarioEditorDialog(self.root, scenario)
        if dlg.result:
            self.controller.update_scenario(dlg.result)
            self._refresh_cards()
            self._select(dlg.result)
            self._set_status(f"'{dlg.result.name}' updated.", color=GREEN)

    def _remove(self, scenario: ScenarioConfig):
        if not messagebox.askyesno(
            "Remove", f"Remove '{scenario.name}'?", parent=self.root
        ):
            return
        self._selected_id = None
        self.controller.remove_scenario(scenario.id)
        self._refresh_cards()
        self._show_empty_detail()
        self._set_status(f"'{scenario.name}' removed.")

    def _toggle(self, scenario: ScenarioConfig):
        import copy
        updated = copy.deepcopy(scenario)
        updated.enabled = not updated.enabled
        self.controller.update_scenario(updated)
        self._refresh_cards()
        self._select(updated)
        state = "enabled" if updated.enabled else "disabled"
        self._set_status(f"'{updated.name}' {state}.", color=GREEN)

    def _run_now(self, scenario: ScenarioConfig):
        self._set_status(f"Running '{scenario.name}'…", color=GREEN)
        self.controller.trigger_scenario(scenario)

    def _reload(self):
        self.controller.reload_config()
        self._refresh_cards()
        self._set_status("Config reloaded.", color=GREEN)

    # ------------------------------------------------------------------
    # Background callbacks (marshal to main thread)
    # ------------------------------------------------------------------

    def _cb_start(self, scenario: ScenarioConfig):
        self.root.after(
            0, lambda: self._set_status(f"Running: '{scenario.name}'…", color=GREEN)
        )

    def _cb_complete(self, scenario: ScenarioConfig, results: list[ActionResult]):
        ok    = sum(1 for r in results if r.success)
        total = len(results)
        color = GREEN if ok == total else "#F59E0B"
        msg   = f"'{scenario.name}' done — {ok}/{total} OK"
        self.root.after(0, lambda: self._set_status(msg, color=color))

    # ------------------------------------------------------------------

    def _on_close(self):
        if messagebox.askokcancel(
            "Quit", "Quit Workspace Launcher?\nHotkeys will stop.", parent=self.root
        ):
            self.controller.stop()
            self.root.destroy()
