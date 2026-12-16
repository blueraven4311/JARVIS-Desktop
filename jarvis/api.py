from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .service import AssistantService


class CommandRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)


class ActionsRequest(BaseModel):
    actions: list[dict[str, Any]]
    approved: bool = False


def create_api(service: AssistantService | None = None) -> FastAPI:
    assistant = service or AssistantService()
    api = FastAPI(title="JARVIS Local Backend", version="1.0.0")

    @api.get("/health")
    def health() -> dict[str, Any]:
        return {
            "online": True,
            "activity": assistant.activity,
            "paused": assistant.paused,
            "automation_active": assistant.automation.active,
        }

    @api.post("/scan")
    def scan() -> dict[str, Any]:
        return assistant.scan().to_dict()

    @api.post("/command")
    def command(request: CommandRequest) -> dict[str, Any]:
        result = assistant.command(request.message)
        if "scan" in result:
            result["scan"] = result["scan"].to_dict()
        if "sources" in result:
            result["sources"] = [source.to_dict() for source in result["sources"]]
        return result

    @api.post("/research")
    def research(request: ResearchRequest) -> list[dict[str, Any]]:
        return [source.to_dict() for source in assistant.research(request.query)]

    @api.post("/automation")
    def automation(request: ActionsRequest) -> dict[str, Any]:
        if not request.approved:
            raise HTTPException(status_code=409, detail="Set approved=true after reviewing the action sequence.")
        for action in request.actions:
            if action.get("type") == "click_text" and assistant._is_homework_control(str(action.get("text", ""))):
                raise HTTPException(status_code=403, detail="Assessed homework selection and submission are not automated.")
        return {"completed": assistant.automation.execute(request.actions)}

    @api.post("/stop")
    def stop() -> dict[str, str]:
        assistant.stop()
        return {"status": "stopped"}

    return api


app = create_api()
