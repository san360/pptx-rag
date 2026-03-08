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

```
                    ┌──────────────────────────────────────────────┐
                    │          Azure Blob Storage                  │
                    │          (PPTX Upload Container)             │
                    └────────────────┬─────────────────────────────┘
                                     │ Event Grid Trigger
                                     ▼
                    ┌──────────────────────────────────────────────┐
                    │          Backend API                         │
                    │          (FastAPI Orchestrator)              │
                    │                                              │
                    │  ● Uploads PPTX files                        │
                    │  ● Dispatches processing jobs                │
                    │  ● Serves structured project data            │
                    └────────────────┬─────────────────────────────┘
                                     │ HTTP
                                     ▼
                    ┌──────────────────────────────────────────────┐
                    │          Processor Service                   │
                    │          (FastAPI Worker Container)          │
                    │                                              │
                    │  ┌─────────────────────────────────────┐    │
                    │  │  Stage 1: Programmatic Triage       │    │
                    │  │  (python-pptx)                      │    │
                    │  │  ● Extract all text per slide       │    │
                    │  │  ● Extract tables → markdown        │    │
                    │  │  ● Extract chart data → JSON        │    │
                    │  │  ● Detect visual-heavy slides       │    │
                    │  │  ● Extract speaker notes            │    │
                    │  │  ● Extract core properties          │    │
                    │  └──────────────┬──────────────────────┘    │
                    │                 │                             │
                    │  ┌──────────────▼──────────────────────┐    │
                    │  │  Stage 2: Visual Extraction          │    │
                    │  │  (LibreOffice → pdf2image)           │    │
                    │  │  ● Convert PPTX → PDF → PNG          │    │
                    │  │  ● Only for slides flagged as       │    │
                    │  │    visual-heavy in Stage 1           │    │
                    │  └──────────────┬──────────────────────┘    │
                    │                 │                             │
                    │  ┌──────────────▼──────────────────────┐    │
                    │  │  Stage 3: LLM Vision Analysis       │    │
                    │  │  (Azure OpenAI GPT-4o/GPT-5)        │    │
                    │  │  ● Send slide images + extracted    │    │
                    │  │    text as context                   │    │
                    │  │  ● Describe Gantt charts, diagrams  │    │
                    │  │  ● Extract milestones, dates,       │    │
                    │  │    dependencies from visuals         │    │
                    │  └──────────────┬──────────────────────┘    │
                    │                 │                             │
                    │  ┌──────────────▼──────────────────────┐    │
                    │  │  Stage 4: Document Structuring       │    │
                    │  │  (Azure OpenAI GPT-4o/GPT-5)        │    │
                    │  │  ● Merge programmatic + vision data │    │
                    │  │  ● Produce structured JSON per deck │    │
                    │  │  ● Validate against schema          │    │
                    │  └──────────────┬──────────────────────┘    │
                    │                 │                             │
                    │  ┌──────────────▼──────────────────────┐    │
                    │  │  Stage 5: Indexing                   │    │
                    │  │  ● Compute embeddings (summary)     │    │
                    │  │  ● Push to Azure AI Search           │    │
                    │  │  ● Store raw JSON in Blob Storage   │    │
                    │  └─────────────────────────────────────┘    │
                    └──────────────────────────────────────────────┘
                                     │
                                     ▼
                    ┌──────────────────────────────────────────────┐
                    │          Azure AI Search                     │
                    │          (Structured Project Index)          │
                    └────────────────┬─────────────────────────────┘
                                     │
                                     ▼
                    ┌──────────────────────────────────────────────┐
                    │     Azure AI Foundry Agent                   │
                    │     ● AI Search tool (retrieval)             │
                    │     ● Code Interpreter (timeline analysis)   │
                    │     ● Function Calling (custom queries)      │
                    └────────────────┬─────────────────────────────┘
                                     │
                                     ▼
                    ┌──────────────────────────────────────────────┐
                    │     React + Vite Frontend                    │
                    │     (Container App / Static Hosting)         │
                    │     ● Chat interface                         │
                    │     ● File upload                            │
                    │     ● Project dashboard                     │
                    └──────────────────────────────────────────────┘
```

### 4.2 Azure Resource Map

| Resource | Purpose | SKU/Tier |
|---|---|---|
| **Azure Blob Storage** | PPTX file storage + processed JSON output | Standard LRS |
| **Azure Function App** | Ingestion pipeline orchestrator | Consumption (Linux, Python) |
| **Azure OpenAI Service** | GPT-4o/GPT-5 for vision + structuring + chat, text-embedding-3-large for vectors | Standard S0 |
| **Azure AI Search** | Structured project index with hybrid search | Basic (S1 for production) |
| **Azure Container Apps** | Backend API + frontend hosting | Consumption |
| **Azure Container Registry** | Docker images for Streamlit app | Basic |
| **Azure AI Foundry** | Agent orchestration with tool-use | Standard |
| **Azure Monitor / App Insights** | Observability | Pay-as-you-go |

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
A slide is flagged as "visual-heavy" (requiring LLM vision) when:
1. Has images/pictures that may be Gantt charts, timelines, or architecture diagrams
2. Has SmartArt or grouped shapes that form visual structures
3. Has chart objects where data extraction alone loses the visual narrative
4. Has low text-to-shape ratio (many shapes but little extractable text)
5. Has shapes positioned in a timeline-like horizontal arrangement

### 5.2 Stage 2: Selective Slide Rendering

Only flagged slides are rendered to images:
- **LibreOffice headless** converts the full PPTX to PDF
- **pdf2image** extracts only the flagged slide pages as PNG (300 DPI)
- This saves significant LLM API costs at scale (500+ docs) — typically only 30-50% of slides need vision analysis

**Docker consideration**: The Function App container needs LibreOffice installed (~500MB). Use a custom Docker image with `libreoffice-writer libreoffice-impress poppler-utils` pre-installed.

### 5.3 Stage 3: LLM Vision Analysis

For each flagged slide image, send to GPT-4o/GPT-5 with:
- The slide image
- The programmatically extracted text from that slide (as context)
- A structured prompt requesting specific roadmap/project elements

**Extraction prompt strategy:**
The prompt should request extraction of:
1. **Visual type identification**: "Is this a Gantt chart, timeline, architecture diagram, org chart, or other?"
2. **Milestone extraction**: Name, start date, end date, status (complete/in-progress/planned), owner
3. **Dependency identification**: Which items depend on which
4. **Phase/workstream grouping**: How activities are organized
5. **Status indicators**: Color coding meaning (red/amber/green), completion percentages
6. **Key callouts**: Important annotations, highlighted items, decision points

The LLM should respond in a structured JSON format that maps to the AI Search schema.

### 5.4 Stage 4: Document Structuring

A final LLM pass merges all per-slide data into a single structured JSON document:

**Input**: All per-slide extractions (programmatic + vision) for the entire deck
**Output**: One structured JSON document conforming to the AI Search index schema

This pass performs:
- **Deduplication**: Milestone mentioned on title slide and Gantt slide → one entry
- **Cross-slide context**: Phase described on slide 3 links to timeline on slide 7
- **Inference**: If a Gantt shows "Phase 2: Q3 2026" and text says "Phase 2: Payment Integration", merge them
- **Summary generation**: A concise narrative summarizing the project and its roadmap
- **Confidence scoring**: Flag items where extraction confidence is low

### 5.5 Stage 5: Indexing

Push the structured JSON into Azure AI Search with:
- **Vector field**: Embedding of the project summary for semantic search
- **Filterable fields**: Project name, status, dates, owners
- **Searchable fields**: Full text, milestone descriptions, notes
- **Facetable fields**: Status, project phase, owner/team

---

## 6. AI Search Index Schema

The index stores one document per PPTX file:

```
Index: "projects"
─────────────────────────────────────────────────────
Field                     Type              Features
─────────────────────────────────────────────────────
id                        String            Key
file_name                 String            Filterable, Sortable
file_path                 String            Retrievable
ingestion_date            DateTimeOffset    Filterable, Sortable
project_name              String            Searchable, Filterable
project_status            String            Filterable, Facetable
project_summary           String            Searchable
project_description       String            Searchable
project_owner             String            Filterable, Facetable
team                      String            Filterable, Facetable
start_date                DateTimeOffset    Filterable, Sortable
end_date                  DateTimeOffset    Filterable, Sortable
current_phase             String            Filterable, Facetable
phases                    Collection(Complex)
  ├── phase_name          String            Searchable
  ├── status              String            Filterable
  ├── start_date          DateTimeOffset    Filterable
  ├── end_date            DateTimeOffset    Filterable
  └── description         String            Searchable
milestones                Collection(Complex)
  ├── name                String            Searchable
  ├── date                DateTimeOffset    Filterable, Sortable
  ├── status              String            Filterable
  ├── owner               String            Filterable
  ├── dependencies        Collection(String)
  └── description         String            Searchable
risks                     Collection(Complex)
  ├── description         String            Searchable
  ├── severity            String            Filterable
  ├── mitigation          String            Searchable
  └── owner               String            Filterable
key_decisions             Collection(Complex)
  ├── decision            String            Searchable
  ├── date                DateTimeOffset    Filterable
  └── rationale           String            Searchable
resources                 Collection(Complex)
  ├── name                String            Filterable
  ├── role                String            Filterable
  └── allocation          String
technologies              Collection(String) Filterable, Facetable
slide_summaries           Collection(Complex)
  ├── slide_number        Int32
  ├── title               String            Searchable
  ├── content_summary     String            Searchable
  └── visual_description  String            Searchable
full_text                 String            Searchable
summary_vector            Collection(Single) Vector (1536 dims)
extraction_confidence     Double            Filterable
raw_json_path             String            Retrievable
─────────────────────────────────────────────────────
```

**Search configuration:**
- **Semantic configuration**: Prioritize `project_summary`, `project_description` as title/content fields
- **Scoring profile**: Boost `project_name`, `milestones.name`, `project_summary`
- **Vector search**: HNSW algorithm on `summary_vector` using text-embedding-3-large (1536 dims)
- **Hybrid search**: Combine keyword + vector for best results

---

## 7. Foundry Agent Design

### 7.1 Agent Configuration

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
├── azure.yaml                    # azd project definition
├── infra/
│   ├── main.bicep                # Main orchestration
│   ├── main.parameters.json      # Environment parameters
│   ├── abbreviations.json        # Resource naming conventions
│   ├── modules/
│   │   ├── ai-search.bicep       # Azure AI Search
│   │   ├── openai.bicep           # Azure OpenAI with model deployments
│   │   ├── storage.bicep          # Blob Storage (upload + processed containers)
│   │   ├── function-app.bicep     # Azure Function App (ingestion pipeline)
│   │   ├── container-apps.bicep   # Container Apps Environment + Streamlit app
│   │   ├── container-registry.bicep # ACR for Docker images
│   │   ├── foundry.bicep          # AI Foundry hub + project
│   │   ├── monitoring.bicep       # App Insights + Log Analytics
│   │   └── security.bicep         # Managed identities + role assignments
│   └── scripts/
│       ├── create-search-index.sh # Post-provisioning: create AI Search index
│       └── deploy-agent.sh        # Post-provisioning: deploy Foundry Agent
├── backend/                       # FastAPI orchestration API
│   ├── Dockerfile
│   ├── app.py                     # API entry point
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
│   ├── pipeline.py                # Structuring + persistence logic
│   └── requirements.txt
├── frontend/                      # React + Vite application
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api.ts
│       └── styles.css
├── data/
│   └── samples/                   # Sample PPTX files for testing
├── docs/
│   └── ARCHITECTURE_AND_PLAN.md   # This document
├── tests/
│   ├── test_extraction.py
│   ├── test_structuring.py
│   └── test_indexing.py
└── scripts/
    ├── local-dev.sh               # Local development setup
    └── generate-sample-pptx.py    # Script to create sample test data
```

### 8.2 azd Configuration (azure.yaml)

The `azure.yaml` should define three services:
1. **backend** — FastAPI orchestration API
2. **processor** — containerized PPTX worker with LibreOffice
3. **frontend** — Vite/React frontend

### 8.3 Deployment Flow

```
azd auth login
azd init
azd env new pptx-rag-dev
azd up
  ├── azd provision (Bicep → Azure resources)
  │   ├── Resource Group
  │   ├── Storage Account + containers (pptx-uploads, processed)
  │   ├── Azure OpenAI (gpt-4o + text-embedding-3-large deployments)
  │   ├── Azure AI Search (Basic tier)
  │   ├── Function App (containerized)
  │   ├── Container Apps Env + Streamlit app
  │   ├── Container Registry
  │   ├── AI Foundry Hub + Project
  │   ├── App Insights + Log Analytics
  │   └── Managed Identity + RBAC role assignments
  ├── azd deploy
  │   ├── Build & push ingestion Function container → ACR
  │   └── Build & push Streamlit container → ACR → Container Apps
  └── Post-provision hooks
      ├── Create AI Search index with schema
      └── Configure Foundry Agent with tools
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
- [ ] Set up backend, processor, and frontend repository structure
- [ ] Create sample PPTX documents with python-pptx (5 samples with realistic project data)
- [ ] Implement python-pptx extraction module (text, tables, chart data, notes)
- [ ] Implement slide classification logic (visual-heavy detection)
- [ ] Add local Docker Compose workflow for backend + processor + frontend

### Phase 2: Visual Pipeline (Week 2-3)
- [ ] Build Docker image with LibreOffice + pdf2image
- [ ] Implement slide-to-image rendering (selective, only flagged slides)
- [ ] Implement GPT-4o vision analysis with structured prompts
- [ ] Implement document structuring/merging pass
- [ ] Define and validate Pydantic schema for structured output
- [ ] Write integration tests with sample PPTX files

### Phase 3: Indexing & Search (Week 3-4)
- [ ] Write Bicep modules for AI Search + Storage + OpenAI
- [ ] Create AI Search index schema (all fields, vector config, semantic config)
- [ ] Implement embedding generation (text-embedding-3-large)
- [ ] Implement AI Search push indexing
- [ ] Implement Azure Function with Blob trigger
- [ ] Test end-to-end: upload PPTX → Function → AI Search

### Phase 4: Agent & Query Layer (Week 4-5)
- [ ] Set up AI Foundry hub + project via Bicep
- [ ] Configure Foundry Agent with AI Search tool
- [ ] Add Code Interpreter tool for timeline calculations
- [ ] Define agent system instructions and test queries
- [ ] Test all query patterns (status, timeline, comparison, dependency, slide search)

### Phase 5: Frontend POC (Week 5-6)
- [ ] Build React/Vite chat interface with Foundry Agent
- [ ] Add PPTX file upload with progress tracking
- [ ] Add project dashboard view (list indexed projects, status overview)
- [ ] Build Docker image for frontend app
- [ ] Write Container Apps Bicep module

### Phase 6: Integration & Deployment (Week 6-7)
- [ ] Complete all Bicep modules
- [ ] Configure azure.yaml for azd
- [ ] Test `azd up` end-to-end from scratch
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

### 11.4 Why Azure Functions over AI Search Indexer + Custom Skillset?

While AI Search supports custom skillsets (call Azure Functions during indexing), this architecture has limitations:
- Custom skills have **30-second timeout per batch** — LLM vision analysis can take longer
- No easy way to do the multi-stage pipeline (triage → render → vision → merge) within skillset constraints
- Debugging skillset failures is harder than debugging standalone Functions
- We need persistent state (rendered images) between stages

A standalone Azure Function gives full control over the pipeline with retries, logging, and no timeout constraints.

---

## 12. Cost Estimates (500-document baseline)

| Resource | Monthly Estimate | Notes |
|---|---|---|
| Azure AI Search (Basic) | ~$75 | 15 GB storage, 3 replicas |
| Azure OpenAI (GPT-4o) | ~$30-60 | Ingestion vision + chat queries. ~50K input tokens/mo for chat, ~500K for batch ingestion |
| Azure OpenAI (Embeddings) | ~$2-5 | text-embedding-3-large, ~500 docs × 2K tokens |
| Azure Functions (Consumption) | ~$5-10 | Pay-per-execution, ~500 invocations/mo |
| Azure Blob Storage | ~$1-2 | PPTX files + processed JSON + rendered images |
| Azure Container Apps | ~$15-35 | Backend API + frontend app, consumption plan, ~low traffic for POC |
| Container Registry (Basic) | ~$5 | Storing 3 container images |
| AI Foundry | ~$0 (preview/included) | Agent runtime costs are Azure OpenAI token costs |
| App Insights | ~$5-10 | Depending on ingestion volume |
| **Total** | **~$140-200/mo** | For POC. Production will scale with usage. |

---

## 13. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| LLM hallucination in extraction (incorrect dates, phantom milestones) | High — bad data in index | Confidence scoring + human review for low-confidence extractions. Compare programmatic data against LLM output for consistency. |
| LibreOffice rendering fidelity | Medium — Gantt chart may look different from PowerPoint | Test with diverse PPTX templates. Consider fallback to commercial renderer (Aspose) if fidelity is critical. |
| GPT-4o vision misinterpreting Gantt charts | High — wrong timeline data | Use programmatic chart data (python-pptx) as ground truth where available. Vision output validates/supplements, doesn't replace. |
| Azure Function cold start with LibreOffice container | Medium — slow first invocation | Use Premium plan or pre-warmed instances for production. Acceptable for POC on Consumption plan. |
| Token limits for large presentations (50+ slides) | Medium — can't fit all in one LLM call | Process per-slide, merge in batches. Final structuring call works on condensed per-slide summaries, not raw content. |
| AI Search complex type limitations | Low — nested arrays have query limitations | Design index schema to balance normalization. Use flattened fields where cross-filtering is critical. |

---

## 14. Success Criteria for POC

1. **End-to-end pipeline works**: Upload a PPTX → Function processes it → structured JSON in AI Search within 5 minutes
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
