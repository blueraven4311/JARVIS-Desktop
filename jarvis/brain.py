from __future__ import annotations

import ast
import json
import operator
import re
import threading
from typing import Any

import requests

from .config import config
from .memory import Memory
from .models import ResearchResult, ScreenAnalysis


SYSTEM_PROMPT = """You are JARVIS, a concise Windows study and productivity co-pilot.
Help the user learn, write, research, create documents, and operate ordinary productivity apps.
For assessed schoolwork, teach and guide rather than impersonating the student or taking over a graded assignment. Explain concepts, ask useful questions, check the user's own reasoning, and help revise their work. Never claim to have clicked, searched, opened a file, or created anything unless a tool result in the conversation confirms it. Cite only sources supplied in tool results. Be honest about limitations. When producing content for a document, return polished content without Markdown code fences.
"""


class Brain:
    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self._cancel = threading.Event()
        self._request_lock = threading.Lock()

    def cancel(self) -> None:
        self._cancel.set()

    def _openai(self, messages: list[dict[str, str]]) -> str:
        settings = config.settings
        base = settings.ai_base_url.rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        headers = {"Content-Type": "application/json"}
        key = config.get_api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        response = requests.post(
            f"{base}/chat/completions",
            headers=headers,
            json={
                "model": settings.ai_model,
                "messages": messages,
                "temperature": 0.4,
                "max_tokens": 1200,
            },
            timeout=(10, 120),
        )
        response.raise_for_status()
        payload = response.json()
        return payload["choices"][0]["message"]["content"].strip()

    def _ollama(self, messages: list[dict[str, str]]) -> str:
        settings = config.settings
        base = settings.ai_base_url.rstrip("/").removesuffix("/v1")
        parts = []
        with requests.post(
            f"{base}/api/chat",
            json={
                "model": settings.ai_model,
                "messages": messages,
                "stream": True,
                "think": False,
                "options": {"temperature": 0.4, "num_predict": 1200, "num_ctx": 4096},
            },
            timeout=(10, 180),
            stream=True,
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines(decode_unicode=True):
                if self._cancel.is_set():
                    raise RuntimeError("AI request cancelled by the user.")
                if not line:
                    continue
                data = json.loads(line)
                if data.get("error"):
                    raise ValueError(str(data["error"]))
                parts.append(data.get("message", {}).get("content", ""))
                if data.get("done"):
                    break
        answer = "".join(parts).strip()
        if not answer:
            raise ValueError("The AI model returned an empty response.")
        return answer

    def test_connection(self) -> tuple[bool, str]:
        try:
            answer = self._complete(
                [{"role": "user", "content": "Reply with exactly: JARVIS online"}],
                remember=False,
            )
            return True, answer
        except (requests.RequestException, KeyError, ValueError) as exc:
            return False, str(exc)

    def _complete(self, messages: list[dict[str, str]], remember: bool = True) -> str:
        with self._request_lock:
            self._cancel.clear()
            full = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
            provider = config.settings.ai_provider.lower()
            if provider == "ollama":
                return self._ollama(full)
            if provider in {"openai", "openai-compatible", "custom"}:
                return self._openai(full)
            raise ValueError(f"Unknown AI provider: {provider}")

    def generate(self, prompt: str) -> str:
        self.memory.add_message("user", prompt)
        try:
            answer = self._complete([{"role": "user", "content": prompt}])
        except (requests.RequestException, KeyError, ValueError) as exc:
            raise RuntimeError(
                f"The AI provider could not generate the document: {exc}. "
                "Configure Ollama or an OpenAI-compatible provider in Settings."
            ) from exc
        self.memory.add_message("assistant", answer)
        return answer

    def respond(
        self,
        message: str,
        screen: ScreenAnalysis | None = None,
        sources: list[ResearchResult] | None = None,
    ) -> str:
        message = message.strip()
        if not message:
            return "Give me a command or ask a question first."
        context = []
        if screen:
            context.append("Current OCR screen context:\n" + screen.all_text[:14000])
        if sources:
            source_blocks = []
            for index, source in enumerate(sources, 1):
                source_blocks.append(
                    f"SOURCE {index}: {source.title}\nURL: {source.url}\n"
                    f"SEARCH SNIPPET: {source.snippet}\nPAGE TEXT: {source.content[:7000]}"
                )
            context.append("Verified research tool results:\n" + "\n\n".join(source_blocks))
        user_content = message
        if context:
            user_content += "\n\n" + "\n\n".join(context)
        self.memory.add_message("user", message)
        messages = [*self.memory.recent_messages()[:-1], {"role": "user", "content": user_content}]
        try:
            answer = self._complete(messages)
        except (requests.RequestException, KeyError, ValueError) as exc:
            offline = self._offline_response(message, screen)
            if offline:
                answer = offline + f"\n\nAI provider unavailable: {exc}"
            else:
                answer = (
                    "I captured the request, but the configured AI provider is unavailable. "
                    f"Details: {exc}\n\nOpen Settings and choose Ollama or an OpenAI-compatible API."
                )
        self.memory.add_message("assistant", answer)
        return answer

    def _offline_response(self, message: str, screen: ScreenAnalysis | None) -> str:
        lowered = message.lower().strip()
        if "what website" in lowered:
            if screen and (screen.website or screen.window_title):
                return f"The active window is {screen.window_title}. Detected site: {screen.website or 'not identified'}."
            return "I could not identify an active browser window."
        if lowered.startswith(("calculate ", "what is ", "what's ")):
            expression = re.sub(r"^(calculate|what is|what's)\s+", "", lowered).rstrip("? ")
            try:
                return f"The result is {safe_calculate(expression)}."
            except (ValueError, ZeroDivisionError, SyntaxError):
                return ""
        if "scan" in lowered and screen:
            return screen.brief()
        return ""


def safe_calculate(expression: str) -> int | float:
    expression = expression.replace("^", "**").replace("×", "*").replace("÷", "/")
    if not re.fullmatch(r"[0-9+\-*/(). %*]+", expression):
        raise ValueError("Not a supported arithmetic expression.")
    operations: dict[type[Any], Any] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent is too large.")
            return operations[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in operations:
            return operations[type(node.op)](evaluate(node.operand))
        raise ValueError("Unsupported arithmetic expression.")

    return evaluate(ast.parse(expression, mode="eval"))
