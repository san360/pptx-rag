# PPTX Processing And Search Flow

This document describes the current local flow, the selective LLM usage path, and the manual Azure AI Search POC path that can be used before wiring a full event-driven ingestion pipeline.

## Current Processing Flow

```mermaid
flowchart TD
    A[Frontend upload] --> B[Backend FastAPI /api/process/upload]
    B --> C[ProcessorClient POST /process]
    C --> D[Processor FastAPI]
    D --> E[python-pptx extraction]
    E --> F{Visual-heavy slide?}
    F -->|No| G[Rule-based summary and table extraction]
    F -->|Yes| H[Render slide to PNG]
    H --> I[Load prompt templates from processor/prompts/*.md]
    I --> J[Azure OpenAI chat.completions.create]
    J --> K[VisualInsight JSON]
    G --> L[Merge per-slide results]
    K --> L
    L --> M[Write processed deck JSON to data/processed]
    M --> N[Backend lists and serves local JSON data]
```

## LLM Request Shape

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
- Selective LLM calls happen only for slides marked visual_heavy.
- Prompt text now lives in markdown files under processor/prompts/ and is loaded by processor/visual_llm.py.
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