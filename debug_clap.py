"""Debug clap detection — shows live RMS and whether each block passes the threshold.

Run:  python3 debug_clap.py
Tap on your laptop and watch the values.
"""
import time
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16_000
BLOCK_SIZE  = 480     # 30 ms per block — same as trigger_clap.py
THRESHOLD   = 0.15    # current default

print(f"Threshold: {THRESHOLD}  |  Block: {BLOCK_SIZE} samples ({BLOCK_SIZE/SAMPLE_RATE*1000:.0f} ms)")
print("Стучи по ноуту — смотри на RMS. Ctrl+C для выхода.\n")
print(f"{'TIME':>8}  {'RMS':>8}  {'PASS?':>6}  BAR")
print("-" * 55)

def callback(indata, frames, time_info, status):
    block = np.frombuffer(indata, dtype=np.int16).astype(np.float32)
    rms = float(np.sqrt(np.mean(block ** 2))) / 32768.0
    passed = rms >= THRESHOLD
    bar = "#" * int(rms * 200)
    mark = "  ← CLAP!" if passed else ""
    print(f"{time.monotonic():>8.2f}  {rms:>8.4f}  {'YES' if passed else 'no':>6}  {bar}{mark}")

with sd.RawInputStream(
    samplerate=SAMPLE_RATE,
    blocksize=BLOCK_SIZE,
    dtype="int16",
    channels=1,
    callback=callback,
):
    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nСтоп.")
