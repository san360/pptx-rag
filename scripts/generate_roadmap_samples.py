"""Generate diverse roadmap sample PPTX decks across non-IT domains.

Each deck uses a distinct visual style inspired by common roadmap infographic templates:
  1. Serpentine steps  – Healthcare EMR Unification
  2. Boulevard pins    – Smart Campus Development (Construction)
  3. Arrow timeline    – Global Cold Chain Optimization (Logistics)
  4. Winding zigzag    – Offshore Wind Farm Network (Renewable Energy)
  5. Vertical highway  – National Digital Learning Platform (Education)

All projects use status=watch for portfolio filtering exercises.
The underlying data model matches the existing ProcessedDeck schema so the
search index does NOT need to be rebuilt.
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = ROOT / "data" / "samples"


# ── Colour helpers ──────────────────────────────────────────────────────────

def rgb(hex_value: str) -> RGBColor:
    return RGBColor.from_string(hex_value)


ROAD_DARK = "4A4A4A"
ROAD_MEDIUM = "78909C"
ROAD_LIGHT = "B0BEC5"
WHITE = "FFFFFF"


# ── Text helpers ────────────────────────────────────────────────────────────

def _font(paragraph, size: int = 14, bold: bool = False, color: str = "333333"):
    """Apply font styling to a paragraph (creates a run if needed)."""
    if not paragraph.runs:
        paragraph.text = paragraph.text
    run = paragraph.runs[0]
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)


def _textbox(slide, left, top, width, height, text,
             size=14, bold=False, color="333333", align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height),
    )
    box.text_frame.word_wrap = True
    box.text_frame.text = text
    _font(box.text_frame.paragraphs[0], size, bold, color)
    box.text_frame.paragraphs[0].alignment = align
    return box


def _shape(slide, shape_type, left, top, width, height, fill_hex,
           text=None, text_size=12, text_bold=False, text_color="FFFFFF",
           text_align=PP_ALIGN.CENTER):
    """Add a filled shape with optional centred text."""
    shp = slide.shapes.add_shape(
        shape_type, Inches(left), Inches(top), Inches(width), Inches(height),
    )
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill_hex)
    shp.line.color.rgb = rgb(fill_hex)
    if text is not None:
        shp.text_frame.text = str(text)
        shp.text_frame.paragraphs[0].alignment = text_align
        _font(shp.text_frame.paragraphs[0], text_size, text_bold, text_color)
    return shp


# ── Shared slide builders ──────────────────────────────────────────────────

def _add_title_slide(prs, title, subtitle, accent, domain):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE, 0, 0, 13.33, 1.4, accent)
    _textbox(slide, 0.8, 0.3, 9, 0.9, domain.upper(),
             14, True, WHITE)
    _textbox(slide, 0.8, 1.7, 10, 1.2, title, 30, True, accent)
    _textbox(slide, 0.8, 3.0, 10, 1, subtitle, 16, False, "555555")

    # slide notes carry structured metadata for the processor
    notes = slide.notes_slide.notes_text_frame
    notes.text = (
        f"Project: {title}\n"
        f"Domain: {domain}\n"
        f"Status: watch\n"
        f"Summary: {subtitle}"
    )


def _add_bullets_slide(prs, title, bullets, accent):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.4, 10, 0.8, title, 24, True, accent)
    body = slide.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11), Inches(5))
    tf = body.text_frame
    tf.word_wrap = True
    for i, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"\u2022  {bullet}"
        _font(p, 16, False, "333333")
        p.space_after = Pt(12)


def _add_table_slide(prs, title, headers, rows, accent):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.4, 10, 0.8, title, 24, True, accent)
    tbl = slide.shapes.add_table(
        len(rows) + 1, len(headers),
        Inches(0.6), Inches(1.5), Inches(12), Inches(4.5),
    ).table
    for ci, h in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.text = h
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(accent)
        _font(cell.text_frame.paragraphs[0], 13, True, WHITE)
    for ri, row in enumerate(rows, 1):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.text = val
            if ri % 2 == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb("F0F0F0")
            _font(cell.text_frame.paragraphs[0], 12, False, "333333")

    # notes mirror table content for text extraction fallback
    notes = slide.notes_slide.notes_text_frame
    lines = [" | ".join(headers)]
    for row in rows:
        lines.append(" | ".join(row))
    notes.text = "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# STYLE 1 — Serpentine S-Curve Road  (inspired by attached Image 1 & PDF)
# ═══════════════════════════════════════════════════════════════════════════

def _add_serpentine_roadmap(prs, title, waypoints, accent):
    """
    waypoints: [(number, label, description, color_hex), ...]
    Creates alternating left/right road segments with numbered circles.
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.15, 10, 0.6, title, 26, True, accent)

    n = len(waypoints)
    road_w = 4.5
    seg_h = 0.38
    v_gap = 0.95
    start_y = 1.2
    center = 6.66

    for i, (num, label, desc, color) in enumerate(waypoints):
        y = start_y + i * (seg_h + v_gap)
        # alternate left / right offset
        offset = -0.6 if i % 2 == 0 else 0.6
        rx = center - road_w / 2 + offset

        # road segment
        _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
               rx, y, road_w, seg_h, ROAD_DARK)

        # white dashes on road
        for frac in (0.25, 0.45, 0.65):
            _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                   rx + road_w * frac, y + 0.12, 0.35, 0.12, WHITE)

        # vertical connector to next segment
        if i < n - 1:
            conn_x = center + (1.2 if i % 2 == 0 else -1.2)
            _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
                   conn_x - 0.17, y + seg_h, 0.34, v_gap, ROAD_DARK)

        # numbered circle waypoint
        cr = 0.28
        if i % 2 == 0:
            cx = rx - 0.9
        else:
            cx = rx + road_w + 0.9
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               cx - cr, y + seg_h / 2 - cr, cr * 2, cr * 2,
               color, text=f"{num:02d}", text_size=13, text_bold=True)

        # label + description
        lx = (cx - 3.2) if i % 2 == 0 else (cx + 0.5)
        _textbox(slide, lx, y - 0.18, 2.8, 0.35, label, 14, True, accent)
        _textbox(slide, lx, y + 0.16, 2.8, 0.55, desc, 10, False, "666666")

    # notes
    notes = slide.notes_slide.notes_text_frame
    notes.text = "Roadmap phases:\n" + "\n".join(
        f"{num}. {label} — {desc}" for num, label, desc, _ in waypoints
    )


# ═══════════════════════════════════════════════════════════════════════════
# STYLE 2 — Boulevard Road with Pin Markers  (inspired by attached Image 2)
# ═══════════════════════════════════════════════════════════════════════════

def _add_boulevard_roadmap(prs, title, waypoints, accent):
    """
    waypoints: [(label, description, icon_char, color_hex), ...]
    Wide horizontal road with coloured pin markers standing above.
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.15, 10, 0.6, title, 26, True, accent)

    road_y = 4.8
    road_h = 2.0

    # road body
    _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
           0, road_y, 13.33, road_h, ROAD_DARK)

    # white border stripes
    for dy in (0, road_h - 0.06):
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               0, road_y + dy, 13.33, 0.06, WHITE)

    # dashed center line
    for dx in range(7):
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               1.0 + dx * 1.7, road_y + road_h / 2 - 0.04, 0.9, 0.08, WHITE)

    n = len(waypoints)
    spacing = 10.5 / n
    start_x = 1.8

    for i, (label, desc, icon, color) in enumerate(waypoints):
        cx = start_x + i * spacing

        # pin stalk
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               cx - 0.035, road_y - 2.0, 0.07, 2.0, color)

        # pin head (circle with icon)
        pr = 0.38
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               cx - pr, road_y - 2.0 - pr * 2, pr * 2, pr * 2,
               color, text=icon, text_size=16, text_bold=True)

        # small dot on road surface
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               cx - 0.08, road_y - 0.08, 0.16, 0.16, color)

        # label + description above the road
        _textbox(slide, cx - 1.3, 0.9, 2.6, 0.4, label,
                 15, True, accent, PP_ALIGN.CENTER)
        _textbox(slide, cx - 1.3, 1.3, 2.6, 0.8, desc,
                 10, False, "666666", PP_ALIGN.CENTER)

    notes = slide.notes_slide.notes_text_frame
    notes.text = "Roadmap phases:\n" + "\n".join(
        f"- {label}: {desc}" for label, desc, _, _ in waypoints
    )


# ═══════════════════════════════════════════════════════════════════════════
# STYLE 3 — Horizontal Arrow Timeline  (inspired by attached Image 3)
# ═══════════════════════════════════════════════════════════════════════════

def _add_arrow_roadmap(prs, title, waypoints, accent):
    """
    waypoints: [(number, label, description, color_hex), ...]
    Horizontal arrow bar with coloured pin markers.
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.15, 10, 0.6, title, 26, True, accent)

    road_y = 4.5
    road_h = 0.7

    # road body
    _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
           0.3, road_y, 11.2, road_h, ROAD_LIGHT)

    # dark top border
    _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
           0.3, road_y - 0.07, 12.4, 0.07, "263238")

    # arrow head
    _shape(slide, MSO_AUTO_SHAPE_TYPE.CHEVRON,
           11.2, road_y - 0.25, 1.6, road_h + 0.5, ROAD_LIGHT)

    # dashed center line
    for dx in range(8):
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               0.9 + dx * 1.35, road_y + road_h / 2 - 0.04, 0.7, 0.08, WHITE)

    n = len(waypoints)
    spacing = 10.0 / n

    for i, (num, label, desc, color) in enumerate(waypoints):
        cx = 1.5 + i * spacing

        # pin stem
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               cx - 0.025, road_y - 0.7, 0.05, 0.7, color)

        # pin head circle
        pr = 0.42
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               cx - pr, road_y - 0.7 - pr * 2, pr * 2, pr * 2,
               color, text=f"{num:02d}", text_size=17, text_bold=True)

        # label + description
        _textbox(slide, cx - 1.2, 1.1, 2.4, 0.4, label,
                 15, True, accent, PP_ALIGN.CENTER)
        _textbox(slide, cx - 1.2, 1.5, 2.4, 0.8, desc,
                 10, False, "666666", PP_ALIGN.CENTER)

    notes = slide.notes_slide.notes_text_frame
    notes.text = "Roadmap phases:\n" + "\n".join(
        f"{num}. {label} — {desc}" for num, label, desc, _ in waypoints
    )


# ═══════════════════════════════════════════════════════════════════════════
# STYLE 4 — Winding Zigzag Path  (inspired by attached Image 4)
# ═══════════════════════════════════════════════════════════════════════════

def _add_zigzag_roadmap(prs, title, subtitle, waypoints, accent):
    """
    waypoints: [(label, color_hex), ...]
    Zigzag road pattern with location-pin markers and coloured labels.
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.15, 10, 0.6, title, 26, True, accent)
    _textbox(slide, 0.6, 0.75, 11.5, 0.55, subtitle, 11, False, "555555")

    road_color = "90A4AE"

    # horizontal road segments (alternating heights)
    h_segs = [
        (0.5, 2.6, 4.0),
        (3.5, 4.5, 4.0),
        (6.5, 2.6, 4.0),
        (9.5, 4.5, 3.3),
    ]
    for sx, sy, sw in h_segs:
        _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
               sx, sy, sw, 0.45, road_color)
        for frac in (0.2, 0.45, 0.7):
            _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                   sx + sw * frac - 0.15, sy + 0.15, 0.3, 0.12, WHITE)

    # vertical connectors between segments
    v_segs = [
        (4.0, 3.05, 1.45),
        (7.0, 3.05, 1.45),
        (10.0, 3.05, 1.45),
    ]
    for vx, vy, vh in v_segs:
        _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
               vx - 0.14, vy, 0.28, vh, road_color)

    # waypoint positions along the path
    pin_positions = [
        (2.2, 2.1),
        (5.2, 4.0),
        (4.0, 3.5),
        (8.4, 2.1),
        (11.0, 4.0),
    ]

    for i, (label, color) in enumerate(waypoints[:len(pin_positions)]):
        px, py = pin_positions[i]

        # dark outer pin
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               px - 0.22, py - 0.22, 0.44, 0.44, "37474F")

        # inner coloured dot
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               px - 0.09, py - 0.09, 0.18, 0.18, color)

        # coloured label above pin
        _textbox(slide, px - 1.0, py - 0.65, 2.0, 0.35, label,
                 13, True, color, PP_ALIGN.CENTER)

    notes = slide.notes_slide.notes_text_frame
    notes.text = "Roadmap waypoints:\n" + "\n".join(
        f"- {label}" for label, _ in waypoints
    )


# ═══════════════════════════════════════════════════════════════════════════
# STYLE 5 — Vertical Highway with Badge Labels  (inspired by attached Image 5)
# ═══════════════════════════════════════════════════════════════════════════

def _add_vertical_roadmap(prs, title, waypoints, accent):
    """
    waypoints: [(label, description, color_hex), ...]
    Vertical road with horizontal connector lines to coloured badges.
    """
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _textbox(slide, 0.6, 0.15, 10, 0.6, title, 26, True, accent)

    road_x = 8.8
    road_w = 1.2
    road_top = 0.8
    road_h = 6.2

    # vertical road
    _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
           road_x, road_top, road_w, road_h, ROAD_MEDIUM)

    # dashed white center line
    for frac in (0.08, 0.22, 0.36, 0.50, 0.64, 0.78, 0.92):
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               road_x + road_w / 2 - 0.04, road_top + road_h * frac,
               0.08, 0.35, WHITE)

    # grey side borders
    for dx in (0, road_w - 0.06):
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               road_x + dx, road_top, 0.06, road_h, "546E7A")

    n = len(waypoints)
    spacing = (road_h - 0.6) / n

    for i, (label, desc, color) in enumerate(waypoints):
        wy = road_top + 0.5 + i * spacing

        # horizontal connector line
        _shape(slide, MSO_AUTO_SHAPE_TYPE.RECTANGLE,
               4.8, wy + 0.17, road_x - 4.8, 0.04, color)

        # connector dot on road
        _shape(slide, MSO_AUTO_SHAPE_TYPE.OVAL,
               road_x - 0.12, wy + 0.06, 0.26, 0.26, color)

        # coloured badge
        badge = _shape(slide, MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
                       2.2, wy - 0.02, 2.4, 0.44, color,
                       text=label, text_size=13, text_bold=True)

        # description
        _textbox(slide, 1.0, wy + 0.48, 3.8, 0.5, desc, 10, False, "666666")

    notes = slide.notes_slide.notes_text_frame
    notes.text = "Roadmap phases:\n" + "\n".join(
        f"- {label}: {desc}" for label, desc, _ in waypoints
    )


# ═══════════════════════════════════════════════════════════════════════════
# PROJECT DATA — five non-IT domains, all status=watch
# ═══════════════════════════════════════════════════════════════════════════

PROJECTS = [
    # ── 1. Healthcare — Serpentine S-Curve ─────────────────────────────────
    {
        "file_name": "healthcare-emr-unification.pptx",
        "title": "Regional Hospital EMR Unification",
        "subtitle": (
            "Consolidate 12 regional hospitals onto a unified electronic "
            "medical records platform with HL7 FHIR interoperability."
        ),
        "accent": "1565C0",
        "domain": "Healthcare",
        "status": "watch",
        "current_phase": "Phase 3 — integration testing and clinical workflow validation",
        "technologies": [
            "HL7 FHIR", "Epic Systems", "Cerner Millennium",
            "Azure Health Data Services", "HIPAA", "Telehealth",
        ],
        "bullets": [
            "Overall status: watch — vendor integration delays impacting pilot timeline.",
            "Current phase: Phase 3 — integration testing and clinical workflow validation.",
            "HIPAA compliance audit must pass before any patient data migration begins.",
            "Key dependency: HL7 FHIR adapter certification from three legacy EMR vendors.",
            "Budget utilization at 68% with procurement variance on radiology module.",
        ],
        "roadmap_style": "serpentine",
        "waypoints": [
            (1, "Assessment", "Hospital readiness audits and legacy system inventory", "4285F4"),
            (2, "Data Migration", "Patient record ETL pipelines and data quality checks", "34A853"),
            (3, "Integration", "HL7 FHIR adapter deployment and interoperability testing", "EA4335"),
            (4, "Clinical Pilot", "Go-live in two pilot hospitals with shadow operations", "FBBC04"),
            (5, "Full Rollout", "Phased activation across all 12 regional facilities", "7B1FA2"),
        ],
        "milestones": [
            ["Legacy data audit complete", "2026-04-15", "Green", "Dr. R. Patel", "All 12 hospitals inventoried"],
            ["FHIR adapter certification", "2026-06-01", "Amber", "T. Nakamura", "Two of three vendors certified"],
            ["Pilot hospital go-live", "2026-08-20", "Amber", "S. Okonkwo", "Pending final compliance review"],
            ["Full platform rollout", "2026-12-01", "Red", "M. Hassan", "Timeline at risk from integration delays"],
        ],
        "risks": [
            ["Vendor integration delays", "High", "Parallel certification tracks with backup adapters", "Integration lead"],
            ["Clinical workflow disruption", "High", "Shadow operation period with rollback capability", "Clinical director"],
            ["HIPAA compliance gap", "Medium", "Pre-migration audit with external assessor", "Compliance officer"],
            ["Staff training adoption", "Medium", "Role-based microlearning modules and floor support", "Training coordinator"],
        ],
    },
    # ── 2. Construction — Boulevard Pins ──────────────────────────────────
    {
        "file_name": "smart-campus-development.pptx",
        "title": "Smart Campus Development Program",
        "subtitle": (
            "Build a mixed-use smart campus with IoT-integrated facilities, "
            "sustainable energy, and digital twin operations management."
        ),
        "accent": "E65100",
        "domain": "Construction",
        "status": "watch",
        "current_phase": "Phase 2 — foundation work and IoT sensor network design",
        "technologies": [
            "BIM", "Siemens MindSphere", "IoT Sensors",
            "HVAC Automation", "LEED Platinum", "Digital Twin",
        ],
        "bullets": [
            "Overall status: watch — structural permitting delay impacting foundation timeline.",
            "Current phase: Phase 2 — foundation work and IoT sensor network design.",
            "Digital twin platform selection completed; Siemens MindSphere selected.",
            "Sustainability target: LEED Platinum certification with net-zero operational carbon.",
            "Budget allocation: USD 340M across five construction phases over 36 months.",
        ],
        "roadmap_style": "boulevard",
        "waypoints": [
            ("Site Prep", "Demolition, grading, and utility relocation", "SP", "4285F4"),
            ("Foundation", "Structural piling and reinforced concrete pours", "FD", "FBBC04"),
            ("Structure", "Steel frame erection and facade installation", "ST", "EA4335"),
            ("Systems", "HVAC, electrical, IoT sensor network deployment", "SY", "34A853"),
        ],
        "milestones": [
            ["Demolition complete", "2026-03-30", "Green", "J. Carpenter", "Site cleared and graded"],
            ["Foundation piling complete", "2026-07-15", "Amber", "A. Rodriguez", "Delayed by permit review"],
            ["Steel frame topped out", "2027-02-28", "Green", "K. Larsson", "On track for schedule"],
            ["IoT network commissioned", "2027-08-10", "Green", "P. Gupta", "Sensor mesh validated"],
            ["Certificate of occupancy", "2028-01-15", "Red", "M. Fontaine", "Dependent on permitting chain"],
        ],
        "risks": [
            ["Structural permit delays", "High", "Engage expedited review with municipal authority", "Permit manager"],
            ["Supply chain for steel members", "High", "Dual-source procurement with 6-month buffer", "Procurement lead"],
            ["IoT integration complexity", "Medium", "Phased commissioning with isolated network testing", "IoT architect"],
            ["Weather impact on schedule", "Medium", "Weather contingency buffer in critical path", "Project director"],
        ],
    },
    # ── 3. Logistics — Arrow Timeline ─────────────────────────────────────
    {
        "file_name": "cold-chain-optimization.pptx",
        "title": "Global Cold Chain Optimization",
        "subtitle": (
            "Overhaul temperature-controlled logistics across 8 distribution "
            "hubs with real-time monitoring and predictive routing."
        ),
        "accent": "00695C",
        "domain": "Logistics",
        "status": "watch",
        "current_phase": "Phase 2 — sensor deployment and fleet GPS integration",
        "technologies": [
            "Emerson Oversight", "IoT Temperature Sensors",
            "GPS Fleet Tracking", "ML Route Optimization",
            "FDA 21 CFR Part 11", "EU GDP Compliance",
        ],
        "bullets": [
            "Overall status: watch — fleet modernization behind schedule in APAC region.",
            "Current phase: Phase 2 — sensor deployment and fleet GPS integration.",
            "Real-time temperature monitoring platform selected: Emerson Oversight.",
            "Route optimization engine using ML-based demand forecasting in pilot.",
            "Compliance: FDA 21 CFR Part 11 and EU GDP guidelines for pharma cold chain.",
        ],
        "roadmap_style": "arrow",
        "waypoints": [
            (1, "Hub Assessment", "Audit all 8 hubs for infrastructure and compliance gaps", "64B5F6"),
            (2, "Sensor Deploy", "Install IoT temp and humidity sensors across fleet", "81C784"),
            (3, "Fleet Upgrade", "Retrofit refrigeration units with GPS-enabled controllers", "FFD54F"),
            (4, "Route Engine", "Deploy ML-based predictive routing optimization", "E57373"),
        ],
        "milestones": [
            ["Hub infrastructure audit", "2026-04-01", "Green", "L. Johansson", "All 8 hubs assessed"],
            ["Sensor network deployment", "2026-06-30", "Amber", "R. Tanaka", "APAC timeline slipping"],
            ["Fleet GPS integration", "2026-09-15", "Red", "B. Okafor", "30% of APAC fleet pending"],
            ["Predictive routing pilot", "2026-11-01", "Green", "C. Martinez", "EU hub pilot validated"],
        ],
        "risks": [
            ["APAC fleet modernization delays", "High", "Regional vendor partnerships accelerated", "Fleet operations"],
            ["Sensor calibration drift", "Medium", "Quarterly recalibration with automated alerts", "Quality assurance"],
            ["Regulatory non-compliance", "High", "Consultants for FDA and EU GDP audits", "Regulatory affairs"],
            ["Data integration latency", "Medium", "Edge computing at each hub for real-time processing", "Technology lead"],
        ],
    },
    # ── 4. Renewable Energy — Winding Zigzag ──────────────────────────────
    {
        "file_name": "offshore-wind-farm.pptx",
        "title": "Offshore Wind Farm Network Expansion",
        "subtitle": (
            "Deploy a 200MW offshore wind farm with grid interconnection, "
            "subsea cabling, and establish a coastal maintenance operations base."
        ),
        "accent": "2E7D32",
        "domain": "Renewable Energy",
        "status": "watch",
        "current_phase": "Phase 2 — turbine procurement and marine survey completion",
        "technologies": [
            "15MW Offshore Turbines", "Subsea HVDC Cable",
            "SCADA Grid Integration", "Marine Geotechnical Survey",
            "Monopile Foundations", "Vessel Management System",
        ],
        "bullets": [
            "Overall status: watch — marine survey findings require revised foundation design.",
            "Current phase: Phase 2 — turbine procurement and marine survey completion.",
            "Grid interconnection agreement signed with National Grid operator.",
            "Environmental impact assessment approved with mitigations for marine ecology.",
            "Budget: EUR 580M with EUR 40M contingency for seabed conditions.",
        ],
        "roadmap_style": "zigzag",
        "waypoints": [
            ("Marine Survey", "2E7D32"),
            ("Turbine Order", "EA4335"),
            ("Foundation", "1565C0"),
            ("Grid Connect", "FF6D00"),
            ("Commission", "7B1FA2"),
        ],
        "milestones": [
            ["Marine seabed survey", "2026-05-15", "Amber", "Dr. K. Strand", "Revised for unexpected rock strata"],
            ["Turbine order confirmed", "2026-07-01", "Green", "H. Bergstrom", "12 x 15MW units secured"],
            ["Foundation piling season", "2026-09-01", "Amber", "F. Moreau", "Weather window dependency"],
            ["Subsea cable laid", "2027-03-15", "Green", "T. O'Brien", "Route survey complete"],
            ["First power generation", "2027-06-01", "Red", "L. van Dijk", "Dependent on foundation schedule"],
        ],
        "risks": [
            ["Seabed conditions require redesign", "High", "Geotechnical specialist for alternative foundations", "Engineering director"],
            ["Weather window delays", "High", "Rolling schedule with standby vessel contracts", "Marine operations"],
            ["Turbine supply chain disruption", "Medium", "Dual-source strategy with penalty clauses", "Procurement lead"],
            ["Grid connection timing", "Medium", "Early energization testing with National Grid", "Grid integration mgr"],
        ],
    },
    # ── 5. Education — Vertical Highway ───────────────────────────────────
    {
        "file_name": "digital-learning-platform.pptx",
        "title": "National Digital Learning Platform",
        "subtitle": (
            "Build and deploy a nationwide K-12 digital learning platform "
            "with adaptive content, teacher tools, and offline capability."
        ),
        "accent": "6A1B9A",
        "domain": "Education",
        "status": "watch",
        "current_phase": "Phase 2 — content authoring tools and teacher training rollout",
        "technologies": [
            "Progressive Web App", "Adaptive Learning Engine",
            "Item Response Theory", "Content Management System",
            "Offline-First Sync", "Learning Analytics",
        ],
        "bullets": [
            "Overall status: watch — content digitization behind target due to curriculum revision.",
            "Current phase: Phase 2 — content authoring tools and teacher training rollout.",
            "Platform architecture: cloud-native with Progressive Web App for offline access.",
            "Adaptive learning engine powered by item response theory and student performance data.",
            "Launched in 200 pilot schools; targeting 5,000 schools by end of fiscal year.",
        ],
        "roadmap_style": "vertical",
        "waypoints": [
            ("Platform Build", "Cloud-native architecture and content management system", "4285F4"),
            ("Content Author", "Digitize curriculum for 8 subjects across 12 grade levels", "34A853"),
            ("Teacher Training", "Certify 15,000 teachers on platform tools and pedagogy", "7B1FA2"),
            ("Pilot Launch", "Deploy in 200 pilot schools with support teams", "FF6D00"),
            ("National Scale", "Expand to 5,000 schools with offline PWA capability", "EA4335"),
        ],
        "milestones": [
            ["Platform MVP launch", "2026-03-15", "Green", "A. Sharma", "Core modules deployed"],
            ["Content for grades 1-6", "2026-06-30", "Amber", "Dr. N. Osei", "Curriculum revision causing delays"],
            ["Teacher cert wave 1", "2026-08-15", "Green", "P. Fernandez", "3,000 teachers certified"],
            ["Pilot school completion", "2026-10-01", "Green", "K. Watanabe", "200 schools operational"],
            ["National rollout start", "2027-01-15", "Red", "R. Adebayo", "Dependent on content completion"],
        ],
        "risks": [
            ["Curriculum revision delays", "High", "Parallel authoring with provisional curriculum", "Content director"],
            ["Connectivity in rural schools", "High", "Offline-first PWA design with periodic sync", "Platform architect"],
            ["Teacher adoption resistance", "Medium", "Blended training with in-school coaching", "Training lead"],
            ["Device availability in schools", "Medium", "Government device procurement partnership", "Operations director"],
        ],
    },
]


# ═══════════════════════════════════════════════════════════════════════════
# Deck assembly
# ═══════════════════════════════════════════════════════════════════════════

def build_roadmap_deck(project: dict) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    accent = project["accent"]
    domain = project["domain"]

    _add_title_slide(prs, project["title"], project["subtitle"], accent, domain)
    _add_bullets_slide(prs, f"Executive Summary \u2014 {domain}", project["bullets"], accent)

    style = project["roadmap_style"]
    if style == "serpentine":
        _add_serpentine_roadmap(prs, "Program Roadmap", project["waypoints"], accent)
    elif style == "boulevard":
        _add_boulevard_roadmap(prs, "Program Roadmap", project["waypoints"], accent)
    elif style == "arrow":
        _add_arrow_roadmap(prs, "Program Roadmap", project["waypoints"], accent)
    elif style == "zigzag":
        _add_zigzag_roadmap(
            prs, "Program Roadmap", project["subtitle"],
            project["waypoints"], accent,
        )
    elif style == "vertical":
        _add_vertical_roadmap(prs, "Program Roadmap", project["waypoints"], accent)

    _add_table_slide(
        prs, "Milestone Tracker",
        ["Milestone", "Date", "Status", "Owner", "Description"],
        project["milestones"], accent,
    )
    _add_table_slide(
        prs, "Risk Register",
        ["Risk", "Severity", "Mitigation", "Owner"],
        project["risks"], accent,
    )

    out = SAMPLES_DIR / project["file_name"]
    prs.save(out)
    print(f"  \u2713 {out.name}  ({domain} / {style} style)")


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    print("Generating roadmap sample decks …")
    for project in PROJECTS:
        build_roadmap_deck(project)
    print(f"\nDone — {len(PROJECTS)} decks saved to {SAMPLES_DIR}")


if __name__ == "__main__":
    main()
