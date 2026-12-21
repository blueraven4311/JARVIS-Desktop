from __future__ import annotations

import asyncio
import queue
import re
import threading
import time
from pathlib import Path
from typing import Callable

import edge_tts
import pyttsx3
import speech_recognition as sr
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from .config import DATA_DIR, config
from .personas import get_persona


class Voice(QObject):
    speaking_changed = Signal(bool)
    _synthesis_ready = Signal(int, str)
    _synthesis_failed = Signal(int, str, str)

    def __init__(
        self,
        on_command: Callable[[str], None],
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__()
        self.on_command = on_command
        self.on_status = on_status or (lambda message: None)
        self._speech_queue: queue.Queue[tuple[int, str] | None] = queue.Queue()
        self._interrupt = threading.Event()
        self._listening = False
        self._speaking = False
        self._generation = 0
        self._generation_lock = threading.Lock()
        self._pending_text: dict[int, str] = {}
        self._stop_listening = None
        self._engine = None
        self._voice_dir = DATA_DIR / "voice"
        self._voice_dir.mkdir(parents=True, exist_ok=True)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(0.9)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.mediaStatusChanged.connect(self._media_status_changed)
        self._player.errorOccurred.connect(self._playback_error)
        self._synthesis_ready.connect(self._play_synthesis)
        self._synthesis_failed.connect(self._neural_failed)
        self._speech_thread = threading.Thread(target=self._speech_loop, daemon=True)
        self._speech_thread.start()

    @property
    def speaking(self) -> bool:
        return self._speaking

    def _set_speaking(self, speaking: bool) -> None:
        if self._speaking != speaking:
            self._speaking = speaking
            self.speaking_changed.emit(speaking)

    def speak(self, text: str, force: bool = False) -> None:
        if (not force and not config.settings.voice_enabled) or not text.strip():
            return
        self.stop_speaking()
        clean = re.sub(r"[*_`#]", "", text).strip()[:5000]
        clean = re.sub(r"\[(?:beep|boop|chirp)[^\]]*\]", "", clean, flags=re.IGNORECASE)
        with self._generation_lock:
            generation = self._generation
            self._pending_text = {generation: clean}
        self._interrupt.clear()
        self._set_speaking(True)
        persona = get_persona(config.settings.persona)
        if config.settings.voice_engine == "offline":
            self._speech_queue.put((generation, clean))
            return
        voice = config.settings.neural_voice or persona.voice
        thread = threading.Thread(
            target=self._synthesize,
            args=(generation, clean, voice, persona.rate, persona.pitch),
            daemon=True,
        )
        thread.start()

    def preview(self) -> None:
        persona = get_persona(config.settings.persona)
        self.speak(f"{persona.name} online. Voice and conversational systems are ready.", force=True)

    def _synthesize(self, generation: int, text: str, voice: str, rate: str, pitch: str) -> None:
        path = self._voice_dir / f"speech-{generation}-{time.time_ns()}.mp3"
        try:
            async def generate() -> None:
                communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
                await communicate.save(str(path))

            asyncio.run(generate())
            if self._interrupt.is_set() or generation != self._generation:
                path.unlink(missing_ok=True)
                return
            if not path.stat().st_size:
                raise RuntimeError("The speech service returned an empty audio file.")
            self._synthesis_ready.emit(generation, str(path))
        except Exception as exc:
            path.unlink(missing_ok=True)
            self._synthesis_failed.emit(generation, str(exc), text)

    def _play_synthesis(self, generation: int, path: str) -> None:
        if generation != self._generation or self._interrupt.is_set():
            Path(path).unlink(missing_ok=True)
            return
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()
        self.on_status(f"Speaking with {get_persona(config.settings.persona).voice}")

    def _neural_failed(self, generation: int, error: str, text: str) -> None:
        if generation != self._generation or self._interrupt.is_set():
            return
        self.on_status(f"Neural voice unavailable; using the offline Windows voice. {error}")
        self._speech_queue.put((generation, text))

    def _media_status_changed(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._pending_text.pop(self._generation, None)
            self._set_speaking(False)
            self.on_status("Voice output ready")
        elif status == QMediaPlayer.MediaStatus.InvalidMedia and self._speaking:
            self._fallback_after_playback("Qt could not decode the neural audio")

    def _playback_error(self, error: QMediaPlayer.MediaError, message: str) -> None:
        if error != QMediaPlayer.MediaError.NoError and self._speaking:
            self._fallback_after_playback(message)

    def _fallback_after_playback(self, message: str) -> None:
        generation = self._generation
        text = self._pending_text.get(generation)
        if not text:
            self._set_speaking(False)
            return
        self._player.stop()
        self.on_status(f"Neural playback unavailable; using the offline Windows voice. {message}")
        self._speech_queue.put((generation, text))

    def stop_speaking(self) -> None:
        self._interrupt.set()
        with self._generation_lock:
            self._generation += 1
        if hasattr(self, "_player"):
            self._player.stop()
            self._player.setSource(QUrl())
        if self._engine is not None:
            try:
                self._engine.stop()
            except RuntimeError:
                pass
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
            except queue.Empty:
                break
        self._set_speaking(False)

    def _speech_loop(self) -> None:
        while True:
            item = self._speech_queue.get()
            if item is None:
                break
            generation, text = item
            if self._interrupt.is_set() or generation != self._generation:
                continue
            try:
                if self._engine is None:
                    self._engine = pyttsx3.init()
                    self._engine.setProperty("rate", 176)
                    self._engine.setProperty("volume", 0.9)
                engine = self._engine
                persona = get_persona(config.settings.persona)
                preferred = "david" if persona.offline_gender == "male" else "zira"
                for voice in engine.getProperty("voices"):
                    if preferred in voice.name.lower():
                        engine.setProperty("voice", voice.id)
                        break
                engine.say(text or "Neural speech is unavailable. The offline voice is active.")
                engine.runAndWait()
            except RuntimeError:
                if self._engine is not None:
                    self._engine.stop()
            finally:
                if generation == self._generation:
                    self._pending_text.pop(generation, None)
                    self._set_speaking(False)

    def start_listening(self) -> tuple[bool, str]:
        if self._listening:
            return True, "Already listening."
        recognizer = sr.Recognizer()
        recognizer.energy_threshold = 300
        recognizer.dynamic_energy_threshold = True
        recognizer.pause_threshold = 0.65 if config.settings.conversation_mode else 0.8
        try:
            microphone = sr.Microphone()
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
        except (OSError, AttributeError) as exc:
            return False, f"Microphone unavailable: {exc}"

        def callback(recognizer_instance, audio) -> None:
            if not self._listening or self._speaking:
                return
            try:
                text = recognizer_instance.recognize_google(audio)
                if self._speaking:
                    return
                self.on_status(f"Heard: {text}")
                self.on_command(text)
            except sr.UnknownValueError:
                self.on_status("Listening; speech was not clear.")
            except sr.RequestError as exc:
                self.on_status(f"Speech recognition service error: {exc}")

        self._listening = True
        self._stop_listening = recognizer.listen_in_background(
            microphone, callback, phrase_time_limit=16 if config.settings.conversation_mode else 12
        )
        if config.settings.conversation_mode:
            return True, "Conversation mode listening. Speak naturally; no wake phrase is needed."
        return True, "Listening. Say ‘Hey JARVIS’ or a command."

    def stop_listening(self) -> None:
        self._listening = False
        if self._stop_listening:
            self._stop_listening(wait_for_stop=False)
            self._stop_listening = None

    def shutdown(self) -> None:
        self.stop_listening()
        self.stop_speaking()
        self._speech_queue.put(None)
