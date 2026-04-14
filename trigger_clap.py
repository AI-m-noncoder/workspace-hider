"""Clap / audio-burst trigger.

Detects single, double, or triple claps by monitoring microphone amplitude.
No machine-learning model required — pure signal processing via numpy.

Requirements:
    pip install sounddevice numpy   (sounddevice already installed)

Config value:  "single" | "double" | "triple"

Example (config.json):
    {
      "trigger": { "type": "clap", "value": "double" }
    }
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable, Optional

from logger import get_logger
from models import ScenarioConfig, TriggerType

log = get_logger("trigger.clap")

try:
    import numpy as np
    import sounddevice as sd
    _DEPS_OK = True
except ImportError:
    np = None   # type: ignore[assignment]
    sd = None   # type: ignore[assignment]
    _DEPS_OK = False

# ---------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------

SAMPLE_RATE   = 16_000   # Hz
BLOCK_MS      = 30       # ms per RMS measurement — short blocks = full tap energy captured
BLOCK_SIZE    = int(SAMPLE_RATE * BLOCK_MS / 1000)   # = 480 samples

# RMS threshold: 0.0–1.0 scale. Raise if false positives, lower if misses.
DEFAULT_THRESHOLD = 0.15

# Max gap (seconds) between claps to be counted as part of one pattern.
CLAP_WINDOW_SEC = 1.5

# After a pattern fires, ignore audio for this long (prevents double-fire).
COOLDOWN_SEC = 1.2

# Minimum gap between two claps (filters out echo / reverb / chassis resonance).
# Laptop taps resonate for ~200 ms — keep this above that.
MIN_CLAP_GAP_SEC = 0.30

# Frequency filter: hand claps have most energy above this Hz.
# Laptop taps / keyboard sounds are mostly below 1500 Hz.
CLAP_LOW_HZ  = 1500   # lower bound of "clap zone"
CLAP_HIGH_HZ = 8000   # upper bound
# Ratio of energy in clap zone vs total that must be met.
# Set to 0.0 to accept any loud sound (hand clap OR laptop tap).
# Set to 0.45+ to accept only hand claps (rejects laptop taps).
MIN_HF_RATIO = 0.0

VALID_PATTERNS = {"single", "double", "triple"}
_PATTERN_COUNT = {"single": 1, "double": 2, "triple": 3}


# ---------------------------------------------------------------------------
# ClapTrigger
# ---------------------------------------------------------------------------

class ClapTrigger:
    """Fires on_trigger() when the configured clap pattern is detected.

    Args:
        on_trigger:  Callback receiving the matching ScenarioConfig.
                     Called from the audio worker thread.
        threshold:   RMS amplitude threshold (0.0–1.0). Default 0.15.
        device:      sounddevice input device index/name. None = system default.
    """

    FEATURE_FLAG = True

    def __init__(
        self,
        on_trigger: Callable[[ScenarioConfig], None],
        threshold: float = DEFAULT_THRESHOLD,
        device: Optional[int | str] = None,
        hf_ratio: float = MIN_HF_RATIO,
    ) -> None:
        self._on_trigger = on_trigger
        self._threshold = threshold
        self._device = device
        self._hf_ratio = hf_ratio  # min fraction of energy in clap frequency band

        self._scenarios: list[ScenarioConfig] = []
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # Ring buffer of recent clap timestamps
        self._clap_times: deque[float] = deque(maxlen=10)
        self._cooldown_until: float = 0.0
        self._last_clap_time: float = 0.0   # block-level debounce
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register_scenarios(self, scenarios: list[ScenarioConfig]) -> None:
        """Filter and store clap-triggered scenarios.

        Args:
            scenarios: Full scenario list.
        """
        self._scenarios = [
            s for s in scenarios
            if s.enabled and s.trigger.type == TriggerType.CLAP
        ]
        patterns = [s.trigger.value for s in self._scenarios]
        log.info("ClapTrigger: %d scenario(s): %s", len(self._scenarios), patterns)

    def start(self) -> None:
        """Activate clap detection (audio arrives via on_audio_chunk)."""
        if not self.FEATURE_FLAG:
            log.debug("ClapTrigger: feature flag is off.")
            return
        if not self._check_deps():
            return
        if not self._scenarios:
            log.info("ClapTrigger: no clap scenarios, not starting.")
            return
        self._stop_event.clear()
        log.info(
            "ClapTrigger ready (threshold=%.2f, window=%.1fs)",
            self._threshold, CLAP_WINDOW_SEC,
        )

    def stop(self) -> None:
        """Deactivate clap detection."""
        self._stop_event.set()
        log.debug("ClapTrigger stopped.")

    def on_audio_chunk(self, chunk: bytes) -> None:
        """Process one audio block received from SharedAudioInput.

        Args:
            chunk: Raw bytes (int16, mono, 16 kHz, 30 ms block).
        """
        if self._stop_event.is_set():
            return
        block = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
        rms = float(np.sqrt(np.mean(block ** 2))) / 32768.0
        if rms >= self._threshold and self._is_clap_like(block):
            self._on_clap_detected()

    def _is_clap_like(self, block: "np.ndarray") -> bool:
        """Return True if the audio block has a clap-like frequency profile.

        Hand claps produce broadband noise with substantial energy above ~1.5 kHz.
        Low-frequency thumps (laptop taps, knocks on desk) have most energy
        below 1.5 kHz and are rejected.

        Args:
            block: Float32 audio samples (not normalised).

        Returns:
            True when the high-frequency energy ratio meets MIN_HF_RATIO.
        """
        spectrum = np.abs(np.fft.rfft(block))
        freqs    = np.fft.rfftfreq(len(block), d=1.0 / SAMPLE_RATE)

        total_energy = float(np.sum(spectrum ** 2))
        if total_energy == 0:
            return False

        hf_mask = (freqs >= CLAP_LOW_HZ) & (freqs <= CLAP_HIGH_HZ)
        hf_energy = float(np.sum(spectrum[hf_mask] ** 2))
        ratio = hf_energy / total_energy

        log.debug("HF ratio: %.2f (threshold %.2f)", ratio, self._hf_ratio)
        return ratio >= self._hf_ratio

    def _on_clap_detected(self) -> None:
        """Record a clap timestamp and check if a pattern has completed."""
        now = time.monotonic()

        with self._lock:
            # Skip if in cooldown (after pattern fired)
            if now < self._cooldown_until:
                return

            # Block-level debounce: ignore bursts within MIN_CLAP_GAP_SEC
            # of the last accepted clap — this stops chassis resonance from
            # counting as a second clap.
            if (now - self._last_clap_time) < MIN_CLAP_GAP_SEC:
                return
            self._last_clap_time = now

            # Also skip if too close to previous clap in the pattern buffer
            if self._clap_times and (now - self._clap_times[-1]) < MIN_CLAP_GAP_SEC:
                return

            self._clap_times.append(now)
            log.debug("Clap detected at %.3f", now)

            # Expire claps outside the detection window
            cutoff = now - CLAP_WINDOW_SEC
            while self._clap_times and self._clap_times[0] < cutoff:
                self._clap_times.popleft()

            count = len(self._clap_times)

        # Check each scenario's pattern
        for scenario in self._scenarios:
            pattern = scenario.trigger.value.strip().lower()
            required = _PATTERN_COUNT.get(pattern, 0)
            if required and count == required:
                log.info(
                    "ClapTrigger: pattern '%s' (%d clap(s)) → '%s'",
                    pattern, count, scenario.name,
                )
                with self._lock:
                    self._cooldown_until = now + COOLDOWN_SEC
                    self._clap_times.clear()
                try:
                    self._on_trigger(scenario)
                except Exception as exc:
                    log.error("ClapTrigger on_trigger error: %s", exc)
                break   # fire only one scenario per pattern

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _check_deps(self) -> bool:
        if not _DEPS_OK:
            log.error(
                "ClapTrigger: missing dependencies. Run: pip install sounddevice numpy"
            )
            return False
        return True
