from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class TextRegion:
    text: str
    left: int
    top: int
    width: int
    height: int
    confidence: float

    def centre(self) -> tuple[int, int]:
        return self.left + self.width // 2, self.top + self.height // 2


@dataclass
class ScreenAnalysis:
    app_name: str = ""
    window_title: str = ""
    website: str = ""
    url: str = ""
    question: str = ""
    options: list[str] = field(default_factory=list)
    controls: list[str] = field(default_factory=list)
    regions: list[TextRegion] = field(default_factory=list)
    all_text: str = ""
    screenshot_path: str = ""
    captured_at: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def brief(self) -> str:
        parts = []
        if self.website or self.window_title:
            parts.append(f"Page: {self.website or self.window_title}")
        if self.question:
            parts.append(f"Question detected: {self.question}")
        if self.options:
            parts.append("Options: " + " | ".join(self.options))
        if not parts:
            parts.append("No clear question was detected in the OCR text.")
        return "\n".join(parts)


@dataclass
class ResearchResult:
    title: str
    url: str
    snippet: str = ""
    content: str = ""
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
