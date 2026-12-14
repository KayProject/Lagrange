"""HTTP API for compliance teams. Run: uv run uvicorn lagrange.api:app --port 8600"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from selfgraph import NotFoundError, ValidationError

from . import config
from .ingest import open_graph
from .pipeline import Lagrange
from .service import Refusal, Service

WEB = config.ROOT / "web" / "out"


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with open_graph("legal") as graphs:
        answerer = None
        if config.NVIDIA_API_KEY:
            from .llm import Client

            answerer = Lagrange(Client(), graphs, "legal")
        service = Service(graphs, "legal", answerer)
        await service.load()
        app.state.service = service
        readiness = asyncio.create_task(service.check_readiness())
        yield
        readiness.cancel()


app = FastAPI(title="Lagrange", version="0.1.0", lifespan=lifespan,
              description="What a UK law said on any date, what changed between two dates, and who changed it.")


def svc(request: Request) -> Service:
    return request.app.state.service


@app.exception_handler(Refusal)
async def _refusal(_: Request, exc: Refusal):
    return JSONResponse(exc.payload)


@app.exception_handler(NotFoundError)
async def _missing(_: Request, exc: NotFoundError):
    return JSONResponse({"error": str(exc)}, status_code=404)


@app.exception_handler(ValidationError)
async def _invalid(_: Request, exc: ValidationError):
    return JSONResponse({"error": str(exc)}, status_code=422)


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class ReviewBody(BaseModel):
    team: str = Field(min_length=1, max_length=80)
    law: str
    reviewed_on: date
    note: str | None = Field(default=None, max_length=2000)


class WatchBody(BaseModel):
    team: str = Field(min_length=1, max_length=80)
    law: str


class CertifyBody(BaseModel):
    by: str = Field(min_length=1, max_length=80)


@app.get("/api/health")
async def health(request: Request):
    return await svc(request).health()


@app.get("/api/laws")
async def laws(request: Request):
    return svc(request).laws()


@app.get("/api/laws/{law}/timeline")
async def timeline(request: Request, law: str):
    return await svc(request).timeline(law)


@app.get("/api/laws/{law}/wording")
async def wording(request: Request, law: str, on: date = Query(alias="date"), provision: str | None = None):
    return await svc(request).wording(law, on, provision)


@app.get("/api/laws/{law}/provisions/{ref}/history")
async def history(request: Request, law: str, ref: str):
    return await svc(request).history(law, ref)


@app.get("/api/laws/{law}/compare")
async def compare(request: Request, law: str, since: date = Query(alias="from"), until: date = Query(alias="to")):
    return await svc(request).compare(law, since, until)


@app.get("/api/laws/{law}/since-review")
async def since_review(request: Request, law: str, team: str, today: date | None = None):
    return await svc(request).since_review(team, law, today)


@app.post("/api/reviews")
async def record_review(request: Request, body: ReviewBody):
    return await svc(request).record_review(body.team, body.law, body.reviewed_on, body.note)


@app.get("/api/reviews")
async def reviews(request: Request, team: str, law: str | None = None):
    return await svc(request).reviews(team, law)


@app.post("/api/watchlist")
async def watch(request: Request, body: WatchBody):
    return await svc(request).watch(body.team, body.law)


@app.get("/api/watchlist")
async def watchlist(request: Request, team: str):
    return await svc(request).watchlist(team)


@app.post("/api/changes/{relation_id}/certify")
async def certify(request: Request, relation_id: str, body: CertifyBody):
    return await svc(request).certify(relation_id, body.by)


@app.delete("/api/changes/{relation_id}/certify")
async def uncertify(request: Request, relation_id: str):
    return await svc(request).uncertify(relation_id)


@app.get("/api/instruments/{instrument_id}/impact")
async def impact(request: Request, instrument_id: str):
    return await svc(request).instrument_impact(instrument_id)


@app.post("/api/ask")
async def ask(request: Request, body: AskBody):
    service = svc(request)
    if service.answerer is None:
        raise HTTPException(503, "No model key is configured, so free-text questions are off.")
    return await service.ask(body.question)


if WEB.exists():
    app.mount("/_next", StaticFiles(directory=WEB / "_next"), name="next")

    @app.get("/{path:path}", include_in_schema=False)
    async def web(path: str):
        for target in (WEB / path, WEB / f"{path.rstrip('/')}.html"):
            if path and target.is_file() and WEB in target.resolve().parents:
                return FileResponse(target)
        if path:
            return FileResponse(WEB / "404.html", status_code=404)
        return FileResponse(WEB / "index.html")
