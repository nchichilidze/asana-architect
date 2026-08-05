"""FastAPI app: chat UI + generate API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asana_architect.service import GenerateError, ensure_seeded, generate_from_prompt

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_seeded()
    yield


app = FastAPI(
    title="Asana Architect",
    description="Agent-assisted yoga sequence builder",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1)


class GenerateResponse(BaseModel):
    provider: str
    intent: dict
    sequence: str


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/generate", response_model=GenerateResponse)
def api_generate(body: GenerateRequest) -> GenerateResponse:
    try:
        result = generate_from_prompt(body.prompt)
    except GenerateError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return GenerateResponse(
        provider=result.provider,
        intent=result.intent.model_dump(),
        sequence=result.sequence,
    )
