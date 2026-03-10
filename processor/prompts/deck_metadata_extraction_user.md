Analyze the following project deck content and extract:
1. All technology, platform, product, framework, programming language, and service names mentioned.
2. The overall project status based on explicit status indicators, risk language, and tone.

Return a JSON object with these keys:
- `technologies`: a list of technology name strings.
- `project_status`: one of "on-track", "watch", "at-risk", or "unknown". Use "on-track" if the project appears healthy with no major concerns. Use "watch" if there are minor concerns or amber indicators. Use "at-risk" if there are significant risks, red indicators, or critical issues. Use "unknown" if the status cannot be determined from the content.

Project summary:
{project_summary}

Slide titles:
{slide_titles}

Deck text content:
{deck_text}