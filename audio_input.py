"""Shared microphone input — opens the mic once and fans out to subscribers.

Both VoiceTrigger and ClapTrigger register a callback here instead of
opening their own sounddevice stream. This avoids the macOS PortAudio
'paramErr -50' that occurs when two streams try to use the same device.
"""
from __future__ import annotations

import threading
from typing import Callable

from logger import get_logger

log = get_logger("audio_input")

try:
    import sounddevice as sd
    _SD_OK = True
except ImportError:
    sd = None  # type: ignore[assignment]
    _SD_OK = False

SAMPLE_RATE = 16_000
BLOCK_SIZE  = 480       # 30 ms — fine-grained enough for clap detection


class SharedAudioInput:
    """Singleton-like shared microphone stream.

    Call register() to add a bytes→None callback that receives every
    audio block. Call start() once all consumers are registered.
    """

    def __init__(self, device=None) -> None:
        self._device = device
        self._callbacks: list[Callable[[bytes], None]] = []
        self._stream = None
        self._lock = threading.Lock()

    def register(self, callback: Callable[[bytes], None]) -> None:
        """Add a subscriber that will receive every audio block.

        Args:
            callback: Function called with raw bytes (int16, mono, 16 kHz).
        """
        with self._lock:
            self._callbacks.append(callback)

    def start(self) -> None:
        """Open the microphone stream (call after all consumers registered)."""
        if not _SD_OK:
            log.error("SharedAudioInput: sounddevice not installed.")
            return
        if not self._callbacks:
            log.info("SharedAudioInput: no subscribers, not opening mic.")
            return

        def _callback(indata, frames, time_info, status):
            if status:
                log.debug("PortAudio status: %s", status)
            chunk = bytes(indata)
            with self._lock:
                for cb in self._callbacks:
                    try:
                        cb(chunk)
                    except Exception as exc:
                        log.warning("Audio subscriber error: %s", exc)

        self._stream = sd.RawInputStream(
            samplerate=SAMPLE_RATE,
            blocksize=BLOCK_SIZE,
            dtype="int16",
            channels=1,
            device=self._device,
            callback=_callback,
        )
        self._stream.start()
        log.info(
            "SharedAudioInput started (%d Hz, block=%d samples, %d subscriber(s))",
            SAMPLE_RATE, BLOCK_SIZE, len(self._callbacks),
        )

    def stop(self) -> None:
        """Close the microphone stream."""
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as exc:
                log.debug("SharedAudioInput stop error: %s", exc)
            self._stream = None
        log.debug("SharedAudioInput stopped.")
