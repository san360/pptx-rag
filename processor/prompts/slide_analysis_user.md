# PPTX Slide Analysis User Prompt

Analyze this rendered PPTX slide and combine the image with the extracted context below.

Return a JSON object with keys: `summary`, `technologies`, `milestones`, `risks`.

- `summary` must be 1-2 sentences.
- `technologies` must be a short list of relevant platform or product names.
- `milestones` must be a list of objects with keys `name`, `date`, `status`, `owner`, `description`.
- `risks` must be a list of objects with keys `description`, `severity`, `mitigation`, `owner`.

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