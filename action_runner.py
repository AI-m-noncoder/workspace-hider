"""Action runner — executes the ordered action list of a scenario.

Designed to run in a background thread. Errors in individual actions are
logged and swallowed (unless the action is marked ``fatal``). The caller
receives a list of ActionResult objects for post-execution reporting.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from logger import get_logger
from models import ActionConfig, ActionType, ScenarioConfig
from launcher.base_launcher import BaseLauncher
from validators import is_valid_url, path_exists, resolve_path

log = get_logger("action_runner")


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class ActionResult:
    """Outcome of a single action execution.

    Attributes:
        action:  The action that was executed.
        success: True when the launcher call succeeded.
        error:   Human-readable failure reason, or None on success.
    """
    action: ActionConfig
    success: bool
    error: Optional[str] = None

    def __str__(self) -> str:
        if self.success:
            return f"[OK]   {self.action.type.value}: {self.action.value}"
        return f"[FAIL] {self.action.type.value}: {self.action.value} — {self.error}"


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

class ActionRunner:
    """Executes a scenario's action list sequentially.

    Args:
        launcher:    Platform-specific launcher instance.
        on_progress: Optional callback invoked after each action finishes.
                     Signature: ``(action_index: int, total: int, result: ActionResult) → None``.
                     Called from the worker thread, not the main thread.
    """

    def __init__(
        self,
        launcher: BaseLauncher,
        on_progress: Optional[Callable[[int, int, ActionResult], None]] = None,
    ) -> None:
        self.launcher = launcher
        self.on_progress = on_progress

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_scenario(self, scenario: ScenarioConfig) -> list[ActionResult]:
        """Execute every action in *scenario* in order.

        * Pauses ``delay_between_actions_ms`` (or the action-level override)
          between consecutive actions.
        * Continues on non-fatal failures; stops immediately on fatal ones.

        Args:
            scenario: The scenario to execute.

        Returns:
            List of ActionResult objects, one per action that was attempted.
        """
        log.info("=== Starting scenario: '%s' ===", scenario.name)
        results: list[ActionResult] = []
        total = len(scenario.actions)

        for idx, action in enumerate(scenario.actions):
            log.info(
                "  [%d/%d] %s → %s",
                idx + 1, total,
                action.type.value,
                action.value,
            )
            result = self._execute(action)
            results.append(result)

            if self.on_progress:
                try:
                    self.on_progress(idx, total, result)
                except Exception as cb_exc:
                    log.warning("on_progress callback raised: %s", cb_exc)

            if not result.success:
                log.warning("  Action failed: %s", result.error)
                if action.fatal:
                    log.error(
                        "  Fatal action failed — aborting scenario '%s'.",
                        scenario.name,
                    )
                    break

            # Delay before next action (skip after the last one)
            if idx < total - 1:
                delay_ms = (
                    action.delay_after_ms
                    if action.delay_after_ms is not None
                    else scenario.delay_between_actions_ms
                )
                if delay_ms > 0:
                    log.debug("  Sleeping %d ms before next action.", delay_ms)
                    time.sleep(delay_ms / 1000.0)

        ok = sum(1 for r in results if r.success)
        log.info("=== Scenario '%s' done: %d/%d OK ===", scenario.name, ok, len(results))
        return results

    def run_scenario_async(self, scenario: ScenarioConfig) -> threading.Thread:
        """Start scenario execution in a daemon background thread.

        Args:
            scenario: The scenario to execute.

        Returns:
            The already-started Thread object.
        """
        t = threading.Thread(
            target=self.run_scenario,
            args=(scenario,),
            name=f"scenario-{scenario.id}",
            daemon=True,
        )
        t.start()
        return t

    # ------------------------------------------------------------------
    # Internal dispatch
    # ------------------------------------------------------------------

    def _execute(self, action: ActionConfig) -> ActionResult:
        """Safely dispatch a single action, catching all exceptions.

        Args:
            action: Action configuration to execute.

        Returns:
            ActionResult with success/failure information.
        """
        try:
            ok = self._dispatch(action)
            return ActionResult(
                action=action,
                success=ok,
                error=None if ok else "Launcher returned False",
            )
        except Exception as exc:
            log.exception("Unexpected error in action %s: %s", action.type, exc)
            return ActionResult(action=action, success=False, error=str(exc))

    def _dispatch(self, action: ActionConfig) -> bool:
        """Route an action to the appropriate launcher method.

        Args:
            action: Action to dispatch.

        Returns:
            True when the launcher call succeeds.
        """
        atype = action.type
        val = action.value

        if atype == ActionType.OPEN_URL:
            if not is_valid_url(str(val)):
                log.error("Invalid URL skipped: %s", val)
                return False
            return self.launcher.open_url(str(val))

        if atype == ActionType.OPEN_URLS:
            if not isinstance(val, list):
                log.error("open_urls expects a list, got %s", type(val).__name__)
                return False
            return all(self.launcher.open_urls(val))

        if atype == ActionType.OPEN_APP:
            return self.launcher.open_app(str(val), action.args or None)

        if atype == ActionType.OPEN_FOLDER:
            resolved = str(resolve_path(str(val)))
            if not path_exists(resolved):
                log.warning("Folder may not exist: %s", resolved)
            return self.launcher.open_folder(resolved)

        if atype == ActionType.OPEN_FILE:
            resolved = str(resolve_path(str(val)))
            if not path_exists(resolved):
                log.warning("File may not exist: %s", resolved)
            return self.launcher.open_file(resolved)

        if atype == ActionType.SLEEP:
            ms = float(val)
            log.debug("  Sleep %.0f ms", ms)
            time.sleep(ms / 1000.0)
            return True

        log.error("Unknown action type: %s", atype)
        return False
