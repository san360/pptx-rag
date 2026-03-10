from typing import Literal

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
