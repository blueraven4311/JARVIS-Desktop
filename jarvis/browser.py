from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyperclip
from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright

from .config import DATA_DIR


class BrowserManager:
    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarvis-browser")

    def _browser_path(self) -> str:
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        program_files = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        program_files_x86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        candidates = [
            program_files / "Google" / "Chrome" / "Application" / "chrome.exe",
            program_files_x86 / "Google" / "Chrome" / "Application" / "chrome.exe",
            local / "Google" / "Chrome" / "Application" / "chrome.exe",
            program_files_x86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            program_files / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
        raise RuntimeError("Google Chrome or Microsoft Edge is required for Google Docs automation.")

    def _ensure_context(self) -> BrowserContext:
        with self._lock:
            if self._context:
                return self._context
            self._playwright = sync_playwright().start()
            profile = DATA_DIR / "browser-profile"
            profile.mkdir(parents=True, exist_ok=True)
            self._context = self._playwright.chromium.launch_persistent_context(
                str(profile),
                executable_path=self._browser_path(),
                headless=False,
                no_viewport=True,
                accept_downloads=True,
                args=["--start-maximized"],
            )
            return self._context

    def create_google_doc(self, title: str, content: str) -> dict[str, str]:
        return self._executor.submit(self._create_google_doc, title, content).result()

    def _create_google_doc(self, title: str, content: str) -> dict[str, str]:
        if not content.strip():
            raise ValueError("The Google Doc content cannot be empty.")
        context = self._ensure_context()
        page = context.pages[0] if context.pages else context.new_page()
        page.bring_to_front()
        page.goto("https://docs.google.com/document/create", wait_until="domcontentloaded", timeout=60000)
        if "accounts.google.com" in page.url:
            raise RuntimeError(
                "Google sign-in is required. Sign in in the opened JARVIS browser window, then run the command again."
            )
        page.wait_for_url("**/document/d/**", timeout=60000)
        page.wait_for_timeout(2500)
        previous_clipboard = ""
        try:
            previous_clipboard = pyperclip.paste()
        except pyperclip.PyperclipException:
            pass
        text = title.strip() + "\n\n" + content.strip()
        try:
            pyperclip.copy(text)
            page.mouse.click(420, 360)
            page.keyboard.press("Control+V")
            page.wait_for_timeout(1500)
        finally:
            try:
                pyperclip.copy(previous_clipboard)
            except pyperclip.PyperclipException:
                pass
        return {"url": page.url, "title": title}

    def open_page(self, url: str) -> str:
        return self._executor.submit(self._open_page, url).result()

    def _open_page(self, url: str) -> str:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        context = self._ensure_context()
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        return page.url

    def close(self) -> None:
        self._executor.submit(self._close).result()
        self._executor.shutdown(wait=False)

    def _close(self) -> None:
        with self._lock:
            if self._context:
                self._context.close()
                self._context = None
            if self._playwright:
                self._playwright.stop()
                self._playwright = None
