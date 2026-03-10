import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException

from config import settings
from models import CallbackEmitter, NullEmitter, ProcessedDeck, ProcessorRequest
from pipeline import ProcessingPipeline
from llm_enricher import LLMConfigurationError, LLMEnricher


logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.processed_dir.mkdir(parents=True, exist_ok=True)
settings.assets_dir.mkdir(parents=True, exist_ok=True)

try:
    pipeline = ProcessingPipeline(
        settings.processed_dir,
        settings.assets_dir,
        LLMEnricher(
            endpoint=settings.azure_ai_foundry_resource_endpoint,
            deployment=settings.azure_openai_chat_deployment,
            api_key=settings.azure_openai_api_key,
        ),
    )
except LLMConfigurationError as error:
    raise RuntimeError(str(error)) from error

app = FastAPI(title="PPTX RAG Processor", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/process", response_model=ProcessedDeck)
async def process_deck(request: ProcessorRequest) -> ProcessedDeck:
    pptx_path = Path(request.file_path)
    if not pptx_path.exists():
        raise HTTPException(status_code=404, detail="Input file not found")
    if pptx_path.suffix.lower() != ".pptx":
        raise HTTPException(status_code=400, detail="Only .pptx files are supported")

    job_id = request.job_id or uuid.uuid4().hex[:12]
    if request.callback_url:
        emitter = CallbackEmitter(job_id=job_id, callback_url=request.callback_url)
    else:
        emitter = NullEmitter()

    return pipeline.process(pptx_path, emitter=emitter)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.processor_host, port=settings.processor_port)
