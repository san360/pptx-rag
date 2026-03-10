# PPTX Processing And Search Flow

This document describes the current local flow, the selective LLM usage path, and the manual Azure AI Search POC path that can be used before wiring a full event-driven ingestion pipeline.

## Current Processing Flow

```mermaid
flowchart TD
    A[Frontend upload] --> B[Backend FastAPI /api/process/upload]
    B --> C[ProcessorClient POST /process]
    C --> D[Processor FastAPI]
    D --> E[python-pptx extraction]
    E --> F{Slide classification}
    F -->|visual_heavy=True| H[Render slide to PNG]
    F -->|needs_llm=True, not visual| T[Text-only LLM analysis]
    F -->|text-only| G[Rule-based summary and table extraction]
    H --> I[Load prompt templates from processor/prompts/*.md]
    I --> J[Azure OpenAI chat.completions.create with image]
    J --> K[VisualInsight JSON]
    T --> I2[Load prompt templates from processor/prompts/*.md]
    I2 --> J2[Azure OpenAI chat.completions.create text-only]
    J2 --> K
    G --> L[Merge per-slide results]
    K --> L
    L --> M1[Deck metadata extraction via LLM]
    M1 --> M[Write processed deck JSON to data/processed]
    M --> N[Backend lists and serves local JSON data]
    M --> O{Azure AI Search configured?}
    O -->|Yes| P[AiSearchClient.index_deck - auto-index slides]
    O -->|No| Q[Local fallback search]
```

## Three-Way Slide Triage

Each slide is classified into one of three processing paths based on its content. This minimises LLM cost and rendering overhead by only invoking the model when necessary.

| Path | Flag(s) | What happens | When it applies |
|------|---------|--------------|-----------------|
| **A — Visual heavy** | `visual_heavy=True` | Slide rendered to PNG via LibreOffice, then sent to GPT-5.1 **vision** call (image + text context) | Slide contains images, charts, or grouped shapes |
| **B — Text-only LLM** | `needs_llm=True`, `visual_heavy=False` | Text, tables, and chart data sent to GPT-5.1 **text-only** call (no rendering) | Slide has tables, complex shapes, or other non-plain-text elements but no visual assets |
| **C — Local only** | `needs_llm=False` | No LLM call — pure rule-based text extraction | Slide contains only plain text bodies and/or speaker notes |

The classification logic lives in `processor/pptx_extractor.py`. `visual_heavy` is determined by shape heuristics (images, charts, groups); `needs_llm` is set when the slide has anything beyond simple text. Plain text-only slides take the cheapest path with no model call.

## LLM Request Shape (Slide Analysis)

```mermaid
flowchart LR
    A[Rendered slide PNG] --> D[User message]
    B[Extracted slide text] --> D
    C[Charts, tables, notes] --> D
    E[System prompt markdown] --> F[Azure OpenAI request]
    D --> F
    F --> G[summary]
    F --> H[technologies]
    F --> I[milestones]
    F --> J[risks]
```

## LLM Request Shape (Deck Metadata Extraction)

```mermaid
flowchart LR
    A[Project summary] --> D[User message]
    B[Slide titles list] --> D
    C[Full deck text - truncated to 6000 chars] --> D
    E[deck_metadata_extraction_system.md] --> F[Azure OpenAI request]
    D --> F
    F --> G[technologies - canonical names]
    F --> H[project_status - on-track/watch/at-risk/unknown]
```

## Manual Azure AI Search POC Flow

```mermaid
flowchart TD
    A[data/processed/*.json] --> B[scripts/create_ai_search_index.py]
    A --> C[scripts/index_processed_decks.py]
    C --> D[Create embeddings with Azure OpenAI embedding deployment]
    D --> E[Upload slide documents to Azure AI Search]
    E --> F[scripts/query_ai_search.py]
    F --> G[Keyword search]
    F --> H[Semantic captions]
    F --> I[Vector search]
    F --> J[Hybrid search with slide-level citations]
```

## What Is Implemented Now

- The backend search endpoint (`/api/projects/search`) uses Azure AI Search when `AZURE_SEARCH_SERVICE_ENDPOINT`, `AZURE_SEARCH_ADMIN_KEY`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`, and `AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT` are configured. It falls back to local file-based search over `data/processed` when those settings are missing.
- When Azure AI Search is configured, newly uploaded decks are automatically indexed at upload time via the backend's `AiSearchClient.index_deck()` call.
- The search endpoint generates LLM-powered answers when `AZURE_OPENAI_CHAT_DEPLOYMENT` is set and the query is non-empty, using search results as context.
- Selective LLM calls happen for slides marked `visual_heavy` (vision analysis with image) and `needs_llm` (text-only structured analysis). Simple text-only slides skip LLM entirely.
- Prompt text now lives in markdown files under `processor/prompts/` and is loaded by `processor/llm_enricher.py`.
- A separate deck-level metadata extraction LLM pass (using `deck_metadata_extraction_system.md` and `deck_metadata_extraction_user.md`) extracts technologies and project status for the whole deck.
- Processor logs now emit start, failure, completion, latency, and token usage information for each LLM call.
- Azure AI Search is provisioned at the infrastructure layer. The index can be created manually with the scripts for POC use, or populated automatically on upload when the backend is configured.

## Manual POC Steps

1. Provision Azure resources with azd up.
2. Pull AZURE_SEARCH_SERVICE_ENDPOINT, AZURE_SEARCH_ADMIN_KEY, AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT, AZURE_OPENAI_API_KEY, and AZURE_OPENAI_EMBEDDING_DEPLOYMENT into .env.
3. Install the script dependencies with pip install -r scripts/requirements.txt.
4. Create the slide index with python scripts/create_ai_search_index.py.
5. Upload the processed deck JSON with python scripts/index_processed_decks.py.
6. Run hybrid search with citations using python scripts/query_ai_search.py "your question" --mode hybrid.

## Why The POC Uses Slide Documents

- Citations are more useful at slide granularity than deck granularity.
- Semantic captions are more precise when the indexed content is a slide summary instead of the entire deck.
- Vector search works better on smaller, focused text units.
- This keeps the POC simple while preserving a path to a richer deck-level index later.