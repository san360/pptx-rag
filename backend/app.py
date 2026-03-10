import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import StreamingResponse

from ai_search import AiSearchClient, local_search_to_hit
from config import settings
from models import ProcessedDeck, SearchResponse
from processor_client import ProcessorClient
from storage import ProjectStore


logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


app = FastAPI(title="PPTX RAG API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.processed_dir.mkdir(parents=True, exist_ok=True)

store = ProjectStore(settings.processed_dir)
processor = ProcessorClient(settings.processor_url)
ai_search = (
    AiSearchClient(
        search_endpoint=settings.azure_search_service_endpoint,
        search_admin_key=settings.azure_search_admin_key,
        index_name=settings.azure_search_index_name,
        openai_endpoint=settings.azure_ai_foundry_resource_endpoint,
        openai_api_key=settings.azure_openai_api_key,
        embedding_deployment=settings.azure_openai_embedding_deployment,
        chat_deployment=settings.azure_openai_chat_deployment,
    )
    if settings.ai_search_enabled
    else None
)

# --- In-memory event buffers for SSE streaming ---
_event_buffers: dict[str, list[dict]] = defaultdict(list)
_event_conditions: dict[str, asyncio.Event] = defaultdict(asyncio.Event)

app.mount("/files", StaticFiles(directory=settings.data_root), name="files")


@app.get("/")
async def root() -> dict[str, object]:
    return {
        "name": app.title,
        "version": app.version,
        "status": "ok",
        "links": {
            "health": "/health",
            "docs": "/docs",
            "projects": "/api/projects",
            "search": "/api/projects/search",
            "files": "/files",
        },
        "search_provider": "azure-ai-search" if ai_search else "local-file-store",
    }


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/projects", response_model=list[ProcessedDeck])
async def list_projects() -> list[ProcessedDeck]:
    return store.list_projects()


@app.get("/api/projects/search", response_model=SearchResponse)
async def search_projects(q: str = "") -> SearchResponse:
    if ai_search is not None:
        return ai_search.search_projects(q)

    results = store.search_projects(q)
    return SearchResponse(total=len(results), provider="local-file-store", items=[local_search_to_hit(deck) for deck in results])


@app.get("/api/projects/{deck_id}", response_model=ProcessedDeck)
async def get_project(deck_id: str) -> ProcessedDeck:
    project = store.load_project(deck_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.post("/api/process/upload")
async def upload_and_process(file: UploadFile = File(...)) -> dict:
    """Async upload — returns job_id immediately, processes in background."""
    if not file.filename or not file.filename.lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="Only .pptx files are supported")

    job_id = uuid.uuid4().hex[:12]
    destination = settings.uploads_dir / Path(file.filename).name
    destination.write_bytes(await file.read())

    # Emit initial job_created event
    _push_event(job_id, {
        "job_id": job_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "job_created",
        "data": {"file_name": file.filename, "slide_count": 0},
    })

    # Kick off background processing
    asyncio.create_task(_run_processing(job_id, destination))

    return {"job_id": job_id, "file_name": file.filename}


async def _run_processing(job_id: str, file_path: Path) -> None:
    """Background task: call processor with callback URL, then index."""
    callback_url = f"{settings.callback_base_url}/api/process/{job_id}/event"
    try:
        processed = await processor.process(
            file_path,
            job_id=job_id,
            callback_url=callback_url,
        )
        if ai_search is not None:
            try:
                succeeded, indexed_docs = ai_search.index_deck(processed)
                _push_event(job_id, {
                    "job_id": job_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "event": "ai_search_indexed",
                    "data": {
                        "documents": indexed_docs,
                        "succeeded": succeeded,
                        "total": len(indexed_docs),
                    },
                })
            except Exception:
                logger.exception("Failed to index deck in AI Search deck_id=%s", processed.id)

        _push_event(job_id, {
            "job_id": job_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "processing_result",
            "data": {"deck_id": processed.id, "success": True},
        })
    except Exception as exc:
        logger.exception("Background processing failed job_id=%s", job_id)
        _push_event(job_id, {
            "job_id": job_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "deck_error",
            "data": {"error": str(exc)},
        })
    finally:
        _push_event(job_id, {
            "job_id": job_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "__stream_end__",
            "data": {},
        })


@app.post("/api/process/{job_id}/event")
async def receive_event(job_id: str, request: Request) -> dict:
    """Callback endpoint — processor POSTs events here during processing."""
    event_data = await request.json()
    _push_event(job_id, event_data)
    return {"status": "ok"}


@app.get("/api/process/{job_id}/events")
async def stream_events(job_id: str) -> StreamingResponse:
    """SSE endpoint — streams events as they arrive for a given job."""
    async def event_generator():
        idx = 0
        while True:
            buf = _event_buffers.get(job_id, [])
            while idx < len(buf):
                evt = buf[idx]
                event_type = evt.get("event", "message")
                if event_type == "__stream_end__":
                    return
                yield f"event: {event_type}\ndata: {_json_dumps(evt)}\n\n"
                idx += 1
            # Wait for new events
            _event_conditions[job_id].clear()
            await _event_conditions[job_id].wait()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/process/{deck_id}/events/replay")
async def replay_events(deck_id: str) -> list[dict]:
    """Return the saved .events.jsonl for a previously processed deck."""
    import json
    log_path = settings.processed_dir / f"{deck_id}.events.jsonl"
    if not log_path.exists():
        raise HTTPException(status_code=404, detail="No event log for this deck")
    events = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def _push_event(job_id: str, event_data: dict) -> None:
    """Push an event into the buffer and wake up any SSE listeners."""
    _event_buffers[job_id].append(event_data)
    _event_conditions[job_id].set()


def _json_dumps(obj: dict) -> str:
    import json
    return json.dumps(obj)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
