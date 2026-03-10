from typing import Any, Literal

from pydantic import BaseModel, Field


ProjectStatus = Literal["on-track", "watch", "at-risk", "unknown"]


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


class SearchHit(BaseModel):
    id: str
    deck_id: str
    file_name: str
    project_name: str
    project_status: ProjectStatus = "unknown"
    current_phase: str | None = None
    slide_number: int | None = None
    title: str
    citation: str
    content: str
    project_summary: str | None = None
    notes: str | None = None
    visual_analysis: str | None = None
    technologies: list[str] = Field(default_factory=list)
    milestone_names: list[str] = Field(default_factory=list)
    risk_descriptions: list[str] = Field(default_factory=list)
    rendered_asset_path: str | None = None
    source_path: str | None = None
    search_score: float | None = None
    reranker_score: float | None = None
    caption: str | None = None
    provider: str = "local-file-store"
    raw_document: dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    total: int
    provider: str
    answer: str | None = None
    items: list[SearchHit]
