import logging
import threading
import uuid
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from langgraph.types import Command
from pydantic import BaseModel, Field

from src.api.limits import LimitReached, RunLimits
from src.brief.notes import user_notes
from src.brief.render import render_markdown
from src.config import MAX_AGE_LIMIT_DAYS, MAX_PARALLEL_BATCHES, RECURSION_LIMIT, ROOT
from src.graph.builder import build_graph
from src.guards.grounding_judge import build_grounding_judge
from src.llm import get_resilient_model
from src.tracing import Tracer

logger = logging.getLogger(__name__)
PAGE = ROOT / "static" / "index.html"


class StartBody(BaseModel):
    request: str = Field(min_length=2, max_length=300)


class PlanDecision(BaseModel):
    action: Literal["approve", "edit"]
    title_variants: list[str] | None = Field(default=None, max_length=10)
    location: str | None = Field(default=None, max_length=100)
    max_age_days: int | None = Field(default=None, ge=1, le=MAX_AGE_LIMIT_DAYS)


class ResumeBody(BaseModel):
    thread_id: str = Field(max_length=64)
    answers: list[str] | None = Field(default=None, max_length=3)
    decision: PlanDecision | None = None


def default_graph():
    return build_graph(get_resilient_model(), guard_judge=build_grounding_judge())


def thread_config(thread_id):
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": RECURSION_LIMIT,
        "max_concurrency": MAX_PARALLEL_BATCHES,
    }


def client_ip(request):
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def present(thread_id, result):
    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        return {**payload, "thread_id": thread_id, "kind": payload["type"]}
    brief = result.get("brief")
    return {
        "thread_id": thread_id,
        "kind": "done",
        "status": result["status"],
        "message": result["message"],
        "brief": brief.model_dump() if brief else None,
        "markdown": render_markdown(brief) if brief else None,
        "notes": [] if brief else user_notes(result),
        "requests_used": result.get("requests_used", 0),
    }


def create_app(graph=None, limits=None):
    app = FastAPI(title="Talent Market Scout")
    limits = limits or RunLimits()
    holder = {"graph": graph}
    tracer = Tracer() if graph is None else None
    build_lock = threading.Lock()
    busy_lock = threading.Lock()
    busy = set()

    def get_graph():
        with build_lock:
            if holder["graph"] is None:
                holder["graph"] = default_graph()
            return holder["graph"]

    def run(thread_id, value):
        try:
            config = thread_config(thread_id)
            if tracer:
                result = tracer.invoke(get_graph(), value, config)
            else:
                result = get_graph().invoke(value, config)
        except Exception as error:
            logger.exception("Run failed")
            raise HTTPException(502, "The search failed partway. Start a new search.") from error
        return present(thread_id, result)

    @app.get("/")
    def page():
        return FileResponse(PAGE)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/start")
    def start(body: StartBody, request: Request):
        try:
            limits.register(client_ip(request))
        except LimitReached as error:
            raise HTTPException(429, str(error)) from error
        return run(str(uuid.uuid4()), {"raw_request": body.request.strip()})

    @app.post("/api/resume")
    def resume(body: ResumeBody):
        with busy_lock:
            if body.thread_id in busy:
                raise HTTPException(409, "This search is already running.")
            busy.add(body.thread_id)
        try:
            snapshot = get_graph().get_state(thread_config(body.thread_id))
            pending = [item for task in snapshot.tasks for item in task.interrupts]
            if not pending:
                raise HTTPException(404, "session_expired")
            if pending[0].value["type"] == "approve_plan":
                value = body.decision.model_dump(exclude_none=True) if body.decision else None
            else:
                value = body.answers
            if not value:
                raise HTTPException(422, "That reply doesn’t match the question being asked.")
            return run(body.thread_id, Command(resume=value))
        finally:
            with busy_lock:
                busy.discard(body.thread_id)

    return app


app = create_app()
