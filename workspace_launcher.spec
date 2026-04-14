# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Workspace Launcher macOS .app bundle."""

from PyInstaller.utils.hooks import collect_all, collect_data_files
import os

block_cipher = None

# ---------------------------------------------------------------------------
# Collect native dependencies
# ---------------------------------------------------------------------------

datas     = []
binaries  = []
hiddenimports = []

for pkg in ("vosk", "sounddevice", "pynput"):
    d, b, h = collect_all(pkg)
    datas          += d
    binaries       += b
    hiddenimports  += h

# Bundle the Vosk model(s)
model_root = "models"
if os.path.isdir(model_root):
    datas.append((model_root, "models"))

# Sample config (for first-run reference)
datas.append(("sample_config.json", "."))

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + [
        "tkinter",
        "tkinter.ttk",
        "tkinter.filedialog",
        "tkinter.messagebox",
        "_tkinter",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ---------------------------------------------------------------------------
# macOS .app bundle
# ---------------------------------------------------------------------------

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Workspace Launcher",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,        # no terminal window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Workspace Launcher",
)

app = BUNDLE(
    coll,
    name="Workspace Launcher.app",
    icon=None,            # add .icns file path here if you have one
    bundle_identifier="com.workspacelauncher.app",
    info_plist={
        "CFBundleName":               "Workspace Launcher",
        "CFBundleDisplayName":        "Workspace Launcher",
        "CFBundleVersion":            "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "LSUIElement":                False,
        "NSMicrophoneUsageDescription":
            "Workspace Launcher uses the microphone for voice and clap triggers.",
        "NSAppleEventsUsageDescription":
            "Workspace Launcher needs Apple Events to open applications.",
        "NSAccessibilityUsageDescription":
            "Workspace Launcher needs Accessibility access for global hotkeys.",
    },
)
