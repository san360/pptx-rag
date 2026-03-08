import hashlib
import json
import logging
import re
from pathlib import Path

from models import Milestone, ProcessedDeck, ProjectStatus, RiskItem, SlideSummary, VisualAsset
from pptx_extractor import PptxExtractor
from slide_renderer import SlideRenderer
from visual_llm import VisualLLMEnricher


logger = logging.getLogger(__name__)


STATUS_PATTERNS: list[tuple[str, ProjectStatus]] = [
    ("at risk", "at-risk"),
    ("critical", "at-risk"),
    ("watch", "watch"),
    ("amber", "watch"),
    ("on track", "on-track"),
    ("green", "on-track"),
]


class ProcessingPipeline:
    def __init__(self, processed_dir: Path, assets_dir: Path, visual_enricher: VisualLLMEnricher):
        self.processed_dir = processed_dir
        self.assets_dir = assets_dir
        self.extractor = PptxExtractor()
        self.renderer = SlideRenderer()
        self.visual_enricher = visual_enricher
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)

    def process(self, pptx_path: Path) -> ProcessedDeck:
        extracted = self.extractor.extract(str(pptx_path))
        slides = extracted["slides"]
        visual_slides = [slide["slide_number"] for slide in slides if slide["visual_heavy"]]
        local_slides = [slide["slide_number"] for slide in slides if not slide["visual_heavy"]]
        logger.info(
            "Processing deck file_name=%s slide_count=%s visual_slide_count=%s local_slide_count=%s",
            pptx_path.name,
            len(slides),
            len(visual_slides),
            len(local_slides),
        )
        logger.info(
            "Slide routing file_name=%s local_text_extraction=%s llm_visual_analysis=%s",
            pptx_path.name,
            local_slides,
            visual_slides,
        )
        rendered_assets = self.renderer.render(pptx_path, visual_slides, self.assets_dir)

        slide_summaries: list[SlideSummary] = []
        milestones: list[Milestone] = []
        risks: list[RiskItem] = []
        full_text_parts: list[str] = []
        current_phase = None
        status = self._detect_status("\n".join(slide["all_text"] for slide in slides))
        technologies = set(extracted["technologies"])

        for slide in slides:
            full_text_parts.append(slide["all_text"])
            if current_phase is None:
                current_phase = self._extract_phase(slide["all_text"])

            milestones.extend(self._extract_milestones(slide["tables"], slide["slide_number"]))
            risks.extend(self._extract_risks(slide["tables"]))

            assets: list[VisualAsset] = []
            visual_analysis = None
            if slide["slide_number"] not in rendered_assets:
                logger.info(
                    "Local text extraction for slide slide_number=%s title=%r method=local_text text_chars=%s tables=%s charts=%s",
                    slide["slide_number"],
                    slide["title"],
                    len(slide["all_text"]),
                    len(slide["tables"]),
                    len(slide["charts"]),
                )
            if slide["slide_number"] in rendered_assets:
                asset_path = Path(rendered_assets[slide["slide_number"]])
                relative_path = str(asset_path.relative_to(self.processed_dir.parent))
                assets.append(
                    VisualAsset(
                        slide_number=slide["slide_number"],
                        kind="rendered-slide",
                        relative_path=relative_path,
                    )
                )
                insight = self.visual_enricher.analyze_slide(
                    asset_path,
                    slide["slide_number"],
                    slide["title"],
                    slide["all_text"],
                    slide["notes"],
                    slide["charts"],
                    slide["tables"],
                )
                visual_analysis = insight.summary
                milestones.extend(insight.milestones)
                risks.extend(insight.risks)
                technologies.update(technology.lower() for technology in insight.technologies if technology)

            summary = self._build_slide_summary(slide, visual_analysis)
            slide_summaries.append(
                SlideSummary(
                    slide_number=slide["slide_number"],
                    title=slide["title"],
                    summary=summary,
                    visual_analysis=visual_analysis,
                    notes=slide["notes"] or None,
                    visual_heavy=slide["visual_heavy"],
                    assets=assets,
                )
            )

        project_name = slides[0]["title"] if slides else pptx_path.stem
        project_summary = self._build_project_summary(slide_summaries)
        deck_id = hashlib.sha1(str(pptx_path).encode("utf-8")).hexdigest()[:12]

        deck = ProcessedDeck(
            id=deck_id,
            file_name=pptx_path.name,
            source_path=str(pptx_path),
            project_name=project_name,
            project_status=status,
            current_phase=current_phase,
            project_summary=project_summary,
            technologies=sorted(technologies),
            milestones=self._dedupe_models(milestones),
            risks=self._dedupe_models(risks),
            slide_summaries=slide_summaries,
            full_text="\n\n".join(part for part in full_text_parts if part),
        )

        target = self.processed_dir / f"{deck.id}.json"
        target.write_text(json.dumps(deck.model_dump(mode="json"), indent=2))
        logger.info(
            "Finished deck processing file_name=%s deck_id=%s milestone_count=%s risk_count=%s",
            pptx_path.name,
            deck.id,
            len(deck.milestones),
            len(deck.risks),
        )
        return deck

    def _build_slide_summary(self, slide: dict, visual_analysis: str | None = None) -> str:
        parts = [slide["title"]]
        if slide["text_blocks"]:
            parts.append(" ".join(slide["text_blocks"][:2]))
        if slide["tables"]:
            parts.append(f"{len(slide['tables'])} table(s) extracted")
        if slide["charts"]:
            parts.append(f"{len(slide['charts'])} chart(s) extracted")
        if slide["visual_heavy"]:
            parts.append("flagged for rendered visual review")
        if visual_analysis:
            parts.append(visual_analysis)
        return " | ".join(part for part in parts if part)

    def _build_project_summary(self, slide_summaries: list[SlideSummary]) -> str:
        headline = slide_summaries[0].title if slide_summaries else "Untitled project"
        supporting = "; ".join(summary.summary for summary in slide_summaries[1:4])
        return f"{headline}. {supporting}".strip()

    def _extract_phase(self, text: str) -> str | None:
        match = re.search(r"(phase\s+[0-9a-z]+[:\-]?\s+[^\n]+)", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None

    def _extract_milestones(self, tables: list[list[list[str]]], slide_number: int) -> list[Milestone]:
        milestones: list[Milestone] = []
        for table in tables:
            if not table:
                continue
            headers = [cell.strip().lower() for cell in table[0]]
            if not any("milestone" in header or "deliverable" in header for header in headers):
                continue

            header_map = {name: idx for idx, name in enumerate(headers)}
            for row in table[1:]:
                if not any(cell.strip() for cell in row):
                    continue
                milestones.append(
                    Milestone(
                        name=self._row_value(row, header_map, ["milestone", "deliverable", "name"]) or f"Slide {slide_number} milestone",
                        date=self._row_value(row, header_map, ["date", "target", "due", "quarter"]),
                        status=self._row_value(row, header_map, ["status", "rag", "health"]),
                        owner=self._row_value(row, header_map, ["owner", "lead"]),
                        description=self._row_value(row, header_map, ["description", "notes"]),
                    )
                )
        return milestones

    def _extract_risks(self, tables: list[list[list[str]]]) -> list[RiskItem]:
        risks: list[RiskItem] = []
        for table in tables:
            if not table:
                continue
            headers = [cell.strip().lower() for cell in table[0]]
            if not any("risk" in header for header in headers):
                continue

            header_map = {name: idx for idx, name in enumerate(headers)}
            for row in table[1:]:
                if not any(cell.strip() for cell in row):
                    continue
                description = self._row_value(row, header_map, ["risk", "description"])
                if not description:
                    continue
                risks.append(
                    RiskItem(
                        description=description,
                        severity=self._row_value(row, header_map, ["severity", "impact"]),
                        mitigation=self._row_value(row, header_map, ["mitigation", "response", "action"]),
                        owner=self._row_value(row, header_map, ["owner", "lead"]),
                    )
                )
        return risks

    def _row_value(self, row: list[str], header_map: dict[str, int], aliases: list[str]) -> str | None:
        for alias in aliases:
            for header, index in header_map.items():
                if alias in header and index < len(row):
                    value = row[index].strip()
                    if value:
                        return value
        return None

    def _detect_status(self, text: str) -> ProjectStatus:
        lowered = text.lower()
        summary_match = re.search(r"overall status:\s*([^\n\.]+)", lowered)
        if summary_match:
            declared_status = summary_match.group(1)
            for token, status in STATUS_PATTERNS:
                if token in declared_status:
                    return status
        for token, status in STATUS_PATTERNS:
            if token in lowered:
                return status
        return "unknown"

    def _dedupe_models(self, items: list):
        seen: set[str] = set()
        deduped = []
        for item in items:
            key = json.dumps(item.model_dump(mode="json"), sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped
