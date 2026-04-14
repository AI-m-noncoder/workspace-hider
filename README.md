# Workspace Launcher

A cross-platform desktop productivity tool that instantly launches preconfigured **work contexts** — sets of browser tabs, desktop apps, folders, and files — triggered by a global hotkey, voice phrase, or clap pattern.

---

## Features

| Capability | Status |
|---|---|
| Global hotkey triggers | ✅ Implemented |
| Voice phrase triggers (offline, Vosk) | ✅ Implemented |
| Clap / tap detection triggers | ✅ Implemented |
| Open URLs / multiple URLs | ✅ |
| Launch desktop apps | ✅ |
| Open folders & files | ✅ |
| Sleep / delay actions | ✅ |
| JSON configuration | ✅ |
| Modern GUI (CustomTkinter) | ✅ |
| Shared audio input (mic used once for all triggers) | ✅ |
| Log file | ✅ |
| macOS `.app` bundle (PyInstaller) | ✅ |

---

## Requirements

- Python 3.12+
- macOS or Windows

```
pynput>=1.7.6
customtkinter>=5.2.0
vosk>=0.3.44
sounddevice>=0.5.5
numpy
```

---

## Installation

### macOS

```bash
git clone <repo-url>
cd workspace_launcher

python3.12 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

# Download the Russian speech model (~45 MB, one time)
python3 download_model.py

# Copy sample config and edit it
cp sample_config.json config.json

python3 main.py
```

#### macOS — Accessibility permission (required for hotkeys)

1. System Settings → Privacy & Security → Accessibility
2. Add your terminal app (Terminal, iTerm2, etc.) and toggle it ON
3. Re-run the app

#### macOS — Microphone permission

macOS will prompt automatically on first launch. Click **OK**.

---

### Windows

```powershell
git clone <repo-url>
cd workspace_launcher

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
python download_model.py
copy sample_config.json config.json

python main.py
```

---

## Usage

```
python main.py [OPTIONS]

  --config PATH       Path to config file (default: config.json)
  --no-gui            Background mode — hotkeys/voice/clap still work
  --log-level LEVEL   DEBUG | INFO | WARNING | ERROR
```

---

## Configuration

Edit `config.json` (use `sample_config.json` as a reference).

### Scenario schema

```jsonc
{
  "name": "Morning Work Setup",
  "enabled": true,
  "trigger": {
    "type": "hotkey",          // "hotkey" | "voice" | "clap"
    "value": "ctrl+alt+m"      // see Trigger types below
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

| type | value examples | Notes |
|---|---|---|
| `hotkey` | `ctrl+alt+m`, `cmd+shift+w` | Global key combination |
| `voice`  | `"открой работу"`, `"launch email"` | Offline Vosk recognition |
| `clap`   | `"single"`, `"double"`, `"triple"` | Mic amplitude detection |

### Action types

| type | value | Notes |
|---|---|---|
| `open_url`    | URL string | Default browser |
| `open_urls`   | `["url1", "url2"]` | Opens all at once |
| `open_app`    | `"Google Chrome"` or `/path/to/App.app` | macOS: `open -a`; Windows: subprocess |
| `open_folder` | `~/Documents/Projects` | Finder / Explorer |
| `open_file`   | `~/Notes/todo.txt` | Default app |
| `sleep`       | `1000` (ms) | Pause between actions |

Per-action options:

```jsonc
{
  "type": "open_app",
  "value": "iTerm",
  "args": ["--profile", "Work"],   // extra args passed to the app
  "fatal": false,                  // true = stop scenario on failure
  "delay_after_ms": 2000           // overrides scenario-level delay
}
```

---

## Voice trigger setup

1. Download a Vosk model (done automatically by `download_model.py`):
   - Russian: `vosk-model-small-ru-0.22`
   - Other languages: [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models)
2. Unpack into `models/<model-name>/`
3. Add a `"type": "voice"` scenario with the phrase as `"value"`
4. Say the phrase — the scenario fires automatically

Matching is case-insensitive substring search, so saying extra words around the phrase is fine.

---

## Clap trigger setup

No model needed — pure amplitude + frequency analysis.

```json
{
  "trigger": { "type": "clap", "value": "double" }
}
```

Tap your laptop body or clap your hands. Tuning constants in `trigger_clap.py`:

| Constant | Default | Effect |
|---|---|---|
| `DEFAULT_THRESHOLD` | `0.15` | Raise if false positives, lower if misses |
| `MIN_CLAP_GAP_SEC`  | `0.30` | Min gap between two counted events |
| `CLAP_WINDOW_SEC`   | `1.50` | Time window to count a pattern |
| `MIN_HF_RATIO`      | `0.0`  | `0.45+` = hand claps only; `0.0` = any tap |

---

## How OS-specific launching works

All platform differences are isolated in `launcher/`:

| Operation | macOS | Windows |
|---|---|---|
| URL | `open <url>` | `webbrowser.open()` |
| App by name | `open -a "App Name"` | `subprocess.Popen` + shell fallback |
| Folder | `open ~/path` | `os.startfile()` |
| File | `open ~/file` | `os.startfile()` |

---

## Architecture

```
main.py                  Entry point, CLI args, GUI bootstrap
app_controller.py        Central coordinator — GUI-facing API
├── config_manager.py    JSON load / save / CRUD
├── trigger_manager.py   Hotkey listener + voice/clap wiring
├── action_runner.py     Sequential action executor
└── launcher/
    ├── base_launcher.py     Abstract interface
    ├── macos_launcher.py    macOS 'open' command backend
    └── windows_launcher.py  Windows os.startfile + subprocess

audio_input.py           Shared mic stream → fans out to voice + clap
trigger_voice.py         Vosk offline speech recognition
trigger_clap.py          RMS amplitude clap/tap detector

models.py                Dataclasses: AppConfig, ScenarioConfig, ActionConfig
validators.py            URL/path validation, hotkey normalisation
logger.py                Logging setup (file + console)
paths.py                 Bundled vs dev path resolution

gui/
├── main_window.py       CustomTkinter two-panel settings window
└── scenario_editor.py   Modal scenario + action editor dialogs

sample_config.json       Reference config (3 example scenarios)
download_model.py        One-time Vosk model downloader
build_macos.sh           PyInstaller .app bundle build script
workspace_launcher.spec  PyInstaller spec
```

---

## Build macOS .app

```bash
./build_macos.sh
# → dist/Workspace Launcher.app
```

Move to `/Applications`, right-click → Open on first launch to bypass Gatekeeper.

---

## Known limitations

- macOS requires Accessibility permission for global hotkeys (see Installation)
- Voice and clap share one mic stream — they cannot use separate devices
- Hotkey conflicts with OS shortcuts will silently fail
- No Linux support (launcher backends not implemented)

---

## Sample scenarios

Three ready-to-use scenarios are included in `sample_config.json`:

| Name | Trigger | What it does |
|---|---|---|
| Morning Work Setup | `ctrl+alt+m` | Opens Chrome + Calendar, Mail, GitHub, Projects folder |
| Client Call Setup  | `ctrl+alt+c` | Opens Zoom + Docs, Calendar, client notes |
| Debug Session      | `ctrl+alt+d` | Opens VS Code + localhost:3000, localhost:8080, GitHub issues |
