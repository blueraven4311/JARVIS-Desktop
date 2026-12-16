from __future__ import annotations

import concurrent.futures
import re
from typing import Iterable
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from ddgs.exceptions import DDGSException

from .models import ResearchResult


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


class Researcher:
    def __init__(self, timeout: float = 12.0) -> None:
        self.timeout = timeout

    def search(self, query: str, limit: int = 5) -> list[ResearchResult]:
        query = query.strip()
        if not query:
            return []
        rows = []
        errors = []
        with DDGS() as client:
            for backend in ("bing", "auto"):
                try:
                    rows = client.text(query, backend=backend, max_results=limit)
                    if rows:
                        break
                except DDGSException as exc:
                    errors.append(str(exc))
        if not rows and errors and len(errors) == 2:
            raise RuntimeError("Live search failed: " + "; ".join(errors))
        return [
            ResearchResult(
                title=(row.get("title") or row.get("href") or "Untitled").strip(),
                url=row.get("href", ""),
                snippet=(row.get("body") or "").strip(),
            )
            for row in rows
            if row.get("href", "").startswith(("http://", "https://"))
        ]

    def read_page(self, url: str, max_chars: int = 12000) -> ResearchResult:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Only public HTTP and HTTPS pages can be read.")
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=self.timeout,
            allow_redirects=True,
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "html" not in content_type.lower():
            raise ValueError(f"This resource is not a readable webpage ({content_type or 'unknown type'}).")
        soup = BeautifulSoup(response.text, "html.parser")
        for element in soup(["script", "style", "noscript", "svg", "form"]):
            element.decompose()
        main = soup.find("main") or soup.find("article") or soup.body or soup
        text = main.get_text("\n", strip=True)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return ResearchResult(
            title=soup.title.get_text(" ", strip=True) if soup.title else url,
            url=response.url,
            content=text[:max_chars],
        )

    def research(self, query: str, limit: int = 4) -> list[ResearchResult]:
        results = self.search(query, limit=limit)
        if not results:
            return []

        def enrich(result: ResearchResult) -> ResearchResult:
            try:
                page = self.read_page(result.url)
                result.url = page.url
                result.content = page.content
                if page.title:
                    result.title = page.title
            except (requests.RequestException, ValueError, OSError) as exc:
                result.error = str(exc)
            return result

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(results))) as pool:
            return list(pool.map(enrich, results))


def format_sources(sources: Iterable[ResearchResult]) -> str:
    lines = []
    for index, source in enumerate(sources, 1):
        lines.append(f"{index}. {source.title}\n{source.url}")
    return "\n\n".join(lines)
