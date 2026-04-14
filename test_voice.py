"""Quick test: microphone + Vosk model.

Run:  python3 test_voice.py
Say something in Russian. Press Ctrl+C to stop.
"""
import json
import queue
import sys

import sounddevice as sd
from vosk import Model, KaldiRecognizer

SAMPLE_RATE = 16_000
BLOCK_SIZE  = 8_000
MODEL_PATH  = "models/vosk-model-small-ru-0.22"
PHRASE      = "открой работу"   # <- фраза которую нужно сказать

print(f"Loading model from {MODEL_PATH}...")
model = Model(MODEL_PATH)
rec   = KaldiRecognizer(model, SAMPLE_RATE)
print("Model loaded.\n")
print(f"Говори в микрофон. Тестовая фраза: \"{PHRASE}\"")
print("Ctrl+C для выхода.\n")

q: queue.Queue[bytes] = queue.Queue()

def callback(indata, frames, time_info, status):
    if status:
        print("  [sounddevice]", status)
    q.put(bytes(indata))

try:
    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=BLOCK_SIZE,
        dtype="int16",
        channels=1,
        callback=callback,
    ):
        while True:
            chunk = q.get()
            if rec.AcceptWaveform(chunk):
                result = json.loads(rec.Result())
                text = result.get("text", "").strip()
                if text:
                    print(f"  Распознано: {text!r}")
                    if PHRASE in text.lower():
                        print(f"  ✓ ФРАЗА НАЙДЕНА — сценарий сработал бы!")
            else:
                partial = json.loads(rec.PartialResult()).get("partial", "")
                if partial:
                    print(f"  ... {partial}", end="\r")

except KeyboardInterrupt:
    print("\nСтоп.")
except Exception as e:
    print(f"\nОшибка: {e}")
    sys.exit(1)
