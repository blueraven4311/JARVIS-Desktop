# JARVIS for Windows

A native Windows AI study and productivity assistant with a distributed transparent HUD, local screen OCR, live internet research, voice commands, document creation, and user-controlled mouse/keyboard automation.

## Features

- Separate transparent, movable, resizable HUD panels
- Custom accent colours, opacity, size, animations, and global shortcuts
- Local OCR through Tesseract
- Local AI through Ollama or an OpenAI-compatible provider
- Live web research with real source links
- Word/PDF document and poster generation
- Browser-assisted Google Docs creation with your own sign-in
- Voice output and optional microphone commands
- Emergency Stop and visible screen/input activity indicators
- Hidden system-tray launch when signing in to Windows

## Install

Download `JARVIS-Setup.exe` from the latest release and follow [SETUP.md](SETUP.md). The installer includes the source and a prerequisite-installation script.

Default shortcuts:

- **Ctrl+End** — show or hide the HUD
- **Ctrl+Shift+End** — Emergency Stop

Both shortcuts can be changed in Settings.

## Run from source

Requires 64-bit Windows and Python 3.12:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Install Tesseract OCR and Ollama using `Install-Prerequisites.ps1`, then configure the provider in Settings.

## Build the Windows app

```powershell
.venv\Scripts\python -m PyInstaller --noconfirm JARVIS.spec
```

Compile `installer.iss` with Inno Setup 6 to create `release\JARVIS-Setup.exe`. Build outputs and the virtual environment are excluded from source control.
