import logging
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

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


@app.post("/api/process/upload", response_model=ProcessedDeck)
async def upload_and_process(file: UploadFile = File(...)) -> ProcessedDeck:
    if not file.filename or not file.filename.lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="Only .pptx files are supported")

    destination = settings.uploads_dir / Path(file.filename).name
    destination.write_bytes(await file.read())
    processed = await processor.process(destination)
    if ai_search is not None:
        try:
            ai_search.index_deck(processed)
        except Exception:
            logger.exception("Failed to index processed deck in Azure AI Search deck_id=%s", processed.id)
            raise HTTPException(status_code=502, detail="Deck processed locally, but Azure AI Search indexing failed")
    return processed


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
