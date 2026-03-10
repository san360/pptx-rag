# PPTX Slide Analysis User Prompt

Analyze this rendered PPTX slide and combine the image with the extracted context below.

Return a JSON object with keys: `summary`, `technologies`, `milestones`, `risks`.

- `summary` must be 1-3 sentences. If the slide contains a timeline, roadmap, or Gantt chart, the summary MUST state the overall time span (e.g. "Jan to Nov") and list each phase/milestone with its approximate month(s) or date range and status.
- `technologies` must be a short list of relevant platform or product names.
- `milestones` must be a list of objects with keys `name`, `date`, `status`, `owner`, `description`.
  - For timeline/roadmap slides: extract EVERY phase or bar as a milestone. Set `date` to the start month or date range shown on the axis (e.g. "Jan–Feb", "Mar–May", "2026-Q3"). Set `status` from any label on the bar (e.g. "Complete", "On track", "Watch", "Planned"). Add a `description` that mentions the timeline position.
  - For table slides (milestone trackers, deliverable tables): extract EVERY row as a milestone. Capture ALL columns exactly as shown — name, date, status, owner, and description. Do not skip any column.
- `risks` must be a list of objects with keys `description`, `severity`, `mitigation`, `owner`.
  - For risk register / risk table slides: extract EVERY row as a risk. Capture ALL columns exactly as shown — description, severity, mitigation, and owner. Do not skip any column.

Only include milestones or risks that are clearly present in the image or text.

Slide title: {slide_title}

Extracted text:
{extracted_text}

Speaker notes:
{notes}

Extracted charts:
{charts_json}

Extracted tables:
{tables_json}