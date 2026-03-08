import logging
from collections import Counter
from typing import Any

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

logger = logging.getLogger(__name__)


TECH_KEYWORDS = {
    "azure",
    "kubernetes",
    "terraform",
    "postgresql",
    "cosmos db",
    "react",
    "python",
    "fastapi",
    "redis",
    "event hub",
    "service bus",
    "spark",
    "databricks",
    "power bi",
    "openai",
}


class PptxExtractor:
    def extract(self, file_path: str) -> dict[str, Any]:
        presentation = Presentation(file_path)
        slides: list[dict[str, Any]] = []
        technologies: set[str] = set()

        for slide_number, slide in enumerate(presentation.slides, start=1):
            slide_payload = self._extract_slide(slide, slide_number)
            slides.append(slide_payload)
            technologies.update(self._extract_technologies(slide_payload["all_text"]))

        return {
            "slides": slides,
            "slide_count": len(slides),
            "technologies": sorted(technologies),
        }

    def _extract_slide(self, slide, slide_number: int) -> dict[str, Any]:
        title = ""
        if slide.shapes.title and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text.strip()

        text_blocks: list[str] = []
        tables: list[list[list[str]]] = []
        charts: list[dict[str, Any]] = []
        shape_types: list[str] = []
        image_count = 0
        chart_count = 0
        connector_count = 0

        for shape in slide.shapes:
            shape_type = str(shape.shape_type)
            shape_types.append(shape_type)

            if getattr(shape, "has_text_frame", False):
                text = "\n".join(
                    paragraph.text.strip()
                    for paragraph in shape.text_frame.paragraphs
                    if paragraph.text.strip()
                ).strip()
                if text:
                    text_blocks.append(text)

            if getattr(shape, "has_table", False):
                table_rows: list[list[str]] = []
                for row in shape.table.rows:
                    table_rows.append([cell.text.strip() for cell in row.cells])
                tables.append(table_rows)

            if getattr(shape, "has_chart", False):
                chart_count += 1
                charts.append(self._extract_chart(shape.chart))

            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                image_count += 1

            if shape.shape_type == MSO_SHAPE_TYPE.LINE:
                connector_count += 1

        notes = self._extract_notes(slide)
        all_text = "\n".join(filter(None, [title, *text_blocks, notes]))
        visual_heavy = bool(
            image_count
            or chart_count
            or connector_count >= 4
            or (len(shape_types) >= 8 and len(text_blocks) <= 3)
        )

        if not title and text_blocks:
            title = text_blocks[0].splitlines()[0].strip()

        if visual_heavy:
            reasons = []
            if image_count:
                reasons.append(f"images={image_count}")
            if chart_count:
                reasons.append(f"charts={chart_count}")
            if connector_count >= 4:
                reasons.append(f"connectors={connector_count}")
            if len(shape_types) >= 8 and len(text_blocks) <= 3:
                reasons.append(f"high_shape_low_text(shapes={len(shape_types)}, text_blocks={len(text_blocks)})")
            logger.info(
                "Slide classified as visual_heavy slide_number=%s title=%r reasons=[%s]",
                slide_number, title or f"Slide {slide_number}", ", ".join(reasons),
            )
        else:
            logger.info(
                "Slide classified as text_extractable slide_number=%s title=%r shapes=%s text_blocks=%s images=%s charts=%s connectors=%s",
                slide_number, title or f"Slide {slide_number}", len(shape_types), len(text_blocks), image_count, chart_count, connector_count,
            )

        return {
            "slide_number": slide_number,
            "title": title or f"Slide {slide_number}",
            "text_blocks": text_blocks,
            "tables": tables,
            "charts": charts,
            "notes": notes,
            "visual_heavy": visual_heavy,
            "shape_counts": Counter(shape_types),
            "all_text": all_text,
        }

    def _extract_chart(self, chart) -> dict[str, Any]:
        series_payload: list[dict[str, Any]] = []
        categories: list[str] = []

        try:
            plot = chart.plots[0]
            categories = [str(category.label) for category in plot.categories]
        except Exception:
            categories = []

        for series in chart.series:
            try:
                values = [float(value) if value is not None else None for value in series.values]
            except Exception:
                values = []
            series_payload.append({"name": series.name, "values": values})

        return {"categories": categories, "series": series_payload}

    def _extract_notes(self, slide) -> str:
        try:
            notes_frame = slide.notes_slide.notes_text_frame
            return "\n".join(
                paragraph.text.strip()
                for paragraph in notes_frame.paragraphs
                if paragraph.text.strip()
            )
        except Exception:
            return ""

    def _extract_technologies(self, text: str) -> set[str]:
        lowered = text.lower()
        return {keyword for keyword in TECH_KEYWORDS if keyword in lowered}
