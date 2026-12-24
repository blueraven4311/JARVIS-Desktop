![JARVIS — AI desktop assistant for Windows](docs/images/github-social-preview.png)

<div align="center">

  **A standalone AI Control Centre, voice-enabled tutor, and transparent desktop HUD for Windows.**

  Chat naturally, choose from eleven AI personas, learn in a dedicated Tutor workspace, see your screen with local OCR, research real web sources, create documents, and control Windows.

  [![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?style=for-the-badge)](https://github.com/blueraven4311/JARVIS-Desktop)
  [![Latest release](https://img.shields.io/github/v/release/blueraven4311/JARVIS-Desktop?display_name=tag&style=for-the-badge&color=18DEF2)](https://github.com/blueraven4311/JARVIS-Desktop/releases/latest)
  [![Python](https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge)](https://www.python.org/)
  [![AI](https://img.shields.io/badge/AI-Ollama%20%2F%20OpenAI--compatible-7952B3?style=for-the-badge)](SETUP.md#3-configure-the-ai)

  ### [Download JARVIS for Windows](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe)

  **154 MB installer · No Python required · Complete source included**

  [Quick start](#quick-start) · [Features](#what-jarvis-can-do) · [Installation video](#watch-the-installation-video) · [AI configuration](#configure-your-ai) · [Setup guide](SETUP.md) · [Developer guide](#developer-guide)
</div>

---

![JARVIS standalone Control Centre with sidebar, persona selector, neural visualizer, and conversation workspace](docs/images/jarvis-control-center.png)

## Standalone Control Centre and Tutor

The desktop icon now opens a complete framed application—not just an overlay. Its sidebar provides real session and conversation-search controls, recent prompts, and quick access to the HUD and settings.

- **Assistant:** persistent text conversation, optional microphone conversation, live activity feedback, voice controls, and eleven selectable personas.
- **Live Computer Use:** watch real OCR-guided desktop actions, steer a running task, choose an action speed, and interrupt automation immediately.
- **Tutor:** Explain, Socratic, Worked Example, Practice, Hint, and Check My Work approaches, with subject and learner-level context.
- **Screen vision:** real OCR results, active window, detected question/options, confidence, and verified research links.
- **Tools:** working document, poster, Google Docs, research, diagnostics, HUD, pause, and Emergency Stop controls.
- **Fast live answers:** response text streams into the Control Centre as it is generated, concise ordinary chat uses the 3B model, and stale research no longer forces the slower model.
- **Creative loading indicator:** animated neural-link activity with real elapsed time; it never displays a fabricated percentage.

![JARVIS neural-link loading animation during a real AI request](docs/images/jarvis-loading.png)

Personas include **J.A.R.V.I.S., F.R.I.D.A.Y., E.D.I.T.H., Karen, E.V., Veronica, D.U.M.-E, U, Tactical A.I., Jocasta, and N.A.T.A.L.I.E.** Each has its own conversational style and neural voice configuration. These are original interface personas, not actor voice clones.

![JARVIS Tutor with teaching approaches, subject selection, and learner-level context](docs/images/jarvis-tutor.png)

---

![JARVIS distributed transparent HUD with system status, neural visualizer, study information, modules, and command interface](docs/images/jarvis-hud.png)

<p align="center"><sub>The actual JARVIS interface rendered with sample study content. Every HUD panel is independently movable and resizable.</sub></p>

## Watch the installation video

[![Watch the one-minute JARVIS installation guide](docs/images/install-video-thumbnail.png)](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.0.0/Install-JARVIS.mp4)

**[Watch or download the 65-second installation guide](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.0.0/Install-JARVIS.mp4)** — covers downloading, running the installer, installing OCR and Ollama, connecting the AI, first launch, diagnostics, and hotkeys.

## What is JARVIS?

JARVIS is a **native Windows desktop application**, not a website or a static dashboard. It includes a full Control Centre and separate transparent HUD panels over your existing apps, all connected to one real local backend.

Ask it to explain a concept, scan readable text, research a topic, produce a Word document or PDF poster, open a website, create a Google Doc through a visible browser, or perform an explicit mouse/keyboard action. The interface stays out of the way when hidden and can be recalled from anywhere with a global shortcut.

## What JARVIS can do

### Interactive transparent HUD

- Distributed glass-style panels instead of one large obstructing window.
- Animated neural visualizer, waveform, scanning lines, and startup/shutdown transitions.
- Independent panel positioning and resizing.
- Adjustable accent colour, HUD scale, and opacity.
- Background click-through mode for working with apps underneath.
- Hidden notification-area mode with global shortcuts still active.
- Automatic hidden launch when you sign in to Windows.

### Screen vision and OCR

- Capture the current Windows desktop on demand.
- Extract positioned text locally using **Tesseract OCR**.
- Identify the active window and readable question/answer structures.
- Recognize visible buttons and text targets for explicit click commands.
- Optional continuous scanning with a configurable interval.
- Visible activity indicator whenever screen capture is active.

### Configurable AI reasoning

- Run locally and privately with **Ollama**.
- Use an **OpenAI-compatible API** when preferred.
- Choose the exact model and base URL in Settings.
- Smart routing uses a configurable fast model for ordinary chat and the stronger model for tutoring, screen analysis, research, and documents.
- Maintain conversation context and remember the current session.
- Ask follow-up questions without repeating the whole request.
- Cancel an in-progress response immediately.

### Real internet research

- Perform live web searches rather than displaying simulated results.
- Open and read public webpages.
- Compare information from multiple sources.
- Show the actual URLs accessed in the Working Process panel.
- Report page and network errors instead of inventing research.

### Documents, posters, and Google Docs

- Generate genuine editable **Word `.docx`** documents.
- Generate real **PDF** posters and documents.
- Save output under `Documents\JARVIS` and open it automatically.
- Launch a dedicated visible Chrome/Edge profile for Google Docs.
- Use your own Google sign-in; JARVIS never needs your Google password.

### Voice and Windows control

- Natural British and international neural voices through Edge TTS, with automatic offline Windows-voice fallback.
- Distinct voice and personality settings for every selectable AI persona.
- Optional microphone commands and natural follow-up conversation, disabled by default.
- Interrupt speech by sending another command or stopping the assistant.
- Move and click the mouse, scroll, type text, and press shortcuts.
- Return to the last app for an explicit typing command.
- Scan immediately before a text-targeted click to check its location.
- Emergency Stop cancels automated input and the active AI response.

### Live Computer Use

- Run a continuous **scan → plan → one verified action → rescan** loop for ordinary desktop tasks.
- Click exact visible text, type, scroll, press keys and shortcuts, open URLs, and activate windows.
- Watch each genuine action in the Control Centre log; no action or progress is simulated.
- Steer the current task with a new text or voice instruction instead of starting over.
- Choose **Deliberate**, **Balanced**, or **Fast** action timing and model routing.
- Optionally stop as soon as you move the mouse. Emergency Stop remains available globally.
- Sensitive actions require approval by default; this can be changed in Settings. Password/secret entry and assessed-homework selection or submission are blocked.
- OCR and local models can misread a screen or choose incorrectly. Use Deliberate mode for difficult tasks and watch the live actions. Sessions stop after 8–12 steps rather than running indefinitely.

## One command bar, real tools

| You type or say | What JARVIS does |
| --- | --- |
| `Scan my screen` | Captures the desktop and performs local OCR. |
| `What website am I on?` | Reports the detected active window or browser address. |
| `Explain photosynthesis with an example` | Uses the configured AI and keeps the conversation context. |
| `Research renewable energy` | Searches the live web, reads pages, and displays real source links. |
| `Make a poster about the water cycle` | Creates and opens actual Word/PDF output. |
| `Create a document about Tudor London` | Produces an editable document in your JARVIS output folder. |
| `Create a Google Doc about my science notes` | Opens the dedicated browser workflow for your signed-in Google account. |
| `Open bbc.co.uk` | Opens the requested website. |
| `Click Save` | Performs a fresh OCR scan and clicks only a matching, unambiguous text target. |
| `Computer use — open the File menu` | Starts a live OCR-guided desktop session and performs verified actions. |
| A new instruction during Computer Use | Queues steering for the next planning step. |
| `Type Meeting notes in box` | Returns to the previous app and types at its current caret. |
| `Press ctrl+s` | Sends the requested Windows keyboard shortcut. |
| `Pause` / `Stop everything` | Pauses activity or immediately cancels the current operation. |

## Make it yours

![JARVIS settings for AI provider, model, OCR, scan interval, opacity, size, accent colour, and global hotkeys](docs/images/jarvis-settings.png)

Open **SETTINGS** in the Interactive Modules panel to configure:

- AI provider, base URL, main model, fast chat model, smart routing, and API key.
- Tesseract OCR location and continuous-scan interval.
- HUD opacity and overall size.
- Any accent colour, with changes applied live to all panels.
- Show/hide and Emergency Stop global shortcuts.
- AI persona, neural/offline voice engine, live voice preview, voice output, optional conversation mode, animations, and overlay effects.
- Optional troubleshooting captures, Computer Use speed, mouse override, and sensitive-action approval.

### Global shortcuts

| Shortcut | Action |
| --- | --- |
| **Ctrl+End** | Show or hide every HUD panel from any application. |
| **Ctrl+Shift+End** | Emergency Stop from any application. |

Both shortcuts are rebindable. JARVIS starts hidden in the notification area when Windows signs in, so the shortcuts remain available without covering your desktop. Opening the desktop icon again activates the existing instance. If another app owns a shortcut, JARVIS still starts and explains how to rebind it instead of crashing.

## Quick start

### 1. Download and install

**Easiest method — no Chrome download warning or renaming:** open **Windows PowerShell**, paste this entire line, and press Enter. It downloads the official release, verifies its SHA-256 hash, and opens the installer only if the file matches exactly.

```powershell
$u='https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe'; $h="$u.sha256"; $f="$env:TEMP\JARVIS-Setup-v1.2.0.exe"; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest $u -OutFile $f; $expected=(Invoke-RestMethod $h).Trim().Split()[0].ToUpper(); if ((Get-FileHash $f -Algorithm SHA256).Hash -ne $expected) { Remove-Item $f -Force; throw 'Download verification failed. The installer was not opened.' }; Start-Process $f
```

Alternatively, download **[JARVIS-Setup.exe](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe)** from release **v1.2.0**, run it, and follow the installer pages. Chrome may display an **isn’t commonly downloaded** reputation warning for this new, unsigned application; choose **See more → Keep** in Chrome’s download bubble if you use the browser method. Never rename a partial `.crdownload` file unless its completed hash has been verified.

The installed application does not require Python. Windows SmartScreen can still appear because the installer is not commercially code-signed; only continue with the official hash-verified file.

### 2. Install OCR and local AI

The installer includes `Install-Prerequisites.ps1`. Open PowerShell in the installation folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File ".\Install-Prerequisites.ps1"
```

The script installs missing prerequisites with `winget` and downloads **Qwen3 14B** for Ollama. That model is approximately **9 GB**, so the initial download can take a while. A smaller model such as `llama3.2:3b` is faster but less capable.

### 3. Configure your AI

For local AI, open **SETTINGS** and use:

| Setting | Value |
| --- | --- |
| AI provider | `ollama` |
| AI base URL | `http://localhost:11434` |
| AI model | `qwen3:14b` |
| API key | Leave empty |

Click **Test AI connection**, then **Save**. Start Ollama first if it is not already running.

For an API provider, choose `openai-compatible` and enter its `/v1` base URL, exact model ID, and API key. Keys are stored using **Windows Credential Manager**, not written into the JARVIS settings file.

See the [beginner setup guide](SETUP.md) for detailed instructions and troubleshooting.

## How it works

```mermaid
flowchart LR
    A[Text or voice command] --> B[JARVIS local assistant service]
    B --> C[Ollama or OpenAI-compatible AI]
    B --> D[Local Tesseract OCR]
    B --> E[Live web research]
    B --> F[Word and PDF generation]
    B --> G[Visible browser workflow]
    B --> H[User-controlled Windows input]
    D --> C
    E --> C
    C --> I[HUD reasoning and sources]
    F --> J[Documents\JARVIS]
```

The interface and backend run locally. Ollama keeps AI processing on your computer. An external AI provider receives the prompts and any screen/research context included in the request.

## Privacy and control

- Microphone listening is **off by default**.
- Screen captures are **not saved by default**.
- Capture and automated-input activity have visible indicators.
- No passwords or API keys belong in the command bar.
- API credentials use Windows Credential Manager.
- Google sign-in happens directly in the visible browser.
- Settings, recent history, and layout hints are stored under `%APPDATA%\JARVIS`.
- You control schoolwork submissions; JARVIS focuses on explanations, checking, research, and ordinary productivity actions.

## Built-in diagnostics

Open **DIAGNOSTICS → Run live checks** to test the actual installation:

- Tesseract OCR and current-screen capture.
- Website, question, and answer-field recognition on the visible page.
- Live search and webpage reading.
- Configured AI connectivity.
- Creation and validation of a real Word/PDF document.

Separate safe tests move the pointer 60 pixels and return it, or type test text into a dedicated diagnostics field. The complete step-by-step acceptance procedure is in [SETUP.md](SETUP.md#10-real-test-procedure).

## Developer guide

### Run from source

Requires 64-bit Windows and Python 3.12:

```powershell
git clone https://github.com/blueraven4311/JARVIS-Desktop.git
cd JARVIS-Desktop
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Run only the local FastAPI backend:

```powershell
.venv\Scripts\python main.py --api --port 8765
```

Start in hidden notification-area mode:

```powershell
.venv\Scripts\python main.py --startup
```

### Build the Windows app

Create the PyInstaller build:

```powershell
.venv\Scripts\python -m PyInstaller --noconfirm JARVIS.spec
```

Compile `installer.iss` with **Inno Setup 6** to produce `release\JARVIS-Setup.exe`. Build outputs, release binaries, logs, caches, and the virtual environment are excluded from source control.

### Project structure

```text
JARVIS-Desktop/
├── main.py                       # Desktop entry point and notification-area app
├── requirements.txt             # Python dependencies
├── JARVIS.spec                  # PyInstaller build definition
├── installer.iss                # Inno Setup installer definition
├── Install-Prerequisites.ps1     # OCR and local-AI setup
├── SETUP.md                     # Beginner setup and real test procedure
├── docs/images/                 # README interface images
└── jarvis/
    ├── control_center.py        # Standalone app, sidebar, Tutor, and tools
    ├── personas.py              # AI personalities and neural voice profiles
    ├── ui.py                    # Distributed HUD and command workflow
    ├── hud_widgets.py           # Transparent panels and desktop overlay
    ├── visualizer.py            # Animated neural visualizer
    ├── service.py               # Assistant command orchestration
    ├── computer_use.py          # Live OCR-guided desktop action sessions
    ├── brain.py                 # Configurable AI provider integration
    ├── screen.py                # Capture, OCR, and page recognition
    ├── research.py              # Live search and webpage retrieval
    ├── automation.py            # Windows mouse and keyboard control
    ├── browser.py               # Visible browser automation
    ├── documents.py             # Word and PDF creation
    ├── voice.py                 # Speech output and voice commands
    ├── hotkeys.py               # Native global Windows shortcuts
    ├── memory.py                # Persistent conversation/session state
    ├── settings_dialog.py       # AI and HUD customization
    └── diagnostics_dialog.py    # Live compatibility and input tests
```

## Documentation and support

- **[Complete beginner setup guide](SETUP.md)**
- **[AI provider configuration](SETUP.md#3-configure-the-ai)**
- **[Voice commands](SETUP.md#7-voice)**
- **[Privacy and stored data](SETUP.md#9-data-and-privacy)**
- **[Real feature-test procedure](SETUP.md#10-real-test-procedure)**
- **[Troubleshooting](SETUP.md#11-troubleshooting)**

If something does not work on a particular website or device, include the diagnostics result and the exact behavior you saw when opening an issue. Do not attach passwords, API keys, private documents, or personal screen captures.

---

<div align="center">
  <strong>JARVIS 1.2.0 for Windows</strong><br>
  <a href="https://github.com/blueraven4311/JARVIS-Desktop/releases/tag/v1.2.0">View the release</a> ·
  <a href="https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe">Download the installer</a>
</div>
