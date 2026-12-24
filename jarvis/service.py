from __future__ import annotations

import re
import threading
import webbrowser
from pathlib import Path
from typing import Any, Callable

from .automation import WindowsAutomation
from .brain import Brain
from .browser import BrowserManager
from .computer_use import ComputerUseSession
from .config import config
from .documents import create_document, open_file
from .memory import Memory
from .models import ResearchResult, ScreenAnalysis
from .research import Researcher, format_sources
from .screen import ScreenVision


class AssistantService:
    def __init__(self) -> None:
        self.memory = Memory()
        self.brain = Brain(self.memory)
        self.researcher = Researcher()
        self.vision = ScreenVision()
        self.automation = WindowsAutomation()
        self.browser = BrowserManager()
        self.last_scan: ScreenAnalysis | None = None
        self.last_sources: list[ResearchResult] = []
        self.last_files: dict[str, str] = {}
        self.paused = False
        self.activity = "Online"
        self.computer_session: ComputerUseSession | None = None
        self._lock = threading.RLock()

    def scan(self, after_capture=None, active_only: bool = False) -> ScreenAnalysis:
        with self._lock:
            self.activity = "Scanning screen with OCR"
        try:
            self.last_scan = self.vision.scan(after_capture=after_capture, active_only=active_only)
            if self.last_scan.website:
                self.memory.remember_layout(
                    self.last_scan.website,
                    {
                        "controls": self.last_scan.controls,
                        "last_seen": self.last_scan.captured_at,
                        "recognition": "OCR heuristic; not a platform integration",
                    },
                )
            return self.last_scan
        finally:
            with self._lock:
                self.activity = "Online"

    def research(self, query: str) -> list[ResearchResult]:
        with self._lock:
            self.activity = "Searching the internet"
        try:
            self.last_sources = self.researcher.research(query)
            return self.last_sources
        finally:
            with self._lock:
                self.activity = "Online"

    def ask(
        self,
        message: str,
        use_screen: bool | None = None,
        after_capture=None,
        tutor_mode: str = "",
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        if use_screen is None:
            use_screen = self._needs_screen(message)
        with self._lock:
            self.activity = "Thinking"
        try:
            screen = self.last_scan if use_screen else None
            if use_screen and screen is None:
                try:
                    screen = self.scan(after_capture=after_capture)
                except (RuntimeError, OSError):
                    screen = None
            return self.brain.respond(
                message,
                screen=screen,
                sources=self.last_sources if self._needs_sources(message) else None,
                tutor_mode=tutor_mode,
                on_token=on_token,
            )
        finally:
            with self._lock:
                self.activity = "Online"

    def command(
        self,
        message: str,
        after_capture=None,
        on_token: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        text = message.strip()
        lowered = text.lower().strip()
        if not text:
            return {"answer": "Enter a command first.", "kind": "info"}
        if lowered.startswith(("hey jarvis", "hey, jarvis")):
            stripped = re.sub(r"^hey,?\s+jarvis[, ]*", "", text, flags=re.IGNORECASE).strip()
            if not stripped:
                return {"answer": "Yes? I’m ready.", "kind": "voice"}
            return self.command(stripped, after_capture=after_capture, on_token=on_token)
        if lowered in {"stop", "stop everything", "emergency stop"}:
            self.stop()
            return {"answer": "All automated input stopped.", "kind": "stop"}
        if lowered in {"pause", "pause automation"}:
            self.paused = True
            if self.computer_session:
                self.computer_session.cancel("Computer use paused by the user.")
            self.automation.stop()
            return {"answer": "Automation and continuous actions paused.", "kind": "pause"}
        if lowered in {"resume", "resume automation"}:
            self.paused = False
            self.automation.reset()
            return {"answer": "JARVIS resumed.", "kind": "resume"}
        if "what website" in lowered:
            scan = self.scan(after_capture=after_capture)
            site = scan.website or scan.window_title or "No active website identified"
            return {"answer": f"Current site: {site}\n{scan.url}".strip(), "kind": "scan", "scan": scan}
        if lowered in {"scan", "scan screen", "scan my screen", "analyse my screen", "analyze my screen"}:
            scan = self.scan(after_capture=after_capture)
            return {"answer": scan.brief(), "kind": "scan", "scan": scan}
        search_match = re.match(r"^(?:search(?: the internet)?(?: for)?|research)\s+(.+)", text, re.IGNORECASE)
        if search_match:
            return self._research_answer(search_match.group(1), on_token=on_token)
        docs_poster_match = re.match(r"^(?:make|create|design)(?: me)? (?:a |an )?poster (?:on|in) (?:google )?docs(?: about| on| titled)?\s*(.*)", text, re.IGNORECASE)
        if docs_poster_match:
            topic = docs_poster_match.group(1).strip()
            if not topic:
                return {"answer": "What should the Google Docs poster be about?", "kind": "info"}
            return self.create_poster(topic, google_docs=True)
        poster_match = re.match(r"^(?:make|create|design)(?: me)? (?:a |an )?poster(?: about| on| titled)?\s*(.*)", text, re.IGNORECASE)
        if poster_match:
            topic = poster_match.group(1).strip() or (self.last_scan.question if self.last_scan else "")
            if not topic:
                return {"answer": "What should the poster be about?", "kind": "info"}
            return self.create_poster(topic)
        doc_match = re.match(r"^(?:make|create|write)(?: me)? (?:a |an )?(?:document|essay|report)(?: about| on| titled)?\s*(.*)", text, re.IGNORECASE)
        if doc_match:
            topic = doc_match.group(1).strip()
            if not topic:
                return {"answer": "What should the document contain?", "kind": "info"}
            return self.create_file_document(topic, poster=False)
        google_match = re.match(r"^(?:make|create|write)(?: me)? (?:a |an )?(?:google )?docs?(?:ument)?(?: about| on| titled)?\s*(.*)", text, re.IGNORECASE)
        if google_match:
            topic = google_match.group(1).strip()
            if not topic:
                return {"answer": "What should the Google Doc contain?", "kind": "info"}
            return self.create_google_doc(topic)
        open_match = re.match(r"^(?:open|go to)\s+([^\s]+\.[a-z]{2,}(?:\S*)?)$", text, re.IGNORECASE)
        if open_match:
            url = open_match.group(1)
            webbrowser.open(url if "://" in url else "https://" + url)
            return {"answer": f"Opened {url} in your default browser.", "kind": "action"}
        click_match = re.match(r"^click\s+(.+)", text, re.IGNORECASE)
        if click_match:
            target = click_match.group(1).strip()
            if self._is_homework_control(target):
                return {
                    "answer": "I can explain or check your answer, but I can’t select or submit assessed homework answers for you.",
                    "kind": "refusal",
                }
            result = self.automation.execute([{"type": "click_text", "text": target}])
            return {"answer": "\n".join(result), "kind": "action"}
        type_match = re.match(r"^type\s+(.+)", text, re.IGNORECASE | re.DOTALL)
        if type_match:
            typed_text = type_match.group(1).strip()
            target_suffix = re.match(
                r"^(.+?)(?:\s+|\b)in\s+(?:the\s+)?(?:text\s*)?(?:box|field)$",
                typed_text,
                re.IGNORECASE | re.DOTALL,
            )
            if target_suffix:
                typed_text = target_suffix.group(1).strip()
            result = self.automation.execute([{"type": "type", "text": typed_text}])
            return {"answer": "\n".join(result), "kind": "action"}
        hotkey_match = re.match(r"^(?:press|hotkey)\s+(.+)", text, re.IGNORECASE)
        if hotkey_match:
            keys = [key.strip() for key in re.split(r"\+|\s+", hotkey_match.group(1)) if key.strip()]
            result = self.automation.execute([{"type": "hotkey", "keys": keys}])
            return {"answer": "\n".join(result), "kind": "action"}
        if lowered in {"scroll up", "scroll down"}:
            amount = 600 if lowered.endswith("up") else -600
            result = self.automation.execute([{"type": "scroll", "amount": amount}])
            return {"answer": "\n".join(result), "kind": "action"}
        if any(phrase in lowered for phrase in ("explain", "working", "check my answer", "find the answer", "what is this question")):
            if self.last_scan is None and self._needs_screen(text):
                self.scan(after_capture=after_capture)
            return {"answer": self.ask(text, after_capture=after_capture, on_token=on_token), "kind": "ai"}
        return {"answer": self.ask(text, after_capture=after_capture, on_token=on_token), "kind": "ai"}

    def tutor(
        self,
        message: str,
        mode: str,
        on_token: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        return {
            "answer": self.ask(message, use_screen=False, tutor_mode=mode, on_token=on_token),
            "kind": "tutor",
        }

    @property
    def computer_active(self) -> bool:
        return bool(self.computer_session and self.computer_session.active)

    def steer_computer(self, message: str) -> bool:
        if not self.computer_active:
            return False
        self.computer_session.steer(message)
        with self._lock:
            self.activity = "Steering computer use"
        return True

    def approve_computer(self, approved: bool) -> bool:
        if not self.computer_session:
            return False
        self.computer_session.approve(approved)
        return True

    def computer_use(
        self,
        task: str,
        on_status: Callable[[str], None] | None = None,
        on_scan: Callable[[ScreenAnalysis], None] | None = None,
        on_approval: Callable[[str], None] | None = None,
        before_capture: Callable[[], None] | None = None,
        after_capture: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        task = task.strip()
        if not task:
            raise ValueError("Describe the desktop task first.")
        if self.paused:
            raise RuntimeError("Resume JARVIS before starting computer use.")
        if self.computer_active:
            self.steer_computer(task)
            return {"answer": f"Steering current session: {task}", "kind": "computer"}
        report = on_status or (lambda message: None)

        def update_status(message: str) -> None:
            with self._lock:
                self.activity = message
            report(message)

        session = ComputerUseSession(
            brain=self.brain,
            automation=self.automation,
            scan=self.scan,
            speed=config.settings.computer_speed,
            require_approval=config.settings.automation_approval,
            mouse_override=config.settings.computer_mouse_override,
            homework_guard=self._is_homework_control,
            on_status=update_status,
            on_scan=on_scan or (lambda scan: None),
            on_approval=on_approval or (lambda reason: None),
            before_capture=before_capture,
            after_capture=after_capture,
        )
        self.computer_session = session
        self.memory.add_message("user", f"Computer use: {task}")
        try:
            answer = session.run(task)
            self.memory.add_message("assistant", answer)
            return {"answer": answer, "kind": "computer"}
        finally:
            self.computer_session = None
            with self._lock:
                self.activity = "Online"

    @staticmethod
    def _needs_screen(message: str) -> bool:
        lowered = message.casefold()
        patterns = (
            r"\bscreen\b", r"\bthis (?:question|page|website|diagram|image|problem)\b",
            r"\bwhat(?:'s| is) on\b", r"\bvisible\b", r"\bmy display\b",
            r"\bcheck my answer\b", r"\bwhat website\b", r"\bthis graph\b",
        )
        return any(re.search(pattern, lowered) for pattern in patterns)

    @staticmethod
    def _needs_sources(message: str) -> bool:
        return bool(re.search(r"\b(?:sources?|research|articles?|citations?|links?)\b", message.casefold()))

    def _research_answer(
        self,
        query: str,
        on_token: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        sources = self.research(query)
        if not sources:
            return {"answer": "The live search returned no results. Try a more specific query.", "kind": "research"}
        answer = self.brain.respond(
            f"Research this request using only the supplied live search and webpage results: {query}. "
            "Compare the sources, explain limitations, and include source numbers with links.",
            screen=self.last_scan,
            sources=sources,
            on_token=on_token,
        )
        return {
            "answer": answer + "\n\nResearch sources:\n" + format_sources(sources),
            "kind": "research",
            "sources": sources,
        }

    def create_poster(self, topic: str, google_docs: bool = False) -> dict[str, Any]:
        self.activity = "Creating poster"
        try:
            content = self.brain.generate(
                f"Create polished, accurate poster content about: {topic}. Include a short subtitle, "
                "three to five clear section headings using ##, concise bullets, and a memorable final line. "
                "Do not include a separate title because it is applied by the document generator."
            )
            title = topic[:80]
            files = create_document(title, content, poster=True)
            self.last_files = files
            open_file(files["pdf"])
            answer = f"Created a real poster and opened the PDF.\nWord: {files['docx']}\nPDF: {files['pdf']}"
            result = {"answer": answer, "kind": "document", "files": files}
            if google_docs:
                document = self.browser.create_google_doc(title, content)
                result["url"] = document["url"]
                result["answer"] += f"\nEditable Google Doc: {document['url']}"
            result["answer"] += f"\n\n{content}"
            return result
        finally:
            self.activity = "Online"

    def create_file_document(self, request: str, poster: bool = False) -> dict[str, Any]:
        self.activity = "Writing document"
        try:
            content = self.brain.generate(f"Write a polished document for this request: {request}")
            files = create_document(request[:80], content, poster=poster)
            self.last_files = files
            open_file(files["docx"])
            return {
                "answer": f"Created and opened the document.\nWord: {files['docx']}\nPDF: {files['pdf']}",
                "kind": "document",
                "files": files,
            }
        finally:
            self.activity = "Online"

    def create_google_doc(self, request: str) -> dict[str, Any]:
        self.activity = "Creating Google Doc"
        try:
            content = self.brain.generate(f"Write polished Google Doc content for: {request}")
            result = self.browser.create_google_doc(request[:80], content)
            return {
                "answer": f"Created an editable Google Doc.\n{result['url']}",
                "kind": "document",
                "url": result["url"],
            }
        finally:
            self.activity = "Online"

    def _is_homework_control(self, target: str) -> bool:
        scan = self.last_scan
        if not scan or not scan.question:
            return False
        target = target.casefold().strip(" .")
        option_matches = any(
            target == option.casefold().strip(" .") or target in {"a", "b", "c", "d", "e"}
            for option in scan.options
        )
        submission = target in {"submit", "check answer", "next", "next question", "finish"}
        return option_matches or submission

    def stop(self) -> None:
        if self.computer_session:
            self.computer_session.cancel()
        self.automation.stop()
        self.brain.cancel()
        self.activity = "Stopped"

    def close(self) -> None:
        self.stop()
        self.browser.close()
