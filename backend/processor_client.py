from pathlib import Path

import httpx

from models import ProcessedDeck, ProcessorRequest


class ProcessorClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    async def process(
        self,
        file_path: Path,
        job_id: str | None = None,
        callback_url: str | None = None,
    ) -> ProcessedDeck:
        payload = ProcessorRequest(
            file_path=str(file_path),
            job_id=job_id,
            callback_url=callback_url,
        )
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(f"{self.base_url}/process", json=payload.model_dump())
            response.raise_for_status()
            return ProcessedDeck.model_validate(response.json())
