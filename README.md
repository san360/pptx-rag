# PPTX RAG

This repository now starts from a local-first architecture that matches the split used in `sharepoint-rag-helper`: a Python backend API, a separate frontend, and an isolated document processor container.

See [docs/PROCESSING_AND_SEARCH_FLOW.md](docs/PROCESSING_AND_SEARCH_FLOW.md) for Mermaid diagrams of the processing flow, the LLM request path, and the manual Azure AI Search POC flow.

## Services

- `backend/`: FastAPI API for uploads, orchestration, project listing, and search.
- `processor/`: FastAPI worker that parses PPTX files, renders visual-heavy slides in-container, sends those rendered slides to a configured LLM for vision analysis (and structurally complex slides for text-only analysis), extracts deck-level metadata, and writes structured JSON output.
- `frontend/`: Vite + React UI for file upload, project search, LLM-synthesized answers, and structured result inspection.
- `infra/`: Bicep and `azd` deployment files for Azure Container Apps, Azure Storage, and Azure AI Foundry-ready infrastructure.
- `data/samples/`: generated PPTX decks used for local testing.

The `/api/projects/search` endpoint now uses Azure AI Search when the backend is configured with Azure Search and embedding settings. If those settings are missing, it falls back to local JSON search over `data/processed`. When Azure AI Search is configured, newly uploaded decks are automatically indexed at upload time. The index schema can also be created and populated manually via the scripts under `scripts/`.

## Local Development

1. Copy `.env.template` to `.env` and set `AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT`, `AZURE_OPENAI_CHAT_DEPLOYMENT`, and `AZURE_OPENAI_API_KEY` before starting the stack. Use an Azure OpenAI inference endpoint such as `https://<resource-name>.openai.azure.com`, not an AI Foundry project URL. Visual-heavy slide processing is LLM-backed and the processor will fail fast if endpoint or API key configuration is invalid.
2. Build and run the containers:

```bash
./scripts/dev-up.sh
```

1. Open the UI at `http://localhost:4173`.
1. For backend smoke tests, use these local endpoints:

```text
http://localhost:8000/         service summary and useful links
http://localhost:8000/health   backend health check
http://localhost:8000/docs     FastAPI Swagger UI
http://localhost:8001/health   processor health check
```

1. Upload a `.pptx` file in the UI to process it and add it to the indexed project list.

If you start with `docker compose up --build`, a `404` at `http://localhost:8000/` used to mean you were hitting the API root instead of the frontend. The frontend is served at `http://localhost:4173`; the backend root now returns a small status document to make local verification easier.

Quick local verification after the containers are up:

```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

The processor now requires a configured Azure OpenAI inference endpoint and API key for app startup. Visual-heavy slides are always sent to that vision-capable deployment, and processing fails if the endpoint, API key, or model call is invalid. The client uses the Azure OpenAI `openai/v1` base URL pattern and does not send an `api-version` query parameter.

The prompt source now lives in [processor/prompts/slide_analysis_system.md](processor/prompts/slide_analysis_system.md) and [processor/prompts/slide_analysis_user.md](processor/prompts/slide_analysis_user.md) for per-slide analysis, and [processor/prompts/deck_metadata_extraction_system.md](processor/prompts/deck_metadata_extraction_system.md) and [processor/prompts/deck_metadata_extraction_user.md](processor/prompts/deck_metadata_extraction_user.md) for deck-level metadata extraction. Processor logs now emit one entry when an LLM call starts and one when it completes, including slide number, deployment, latency, and token usage when the SDK returns it.

The frontend now proxies `/api` and `/files` through nginx at runtime, so local container startup no longer depends on a build-time API URL.

If you are running inside WSL and see `docker: unknown command: docker compose` or `docker-compose could not be found in this WSL 2 distro`, enable Docker Desktop WSL integration for this distro or install the Docker Compose plugin inside the distro.

## Regenerating Sample PPTX Files

After installing the processor dependencies locally or inside a container, run:

```bash
/usr/bin/python3 scripts/generate_sample_pptx.py
```

The script creates five different IT project decks with tables, charts, timelines, diagrams, and status visuals under `data/samples/`.

For diverse non-IT domain samples (healthcare, construction, logistics, energy, education), run:

```bash
/usr/bin/python3 scripts/generate_roadmap_samples.py
```

This creates five additional sample decks with distinct visual styles (S-curve, boulevard pins, arrow timeline, zigzag, vertical highway) under `data/samples/`.

## Compose Detection

Use [scripts/dev-up.sh](scripts/dev-up.sh) for local startup. It tries `docker compose` first, falls back to `docker-compose`, and emits an actionable error if neither is available.

## Azure Deployment

The repository is now `azd up` ready for a three-service Azure Container Apps deployment.

Provisioned resources:

- Azure Container Registry for remote Docker builds.
- Azure Container Apps environment with Log Analytics and Application Insights.
- Three Container Apps for `backend`, `processor`, and `frontend`.
- Azure Storage account with an Azure Files share mounted at `/workspace/data` for backend and processor persistence.
- An Azure AI Services account deployed through Azure Verified Modules (AI Foundry project management toggleable via `enableFoundryProjectManagement` parameter).
- Azure OpenAI chat model deployment so the processor can analyze rendered visual-heavy slides.
- Azure AI Search service for manual POC indexing and retrieval.

Run:

```bash
azd up
```

Notes:

- `azure.yaml` uses Docker-language services with remote ACR builds.
- `infra/main.bicep` provisions shared infrastructure and now uses Azure Verified Modules for the storage account, Container Apps environment, and Azure AI Services account.
- `infra/backend.bicep`, `infra/processor.bicep`, and `infra/frontend.bicep` now use the Azure Verified Module for Container Apps.
- The frontend proxies requests to `https://backend.<container-apps-default-domain>` inside the Container Apps environment.
- AI Foundry model deployments are controlled by `enableAiModelDeployments` in [infra/main.bicep](infra/main.bicep), and Foundry project management by `enableFoundryProjectManagement`. The processor requires a vision-capable deployment being available.
- Azure Verified Module versions pinned in the repo are `avm/res/storage/storage-account:0.32.0`, `avm/res/app/managed-environment:0.13.0`, `avm/res/app/container-app:0.20.0`, and `avm/res/cognitive-services/account:0.14.1`.

Post-deployment test checks:

```bash
azd env get-values | grep '^AZURE_'
curl "$(azd env get-value AZURE_FRONTEND_URI)"
```

Useful Azure outputs after `azd up` now include:

- `AZURE_FRONTEND_URI`
- `AZURE_AI_FOUNDRY_ACCOUNT_NAME`
- `AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT`
- `AZURE_AI_FOUNDRY_PROJECT_MANAGEMENT_ENABLED`
- `AZURE_AI_MODEL_DEPLOYMENTS_ENABLED`
- `AZURE_OPENAI_API_KEY`
- `AZURE_SEARCH_SERVICE_ENDPOINT`
- `AZURE_SEARCH_ADMIN_KEY`
- `AZURE_SEARCH_INDEX_NAME`

Before the first deployment, make sure the subscription has these providers registered if they are not already present:

- `Microsoft.App`
- `Microsoft.OperationalInsights`
- `Microsoft.ContainerRegistry`
- `Microsoft.Storage`
- `Microsoft.CognitiveServices`

## Azure AI Foundry Template

Use [.env.template](/home/san360/dev/pptx-rag/.env.template) as the starting point for Azure configuration. The placeholders cover:

- Azure AI Foundry resource endpoint
- Chat deployment name
- Embedding deployment name
- Azure OpenAI API key
- Azure AI Search endpoint
- Azure AI Search admin key
- Azure AI Search index name

## Manual Azure AI Search POC

If you want to keep the POC simple, you can push the processed JSON directly into Azure AI Search without adding Blob-trigger or Function-based ingestion.

1. Install the script dependencies:

```bash
pip install -r scripts/requirements.txt
```

2. Create the Azure AI Search index:

```bash
python scripts/create_ai_search_index.py
```

3. Upload the processed deck data from `data/processed`:

```bash
python scripts/index_processed_decks.py
```

4. Run semantic, vector, or hybrid queries with slide-level citations:

```bash
python scripts/query_ai_search.py "Which projects are at risk?" --mode hybrid
```

Notes:

- The POC index stores one document per slide so citations point to `file_name#slide-N`.
- Semantic search is configured on `title`, `content`, `project_summary`, `notes`, and `visual_analysis`.
- Vector search uses embeddings generated from each slide document's `content` field.
- Hybrid search combines both and is the best default for this dataset.
- The frontend search experience uses the backend `/api/projects/search` route and will show Azure AI Search hits, LLM-synthesized answers, captions, citations, and raw JSON when Azure Search is configured.
