"""Global hotkey trigger management.

Uses pynput.keyboard.GlobalHotKeys to listen for OS-level key combinations.
The audio/voice trigger architecture is stubbed here for future extension.

Feature flag: pynput is imported at runtime so the rest of the application
still works (without hotkeys) when the library is not installed.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional

from audio_input import SharedAudioInput
from logger import get_logger
from models import ScenarioConfig, TriggerType
from validators import normalize_hotkey

log = get_logger("trigger")

# ---------------------------------------------------------------------------
# Optional pynput import
# ---------------------------------------------------------------------------
try:
    from pynput import keyboard as _kb
    PYNPUT_AVAILABLE = True
except ImportError:
    _kb = None  # type: ignore[assignment]
    PYNPUT_AVAILABLE = False
    log.warning(
        "pynput is not installed — global hotkey triggers are disabled. "
        "Install it with: pip install pynput"
    )


# ---------------------------------------------------------------------------
# Voice trigger — real implementation via trigger_voice.py
# ---------------------------------------------------------------------------
try:
    from trigger_voice import VoiceTrigger as _VoiceTrigger
    _VOICE_MODULE_OK = True
except ImportError:
    _VoiceTrigger = None  # type: ignore[assignment, misc]
    _VOICE_MODULE_OK = False


class _VoiceTriggerStub:
    """Thin wrapper that either delegates to VoiceTrigger or logs a warning.

    When trigger_voice.py is present and its FEATURE_FLAG is True the real
    recogniser is used.  Otherwise this stub silently does nothing so the
    rest of the app is unaffected.
    """
    FEATURE_FLAG = _VOICE_MODULE_OK  # True when trigger_voice.py is importable

    def __init__(self, on_trigger: Callable[[ScenarioConfig], None]) -> None:
        self._impl = _VoiceTrigger(on_trigger) if _VOICE_MODULE_OK and _VoiceTrigger else None

    def register_scenarios(self, scenarios: list[ScenarioConfig]) -> None:  # noqa: D102
        if self._impl:
            self._impl.register_scenarios(scenarios)

    def start(self) -> None:  # noqa: D102
        if self._impl:
            self._impl.start()
        else:
            log.debug("VoiceTrigger: trigger_voice.py not found or not importable.")

    def stop(self) -> None:  # noqa: D102
        if self._impl:
            self._impl.stop()

    def on_audio_chunk(self, chunk: bytes) -> None:  # noqa: D102
        if self._impl:
            self._impl.on_audio_chunk(chunk)


try:
    from trigger_clap import ClapTrigger as _ClapTrigger
    _CLAP_MODULE_OK = True
except ImportError:
    _ClapTrigger = None  # type: ignore[assignment, misc]
    _CLAP_MODULE_OK = False


class _ClapTriggerStub:
    """Thin wrapper around ClapTrigger (or a silent no-op if unavailable)."""

    FEATURE_FLAG = _CLAP_MODULE_OK

    def __init__(self, on_trigger: Callable[[ScenarioConfig], None]) -> None:
        self._impl = _ClapTrigger(on_trigger) if _CLAP_MODULE_OK and _ClapTrigger else None

    def register_scenarios(self, scenarios: list[ScenarioConfig]) -> None:  # noqa: D102
        if self._impl:
            self._impl.register_scenarios(scenarios)

    def start(self) -> None:  # noqa: D102
        if self._impl:
            self._impl.start()
        else:
            log.debug("ClapTrigger: trigger_clap.py not found or not importable.")

    def stop(self) -> None:  # noqa: D102
        if self._impl:
            self._impl.stop()

    def on_audio_chunk(self, chunk: bytes) -> None:  # noqa: D102
        if self._impl:
            self._impl.on_audio_chunk(chunk)


# ---------------------------------------------------------------------------
# TriggerManager
# ---------------------------------------------------------------------------

class TriggerManager:
    """Registers and manages all trigger types for the active scenario list.

    Currently only HOTKEY triggers are fully implemented.  VOICE and CLAP
    are wired through placeholder stubs that do nothing until their feature
    flags are enabled and the modules are implemented.

    Args:
        on_trigger: Callback invoked when any trigger fires.
                    Receives the matching ScenarioConfig.
                    Called from a background thread.
    """

    def __init__(self, on_trigger: Callable[[ScenarioConfig], None]) -> None:
        self.on_trigger = on_trigger
        self._scenarios: list[ScenarioConfig] = []
        self._hotkey_listener: Optional[object] = None
        self._listener_thread: Optional[threading.Thread] = None
        self._running = False

        # Optional trigger stubs (enabled via feature flags)
        self._voice = _VoiceTriggerStub(on_trigger)
        self._clap = _ClapTriggerStub(on_trigger)
        self._audio = SharedAudioInput()

    # ------------------------------------------------------------------
    # Public lifecycle
    # ------------------------------------------------------------------

    def register_scenarios(self, scenarios: list[ScenarioConfig]) -> None:
        """Snapshot the list of enabled scenarios for trigger binding.

        Args:
            scenarios: Full scenario list; disabled scenarios are ignored.
        """
        self._scenarios = [s for s in scenarios if s.enabled]
        log.debug(
            "%d enabled scenario(s) registered for trigger binding.",
            len(self._scenarios),
        )

    def start(self) -> None:
        """Start all active trigger listeners.

        - Hotkey listener runs in a daemon thread.
        - Optional trigger modules are started if their feature flags are on.

        Safe to call when already running — performs a stop/restart.
        """
        self.stop()
        self._start_hotkeys()
        self._start_optional_triggers()

    def stop(self) -> None:
        """Stop all active trigger listeners gracefully."""
        self._running = False
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()  # type: ignore[union-attr]
            except Exception as exc:
                log.debug("Error stopping hotkey listener: %s", exc)
            self._hotkey_listener = None
        self._voice.stop()
        self._clap.stop()
        self._audio.stop()
        log.debug("TriggerManager stopped.")

    def restart(self, scenarios: list[ScenarioConfig]) -> None:
        """Re-register scenarios and restart all trigger listeners.

        Args:
            scenarios: Updated scenario list.
        """
        log.info("Restarting trigger manager with %d scenario(s).", len(scenarios))
        self.stop()
        self._audio = SharedAudioInput()   # fresh instance — clears all subscribers
        self.register_scenarios(scenarios)
        self.start()

    # ------------------------------------------------------------------
    # Hotkey internals
    # ------------------------------------------------------------------

    def _start_hotkeys(self) -> None:
        """Build the hotkey map and launch the pynput listener thread."""
        if not PYNPUT_AVAILABLE:
            log.error(
                "Hotkey listener cannot start — pynput is not installed.\n"
                "Run: pip install pynput"
            )
            return

        hotkey_scenarios = [
            s for s in self._scenarios
            if s.trigger.type == TriggerType.HOTKEY
        ]
        if not hotkey_scenarios:
            log.info("No hotkey scenarios to register.")
            return

        hotkey_map = self._build_hotkey_map(hotkey_scenarios)
        if not hotkey_map:
            return

        self._running = True
        self._listener_thread = threading.Thread(
            target=self._run_listener,
            args=(hotkey_map,),
            name="hotkey-listener",
            daemon=True,
        )
        self._listener_thread.start()
        log.info(
            "Hotkey listener started with %d binding(s).", len(hotkey_map)
        )

    def _build_hotkey_map(
        self, scenarios: list[ScenarioConfig]
    ) -> dict[str, Callable]:
        """Translate scenario trigger values into a pynput-compatible map.

        Args:
            scenarios: Hotkey-triggered scenarios to register.

        Returns:
            Dict of ``{pynput_hotkey_string: callback}`` pairs.
        """
        hotkey_map: dict[str, Callable] = {}

        for scenario in scenarios:
            raw = scenario.trigger.value
            pynput_key = normalize_hotkey(raw)

            if pynput_key in hotkey_map:
                log.warning(
                    "Hotkey conflict: '%s' (%s) already registered — '%s' will override it.",
                    pynput_key, raw, scenario.name,
                )

            def _make_cb(s: ScenarioConfig, rk: str) -> Callable:
                def _cb() -> None:
                    log.info(
                        "Hotkey '%s' fired → scenario '%s'", rk, s.name
                    )
                    self.on_trigger(s)
                return _cb

            hotkey_map[pynput_key] = _make_cb(scenario, raw)
            log.debug("  Bound '%s' → '%s'", pynput_key, scenario.name)

        return hotkey_map

    def _run_listener(self, hotkey_map: dict[str, Callable]) -> None:
        """Block inside the pynput GlobalHotKeys loop (runs in its own thread).

        Args:
            hotkey_map: pynput-format hotkey map.
        """
        try:
            listener = _kb.GlobalHotKeys(hotkey_map)
            self._hotkey_listener = listener
            listener.run()
        except Exception as exc:
            log.error("Hotkey listener crashed: %s", exc)
        finally:
            self._running = False
            log.debug("Hotkey listener thread exited.")

    # ------------------------------------------------------------------
    # Optional trigger stubs
    # ------------------------------------------------------------------

    def _start_optional_triggers(self) -> None:
        """Start any optional trigger modules whose feature flags are True."""
        voice_scenarios = [
            s for s in self._scenarios
            if s.trigger.type == TriggerType.VOICE
        ]
        clap_scenarios = [
            s for s in self._scenarios
            if s.trigger.type == TriggerType.CLAP
        ]

        need_audio = False

        if voice_scenarios and _VoiceTriggerStub.FEATURE_FLAG:
            self._voice.register_scenarios(self._scenarios)
            self._voice.start()
            self._audio.register(self._voice.on_audio_chunk)
            need_audio = True
        elif voice_scenarios:
            log.warning(
                "%d voice-triggered scenario(s) defined but voice trigger "
                "module is not yet implemented.",
                len(voice_scenarios),
            )

        if clap_scenarios and _ClapTriggerStub.FEATURE_FLAG:
            self._clap.register_scenarios(self._scenarios)
            self._clap.start()
            self._audio.register(self._clap.on_audio_chunk)
            need_audio = True
        elif clap_scenarios:
            log.warning(
                "%d clap-triggered scenario(s) defined but clap trigger "
                "module is not yet implemented.",
                len(clap_scenarios),
            )

        if need_audio:
            self._audio.start()
