#!/bin/bash
set -e

echo "=== Workspace Launcher — macOS build ==="

# Install PyInstaller if needed
pip install pyinstaller --quiet

# Clean previous build
rm -rf build dist

# Build
pyinstaller workspace_launcher.spec

echo ""
echo "=== Done! ==="
echo "App: dist/Workspace Launcher.app"
echo ""
echo "Next steps:"
echo "  1. Move 'Workspace Launcher.app' to /Applications"
echo "  2. First launch: right-click → Open (to bypass Gatekeeper)"
echo "  3. Grant Accessibility permission for hotkeys:"
echo "     System Settings → Privacy & Security → Accessibility"
echo "  4. Grant Microphone permission when prompted"
