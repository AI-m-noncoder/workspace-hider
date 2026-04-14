"""Data models for Workspace Launcher.

All models use dataclasses for clarity, serialise to/from plain dicts,
and carry only data (no business logic).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class ActionType(str, Enum):
    """All supported action types.

    New types should be added here and handled in action_runner.py.
    """
    OPEN_URL = "open_url"
    OPEN_URLS = "open_urls"
    OPEN_APP = "open_app"
    OPEN_FOLDER = "open_folder"
    OPEN_FILE = "open_file"
    SLEEP = "sleep"


class TriggerType(str, Enum):
    """Supported trigger mechanisms.

    Only HOTKEY is fully implemented. VOICE and CLAP are architecture
    placeholders for future optional modules.
    """
    HOTKEY = "hotkey"
    VOICE = "voice"   # placeholder — not yet implemented
    CLAP = "clap"     # placeholder — not yet implemented


# ---------------------------------------------------------------------------
# Action
# ---------------------------------------------------------------------------

@dataclass
class ActionConfig:
    """Configuration for a single action within a scenario.

    Attributes:
        type:          The kind of action to perform.
        value:         Primary value — URL string, path string, list of URLs,
                       app name, or float milliseconds for sleep.
        args:          Optional extra arguments passed to an app launch.
        fatal:         When True, a failure stops the entire scenario.
        delay_after_ms: Override the scenario-level inter-action delay just
                        for this action (None = use scenario default).
    """
    type: ActionType
    value: Any
    args: list[str] = field(default_factory=list)
    fatal: bool = False
    delay_after_ms: Optional[int] = None

    # --- serialisation -------------------------------------------------------

    def to_dict(self) -> dict:
        d: dict = {
            "type": self.type.value,
            "value": self.value,
        }
        if self.args:
            d["args"] = self.args
        if self.fatal:
            d["fatal"] = self.fatal
        if self.delay_after_ms is not None:
            d["delay_after_ms"] = self.delay_after_ms
        return d

    @classmethod
    def from_dict(cls, data: dict) -> ActionConfig:
        return cls(
            type=ActionType(data["type"]),
            value=data["value"],
            args=data.get("args", []),
            fatal=data.get("fatal", False),
            delay_after_ms=data.get("delay_after_ms"),
        )


# ---------------------------------------------------------------------------
# Trigger
# ---------------------------------------------------------------------------

@dataclass
class TriggerConfig:
    """Configuration for how a scenario is triggered.

    Attributes:
        type:  The trigger mechanism (hotkey, voice, clap).
        value: The trigger value — for hotkeys this is a string like
               'ctrl+alt+m'; for voice it would be a phrase string.
    """
    type: TriggerType
    value: str

    def to_dict(self) -> dict:
        return {
            "type": self.type.value,
            "value": self.value,
        }

    @classmethod
    def from_dict(cls, data: dict) -> TriggerConfig:
        return cls(
            type=TriggerType(data["type"]),
            value=data["value"],
        )


# ---------------------------------------------------------------------------
# Scenario
# ---------------------------------------------------------------------------

@dataclass
class ScenarioConfig:
    """A complete user-defined work context scenario.

    Attributes:
        name:                     Human-readable label shown in the UI.
        enabled:                  When False the scenario is skipped during
                                  trigger registration.
        trigger:                  How the scenario is activated.
        actions:                  Ordered list of actions to execute.
        delay_between_actions_ms: Default pause (ms) inserted between actions
                                  unless an action overrides with delay_after_ms.
        id:                       Auto-generated short identifier used as a
                                  stable key for config updates.
    """
    name: str
    enabled: bool
    trigger: TriggerConfig
    actions: list[ActionConfig]
    delay_between_actions_ms: int = 500
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "trigger": self.trigger.to_dict(),
            "delay_between_actions_ms": self.delay_between_actions_ms,
            "actions": [a.to_dict() for a in self.actions],
        }

    @classmethod
    def from_dict(cls, data: dict) -> ScenarioConfig:
        return cls(
            id=data.get("id", str(uuid.uuid4())[:8]),
            name=data["name"],
            enabled=data.get("enabled", True),
            trigger=TriggerConfig.from_dict(data["trigger"]),
            actions=[ActionConfig.from_dict(a) for a in data.get("actions", [])],
            delay_between_actions_ms=data.get("delay_between_actions_ms", 500),
        )


# ---------------------------------------------------------------------------
# Top-level app config
# ---------------------------------------------------------------------------

@dataclass
class AppConfig:
    """Root-level application configuration.

    Attributes:
        scenarios: All defined scenarios.
        log_level: Python logging level string.
        log_file:  Path to the log file (relative or absolute).
    """
    scenarios: list[ScenarioConfig]
    log_level: str = "INFO"
    log_file: str = "workspace_launcher.log"

    def to_dict(self) -> dict:
        return {
            "log_level": self.log_level,
            "log_file": self.log_file,
            "scenarios": [s.to_dict() for s in self.scenarios],
        }

    @classmethod
    def from_dict(cls, data: dict) -> AppConfig:
        return cls(
            log_level=data.get("log_level", "INFO"),
            log_file=data.get("log_file", "workspace_launcher.log"),
            scenarios=[ScenarioConfig.from_dict(s) for s in data.get("scenarios", [])],
        )
