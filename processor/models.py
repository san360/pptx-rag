from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


ProjectStatus = Literal["on-track", "watch", "at-risk", "unknown"]


class ProcessingEvent(BaseModel):
    job_id: str
    timestamp: datetime
    event: str
    data: dict[str, Any]


class EventEmitter(Protocol):
    """Callback protocol — pipeline calls this to emit events."""
    def emit(self, event: str, data: dict[str, Any]) -> None: ...


class NullEmitter:
    """No-op emitter used when no event listener is connected."""
    def emit(self, event: str, data: dict[str, Any]) -> None:
        pass


class CallbackEmitter:
    """Emitter that buffers events and optionally forwards to an HTTP callback."""

    def __init__(self, job_id: str, callback_url: str | None = None):
        self.job_id = job_id
        self.events: list[ProcessingEvent] = []
        self.callback_url = callback_url

    def emit(self, event: str, data: dict[str, Any]) -> None:
        import logging
        evt = ProcessingEvent(
            job_id=self.job_id,
            timestamp=datetime.now(timezone.utc),
            event=event,
            data=data,
        )
        self.events.append(evt)
        logging.getLogger(__name__).info("Event emitted job_id=%s event=%s", self.job_id, event)
        if self.callback_url:
            self._forward(evt)

    def _forward(self, evt: ProcessingEvent) -> None:
        import httpx
        try:
            httpx.post(
                self.callback_url,
                json=evt.model_dump(mode="json"),
                timeout=5.0,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).warning(
                "Failed to forward event job_id=%s event=%s", evt.job_id, evt.event, exc_info=True,
            )


class Milestone(BaseModel):
    name: str
    date: str | None = None
    status: str | None = None
    owner: str | None = None
    description: str | None = None


class RiskItem(BaseModel):
    description: str
    severity: str | None = None
    mitigation: str | None = None
    owner: str | None = None


class VisualAsset(BaseModel):
    slide_number: int
    kind: str
    relative_path: str


class SlideSummary(BaseModel):
    slide_number: int
    title: str
    summary: str
    visual_analysis: str | None = None
    notes: str | None = None
    visual_heavy: bool = False
    needs_llm: bool = False
    assets: list[VisualAsset] = Field(default_factory=list)


class ProcessedDeck(BaseModel):
    id: str
    file_name: str
    source_path: str
    project_name: str
    project_status: ProjectStatus = "unknown"
    current_phase: str | None = None
    project_summary: str
    technologies: list[str] = Field(default_factory=list)
    milestones: list[Milestone] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
    slide_summaries: list[SlideSummary] = Field(default_factory=list)
    full_text: str


class ProcessorRequest(BaseModel):
    file_path: str
    job_id: str | None = None
    callback_url: str | None = None
