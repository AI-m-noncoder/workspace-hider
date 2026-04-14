"""Quick test for clap detection.

Run:  python3 test_clap.py
Хлопни 2 раза — должно сработать.
"""
import time
from models import ScenarioConfig, TriggerConfig, TriggerType, ActionConfig, ActionType
from trigger_clap import ClapTrigger

def on_trigger(scenario):
    print(f"\n  ✓ СРАБОТАЛ: {scenario.name}  (паттерн: {scenario.trigger.value})")

ct = ClapTrigger(on_trigger, threshold=0.15)

scenarios = [
    ScenarioConfig(
        name="Двойной хлопок",
        enabled=True,
        trigger=TriggerConfig(type=TriggerType.CLAP, value="double"),
        actions=[ActionConfig(type=ActionType.OPEN_URL, value="https://google.com")]
    ),
    ScenarioConfig(
        name="Тройной хлопок",
        enabled=True,
        trigger=TriggerConfig(type=TriggerType.CLAP, value="triple"),
        actions=[ActionConfig(type=ActionType.OPEN_URL, value="https://github.com")]
    ),
]

ct.register_scenarios(scenarios)
ct.start()

print("Слушаю хлопки... (Ctrl+C для выхода)")
print("  2 хлопка = Двойной хлопок  (пауза ~0.5 сек между ударами)")
print("  3 хлопка = Тройной хлопок\n")

# Патчим _on_clap_detected чтобы видеть счётчик
import time as _time
_orig = ct._on_clap_detected
def _verbose():
    before = len(ct._clap_times)
    _orig()
    after = len(ct._clap_times)
    if after > before:
        print(f"  [{_time.strftime('%H:%M:%S')}] хлопок засчитан → всего в буфере: {after}")
ct._on_clap_detected = _verbose

try:
    while True:
        time.sleep(0.1)
except KeyboardInterrupt:
    ct.stop()
    print("Стоп.")
