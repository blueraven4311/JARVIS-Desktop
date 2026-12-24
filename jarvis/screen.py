from __future__ import annotations

import ctypes
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import cv2
import mss
import numpy as np
import pygetwindow
import pytesseract
from PIL import Image
from pytesseract import Output

from .config import CAPTURE_DIR, config, find_tesseract
from .models import ScreenAnalysis, TextRegion


if hasattr(ctypes, "windll"):
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


OPTION_PATTERN = re.compile(r"^\s*(?:\(?([A-Ea-e1-9])[).:\-]|[•●○◉☐☑✓✗])\s+(.+)")
QUESTION_WORDS = re.compile(
    r"^(who|what|when|where|why|how|which|calculate|solve|explain|describe|name|state|give|find|determine|compare)\b",
    re.IGNORECASE,
)
CONTROL_WORDS = re.compile(
    r"\b(next|continue|submit|check answer|check|finish|previous|back|start|resume|try again|confirm|save)\b",
    re.IGNORECASE,
)
ERROR_WORDS = re.compile(
    r"\b(error|something went wrong|access denied|unavailable|session expired|sign in required|blocked)\b",
    re.IGNORECASE,
)


class ScreenVision:
    def _active_window(self) -> tuple[str, str, int | None]:
        try:
            window = pygetwindow.getActiveWindow()
            if window:
                title = window.title.strip()
                return title, title.split(" - ")[-1] if " - " in title else title, window._hWnd
        except (AttributeError, OSError, RuntimeError):
            pass
        return "", "", None

    def _browser_url(self, handle: int | None) -> str:
        if not handle:
            return ""
        try:
            from pywinauto import Desktop

            window = Desktop(backend="uia").window(handle=handle)
            for edit in window.descendants(control_type="Edit"):
                name = (edit.element_info.name or "").lower()
                if not any(term in name for term in ("address", "search", "omnibox", "url")):
                    continue
                value = edit.window_text().strip()
                if value.startswith(("http://", "https://")):
                    return value
                if re.match(r"^[\w.-]+\.[A-Za-z]{2,}(?:/|$)", value):
                    return "https://" + value
        except Exception:
            return ""
        return ""

    def capture(self, bounds: tuple[int, int, int, int] | None = None) -> tuple[Image.Image, tuple[int, int]]:
        with mss.mss() as capture:
            monitor = capture.monitors[1]
            if bounds:
                left, top, right, bottom = bounds
                monitor = {
                    "left": max(monitor["left"], left),
                    "top": max(monitor["top"], top),
                    "width": min(right, monitor["left"] + monitor["width"]) - max(monitor["left"], left),
                    "height": min(bottom, monitor["top"] + monitor["height"]) - max(monitor["top"], top),
                }
                if monitor["width"] <= 0 or monitor["height"] <= 0:
                    monitor = capture.monitors[1]
            raw = capture.grab(monitor)
            image = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            return image, (monitor["left"], monitor["top"])

    def scan(
        self,
        save_capture: bool | None = None,
        after_capture=None,
        active_only: bool = False,
    ) -> ScreenAnalysis:
        if not find_tesseract():
            raise RuntimeError(
                "Tesseract OCR was not found. Install it or set its path in Settings."
            )
        title, app_name, handle = self._active_window()
        bounds = None
        if active_only:
            try:
                window = pygetwindow.getActiveWindow()
                if window and window.width > 0 and window.height > 0:
                    bounds = (window.left, window.top, window.right, window.bottom)
            except (AttributeError, OSError, RuntimeError):
                pass
        image, (offset_x, offset_y) = self.capture(bounds)
        should_save = config.settings.save_captures if save_capture is None else save_capture
        screenshot_path = ""
        if should_save:
            path = CAPTURE_DIR / "latest.png"
            image.save(path)
            screenshot_path = str(path)

        url = self._browser_url(handle)
        website = urlparse(url).hostname or "" if url else ""
        if after_capture:
            after_capture()
        analysis = ScreenAnalysis(
            app_name=app_name,
            window_title=title,
            website=website,
            url=url,
            screenshot_path=screenshot_path,
            captured_at=datetime.now(timezone.utc).isoformat(),
        )
        analysis.regions = self._ocr(image, offset_x, offset_y)
        lines = [region.text for region in analysis.regions if region.text]
        analysis.all_text = "\n".join(lines)
        analysis.options = self._options(lines)
        analysis.question = self._question(lines, analysis.options)
        analysis.controls = [
            region.text for region in analysis.regions if CONTROL_WORDS.search(region.text)
        ][:12]
        for line in lines:
            if ERROR_WORDS.search(line):
                analysis.warnings.append(f"Possible page message: {line}")
        if not analysis.all_text.strip():
            analysis.warnings.append("No readable text was detected on the primary display.")
        elif not analysis.question:
            analysis.warnings.append("OCR found text, but no clear question was identified.")
        return analysis

    def _ocr(self, image: Image.Image, offset_x: int, offset_y: int) -> list[TextRegion]:
        scale = 1.5 if image.width < 2200 else 1.15
        resized = image.resize(
            (int(image.width * scale), int(image.height * scale)), Image.Resampling.LANCZOS
        )
        grey = cv2.cvtColor(np.array(resized), cv2.COLOR_RGB2GRAY)
        grey = cv2.normalize(grey, None, 0, 255, cv2.NORM_MINMAX)
        data = pytesseract.image_to_data(
            grey, output_type=Output.DICT, config="--oem 3 --psm 11"
        )
        grouped: dict[tuple[int, int, int, int], list[int]] = {}
        for index, text in enumerate(data["text"]):
            if not text.strip():
                continue
            try:
                confidence = float(data["conf"][index])
            except (ValueError, TypeError):
                confidence = -1
            if confidence < 30:
                continue
            key = (
                data["block_num"][index],
                data["par_num"][index],
                data["line_num"][index],
                data["page_num"][index],
            )
            grouped.setdefault(key, []).append(index)

        regions = []
        for indexes in grouped.values():
            text = " ".join(data["text"][index].strip() for index in indexes).strip()
            if not text:
                continue
            left = min(data["left"][index] for index in indexes)
            top = min(data["top"][index] for index in indexes)
            right = max(data["left"][index] + data["width"][index] for index in indexes)
            bottom = max(data["top"][index] + data["height"][index] for index in indexes)
            confidences = [float(data["conf"][index]) for index in indexes]
            regions.append(
                TextRegion(
                    text=text,
                    left=round(left / scale) + offset_x,
                    top=round(top / scale) + offset_y,
                    width=round((right - left) / scale),
                    height=round((bottom - top) / scale),
                    confidence=sum(confidences) / len(confidences),
                )
            )
        return sorted(regions, key=lambda region: (region.top, region.left))

    def _options(self, lines: list[str]) -> list[str]:
        options = []
        for line in lines:
            match = OPTION_PATTERN.match(line)
            if match:
                value = match.group(2) or line
                options.append(value.strip())
        if not options and sum(line.strip().lower() in {"true", "false"} for line in lines) == 2:
            options = ["True", "False"]
        return options[:10]

    def _question(self, lines: list[str], options: list[str]) -> str:
        candidates = []
        for index, line in enumerate(lines):
            clean = line.strip()
            if clean in options or OPTION_PATTERN.match(clean) or CONTROL_WORDS.fullmatch(clean):
                continue
            if "?" in clean or QUESTION_WORDS.match(clean):
                candidate = clean
                if len(candidate) < 35 and index + 1 < len(lines):
                    following = lines[index + 1].strip()
                    if not OPTION_PATTERN.match(following) and not CONTROL_WORDS.fullmatch(following):
                        candidate += " " + following
                candidates.append(candidate)
        if candidates:
            return max(candidates, key=lambda value: ("?" in value, len(value)))[:1500]
        for index, line in enumerate(lines):
            if re.match(r"^(question|q)\s*\d+", line, re.IGNORECASE):
                return (line + " " + (lines[index + 1] if index + 1 < len(lines) else ""))[:1500]
        return ""
