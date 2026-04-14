"""Voice phrase trigger using Vosk (offline speech recognition).

Listens to the microphone in a background thread and fires on_trigger()
when a scenario's trigger phrase is detected in the transcription.

Requirements:
    pip install vosk sounddevice

Model download (once):
    Russian: https://alphacephei.com/vosk/models  →  vosk-model-small-ru-0.22
    English: vosk-model-small-en-us-0.15
    Unpack into:  workspace_launcher/models/<model-folder>/

Config example (config.json):
    {
      "trigger": { "type": "voice", "value": "открой работу" }
    }

Feature flag: set FEATURE_FLAG = True in this file to activate,
then import VoiceTrigger in trigger_manager.py.
"""
from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
from typing import Callable, Optional

from logger import get_logger
from models import ScenarioConfig, TriggerType

log = get_logger("trigger.voice")

# ---------------------------------------------------------------------------
# Optional imports — graceful degradation if libraries are not installed
# ---------------------------------------------------------------------------
try:
    import vosk
    _VOSK_OK = True
except ImportError:
    vosk = None  # type: ignore[assignment]
    _VOSK_OK = False

try:
    import sounddevice as sd
    _SD_OK = True
except ImportError:
    sd = None  # type: ignore[assignment]
    _SD_OK = False


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SAMPLE_RATE   = 16_000        # Hz — Vosk models expect 16 kHz mono
BLOCK_SIZE    = 8_000         # samples per microphone callback (~0.5 s)
# SharedAudioInput sends 480-sample chunks (30 ms) for clap granularity.
# Vosk needs bigger chunks to produce non-empty results — accumulate until
# we have at least VOSK_MIN_SAMPLES before calling AcceptWaveform.
VOSK_MIN_SAMPLES = 4_000      # 250 ms worth of audio per Vosk call
from paths import models_dir as _models_dir
DEFAULT_MODEL_DIR = _models_dir()


# ---------------------------------------------------------------------------
# VoiceTrigger
# ---------------------------------------------------------------------------

class VoiceTrigger:
    """Listens to the microphone and calls on_trigger() on phrase match.

    Phrase matching is case-insensitive substring search.  The recognised
    text is checked against every registered scenario's trigger.value.

    Args:
        on_trigger:  Callback that receives the matching ScenarioConfig.
                     Called from the audio worker thread.
        model_path:  Path to an unpacked Vosk model directory.
                     If None, the first subfolder of DEFAULT_MODEL_DIR is used.
        device:      sounddevice input device index or name. None = system default.
    """

    FEATURE_FLAG = True   # set False to disable without removing the import

    def __init__(
        self,
        on_trigger: Callable[[ScenarioConfig], None],
        model_path: Optional[Path] = None,
        device: Optional[int | str] = None,
    ) -> None:
        self._on_trigger = on_trigger
        self._model_path = model_path or self._auto_detect_model()
        self._device = device

        self._scenarios: list[ScenarioConfig] = []
        self._audio_queue: queue.Queue[bytes] = queue.Queue()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._model: Optional[object] = None   # vosk.Model
        self._audio_buffer = bytearray()       # accumulates small chunks

    # ------------------------------------------------------------------
    # Public API (same contract as _VoiceTriggerStub)
    # ------------------------------------------------------------------

    def register_scenarios(self, scenarios: list[ScenarioConfig]) -> None:
        """Update the list of voice-triggered scenarios.

        Args:
            scenarios: Full scenario list; only VOICE-typed enabled ones are kept.
        """
        self._scenarios = [
            s for s in scenarios
            if s.enabled and s.trigger.type == TriggerType.VOICE
        ]
        phrases = [s.trigger.value for s in self._scenarios]
        log.info(
            "VoiceTrigger: %d phrase(s) registered: %s",
            len(phrases), phrases,
        )

    def start(self) -> None:
        """Initialise the Vosk recogniser and start the recognition thread.

        Audio data is fed via on_audio_chunk() from SharedAudioInput —
        this class no longer opens its own sounddevice stream.
        """
        if not self.FEATURE_FLAG:
            log.debug("VoiceTrigger: feature flag is off, not starting.")
            return

        if not self._check_dependencies():
            return

        if not self._scenarios:
            log.info("VoiceTrigger: no voice scenarios — not starting.")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="voice-trigger",
            daemon=True,
        )
        self._thread.start()
        log.info("VoiceTrigger started (model: %s)", self._model_path)

    def stop(self) -> None:
        """Signal the recognition thread to stop."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None
        log.debug("VoiceTrigger stopped.")

    def on_audio_chunk(self, chunk: bytes) -> None:
        """Receive an audio chunk from SharedAudioInput.

        Args:
            chunk: Raw bytes (int16, mono, 16 kHz).
        """
        self._audio_queue.put(chunk)

    # ------------------------------------------------------------------
    # Internal — recognition loop (no mic stream here)
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Load the Vosk model and run the recognition loop."""
        try:
            model = vosk.Model(str(self._model_path))
            recogniser = vosk.KaldiRecognizer(model, SAMPLE_RATE)
            recogniser.SetWords(False)
        except Exception as exc:
            log.error("VoiceTrigger: failed to load Vosk model: %s", exc)
            return

        log.info("VoiceTrigger: recogniser ready, waiting for audio…")
        self._recognition_loop(recogniser)

    def _recognition_loop(self, recogniser) -> None:
        """Drain the audio queue and feed chunks into the Vosk recogniser.

        SharedAudioInput sends 480-sample (30 ms) chunks optimised for clap
        detection.  Vosk needs at least ~250 ms of audio to produce non-empty
        results, so we accumulate chunks in a bytearray buffer and only call
        AcceptWaveform once we have VOSK_MIN_SAMPLES samples.
        """
        bytes_per_sample = 2  # int16
        min_bytes = VOSK_MIN_SAMPLES * bytes_per_sample
        buf = self._audio_buffer  # shared mutable buffer

        while not self._stop_event.is_set():
            try:
                chunk = self._audio_queue.get(timeout=0.5)
            except queue.Empty:
                # Flush whatever is in the buffer so a trailing word isn't lost
                if buf:
                    self._feed_vosk(recogniser, bytes(buf))
                    buf.clear()
                continue

            buf.extend(chunk)
            if len(buf) < min_bytes:
                continue  # keep accumulating

            self._feed_vosk(recogniser, bytes(buf))
            buf.clear()

    def _feed_vosk(self, recogniser, data: bytes) -> None:
        """Feed *data* to Vosk and fire on any recognised text."""
        if recogniser.AcceptWaveform(data):
            result = json.loads(recogniser.Result())
            text = result.get("text", "").strip()
            if text:
                log.debug("VoiceTrigger recognised (final): %r", text)
                self._match_and_fire(text)
        else:
            partial = json.loads(recogniser.PartialResult())
            partial_text = partial.get("partial", "").strip()
            if partial_text:
                log.debug("VoiceTrigger recognised (partial): %r", partial_text)
                self._match_and_fire(partial_text)

    @staticmethod
    def _normalize(text: str) -> str:
        """Lowercase and strip punctuation so Vosk output matches user phrases.

        Vosk never produces punctuation, so phrases like 'давай!' must be
        cleaned before comparison.
        """
        import re
        return re.sub(r"[^\w\s]", "", text.lower()).strip()

    def _match_and_fire(self, text: str) -> None:
        """Check *text* against registered phrases and call on_trigger if matched.

        Matching is case-insensitive substring search so the user does not
        need to speak the phrase with exact word boundaries.

        Args:
            text: Recognised speech text.
        """
        normalized = self._normalize(text)
        for scenario in self._scenarios:
            phrase = self._normalize(scenario.trigger.value)
            if phrase and phrase in normalized:
                log.info(
                    "VoiceTrigger: phrase %r matched in %r → '%s'",
                    phrase, text, scenario.name,
                )
                try:
                    self._on_trigger(scenario)
                except Exception as exc:
                    log.error("VoiceTrigger on_trigger callback error: %s", exc)
                # Fire only the first match per utterance to avoid duplicate triggers
                return

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _check_dependencies(self) -> bool:
        """Return True if vosk and sounddevice are importable."""
        if not _VOSK_OK:
            log.error(
                "VoiceTrigger: 'vosk' is not installed. Run: pip install vosk"
            )
            return False
        if not _SD_OK:
            log.error(
                "VoiceTrigger: 'sounddevice' is not installed. Run: pip install sounddevice"
            )
            return False
        if not self._model_path or not self._model_path.exists():
            log.error(
                "VoiceTrigger: model directory not found: %s\n"
                "Download a Vosk model from https://alphacephei.com/vosk/models\n"
                "and unpack it into:  %s",
                self._model_path,
                DEFAULT_MODEL_DIR,
            )
            return False
        return True

    @staticmethod
    def _auto_detect_model() -> Optional[Path]:
        """Return the first model subfolder found in DEFAULT_MODEL_DIR."""
        if not DEFAULT_MODEL_DIR.exists():
            return None
        for child in sorted(DEFAULT_MODEL_DIR.iterdir()):
            if child.is_dir() and (child / "am").exists():
                log.debug("VoiceTrigger: auto-detected model at %s", child)
                return child
        return None
