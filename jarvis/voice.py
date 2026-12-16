from __future__ import annotations

import queue
import threading
from typing import Callable

import pyttsx3
import speech_recognition as sr

from .config import config


class Voice:
    def __init__(
        self,
        on_command: Callable[[str], None],
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        self.on_command = on_command
        self.on_status = on_status or (lambda message: None)
        self._speech_queue: queue.Queue[str | None] = queue.Queue()
        self._interrupt = threading.Event()
        self._listening = False
        self._stop_listening = None
        self._speech_thread = threading.Thread(target=self._speech_loop, daemon=True)
        self._engine = None
        self._speech_thread.start()

    def speak(self, text: str) -> None:
        if not config.settings.voice_enabled or not text.strip():
            return
        self.stop_speaking()
        clean = text.replace("**", "").replace("#", "")[:5000]
        self._interrupt.clear()
        self._speech_queue.put(clean)

    def stop_speaking(self) -> None:
        self._interrupt.set()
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

    def _speech_loop(self) -> None:
        engine = pyttsx3.init()
        self._engine = engine
        engine.setProperty("rate", 178)
        engine.setProperty("volume", 0.9)
        voices = engine.getProperty("voices")
        for voice in voices:
            if "zira" in voice.name.lower() or "hazel" in voice.name.lower():
                engine.setProperty("voice", voice.id)
                break
        while True:
            text = self._speech_queue.get()
            if text is None:
                break
            if self._interrupt.is_set():
                continue
            try:
                engine.say(text)
                engine.runAndWait()
            except RuntimeError:
                engine.stop()

    def start_listening(self) -> tuple[bool, str]:
        if self._listening:
            return True, "Already listening."
        recognizer = sr.Recognizer()
        recognizer.energy_threshold = 300
        recognizer.dynamic_energy_threshold = True
        recognizer.pause_threshold = 0.7
        try:
            microphone = sr.Microphone()
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
        except (OSError, AttributeError) as exc:
            return False, f"Microphone unavailable: {exc}"

        def callback(recognizer_instance, audio) -> None:
            if not self._listening:
                return
            try:
                text = recognizer_instance.recognize_google(audio)
                self.on_status(f"Heard: {text}")
                self.on_command(text)
            except sr.UnknownValueError:
                self.on_status("Listening; speech was not clear.")
            except sr.RequestError as exc:
                self.on_status(f"Speech recognition service error: {exc}")

        self._listening = True
        self._stop_listening = recognizer.listen_in_background(
            microphone, callback, phrase_time_limit=12
        )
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
