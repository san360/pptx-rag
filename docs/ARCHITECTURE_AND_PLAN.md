# PPTX RAG: Project Roadmap Intelligence System

## Architecture & Implementation Plan

---

## 1. Problem Statement

Organizations maintain project roadmap information in PowerPoint presentations — these contain Gantt charts, visual timelines, milestone tables, resource allocations, and project summaries. This data is trapped in visual formats, making it unsearchable and impossible to query programmatically.

**Goal**: Build an intelligent system that extracts structured project/roadmap data from PPTX files, indexes it in Azure AI Search, and exposes it through a Foundry Agent that can answer complex cross-project queries.

---

## 2. Requirements Summary

| Dimension | Decision |
|---|---|
| **LLM Provider** | Azure OpenAI (via Azure AI Foundry) |
| **Scale** | 500+ documents, continuous pipeline |
| **Query Types** | Project status, roadmap/timeline, cross-project comparison, resource/dependency, slide-level search |
| **Extraction Strategy** | Programmatic triage → selective LLM vision |
| **Index Schema** | Structured JSON per document |
| **Query Layer** | Foundry Agent with tool-use (AI Search retriever) |
| **Ingestion Compute** | Containerized processor service (FastAPI worker, LibreOffice + pdf2image) |
| **Frontend** | React + Vite POC (no auth) |
| **Infrastructure** | All-fresh provisioning via Bicep + `azd up` |
| **Hosting** | Azure Container Apps |

---

## 3. Research Findings

### 3.1 Existing Implementations & References

| Reference | Relevance | Key Takeaway |
|---|---|---|
| **[Azure-Samples/azure-search-openai-demo](https://github.com/Azure-Samples/azure-search-openai-demo)** (7.6k stars) | High — canonical RAG reference on Azure | Uses Azure Container Apps + AI Search + Bicep + azd. Supports PPTX via Document Intelligence but **multimodal pipeline is PDF-only**. Our architecture should follow their infra patterns but replace the ingestion layer. |
| **Azure AI Document Intelligence v4.0** | Medium — text/table extraction only | Supports PPTX (each slide = 1 page). Extracts text, tables, selection marks. **Does NOT extract embedded images/charts from Office formats.** Critical gap for Gantt chart interpretation. |
| **python-pptx 1.0.2** | High — best pure-Python PPTX library | Extracts text, tables, chart data (series/categories/values), images (raw bytes), shapes, notes, hyperlinks. **Cannot render slides to images.** |
| **LibreOffice headless + pdf2image** | High — slide rendering | Converts PPTX → PDF → PNG images. Works in Docker. Only reliable server-side method for generating slide screenshots for LLM vision analysis. |
| **Azure AI Foundry Agent Service** | High — query layer | Supports Azure AI Search tool, Code Interpreter, Function Calling, multi-agent composition. Ideal for complex cross-project queries. |

### 3.2 Gap Analysis — Why No Existing Solution Works Out-of-the-Box

1. **Document Intelligence cannot extract visuals from PPTX** — Gantt charts, diagrams, and embedded images are invisible to DI. This is the primary gap.
2. **azure-search-openai-demo's multimodal pipeline is PDF-centric** — It uses DI's figure detection with bounding boxes, which doesn't work for Office formats.
3. **No mature open-source PPTX → structured RAG data pipeline exists** — This is a green-field opportunity. Existing repos (SWHL/ExtractOfficeContent, 2TallTyler/powerpoint-extractor) only do basic text/image extraction without LLM-assisted structuring.
4. **Traditional chunking is wrong for this use case** — Project roadmap data needs to be extracted as structured entities (milestones, timelines, dependencies), not split into arbitrary text chunks.

### 3.3 Why Chunking Doesn't Apply Here

Traditional RAG systems chunk documents into ~500-1000 token segments for embedding. This fails for roadmap PPTX because:

- A Gantt chart on one slide encodes 20 milestones — chunking would split this data arbitrarily
- Project context spans the entire deck — status on slide 3 relates to the timeline on slide 8
- The unit of retrieval should be a **structured project summary**, not a text fragment
- Cross-project comparison requires querying structured fields (dates, statuses, owners), not running semantic similarity on raw text

**Our approach: LLM-assisted extraction → structured JSON → AI Search index with typed fields.**

---

## 4. Architecture

### 4.1 High-Level Data Flow

```mermaid
flowchart TD
    subgraph Storage["Azure Files / Local Volume"]
        ST["PPTX Upload Storage"]
    end

    subgraph Backend["Backend API — FastAPI Orchestrator"]
        B1["Upload PPTX files"]
        B2["Dispatch processing jobs"]
        B3["Serve structured project data"]
        B4["Search via Azure AI Search (hybrid + answer gen)\nor local JSON fallback"]
    end

    subgraph Processor["Processor Service — FastAPI Worker Container"]
        S1["Stage 1: Programmatic Triage\n(python-pptx)\n• Extract text, tables, chart data\n• Classify slides: visual_heavy + needs_llm\n• Extract speaker notes & properties"]
        S2["Stage 2: Visual Extraction\n(LibreOffice → pdf2image)\n• Render visual-heavy slides to PNG"]
        S3["Stage 3: LLM Analysis\n(Azure OpenAI gpt-4o-mini)\n• Vision analysis for visual-heavy slides\n• Text-only analysis for complex non-visual slides\n• Extract milestones, technologies, risks"]
        S4["Stage 4: Deck Metadata + Result Merging\n• LLM deck-level metadata extraction\n• Merge programmatic + vision + text-only data\n• Deduplicate and produce structured JSON"]
    end

    subgraph Index["Azure AI Search"]
        IDX["Slide-Level Index (pptx-slides)\n(auto-indexed at upload, or manual via scripts)"]
    end

    subgraph Frontend["React + Vite Frontend — Container App"]
        FE1["File upload"]
        FE2["Project search & dashboard"]
    end

    FE1 -->|"POST /api/process/upload"| B1
    B1 --> ST
    B1 -->|"HTTP POST /process"| S1
    S1 --> S2
    S2 --> S3
    S3 --> S4
    S4 -->|"Write JSON"| ST
    S4 -.->|"Index deck (when AI Search configured)"| IDX
    FE2 -->|"GET /api/projects/search"| B4
    B4 -->|"Azure AI Search"| IDX
    B4 -->|"Local fallback"| ST
    B3 -->|"GET /api/projects"| ST
```

### 4.2 Azure Resource Map

| Resource | Purpose | SKU/Tier |
|---|---|---|
| **Azure Storage Account** | Azure Files share mounted at `/workspace/data` for uploads and processed JSON | Standard LRS |
| **Azure OpenAI Service** | gpt-4o-mini for vision + structuring, text-embedding-3-small for vectors | Standard S0 (via Azure AI Services account) |
| **Azure AI Search** | Slide-level index with hybrid search (keyword + vector + semantic) | Basic |
| **Azure Container Apps** | Backend API + Processor worker + React frontend (3 apps) | Consumption |
| **Azure Container Registry** | Remote Docker builds for all 3 services | Basic |
| **Azure AI Foundry** | AI Services account (project management toggleable via parameter) | Standard |
| **Log Analytics Workspace** | Central logging for all services | PerGB2018, 30-day retention |
| **Application Insights** | APM & telemetry | Standard |

---

## 5. Data Engineering Pipeline — Detailed Design

### 5.1 Stage 1: Programmatic Triage (python-pptx)

For each PPTX file, extract all programmatically-accessible data:

**Per-slide extraction:**
- **Text content**: All text from shapes, text frames, placeholders
- **Tables**: Converted to markdown format with headers detected
- **Chart data**: Series names, categories, values extracted from native PPTX chart objects (bar, line, pie, etc.)
- **Image detection**: Flag slides that contain `Picture` shape types or chart types that python-pptx can't fully decode (e.g., SmartArt, OLE objects)
- **Speaker notes**: Often contain context the presenter meant to convey
- **Shape metadata**: Position, size, type — helps understand slide layout/importance

**Slide classification logic:**
A slide is flagged as `visual_heavy` (requiring LLM vision with image) when:
1. Has images/pictures that may be Gantt charts, timelines, or architecture diagrams
2. Has SmartArt or grouped shapes that form visual structures
3. Has chart objects where data extraction alone loses the visual narrative
4. Has low text-to-shape ratio (many shapes but little extractable text)
5. Has connector shapes (≥2) or auto-shapes (≥3) suggesting diagrams
6. Has tables (structured data that benefits from LLM interpretation)

A slide is flagged as `needs_llm` (requiring LLM text-only analysis) when:
- It is not pure text-only — i.e., it has tables, charts, images, connectors, auto-shapes, or grouped shapes
- Visual-heavy slides also have `needs_llm=True`
- Simple text-only slides (only text frames, no shapes/tables/images) skip LLM entirely

### 5.2 Stage 2: Selective Slide Rendering

Only flagged slides are rendered to images:
- **LibreOffice headless** converts the full PPTX to PDF
- **pdf2image** extracts only the flagged slide pages as PNG (300 DPI)
- This saves significant LLM API costs at scale (500+ docs) — typically only 30-50% of slides need vision analysis

**Docker consideration**: The processor container needs LibreOffice installed (~500MB). The Dockerfile includes `libreoffice-writer libreoffice-impress poppler-utils` pre-installed.

### 5.3 Stage 3: LLM Analysis

For each slide that requires LLM analysis, the `LLMEnricher` follows one of two paths:

**Path A: Vision Analysis (visual-heavy slides)**

For each flagged visual-heavy slide image, send to gpt-4o-mini with:
- The rendered slide image (base64-encoded PNG)
- The programmatically extracted text from that slide (as context)
- Charts and tables as JSON context
- A structured prompt from `processor/prompts/slide_analysis_system.md` and `slide_analysis_user.md`

**Path B: Text-Only Analysis (structurally complex slides without images)**

For slides that are not visual-heavy but have tables, charts, or complex shapes (`needs_llm=True`):
- Same LLM call but without the image
- LLM processes only text context + structured data (charts, tables as JSON)

**Path C: No LLM (simple text-only slides)**
- Slides that are text-only (no images, charts, connectors, auto-shapes, groups, or tables)
- No LLM call; programmatic extraction is sufficient

**Extraction prompt strategy (`slide_analysis_user.md`):**
The prompt requests extraction of:
1. **Visual type identification**: "Is this a Gantt chart, timeline, architecture diagram, org chart, or other?"
2. **Milestone extraction**: Name, start date, end date, status (complete/in-progress/planned), owner
3. **Dependency identification**: Which items depend on which
4. **Phase/workstream grouping**: How activities are organized
5. **Status indicators**: Color coding meaning (red/amber/green), completion percentages
6. **Key callouts**: Important annotations, highlighted items, decision points

The LLM should respond in a structured JSON format that maps to the AI Search schema.

### 5.4 Stage 4: Deck-Level Metadata Extraction & Result Merging

A final LLM pass extracts deck-level metadata using prompts from `processor/prompts/deck_metadata_extraction_system.md` and `deck_metadata_extraction_user.md`:

**Input**: Project summary (concatenation of first 3 slide summaries), slide titles, and full deck text (truncated to 6000 chars)
**Output**: A `DeckMetadata` JSON object containing:
- `technologies`: Canonical technology names explicitly mentioned in the deck
- `project_status`: One of `"on-track"`, `"watch"`, `"at-risk"`, `"unknown"`

This separate pass ensures deck-level fields are derived from the whole deck's context rather than individual slides.

**Result merging then assembles the final `ProcessedDeck` JSON:**
- **id**: SHA1 hash of PPTX path (first 12 chars)
- **file_name**: Original filename
- **source_path**: Full path to uploaded PPTX
- **project_name**: First slide's title (or PPTX stem)
- **project_status**: From deck-level metadata extraction
- **current_phase**: Regex match for `"phase [0-9a-z]+"` patterns in text
- **project_summary**: Concatenation of first 3 slide summaries
- **technologies**: Union of per-slide LLM techs + deck metadata techs (deduplicated, sorted)
- **milestones**: Deduplicated milestones from all sources (table extraction + LLM analysis)
- **risks**: Deduplicated risks from all sources
- **slide_summaries**: List of `SlideSummary` per slide
- **full_text**: All slide text concatenated

Deduplication uses JSON serialization to compare models (removes exact duplicates). The result is written to `data/processed/{deck_id}.json`.

### 5.5 Indexing

When Azure AI Search is configured on the backend, newly uploaded decks are automatically indexed at upload time via `AiSearchClient.index_deck()`. The backend builds one search document per slide and generates vector embeddings using text-embedding-3-small.

For the manual POC path, indexing is done via scripts:
- `scripts/create_ai_search_index.py` — creates the index schema
- `scripts/index_processed_decks.py` — batch-uploads all processed JSON to AI Search

Both paths push slide-level documents with:
- **Vector field**: Embedding of the slide content for semantic search
- **Filterable fields**: Project name, status, deck_id, slide_number
- **Searchable fields**: Title, content, project summary, notes, visual analysis
- **Facetable fields**: Project status, technologies
- **Citation field**: `file_name#slide-N` for source attribution

---

## 6. AI Search Index Schema

The index stores one document per slide (not per deck):

```mermaid
classDiagram
    class SlideDocument {
        <<Index: pptx-slides>>
        +String id [Key]
        +String deck_id [Filterable]
        +String file_name [Searchable, Filterable, Sortable]
        +String source_path [Searchable, Filterable]
        +String project_name [Searchable, Filterable, Sortable]
        +String project_status [Filterable, Facetable, Sortable]
        +String current_phase [Searchable, Filterable]
        +String project_summary [Searchable]
        +Collection~String~ technologies [Searchable, Filterable, Facetable]
        +Collection~String~ milestone_names [Searchable]
        +Collection~String~ risk_descriptions [Searchable]
        +Int32 slide_number [Filterable, Sortable]
        +String title [Searchable]
        +String content [Searchable]
        +String notes [Searchable]
        +String visual_analysis [Searchable]
        +String rendered_asset_path [Searchable, Filterable]
        +String citation [Searchable, Filterable, Sortable]
        +Collection~Single~ content_vector [Vector 1536d, HNSW]
    }

    class ProcessedDeckJSON {
        <<Local JSON: data/processed>>
        +String id
        +String file_name
        +String source_path
        +String project_name
        +String project_status
        +String current_phase
        +String project_summary
        +List~String~ technologies
        +List~Milestone~ milestones
        +List~RiskItem~ risks
        +List~SlideSummary~ slide_summaries
        +String full_text
    }

    class SlideSummary {
        +Int slide_number
        +String title
        +String summary
        +String visual_analysis
        +String notes
        +Bool visual_heavy
        +Bool needs_llm
        +List~VisualAsset~ assets
    }

    class Milestone {
        +String name
        +String date
        +String status
        +String owner
        +String description
    }

    class RiskItem {
        +String description
        +String severity
        +String mitigation
        +String owner
    }

    class VisualAsset {
        +Int slide_number
        +String kind
        +String relative_path
    }

    ProcessedDeckJSON "1" --> "*" SlideSummary
    ProcessedDeckJSON "1" --> "*" Milestone
    ProcessedDeckJSON "1" --> "*" RiskItem
    SlideSummary "1" --> "*" VisualAsset
    SlideDocument .. SlideSummary : indexed from
```

> **Note:** The POC index (`pptx-slides`) stores **one document per slide** so citations point to `file_name#slide-N`. The full structured deck JSON is stored locally in `data/processed/` and served by the backend API.

**Search configuration:**
- **Semantic configuration**: Prioritize `title`, `content`, `project_summary`, `notes`, `visual_analysis` as key fields
- **Vector search**: HNSW algorithm on `content_vector` using text-embedding-3-small (1536 dims)
- **Hybrid search**: Combine keyword + vector + semantic captions for best results

---

## 7. Foundry Agent Design (Future — Not Yet Implemented)

> **Status**: The Foundry Agent layer is architectural future work. The current system uses a backend search endpoint (`/api/projects/search`) with optional LLM-powered answer generation. When `AZURE_OPENAI_CHAT_DEPLOYMENT` is configured and the query is non-empty, the backend generates a synthesized answer using the AI Search results as context. This provides basic RAG-style Q&A without a full agent framework.

### 7.1 Agent Configuration (Planned)

The Foundry Agent acts as the intelligent query layer:

**Model**: GPT-4o / GPT-5 (whichever is latest in Foundry)

**Tools:**
| Tool | Purpose |
|---|---|
| **Azure AI Search** | Primary retrieval — search the projects index using hybrid queries |
| **Code Interpreter** | Timeline calculations ("which milestones are due in next 30 days"), date arithmetic, comparison tables |
| **Function Calling** | Custom functions for: filtered aggregation queries, status dashboard data, dependency graph generation |

**System Instructions:**
The agent should understand it's querying a structured project index. It should:
- Use AI Search filter syntax for date ranges, status values, and owner queries
- Use semantic search for open-ended questions about projects
- Use Code Interpreter when asked to compare, calculate, or visualize timelines
- Present structured data (milestones, timelines) in table format
- Cite source documents (file_name + slide_number)

### 7.2 Query Patterns the Agent Handles

| Query Type | Agent Behavior |
|---|---|
| "What is Project X's current status?" | AI Search: filter by project_name, return summary + milestones |
| "Which milestones are due in Q3 2026?" | AI Search: filter milestones.date range + Code Interpreter for formatting |
| "Compare timelines of Project A vs B" | AI Search: retrieve both → Code Interpreter to generate comparison table |
| "Which projects are at risk?" | AI Search: filter by project_status or risks.severity |
| "Who owns the payment integration milestone?" | AI Search: filter milestones.name + return owner |
| "Find slides about security architecture" | AI Search: semantic search on slide_summaries.content_summary |
| "What are the dependencies for Phase 2 launch?" | AI Search: retrieve project → navigate milestones.dependencies |

---

## 8. Infrastructure (Bicep + azd)

### 8.1 Project Structure

```
pptx-rag/
├── azure.yaml                     # azd project definition (3 Docker services)
├── docker-compose.yml             # Local development compose file
├── infra/
│   ├── main.bicep                 # Shared infrastructure (AVM modules)
│   ├── main.parameters.json       # Environment parameters
│   ├── backend.bicep              # Backend Container App (AVM module)
│   ├── backend.parameters.json
│   ├── processor.bicep            # Processor Container App (AVM module)
│   ├── processor.parameters.json
│   ├── frontend.bicep             # Frontend Container App (AVM module)
│   └── frontend.parameters.json
├── backend/                       # FastAPI orchestration API
│   ├── Dockerfile
│   ├── app.py                     # API entry point
│   ├── ai_search.py               # Azure AI Search client + indexing
│   ├── config.py                  # Environment management
│   ├── models.py                  # API contract models
│   ├── processor_client.py        # Calls processor container
│   ├── storage.py                 # Local project catalog/search
│   └── requirements.txt
├── processor/                     # PPTX processing worker
│   ├── Dockerfile                 # LibreOffice + pdf2image container
│   ├── app.py                     # Processor API entry point
│   ├── config.py                  # Worker configuration
│   ├── models.py                  # Structured extraction models
│   ├── pptx_extractor.py          # python-pptx programmatic extraction
│   ├── slide_renderer.py          # LibreOffice → pdf2image rendering
│   ├── llm_enricher.py             # Azure OpenAI vision + text-only analysis + deck metadata
│   ├── pipeline.py                # 4-stage processing orchestration + result merging
│   ├── requirements.txt
│   └── prompts/
│       ├── slide_analysis_system.md
│       ├── slide_analysis_user.md
│       ├── deck_metadata_extraction_system.md
│       └── deck_metadata_extraction_user.md
├── frontend/                      # React + Vite application
│   ├── Dockerfile                 # nginx-based production image
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api.ts
│       ├── styles.css
│       └── vite-env.d.ts
├── data/
│   ├── samples/                   # Generated PPTX files for testing
│   ├── uploads/                   # Uploaded PPTX files
│   └── processed/                 # Structured JSON output + assets
├── docs/
│   ├── ARCHITECTURE_AND_PLAN.md   # This document
│   └── PROCESSING_AND_SEARCH_FLOW.md
└── scripts/
    ├── dev-up.sh                  # Local development startup
    ├── generate_sample_pptx.py    # Create IT project sample decks
    ├── generate_roadmap_samples.py # Create 5 diverse non-IT domain sample decks
    ├── ai_search_common.py        # Shared AI Search config + utilities
    ├── create_ai_search_index.py  # Create AI Search index schema
    ├── index_processed_decks.py   # Upload processed JSON to AI Search
    ├── query_ai_search.py         # Query AI Search (keyword/vector/hybrid)
    ├── clear_ai_search_index.sh   # Delete and recreate the AI Search index
    └── requirements.txt
```

### 8.2 azd Configuration (azure.yaml)

`azure.yaml` defines three Docker-language services deployed to Azure Container Apps with remote ACR builds:
1. **backend** — FastAPI orchestration API (module: `backend`)
2. **processor** — containerized PPTX worker with LibreOffice (module: `processor`)
3. **frontend** — React + Vite frontend behind nginx (module: `frontend`)

Each service's Bicep module lives in `infra/{service}.bicep` and uses Azure Verified Modules for Container Apps.

### 8.3 Deployment Flow

```mermaid
flowchart TD
    A["azd auth login"] --> B["azd up"]
    B --> C["azd provision\n(Bicep → Azure resources)"]
    B --> D["azd deploy\n(remote Docker builds)"]

    C --> C1["Resource Group"]
    C --> C2["Storage Account + Azure Files share"]
    C --> C3["Azure AI Services account\n(OpenAI chat + embedding deployments)"]
    C --> C4["Azure AI Search (Basic tier)"]
    C --> C5["Container Apps Environment\n+ Log Analytics + App Insights"]
    C --> C6["Azure Container Registry"]

    D --> D1["Build & push backend → ACR → Container App"]
    D --> D2["Build & push processor → ACR → Container App"]
    D --> D3["Build & push frontend → ACR → Container App"]
```

---

## 9. Sample PPTX Test Data

We'll create 5 sample PPTX documents that simulate real project roadmap presentations:

### Sample 1: "Project Phoenix — CRM Consolidation"
- **Slides**: Title, Executive Summary, Architecture Overview, Gantt Chart (phases over 12 months), Risk Register (table), Team & Resources, Q3 Milestone Deep-dive, Technology Stack, Budget Summary, Next Steps
- **Visual elements**: Gantt chart (created with grouped shapes/rectangles), RAG status indicators, architecture diagram (shapes + connectors)

### Sample 2: "Project Atlas — Data Lakehouse Program"
- **Slides**: Title, Program Overview, Current State Assessment, Target Architecture, Migration Waves Timeline, Wave 1 Detail, Wave 2 Detail, Dependency Map, Risk & Mitigation (table), Governance & Decision Log
- **Visual elements**: Timeline with colored phases, dependency arrows, status matrices

### Sample 3: "Project Nimbus — Mobile Banking Launch"
- **Slides**: Title, Release Objectives, Market Rollout, Sprint Timeline, Feature Readiness Board, Risk Table, KPI Scorecard
- **Visual elements**: Release train timeline, stacked status bars, decision board, roadmap lanes

### Sample 4: "Project Helios — Zero Trust Security Uplift"
- **Slides**: Title, Executive Summary, Identity Workstreams, Control Heatmap, Milestone Tracker, Risk & Mitigation, Funding Needs
- **Visual elements**: Heatmap grid, workstream swim lanes, milestone table, color-coded risk indicators

### Sample 5: "Project Orion — Copilot Rollout"
- **Slides**: Title, Vision & Objectives, Capability Roadmap, Sprint Timeline, Data Pipeline Architecture, Model Training Infrastructure, Integration Points, Team Allocation (table), KPIs & Success Metrics, Phase Gate Criteria
- **Visual elements**: Horizontal roadmap with swim lanes, sprint timeline bars, tech stack diagram

These samples will include:
- Tables (milestones, RAID logs, resource allocations)
- Gantt-style charts built with shapes (rectangles with date labels)
- Status indicators (colored circles: green/amber/red)
- Architecture diagrams (shapes + connectors)
- Speaker notes with additional context

---

## 10. Implementation Phases

### Phase 1: Foundation (Week 1-2)
- [x] Set up backend, processor, and frontend repository structure
- [x] Create sample PPTX documents with python-pptx (5 samples with realistic project data)
- [x] Implement python-pptx extraction module (text, tables, chart data, notes)
- [x] Implement slide classification logic (visual-heavy detection)
- [x] Add local Docker Compose workflow for backend + processor + frontend

### Phase 2: Visual Pipeline (Week 2-3)
- [x] Build Docker image with LibreOffice + pdf2image
- [x] Implement slide-to-image rendering (selective, only flagged slides)
- [x] Implement LLM vision analysis with structured prompts (gpt-4o-mini via `LLMEnricher`)
- [x] Implement text-only LLM analysis for structurally complex non-visual slides
- [x] Implement deck-level metadata extraction (technologies, project status)
- [x] Implement document structuring/merging pass with deduplication
- [x] Define and validate Pydantic schema for structured output
- [ ] Write integration tests with sample PPTX files

### Phase 3: Indexing & Search (Week 3-4)
- [x] Write Bicep modules for AI Search + Storage + OpenAI (AVM-based)
- [x] Create AI Search index schema (slide-level, vector config, semantic config)
- [x] Implement embedding generation (text-embedding-3-small)
- [x] Implement AI Search push indexing (via backend `AiSearchClient`)
- [x] Implement upload-time indexing in backend `/api/process/upload`
- [x] Implement LLM-powered answer generation in search endpoint
- [x] Implement local fallback search over `data/processed` JSON files
- [x] Test end-to-end: upload PPTX → process → AI Search index

### Phase 4: Agent & Query Layer (Week 4-5)
- [ ] Set up AI Foundry hub + project via Bicep
- [ ] Configure Foundry Agent with AI Search tool
- [ ] Add Code Interpreter tool for timeline calculations
- [ ] Define agent system instructions and test queries
- [ ] Test all query patterns (status, timeline, comparison, dependency, slide search)

### Phase 5: Frontend POC (Week 5-6)
- [x] Build React/Vite interface with file upload and project search
- [x] Add PPTX file upload with progress tracking
- [x] Add project dashboard view (list indexed projects, search results)
- [x] Build Docker image for frontend app (nginx-based)
- [x] Write Container Apps Bicep module (AVM-based)

### Phase 6: Integration & Deployment (Week 6-7)
- [x] Complete all Bicep modules (AVM-based: storage, container apps, AI services)
- [x] Configure azure.yaml for azd (3 Docker services with remote ACR builds)
- [x] Test `azd up` end-to-end from scratch
- [ ] Add post-provisioning hooks (index creation, agent setup)
- [ ] Load testing with 50+ sample documents
- [ ] Documentation and runbook

---

## 11. Key Design Decisions & Rationale

### 11.1 Why Not Traditional Chunking?

Roadmap PPTX data is fundamentally **structured, not sequential**. A Gantt chart encodes a data structure (tasks × time × dependencies), not a narrative. Chunking this into 500-token windows destroys the structure. Instead, we extract the structure directly using LLM-assisted analysis and store it as typed fields in AI Search.

This enables:
- **Filter queries**: "Show me all milestones due in Q3 2026" → date range filter
- **Aggregation**: "How many projects are at risk?" → facet on status field
- **Comparison**: "Compare Project A and B timelines" → retrieve both structured docs, present side-by-side
- **Semantic search fallback**: For open-ended questions, the `project_summary` and `full_text` fields provide traditional semantic search

### 11.2 Why Programmatic Triage Before Vision?

At 500+ documents with ~15 slides each = ~7,500+ slides. Sending all to GPT-4o vision would cost:
- ~$0.003 per image (assuming 1024x1024 at standard detail) × 7,500 = ~$22.50 per full re-index
- Plus output token costs for structured extraction

With programmatic triage, we estimate only 30-50% of slides need vision (those with Gantt charts, diagrams, complex visuals). The rest are text/table slides where python-pptx extraction is sufficient and free.

**Cost estimate with triage**: ~$7-11 per full re-index instead of ~$22+ — a 2-3x saving.

### 11.3 Why Foundry Agent over Simple RAG?

Simple RAG (retrieve → generate) works for single-document Q&A but fails for:
- **Cross-project comparison**: Requires retrieving multiple documents and reasoning across them
- **Timeline arithmetic**: "Which milestones are due in the next 30 days?" requires date math
- **Multi-hop queries**: "What projects depend on Project Phoenix's Phase 2?" requires following dependency chains
- **Structured output**: Generating comparison tables, timeline views

A Foundry Agent with tools can:
1. First search AI Search for relevant projects
2. Then use Code Interpreter to process dates, generate tables
3. Then formulate a coherent answer citing sources

### 11.4 Why Container Apps over AI Search Indexer + Custom Skillset?

While AI Search supports custom skillsets (call Azure Functions during indexing), this architecture has limitations:
- Custom skills have **30-second timeout per batch** — LLM vision analysis can take longer
- No easy way to do the multi-stage pipeline (triage → render → vision → merge) within skillset constraints
- Debugging skillset failures is harder than debugging standalone services
- We need persistent state (rendered images) between stages
- The processor container requires LibreOffice installed (~500MB), which fits Container Apps better than Azure Functions

A dedicated processor Container App gives full control over the pipeline with shared storage, retries, logging, and no timeout constraints.

---

## 12. Cost Estimates (500-document baseline)

| Resource | Monthly Estimate | Notes |
|---|---|---|
| Azure AI Search (Basic) | ~$75 | 15 GB storage, 3 replicas |
| Azure OpenAI (GPT-4o) | ~$30-60 | Ingestion vision + chat queries. ~50K input tokens/mo for chat, ~500K for batch ingestion |
| Azure OpenAI (Embeddings) | ~$2-5 | text-embedding-3-small, ~500 docs × 2K tokens |
| Azure Container Apps (Processor) | ~$10-20 | Consumption plan, scales to zero when idle |
| Azure Blob Storage | ~$1-2 | PPTX files + processed JSON + rendered images |
| Azure Container Apps (Backend + Frontend) | ~$15-35 | Consumption plan, ~low traffic for POC |
| Container Registry (Basic) | ~$5 | Remote Docker builds for 3 services |
| AI Foundry | ~$0 (preview/included) | Agent runtime costs are Azure OpenAI token costs |
| App Insights | ~$5-10 | Depending on ingestion volume |
| **Total** | **~$145-210/mo** | For POC. Production will scale with usage. |

---

## 13. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| LLM hallucination in extraction (incorrect dates, phantom milestones) | High — bad data in index | Confidence scoring + human review for low-confidence extractions. Compare programmatic data against LLM output for consistency. |
| LibreOffice rendering fidelity | Medium — Gantt chart may look different from PowerPoint | Test with diverse PPTX templates. Consider fallback to commercial renderer (Aspose) if fidelity is critical. |
| GPT-4o vision misinterpreting Gantt charts | High — wrong timeline data | Use programmatic chart data (python-pptx) as ground truth where available. Vision output validates/supplements, doesn't replace. |
| Container App cold start with LibreOffice | Medium — slow first invocation after scale-to-zero | Use minimum replica count or keep-alive for production. Acceptable for POC on Consumption plan. |
| Token limits for large presentations (50+ slides) | Medium — can't fit all in one LLM call | Process per-slide, merge in batches. Final structuring call works on condensed per-slide summaries, not raw content. |
| AI Search complex type limitations | Low — nested arrays have query limitations | Design index schema to balance normalization. Use flattened fields where cross-filtering is critical. |

---

## 14. Success Criteria for POC

1. **End-to-end pipeline works**: Upload a PPTX → processor extracts and structures it → JSON in AI Search within 5 minutes
2. **Gantt chart extraction accuracy**: Milestones, dates, and statuses extracted from sample Gantt charts with ≥80% accuracy
3. **All query types work**: Demonstrate each of the 7 query patterns from Section 7.2 returning correct results
4. **azd up works from scratch**: A fresh `azd up` provisions all resources and deploys the app successfully
5. **Cross-project queries work**: Agent can compare two projects and identify overlapping timelines or resource conflicts
6. **Sample data indexed**: All 5 sample PPTX documents fully processed and queryable

---

## 15. Open Questions & Future Considerations

1. **Incremental updates**: When a PPTX is re-uploaded (updated version), should we version the project data or overwrite? For POC, overwrite by matching on file_name.
2. **PPTX template standardization**: If the organization uses standard slide templates, extraction accuracy improves dramatically. Consider a "template learning" phase where the system is trained on the org's specific layouts.
3. **Real-time collaboration data**: PPTX doesn't capture "last updated" per slide. Consider integrating with SharePoint/OneDrive APIs for change tracking.
4. **Multi-language support**: International teams may have PPTX in different languages. GPT-4o handles this natively, but index fields/search may need multilingual analyzers.
5. **Feedback loop**: Build a mechanism where users can correct extraction errors. These corrections become fine-tuning data for future extraction accuracy improvements.
