from datetime import date
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = ROOT / "data" / "samples"


def rgb(hex_value: str):
    from pptx.dml.color import RGBColor

    return RGBColor.from_string(hex_value)


def set_run_font(paragraph, size: int = 20, bold: bool = False, color: str = "14231F"):
    if not paragraph.runs:
        paragraph.text = paragraph.text
    run = paragraph.runs[0]
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)


def add_title_slide(prs: Presentation, title: str, subtitle: str, accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    banner = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(0), Inches(0), Inches(13.33), Inches(1.35))
    banner.fill.solid()
    banner.fill.fore_color.rgb = rgb(accent)
    banner.line.color.rgb = rgb(accent)

    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(8.8), Inches(1.4))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 28, True, accent)

    subtitle_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.6), Inches(9.0), Inches(1.2))
    subtitle_frame = subtitle_box.text_frame
    subtitle_frame.text = subtitle
    set_run_font(subtitle_frame.paragraphs[0], 16, False, "32413C")


def add_bullets_slide(prs: Presentation, title: str, bullets: list[str], accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8), Inches(0.8))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 24, True, accent)

    body = slide.shapes.add_textbox(Inches(0.8), Inches(1.4), Inches(6.2), Inches(4.6))
    frame = body.text_frame
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = bullet
        paragraph.level = 0
        set_run_font(paragraph, 18, False, "25302B")


def add_timeline_slide(prs: Presentation, title: str, phases: list[tuple[str, str, float, float]], accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8), Inches(0.8))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 24, True, accent)

    axis = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(1.0), Inches(2.2), Inches(10.8), Inches(0.08))
    axis.fill.solid()
    axis.fill.fore_color.rgb = rgb("B8C4BC")
    axis.line.color.rgb = rgb("B8C4BC")

    for month_index, month in enumerate(["Jan", "Mar", "May", "Jul", "Sep", "Nov"]):
        month_box = slide.shapes.add_textbox(Inches(1.0 + month_index * 1.8), Inches(1.55), Inches(1.0), Inches(0.4))
        month_frame = month_box.text_frame
        month_frame.text = month
        set_run_font(month_frame.paragraphs[0], 12, True, "57645E")

    top = 2.6
    colors = [accent, "2C7DA0", "6D597A", "CA6702", "5F0F40"]
    for index, (label, status, start, span) in enumerate(phases):
        band = slide.shapes.add_shape(
            MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
            Inches(1.0 + start),
            Inches(top + index * 0.62),
            Inches(span),
            Inches(0.42),
        )
        band.fill.solid()
        band.fill.fore_color.rgb = rgb(colors[index % len(colors)])
        band.line.color.rgb = rgb(colors[index % len(colors)])
        text_frame = band.text_frame
        text_frame.text = f"{label} ({status})"
        paragraph = text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        set_run_font(paragraph, 12, True, "FFFDF7")


def add_table_slide(prs: Presentation, title: str, headers: list[str], rows: list[list[str]], accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8), Inches(0.8))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 24, True, accent)

    table = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(0.6), Inches(1.4), Inches(12.0), Inches(4.6)).table
    for column_index, header in enumerate(headers):
        cell = table.cell(0, column_index)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(accent)
        set_run_font(cell.text_frame.paragraphs[0], 13, True, "FFFDF7")

    for row_index, row in enumerate(rows, start=1):
        for column_index, value in enumerate(row):
            cell = table.cell(row_index, column_index)
            cell.text = value
            if row_index % 2 == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb("F4EDE2")
            set_run_font(cell.text_frame.paragraphs[0], 12, False, "1F2C27")


def add_chart_slide(prs: Presentation, title: str, categories: list[str], series_name: str, values: list[int], accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8), Inches(0.8))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 24, True, accent)

    chart_data = CategoryChartData()
    chart_data.categories = categories
    chart_data.add_series(series_name, values)

    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(0.8),
        Inches(1.4),
        Inches(6.0),
        Inches(4.0),
        chart_data,
    ).chart
    chart.value_axis.maximum_scale = max(values) + 10
    chart.chart_title.has_text_frame = True
    chart.chart_title.text_frame.text = series_name

    notes = slide.shapes.add_textbox(Inches(7.2), Inches(1.7), Inches(5.2), Inches(3.7))
    frame = notes.text_frame
    frame.text = "Visual callouts"
    set_run_font(frame.paragraphs[0], 18, True, accent)
    for bullet in [
        "The tallest bars represent dependencies that need architecture review.",
        "Values over 70 should be treated as watch items.",
        "Use this slide as the visual benchmark for chart extraction.",
    ]:
        paragraph = frame.add_paragraph()
        paragraph.text = bullet
        set_run_font(paragraph, 14, False, "25302B")


def add_architecture_slide(prs: Presentation, title: str, labels: list[str], accent: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8), Inches(0.8))
    title_frame = title_box.text_frame
    title_frame.text = title
    set_run_font(title_frame.paragraphs[0], 24, True, accent)

    positions = [(1.0, 1.8), (4.6, 1.8), (8.2, 1.8), (2.8, 4.1), (6.4, 4.1)]
    for (left, top), label in zip(positions, labels, strict=False):
        shape = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(2.4), Inches(0.85))
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb("F2C078")
        shape.line.color.rgb = rgb(accent)
        text_frame = shape.text_frame
        text_frame.text = label
        paragraph = text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        set_run_font(paragraph, 14, True, "6B2D00")

    connectors = [
        (2.2, 2.65, 4.6, 2.65),
        (5.8, 2.65, 8.2, 2.65),
        (5.0, 3.0, 4.0, 4.1),
        (7.0, 3.0, 7.6, 4.1),
    ]
    for x1, y1, x2, y2 in connectors:
        line = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        line.line.color.rgb = rgb(accent)
        line.line.width = Pt(2)


def build_deck(file_name: str, title: str, subtitle: str, accent: str, bullets: list[str], phases, milestones, risks, categories, values, architecture_labels):
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    add_title_slide(prs, title, subtitle, accent)
    add_bullets_slide(prs, "Executive summary", bullets, accent)
    add_timeline_slide(prs, "Program roadmap", phases, accent)
    add_table_slide(prs, "Milestone tracker", ["Milestone", "Date", "Status", "Owner", "Description"], milestones, accent)
    add_table_slide(prs, "Risk register", ["Risk", "Severity", "Mitigation", "Owner"], risks, accent)
    add_chart_slide(prs, "Delivery pressure index", categories, "Pressure", values, accent)
    add_architecture_slide(prs, "Architecture and workstream map", architecture_labels, accent)

    prs.save(SAMPLES_DIR / file_name)


def main():
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    build_deck(
        "phoenix-crm-consolidation.pptx",
        "Project Phoenix - CRM Consolidation",
        "Unify regional CRM stacks into a single operating model by Q4 2026.",
        "B54A14",
        [
            "Overall status: on track with governance approved and vendor shortlist locked.",
            "Current phase: Phase 2 - data model harmonization and process cutover design.",
            "Primary dependency is identity federation for sales tooling and partner portals.",
        ],
        [
            ("Discovery", "Complete", 0.2, 1.1),
            ("Data harmonization", "On track", 1.6, 1.8),
            ("Regional pilot", "Watch", 3.7, 1.4),
            ("Global rollout", "Planned", 5.4, 2.0),
        ],
        [
            ["Canonical customer model", "2026-04-18", "Green", "A. Singh", "Approved by global sales ops"],
            ["Partner portal cutover", "2026-Q3", "Amber", "M. Diaz", "Blocked on SSO federation"],
            ["North America go-live", "2026-10-06", "Green", "R. Patel", "Pilot pack ready"],
        ],
        [
            ["Legacy field mapping complexity", "High", "Lock the canonical schema and freeze custom fields", "Platform architect"],
            ["Change fatigue in sales org", "Medium", "Regional enablement sprints and shadow support", "Transformation lead"],
        ],
        ["Identity", "Data", "Migration", "Testing"],
        [46, 78, 62, 54],
        ["Sales Hub", "Integration API", "Data Quality", "Partner Portal", "Support Desk"],
    )

    build_deck(
        "atlas-data-lakehouse-program.pptx",
        "Project Atlas - Data Lakehouse Program",
        "Consolidate analytics estates into a governed lakehouse for finance, retail, and supply chain.",
        "0F766E",
        [
            "Overall status: watch due to procurement lead time on the observability platform.",
            "Current phase: Phase 3 - ingestion foundations with domain onboarding starting in May.",
            "Key deliverable is a shared semantic layer for executive reporting.",
        ],
        [
            ("Platform landing zone", "Complete", 0.4, 1.0),
            ("Ingestion framework", "On track", 1.6, 1.6),
            ("Domain onboarding", "Watch", 3.6, 1.7),
            ("BI migration", "Planned", 5.6, 1.6),
        ],
        [
            ["Metadata catalog live", "2026-05-10", "Green", "L. Brown", "Includes glossary and lineage"],
            ["Retail pipeline onboarding", "2026-06-14", "Amber", "T. Kim", "Waiting for source approvals"],
            ["Finance Power BI cutover", "2026-09-21", "Green", "J. Walker", "Executive dashboard pack signed off"],
        ],
        [
            ["Late source system contracts", "High", "Use staged adapters and temporary exports", "Program manager"],
            ["Model duplication across domains", "Medium", "Enforce review board for semantic models", "Chief data architect"],
        ],
        ["Landing zone", "Pipelines", "Catalog", "Domains"],
        [34, 71, 58, 76],
        ["Source Apps", "Ingestion", "Lakehouse", "Semantic Layer", "Executive BI"],
    )

    build_deck(
        "nimbus-mobile-banking-launch.pptx",
        "Project Nimbus - Mobile Banking Launch",
        "Launch the new consumer banking app across three markets with biometric onboarding.",
        "6D597A",
        [
            "Overall status: at risk because app-store certification remains unresolved in one market.",
            "Current phase: Phase 4 - release hardening and go-to-market readiness.",
            "Fraud controls and remote onboarding flows are the highest scrutiny workstreams.",
        ],
        [
            ("Core journeys", "Complete", 0.5, 1.1),
            ("Certification", "At risk", 2.0, 1.4),
            ("Pilot launch", "Watch", 3.9, 1.2),
            ("Regional release", "Planned", 5.5, 1.9),
        ],
        [
            ["Biometric onboarding", "2026-03-29", "Green", "D. Fischer", "KYC flows validated"],
            ["App store approval", "2026-04-18", "Red", "E. Novak", "Pending legal copy changes"],
            ["Launch campaign readiness", "2026-05-07", "Amber", "S. Lopez", "Creative assets in review"],
        ],
        [
            ["Certification rejection", "High", "Freeze UI copy and rerun compliance sign-off", "Product director"],
            ["Fraud false positives", "Medium", "Tune risk thresholds during pilot cohort", "Fraud lead"],
        ],
        ["Journeys", "Security", "Launch", "Support"],
        [52, 83, 67, 49],
        ["Mobile App", "Identity", "Fraud Engine", "Notifications", "Service Desk"],
    )

    build_deck(
        "helios-zero-trust-uplift.pptx",
        "Project Helios - Zero Trust Security Uplift",
        "Modernize identity, endpoint, and privileged access controls for the enterprise core.",
        "B42318",
        [
            "Overall status: watch with executive attention on privileged access workflows.",
            "Current phase: Phase 2 - identity posture and endpoint segmentation rollout.",
            "Target outcome is measurable reduction in standing privilege by fiscal year end.",
        ],
        [
            ("Identity baseline", "Complete", 0.3, 1.2),
            ("PAM rollout", "Watch", 1.8, 1.5),
            ("Endpoint segmentation", "On track", 3.7, 1.6),
            ("Supplier access controls", "Planned", 5.8, 1.5),
        ],
        [
            ["Privileged access pilot", "2026-05-02", "Amber", "K. Ahmed", "Approver model under redesign"],
            ["Conditional access expansion", "2026-06-11", "Green", "P. Zhou", "Wave 2 ready for rollout"],
            ["Endpoint segmentation complete", "2026-08-19", "Green", "R. Osei", "Coverage at 92 percent"],
        ],
        [
            ["Approver bottlenecks for PAM", "High", "Shift to role-based approval pools", "IAM lead"],
            ["Legacy endpoint incompatibility", "Medium", "Create exception path with compensating controls", "Endpoint architect"],
        ],
        ["Identity", "PAM", "Endpoint", "Supplier"],
        [41, 74, 63, 57],
        ["Identity", "PAM", "Policy Engine", "Endpoints", "Suppliers"],
    )

    build_deck(
        "orion-copilot-rollout.pptx",
        "Project Orion - Copilot Rollout",
        "Roll out internal copilots for service, engineering, and operations with governed prompt patterns.",
        "1D4ED8",
        [
            "Overall status: on track with service desk assistant already in controlled pilot.",
            "Current phase: Phase 3 - enterprise prompt operations and usage analytics.",
            "Critical decision is whether code review copilots move to broad release in Q3.",
        ],
        [
            ("Prompt library", "Complete", 0.2, 1.0),
            ("Guardrails", "On track", 1.5, 1.6),
            ("Pilot expansion", "Watch", 3.6, 1.7),
            ("Enterprise rollout", "Planned", 5.7, 1.7),
        ],
        [
            ["Prompt catalog v1", "2026-04-03", "Green", "N. Carter", "Approved for service and operations"],
            ["Code review copilot pilot", "2026-06-02", "Amber", "V. Rao", "Awaiting security review"],
            ["Usage analytics dashboard", "2026-07-15", "Green", "G. Murray", "Telemetry model aligned"],
        ],
        [
            ["Prompt leakage to public tools", "High", "Enforce network controls and monitored workspaces", "Security lead"],
            ["Low adoption in engineering", "Medium", "Target high-friction workflows first", "Adoption lead"],
        ],
        ["Guardrails", "Pilots", "Telemetry", "Adoption"],
        [28, 65, 57, 71],
        ["Users", "Copilot UX", "Prompt Hub", "Policy Layer", "Telemetry"],
    )

    today = date.today().isoformat()
    print(f"Generated sample decks in {SAMPLES_DIR} on {today}")


if __name__ == "__main__":
    main()
