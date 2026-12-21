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
from .personas import persona_prompt


class Brain:
    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self._cancel = threading.Event()
        self._request_lock = threading.Lock()

    def cancel(self) -> None:
        self._cancel.set()

    def _openai(self, messages: list[dict[str, str]], model: str | None = None) -> str:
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
                "model": model or settings.ai_model,
                "messages": messages,
                "temperature": 0.4,
                "max_tokens": 400 if model == settings.fast_model and settings.smart_routing else 1200,
            },
            timeout=(10, 120),
        )
        response.raise_for_status()
        payload = response.json()
        return payload["choices"][0]["message"]["content"].strip()

    def _ollama(self, messages: list[dict[str, str]], model: str | None = None) -> str:
        settings = config.settings
        base = settings.ai_base_url.rstrip("/").removesuffix("/v1")
        parts = []
        with requests.post(
            f"{base}/api/chat",
            json={
                "model": model or settings.ai_model,
                "messages": messages,
                "stream": True,
                "think": False,
                "options": {
                    "temperature": 0.4,
                    "num_predict": 400 if model == settings.fast_model and settings.smart_routing else 1200,
                    "num_ctx": 2048 if model == settings.fast_model and settings.smart_routing else 4096,
                },
            },
            timeout=(10, 180),
            stream=True,
        ) as response:
            response.raise_for_status()
            response.encoding = "utf-8"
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

    def _complete(
        self,
        messages: list[dict[str, str]],
        remember: bool = True,
        tutor: bool = False,
        fast: bool = False,
    ) -> str:
        with self._request_lock:
            self._cancel.clear()
            provider = config.settings.ai_provider.lower()
            fast_model_available = provider == "ollama" or config.settings.fast_model != "llama3.2:3b"
            use_fast = (
                fast
                and config.settings.smart_routing
                and bool(config.settings.fast_model.strip())
                and fast_model_available
            )
            model = config.settings.fast_model if use_fast else config.settings.ai_model
            full = [
                {"role": "system", "content": persona_prompt(config.settings.persona, tutor=tutor)},
                *messages,
            ]
            if provider == "ollama":
                return self._ollama(full, model=model)
            if provider in {"openai", "openai-compatible", "custom"}:
                return self._openai(full, model=model)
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
        tutor_mode: str = "",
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
        if tutor_mode:
            user_content = f"Tutor approach for this turn: {tutor_mode}.\nLearner message: {message}"
        if context:
            user_content += "\n\n" + "\n\n".join(context)
        self.memory.add_message("user", message)
        messages = [*self.memory.recent_messages()[:-1], {"role": "user", "content": user_content}]
        try:
            fast = not screen and not sources and not tutor_mode
            if fast and config.settings.smart_routing:
                messages = messages[-8:]
            answer = self._complete(
                messages,
                tutor=bool(tutor_mode),
                fast=fast,
            )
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
