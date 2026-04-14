# Workspace Launcher

Launch your full work context in one shot — browser tabs, apps, folders, files — triggered by a hotkey, voice phrase, or a tap on your laptop.

---

## Features

- **Global hotkeys** — `ctrl+alt+m`, `cmd+shift+w`, etc.
- **Voice triggers** — offline speech recognition via [Vosk](https://alphacephei.com/vosk/), no internet required
- **Clap / tap detection** — single, double, or triple tap on your laptop body
- **Actions** — open URLs, apps, folders, files, add delays between steps
- **Modern GUI** — CustomTkinter, scenario cards, visual editor
- **Shared mic stream** — voice and clap use one audio input, no conflicts
- **JSON config** — human-readable, easy to edit by hand
- **macOS `.app` bundle** — via PyInstaller

---

## Requirements

- Python 3.12+
- macOS or Windows

```
pynput>=1.7.6
customtkinter>=5.2.0
vosk>=0.3.44
sounddevice>=0.5.1
numpy
```

---

## Quick start

```bash
git clone https://github.com/your-username/workspace-launcher
cd workspace-launcher/workspace_launcher

python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1

pip install -r requirements.txt

python download_model.py           # downloads ~45 MB Russian Vosk model (one-time)

cp sample_config.json config.json  # edit to your needs
python main.py
```

### macOS — permissions

| Permission | Where to enable |
|---|---|
| Accessibility (hotkeys) | System Settings → Privacy & Security → Accessibility → add Terminal |
| Microphone (voice/clap) | macOS prompts automatically on first launch |

---

## Configuration

Edit `config.json`. Use `sample_config.json` as a reference.

```jsonc
{
  "name": "Morning Work Setup",
  "enabled": true,
  "trigger": {
    "type": "hotkey",       // "hotkey" | "voice" | "clap"
    "value": "ctrl+alt+m"
  },
  "delay_between_actions_ms": 700,
  "actions": [
    { "type": "open_app",    "value": "Google Chrome" },
    { "type": "open_url",    "value": "https://mail.google.com" },
    { "type": "open_folder", "value": "~/Documents/Projects" },
    { "type": "sleep",       "value": 1000 }
  ]
}
```

### Trigger types

| type | value | Notes |
|---|---|---|
| `hotkey` | `ctrl+alt+m`, `cmd+shift+w` | Global key combination |
| `voice`  | `"открой работу"`, `"launch email"` | Offline, no internet |
| `clap`   | `single`, `double`, `triple` | Mic amplitude detection |

### Action types

| type | value | Notes |
|---|---|---|
| `open_url`    | `"https://..."` | Opens in default browser |
| `open_urls`   | `["url1", "url2"]` | Opens all at once |
| `open_app`    | `"Google Chrome"` or `/path/to/App.app` | macOS: `open -a`; Windows: subprocess |
| `open_folder` | `"~/Documents/Projects"` | Finder / Explorer |
| `open_file`   | `"~/Notes/todo.txt"` | Default app |
| `sleep`       | `1000` (ms) | Pause between actions |

Per-action options:

```jsonc
{
  "type": "open_app",
  "value": "iTerm",
  "args": ["--profile", "Work"],
  "fatal": false,
  "delay_after_ms": 2000
}
```

---

## Voice trigger setup

1. Run `python download_model.py` — downloads `vosk-model-small-ru-0.22` (~45 MB)
2. For other languages, download a model from [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) and unpack into `models/<model-name>/`
3. Add a scenario with `"type": "voice"` and your phrase as `"value"`
4. Say the phrase — matching is case-insensitive substring search

---

## Clap / tap trigger setup

No model needed — pure amplitude detection.

```json
{ "trigger": { "type": "clap", "value": "double" } }
```

Tap your laptop body or clap your hands. Tuning constants in `trigger_clap.py`:

| Constant | Default | Effect |
|---|---|---|
| `DEFAULT_THRESHOLD` | `0.15` | Raise to reduce false positives, lower if misses |
| `MIN_CLAP_GAP_SEC`  | `0.30` | Min gap between two counted taps |
| `CLAP_WINDOW_SEC`   | `1.50` | Time window to count a pattern |

---

## Build macOS .app

```bash
./build_macos.sh
# → dist/Workspace Launcher.app
```

Move to `/Applications`. On first launch: right-click → Open to bypass Gatekeeper.

---

## Architecture

```
main.py                  Entry point, CLI args, GUI bootstrap
app_controller.py        Central coordinator
├── config_manager.py    JSON load / save / CRUD
├── trigger_manager.py   Hotkey, voice, and clap wiring
├── action_runner.py     Sequential action executor
└── launcher/
    ├── macos_launcher.py
    └── windows_launcher.py

audio_input.py           Shared mic stream → fans out to voice + clap
trigger_voice.py         Vosk offline speech recognition
trigger_clap.py          RMS amplitude tap/clap detector

gui/
├── main_window.py       CustomTkinter scenario list + detail panel
└── scenario_editor.py   Scenario and action editor dialogs
```

---

## Known limitations

- Linux is not supported (launcher backends not implemented)
- Voice and clap share one mic — they cannot use separate devices
- macOS requires Accessibility permission for global hotkeys
