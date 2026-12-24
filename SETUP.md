# JARVIS for Windows — Beginner Setup Guide

JARVIS is a Windows desktop study and productivity assistant with a standalone Control Centre, dedicated Tutor, eleven voice/personality modes, distributed transparent HUD, real OCR, live web research, local or API-based AI, document creation, and user-controlled Windows input.

**New to JARVIS? [Watch the 65-second video installation guide](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.0.0/Install-JARVIS.mp4), then follow the detailed steps below.**

## 1. Install JARVIS

**Recommended — one command, no browser download warning or renaming:** open **Windows PowerShell**, paste this entire line, and press Enter.

```powershell
$u='https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe'; $h="$u.sha256"; $f="$env:TEMP\JARVIS-Setup-v1.2.0.exe"; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest $u -OutFile $f; $expected=(Invoke-RestMethod $h).Trim().Split()[0].ToUpper(); if ((Get-FileHash $f -Algorithm SHA256).Hash -ne $expected) { Remove-Item $f -Force; throw 'Download verification failed. The installer was not opened.' }; Start-Process $f
```

This downloads the official release, verifies its SHA-256 hash, and opens the installer only if the file matches exactly. Windows SmartScreen can still appear because the installer is not commercially code-signed; only continue with the official hash-verified file.

**Browser alternative:** download **[JARVIS-Setup.exe](https://github.com/blueraven4311/JARVIS-Desktop/releases/download/v1.2.0/JARVIS-Setup.exe)**. Chrome may display an **isn’t commonly downloaded** reputation warning for this new, unsigned application; choose **See more → Keep** in Chrome’s download bubble. Never rename a partial `.crdownload` file unless its completed hash has been verified.

1. Run **`JARVIS-Setup.exe`** if it is not already open.
2. Choose the install location and whether to create a Desktop shortcut.
3. Launch JARVIS from the final installer page or the Desktop shortcut.
4. The standalone **Control Centre** opens. Use **Ctrl+End** whenever you want the separate transparent HUD. JARVIS also appears in the notification area near the clock; closing the Control Centre leaves it running there.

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
- Fast chat model: `llama3.2:3b` (run `ollama pull llama3.2:3b` if it is not installed)
- Smart routing: enabled for faster ordinary conversation
- API key: leave empty

Click **Test AI connection**, then **Save**. A connection test can take time while the model loads. If Ollama is not running, start it from Windows or run `ollama serve` in a terminal.

Ordinary Assistant replies stream into a live panel as they are generated. The fast chat model stays loaded for 30 minutes after its last request to reduce cold-start delays; this keeps approximately 2.3 GB of model memory in use on the development PC. Run `ollama stop llama3.2:3b` if you want to free that memory immediately. Tutor, research, and screen analysis continue to use the stronger configured model.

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

## 6. Control Centre and Tutor

The desktop icon opens the standalone Control Centre. The sidebar's **New session** archives the current conversation locally and starts a fresh context. **Search conversation** finds text in the Assistant or Tutor transcript. Recent prompts can be reused with one click.

### Live Computer Use

Open the destination app first, then return to **Control Centre → Computer use**. Describe an ordinary desktop task, such as **Open the File menu**, and click **Start live session**. JARVIS switches back to the destination app and repeatedly scans the active window, asks the configured AI for one next action, verifies it, performs it, and rescans. The live log reports the real OCR, planning, actions, errors, and completion—never simulated progress.

- Type a new instruction in the Computer use box or the Assistant command bar to steer the active session. Voice commands can also steer it when the microphone is enabled.
- **Deliberate** uses the stronger model with longer pauses and up to 8 steps. **Balanced** uses the fast model with short pauses and up to 10 steps. **Fast** uses the shortest pauses and up to 12 steps.
- **Stop when I move the mouse** is enabled by default. Moving the pointer yourself cancels the session before its next automated input.
- Sensitive clicks and Enter request approval by default. You can approve or deny in the Computer use page. This approval is configurable under Settings; it is not a child/supervision mode.
- **Pause** stops the current session. **Emergency Stop** or **Ctrl+Shift+End** cancels planning and automated input immediately.
- You can also say **Hey JARVIS, computer use — open the File menu**.

Live Computer Use supports visible-text clicks, typing, scrolling, keys, shortcuts, URLs, and window activation. Every text target must be present and unambiguous in a fresh OCR scan before it can be clicked. Passwords/secrets and assessed-homework answer selection or submission are blocked. OCR and AI planning can make mistakes, especially on dense or unusual interfaces, so watch the actions and use Deliberate mode for difficult tasks. The step limit prevents an unattended session from continuing indefinitely.

Open **Tutor** for guided learning rather than ordinary chat. Choose a subject, optionally enter a level such as Year 9 or GCSE, then select an approach:

- **Explain:** a clear concept explanation.
- **Socratic:** one guiding question at a time.
- **Worked example:** steps and a worked example.
- **Practice:** one practice question at a time; answer in the same box to continue.
- **Hint:** the smallest useful next clue.
- **Check my work:** paste your reasoning and answer for precise feedback.

**Scan screen** captures real OCR context. **Use scanned question** places the detected question in the Tutor input for review before sending. The animated neural-link bar appears during genuine AI work and shows elapsed time, not a simulated percentage.

## 7. Voice

The default neural voices use Microsoft's online Edge TTS service and require internet access. Choose **Offline Windows voices** in Settings if you prefer fully offline speech. If neural synthesis fails, JARVIS automatically falls back to an installed Windows voice and reports the change. The offline selection is Microsoft David or Zira, depending on the persona.

Choose any of the eleven modes: **J.A.R.V.I.S., F.R.I.D.A.Y., E.D.I.T.H., Karen, E.V., Veronica, D.U.M.-E, U, Tactical A.I., Jocasta, or N.A.T.A.L.I.E.** Each mode changes both the conversational style and voice configuration. They are fictional interface personas, not actor voice clones. **Preview voice** synthesizes and plays a real sample.

Enable or disable voice output in the Control Centre or Settings. Enable **Listen for voice commands at startup** only if you want the microphone active; it is off by default. **Conversation mode** enables natural follow-ups without repeating a wake phrase. Speech recognition uses Google's online recognition service and requires internet access. Sending another command or pressing Emergency Stop interrupts speech.

## 8. Screen vision, research, and study help

OCR is performed locally with Tesseract. Screen captures are not saved by default; optional troubleshooting captures are controlled in Settings. Internet research performs live searches, reads pages, and displays the real URLs used.

JARVIS explains concepts, helps with reasoning, checks work you provide, researches educational topics, and operates ordinary productivity apps through explicit commands. You review and control schoolwork submissions. The recognition engine analyses each page instead of using a fixed list of supported sites, and it remembers useful OCR layout hints for future sessions.

## 9. Data and privacy

JARVIS stores settings, recent conversation history, preferences, and remembered OCR layout hints under `%APPDATA%\JARVIS`. Output documents are under `Documents\JARVIS`. The dedicated browser profile is under `%APPDATA%\JARVIS\browser-profile`.

Uninstalling the app does not delete these personal files. Delete that JARVIS data folder yourself if you want to remove conversation history and the dedicated browser profile. Do not share API keys or passwords in chat.

## 10. Real test procedure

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
9. **Voice and personas:** select each required mode and click **Preview voice**. Confirm that a real sample plays and that the mode description changes. Disconnect from the internet or choose **Offline Windows voices** and confirm that speech still works through the fallback.
10. **Control Centre and Tutor:** ask an ordinary follow-up in Assistant and confirm that no scan occurs unless you refer to the screen. In Tutor, select **Practice**, request a mathematics question, answer it, and confirm that the next response evaluates your attempt. Start a new session and verify that conversation search and recent-prompt controls still work.
11. **Live Computer Use:** open Notepad, return to JARVIS, and start `Open the File menu` in the Computer use page. Confirm that Notepad's real File menu opens and that the log reports a verified visible-text click followed by a fresh scan. Try a longer task, type a steering instruction, then move the mouse and confirm that the session stops before another action.
12. **Repeat launch and shortcut conflicts:** with JARVIS running, open its desktop icon again. The existing Control Centre should appear without another process or an exception. If another app owns a global shortcut, JARVIS should still open and direct you to Settings to rebind it.
13. **Navigation:** use your own school account and remain in control. Scan a question and check the OCR report. JARVIS deliberately does not automatically submit or advance assessed work; this is not reported as a passing automatic-navigation test.

## 11. Troubleshooting

- **AI unavailable:** start Ollama; run `ollama list`; check the exact model name; test `http://localhost:11434` in a browser. For an API, check its URL, model ID, quota, and key.
- **AI is slow:** the 14B model can take tens of seconds on CPU. Wait or stop the task. You can choose a smaller installed model in Settings.
- **OCR unavailable:** install Tesseract, restart JARVIS, and select `tesseract.exe` in Settings if automatic detection fails.
- **Text is wrong:** maximize the app, use 100–125% display scaling, increase browser zoom, hide overlapping panels, and scan again.
- **Clicks do not reach another app:** enable PASS-THROUGH or hide the HUD with Ctrl+End.
- **Hotkeys do not work:** open Settings and choose a different combination. Another program may already own the shortcut. JARVIS remains usable from the Control Centre and notification area even when global registration fails. Opening the desktop icon again should activate the existing instance.
- **Google Docs asks for sign-in:** sign in yourself in the visible dedicated browser and retry. Do not use your normal browser profile credentials in the command bar.
- **App will not start:** run the source diagnostics with `python main.py`, or reinstall using the latest installer. Check Windows Security notifications before disabling any security feature.
