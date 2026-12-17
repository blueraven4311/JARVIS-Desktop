# JARVIS for Windows — Beginner Setup Guide

JARVIS is a Windows desktop study and productivity assistant with a distributed transparent HUD, real OCR, live web research, local or API-based AI, voice output, document creation, and user-controlled Windows input.

**New to JARVIS? [Watch the 65-second video installation guide](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.0.0/Install-JARVIS.mp4), then follow the detailed steps below.**

## 1. Install JARVIS

1. Run **`JARVIS-Setup.exe`**.
2. Choose the install location and whether to create a Desktop shortcut.
3. Launch JARVIS from the final installer page or the Desktop shortcut.
4. The panels appear separately over your desktop. JARVIS also appears in the notification area near the clock.

The installed app does not require Python. The complete Python source is included in the app's `Source` folder.

## 2. Install OCR and the local AI

Tesseract OCR and Ollama are separate prerequisites. Chrome or Edge is required only for Google Docs automation.

If you have the source folder, open PowerShell there and run:

```powershell
powershell -ExecutionPolicy Bypass -File ".\Install-Prerequisites.ps1"
```

Alternatively, find `Install-Prerequisites.ps1` in the JARVIS installation folder and run it in PowerShell. The script uses `winget` to install missing OCR/AI software and downloads **qwen3:14b**. That model is approximately 9 GB, so the download can take a long time.

To install manually instead:

```powershell
winget install --id UB-Mannheim.TesseractOCR -e
winget install --id Ollama.Ollama -e
ollama pull qwen3:14b
```

Restart Windows if a newly installed command is not found. Start Ollama before using JARVIS. On the development PC, `qwen3:14b` was selected as the strongest installed practical local model. It runs on the CPU here; a short poster took about 32 seconds. A smaller model such as `llama3.2:3b` is faster but less capable.

## 3. Configure the AI

Open **SETTINGS** in the Interactive Modules panel.

### Local and private: Ollama

- AI provider: `ollama`
- AI base URL: `http://localhost:11434`
- AI model: `qwen3:14b`
- API key: leave empty

Click **Test AI connection**, then **Save**. A connection test can take time while the model loads. If Ollama is not running, start it from Windows or run `ollama serve` in a terminal.

### OpenAI or another compatible provider

- AI provider: `openai-compatible`
- AI base URL: the provider's base URL, for example `https://api.openai.com/v1`
- AI model: the exact model ID supplied by that provider
- API key: your API key

The key is stored using Windows Credential Manager, not written into JARVIS settings. JARVIS sends prompts and any included screen/research context to the configured provider. Ollama keeps that processing on your computer.

## 4. Use the HUD

JARVIS starts automatically when you sign in to Windows. It begins in the notification area without covering your screen, and its global shortcuts remain active. Use **Ctrl+End** whenever you want the HUD. You can disable this later in Windows Settings → Apps → Startup.

- **Ctrl+End** (default): show or hide all HUD panels.
- **Ctrl+Shift+End** (default): Emergency Stop. This cancels an AI response and stops automated Windows input.
- **Customization:** open Settings to choose an accent colour, capture new global hotkeys, and enable or disable HUD animations. Changes are saved automatically.
- **Ctrl+End** or the JARVIS tray icon: restore the HUD after it is hidden.
- Drag a panel by its title area; resize it from the marked corner.
- Change panel opacity and overall size in Settings.
- **PASS-THROUGH** makes the panels click-through so you can use the app underneath. Press **Ctrl+End** twice to hide and restore normal panel controls.
- Startup and shutdown animations play when the HUD opens or JARVIS is deactivated.
- The red activity indicator is shown during screen capture or automated input.

Type commands in the bottom command bar. Examples:

- `Scan my screen`
- `What website am I on?`
- `Explain this to me`
- `Research renewable energy`
- `Make a poster about the water cycle`
- `Create a document about Tudor London`
- `Create a Google Doc about my science notes`
- `Open bbc.co.uk`
- `Click Save` (JARVIS performs a fresh OCR scan and refuses ambiguous/missing text)
- `Type Meeting notes in box` (returns to the last app you used and types at its current caret)
- `Press ctrl+s`
- `Scroll down`
- `Pause`, `Resume`, or `Stop everything`

Only one task runs at a time. Wait for it to finish or use Emergency Stop.

## 5. Google Docs

The first Google Docs command opens a **dedicated JARVIS Chrome/Edge profile**. If Google asks you to sign in, sign in yourself in that visible browser window and run the command again. Never type your password into the JARVIS command bar.

Google uses your own signed-in session. Local Word/PDF creation has also been verified. Files are saved under **Documents\JARVIS** by date and opened automatically.

## 6. Voice

Voice output uses installed Windows voices. Enable or disable it in Settings. Enable **Listen for voice commands at startup** only if you want the microphone active; it is off by default. Speech recognition uses Google's online recognition service and requires internet access. Speak commands such as `Hey JARVIS`, `Scan my screen`, or `Stop everything`. Sending another command or pressing Emergency Stop interrupts speech.

## 7. Screen vision, research, and study help

OCR is performed locally with Tesseract. Screen captures are not saved by default; optional troubleshooting captures are controlled in Settings. Internet research performs live searches, reads pages, and displays the real URLs used.

JARVIS explains concepts, helps with reasoning, checks work you provide, researches educational topics, and operates ordinary productivity apps through explicit commands. You review and control schoolwork submissions. The recognition engine analyses each page instead of using a fixed list of supported sites, and it remembers useful OCR layout hints for future sessions.

## 8. Data and privacy

JARVIS stores settings, recent conversation history, preferences, and remembered OCR layout hints under `%APPDATA%\JARVIS`. Output documents are under `Documents\JARVIS`. The dedicated browser profile is under `%APPDATA%\JARVIS\browser-profile`.

Uninstalling the app does not delete these personal files. Delete that JARVIS data folder yourself if you want to remove conversation history and the dedicated browser profile. Do not share API keys or passwords in chat.

## 9. Real test procedure

Open **DIAGNOSTICS** and choose **Run live checks**. It tests the installed OCR engine, captures the current screen, attempts website/question recognition, performs a real web search and page read, contacts the configured AI, and creates then removes a test Word/PDF document.

For individual proof:

1. **Screen/OCR:** open a readable document, click **SCAN**, and compare the detected text/question with the screen. The Working Process panel reports the active window and OCR confidence.
2. **Research:** enter `Research OpenStax education`. Confirm that the displayed links open the pages actually read and that any page errors are visible.
3. **Mouse:** in Diagnostics, click **Run safe mouse test**. The pointer moves 60 pixels and returns; the dialog reports the measured result. Do not move the mouse during the test.
4. **Keyboard:** click **Run keyboard test in this field**. Confirm that `JARVIS keyboard test` appears in that field and nowhere else.
5. **AI:** use Settings → **Test AI connection**. The expected answer is `JARVIS online`.
6. **Document:** enter `Make a poster about the water cycle`. Confirm that the PDF opens and that real `.docx` and `.pdf` files exist in `Documents\JARVIS\<date>`.
7. **Emergency Stop:** start an AI request, then press **Ctrl+Shift+End**. The response should end with a cancellation message and automated input must remain stopped.
8. **Shortcuts/click-through:** press **Ctrl+End** to hide and restore the HUD. Click **PASS-THROUGH**, verify clicks reach the app beneath a panel, then press **Ctrl+End** twice to restore controls.
9. **Navigation:** use your own school account and remain in control. Scan a question and check the OCR report. JARVIS deliberately does not automatically submit or advance assessed work; this is not reported as a passing automatic-navigation test.

## 10. Troubleshooting

- **AI unavailable:** start Ollama; run `ollama list`; check the exact model name; test `http://localhost:11434` in a browser. For an API, check its URL, model ID, quota, and key.
- **AI is slow:** the 14B model can take tens of seconds on CPU. Wait or stop the task. You can choose a smaller installed model in Settings.
- **OCR unavailable:** install Tesseract, restart JARVIS, and select `tesseract.exe` in Settings if automatic detection fails.
- **Text is wrong:** maximize the app, use 100–125% display scaling, increase browser zoom, hide overlapping panels, and scan again.
- **Clicks do not reach another app:** enable PASS-THROUGH or hide the HUD with Ctrl+End.
- **Hotkeys do not work:** restart JARVIS. Another program may already own the same global shortcut.
- **Google Docs asks for sign-in:** sign in yourself in the visible dedicated browser and retry. Do not use your normal browser profile credentials in the command bar.
- **App will not start:** run the source diagnostics with `python main.py`, or reinstall using the latest installer. Check Windows Security notifications before disabling any security feature.
