# Debug Pane — Processing Flow Visualiser

> **Goal**: A separate, collapsible pane in the UI that mirrors back every extraction
> step and classification decision for a deck being processed — in real-time.

---

## 1 · What the user sees

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  PPTX RAG Control Room                                        [🔍 Debug ▸]  │
├──────────────────────────────────────┬───────────────────────────────────────┤
│  (existing left pane — controls)     │  (existing right pane — results)      │
│                                      │                                       │
│  Search / Upload / Sample queries    │  AI answer, search hits, etc.         │
│                                      │                                       │
├──────────────────────────────────────┴───────────────────────────────────────┤
│  ◀ DEBUG PANE  (slide-out from bottom or right, toggled by button above)     │
│                                                                              │
│  ┌─ DECK: digital-learning-platform.pptx ──────────────────────────────────┐ │
│  │  Pipeline Progress ████████░░░░  62 %   (5 / 8 slides)                 │ │
│  │                                                                         │ │
│  │  Stage 1 · Triage        ✅ complete   0.4 s                            │ │
│  │  Stage 2 · Rendering     ✅ complete   3.2 s  (3 slides rendered)       │ │
│  │  Stage 3 · LLM Analysis  ⏳ running    slide 5/8                        │ │
│  │  Stage 4 · Merge & Save  ○ pending                                      │ │
│  ├─────────────────────────────────────────────────────────────────────────┤ │
│  │  SLIDE CARDS (horizontal scroll)                                        │ │
│  │                                                                         │ │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐               │ │
│  │  │ Slide 1  │  │ Slide 2  │  │ Slide 3  │  │ Slide 4  │  ...          │ │
│  │  │ ──────── │  │ ──────── │  │ ──────── │  │ ──────── │               │ │
│  │  │ LOCAL    │  │ LLM TEXT │  │ LLM+VIS  │  │ LOCAL    │               │ │
│  │  │          │  │          │  │ ┌──────┐ │  │          │               │ │
│  │  │ "EDUCA…" │  │ "Exec…"  │  │ │ img  │ │  │ "Key…"   │               │ │
│  │  │          │  │          │  │ └──────┘ │  │          │               │ │
│  │  │ ✅ done  │  │ ✅ done  │  │ ⏳ LLM   │  │ ✅ done  │               │ │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘               │ │
│  │                                                                         │ │
│  │  ┌ Slide 3 Detail (click to expand) ──────────────────────────────────┐ │ │
│  │  │ Classification: visual_heavy=true, needs_llm=true                  │ │ │
│  │  │ Reasons: images=1, charts=1, auto_shapes=4                         │ │ │
│  │  │ Path: A — Vision LLM                                               │ │ │
│  │  │ Render time: 1.8 s   │  LLM latency: 2.4 s                        │ │ │
│  │  │ Tokens: prompt=1 204, completion=387, total=1 591                   │ │ │
│  │  │ ┌────────────────────────────────────────────────────────────────┐  │ │ │
│  │  │ │  [Rendered PNG preview — 200 px thumbnail]                     │  │ │ │
│  │  │ └────────────────────────────────────────────────────────────────┘  │ │ │
│  │  │ Extracted text (raw):                                              │ │ │
│  │  │   "Program Roadmap  Phase 1 — Platform Build ..."                  │ │ │
│  │  │ LLM summary:                                                       │ │ │
│  │  │   "The Roadmap slide shows 5 sequential phases …"                  │ │ │
│  │  │ Technologies: [cloud-native, PWA, …]                               │ │ │
│  │  │ Milestones extracted: 4   │  Risks extracted: 1                    │ │ │
│  │  └────────────────────────────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 1.1 Slide card anatomy

Each card is a compact vertical tile (~140 × 180 px):

| Element | Source |
|---------|--------|
| **Slide number & title** | `SlideSummary.slide_number`, `.title` |
| **Path badge** | Derived from `visual_heavy` + `needs_llm` flags |
| **Preview** | If `visual_heavy` → thumbnail of rendered PNG (`assets[0].relative_path`); else → first ~80 chars of extracted text |
| **Status indicator** | `pending` → `running` → `done` / `error` |

Badge colours:

| Badge | Condition | Colour |
|-------|-----------|--------|
| `LOCAL` | `needs_llm=false` | grey |
| `LLM TEXT` | `needs_llm=true`, `visual_heavy=false` | blue |
| `LLM + VISION` | `visual_heavy=true` | purple |

### 1.2 Expanded slide detail

Clicking a card opens an inline detail panel showing everything the pipeline
extracted and decided for that slide — text, image preview, LLM output,
token counts, latencies, classification reasons.

---

## 2 · Real-time event delivery

### Option A — Server-Sent Events (SSE) — recommended for v1

Simplest to implement; no extra infrastructure.

```
Frontend                    Backend                   Processor
   │                           │                          │
   │─ POST /api/process/upload │                          │
   │   (returns job_id)        │                          │
   │                           │                          │
   │─ GET /api/process/{id}/events (SSE stream) ─────────▶│
   │   ◀── event: stage_start  {stage:"triage"}           │
   │   ◀── event: slide_classified {slide:1, ...}         │
   │   ◀── event: slide_classified {slide:2, ...}         │
   │   ◀── event: stage_complete {stage:"triage"}         │
   │   ◀── event: stage_start  {stage:"rendering"}        │
   │   ◀── event: slide_rendered {slide:3, path:"..."}    │
   │   ◀── event: stage_start  {stage:"llm_analysis"}     │
   │   ◀── event: slide_analyzed {slide:2, tokens:...}    │
   │   ◀── event: slide_analyzed {slide:3, tokens:...}    │
   │   ◀── event: stage_complete {stage:"llm_analysis"}   │
   │   ◀── event: stage_start  {stage:"merge"}            │
   │   ◀── event: deck_complete {deck_id:"44d3..."}       │
   │   ◀── (stream closes)                                │
```

**How it works**:

1. `POST /api/process/upload` becomes **async** — saves the file, creates a
   `job_id`, returns it immediately, and kicks off processing in a background
   task.
2. A new `GET /api/process/{job_id}/events` endpoint streams SSE events.
3. The processor pipeline emits structured events via a callback; the backend
   buffers them and pushes them over the SSE connection.
4. Frontend uses `EventSource` (native browser API) to receive and render.

**Pros**: Zero new infra, works locally with `docker compose`, trivial to
implement with FastAPI's `StreamingResponse`.

**Cons**: Single-directional; one connection per client; if backend restarts
mid-stream the client must reconnect (browser `EventSource` auto-reconnects).

### Option B — Azure Web PubSub

Better for multi-client fan-out, persistent connections, and production scale.

```
Frontend ◀──── WebSocket ────▶ Azure Web PubSub
                                       ▲
                                       │  REST publish
                                       │
                              Backend / Processor
```

**How it works**:

1. Backend provisions a **group** per `job_id`.
2. Frontend requests a client access token (JWT) for that group.
3. Processor publishes JSON events to the group via the Web PubSub REST API.
4. Frontend receives them over WebSocket instantly.

**Implementation sketch**:

```python
# backend — generate client token
from azure.messaging.webpubsubservice import WebPubSubServiceClient
wps = WebPubSubServiceClient.from_connection_string(conn_str, hub="processing")

@app.get("/api/process/{job_id}/ws-token")
def get_token(job_id: str):
    token = wps.get_client_access_token(
        roles=[f"webpubsub.joinLeaveGroup.{job_id}"],
        groups=[job_id],
    )
    return {"url": token["url"]}
```

```typescript
// frontend
const { url } = await api.getWsToken(jobId)
const ws = new WebSocket(url)
ws.onmessage = (e) => {
  const event = JSON.parse(e.data)
  dispatch(event)  // update debug pane state
}
```

**Pros**: Scales to many concurrent viewers; persistent WebSocket; Azure-managed.

**Cons**: Requires an Azure resource; adds a dependency for local dev (can be
stubbed with the SSE fallback).

### Option C — Hybrid (recommended for production)

Use **SSE locally** (zero-infra dev loop) and **Web PubSub in Azure** — the
frontend auto-detects which transport is available.

```typescript
function connectToProcessingEvents(jobId: string) {
  if (WEB_PUBSUB_ENABLED) {
    return connectViaPubSub(jobId)   // WebSocket
  }
  return connectViaSSE(jobId)        // EventSource fallback
}
```

---

## 3 · Event schema

All events share a common envelope:

```jsonc
{
  "job_id": "abc123",
  "timestamp": "2026-03-10T14:22:01.123Z",
  "event": "<event_type>",
  "data": { /* event-specific payload */ }
}
```

### Event catalogue

| Event | Emitted by | Payload |
|-------|------------|---------|
| `job_created` | Backend | `{ file_name, slide_count }` |
| `stage_start` | Pipeline | `{ stage: "triage"\|"rendering"\|"llm_analysis"\|"merge" }` |
| `stage_complete` | Pipeline | `{ stage, duration_ms }` |
| `slide_classified` | PptxExtractor | `{ slide_number, title, visual_heavy, needs_llm, reasons: string[], path: "A"\|"B"\|"C", extracted_text_preview: string (first 200 chars) }` |
| `slide_rendered` | SlideRenderer | `{ slide_number, asset_path, render_time_ms }` |
| `slide_analysis_start` | LLMEnricher | `{ slide_number, model, is_vision }` |
| `slide_analysis_complete` | LLMEnricher | `{ slide_number, summary, visual_analysis?, technologies[], milestones_count, risks_count, prompt_tokens, completion_tokens, total_tokens, latency_ms }` |
| `slide_analysis_error` | LLMEnricher | `{ slide_number, error }` |
| `deck_metadata_complete` | LLMEnricher | `{ project_name, project_status, technologies_count, milestones_count, risks_count }` |
| `deck_complete` | Pipeline | `{ deck_id, file_name, total_duration_ms, slides_processed }` |
| `deck_error` | Pipeline | `{ error }` |

---

## 4 · Local file-based event log

Every processing run writes a companion event log alongside the deck JSON:

```
data/processed/
  44d3be3324a7.json          ← existing ProcessedDeck
  44d3be3324a7.events.jsonl  ← NEW: newline-delimited JSON event log
  assets/
    digital-learning-platform-slide-3.png
```

Each line in `.events.jsonl` is one event from the table above:

```jsonl
{"job_id":"abc","timestamp":"...","event":"job_created","data":{"file_name":"digital-learning-platform.pptx","slide_count":8}}
{"job_id":"abc","timestamp":"...","event":"stage_start","data":{"stage":"triage"}}
{"job_id":"abc","timestamp":"...","event":"slide_classified","data":{"slide_number":1,"title":"EDUCATION","visual_heavy":false,"needs_llm":false,"reasons":[],"path":"C","extracted_text_preview":"EDUCATION"}}
...
{"job_id":"abc","timestamp":"...","event":"deck_complete","data":{"deck_id":"44d3be3324a7","total_duration_ms":12340,"slides_processed":8}}
```

This gives:
- **Full replay**: The debug pane can replay the entire flow for past uploads
  by fetching `GET /api/process/{deck_id}/events` (returns the `.events.jsonl`).
- **Offline debugging**: Anyone can inspect the log file directly.
- **No database needed**: Fits the existing file-based storage model.

### Replay vs live

| Scenario | Transport | Data source |
|----------|-----------|-------------|
| Upload in progress | SSE / WebSocket (live) | In-memory event buffer |
| Past upload (review) | REST `GET /api/process/{deck_id}/events` | `.events.jsonl` file |

---

## 5 · Backend changes

### 5.1 New model: `ProcessingEvent`

```python
# processor/models.py  (or a new shared events.py)

class ProcessingEvent(BaseModel):
    job_id: str
    timestamp: datetime
    event: str                       # event type name
    data: dict[str, Any]

class EventEmitter(Protocol):
    """Callback protocol — pipeline calls this to emit events."""
    def emit(self, event: str, data: dict[str, Any]) -> None: ...
```

### 5.2 Pipeline changes (`processor/pipeline.py`)

Thread an `EventEmitter` through the pipeline:

```python
class ProcessingPipeline:
    def __init__(self, ..., emitter: EventEmitter | None = None):
        self.emitter = emitter or NullEmitter()

    async def process(self, file_path: Path) -> ProcessedDeck:
        self.emitter.emit("stage_start", {"stage": "triage"})

        slides = self.extractor.extract(file_path)
        for s in slides:
            self.emitter.emit("slide_classified", {
                "slide_number": s.slide_number,
                "title": s.title,
                "visual_heavy": s.visual_heavy,
                "needs_llm": s.needs_llm,
                "reasons": s.classification_reasons,  # NEW field
                "path": "A" if s.visual_heavy else ("B" if s.needs_llm else "C"),
                "extracted_text_preview": s.text[:200],
            })

        self.emitter.emit("stage_complete", {"stage": "triage", "duration_ms": ...})
        # ... similar for rendering, llm_analysis, merge stages
```

**Changes to `PptxExtractor`**: Capture the *reasons* list (currently only
logged) and attach it to the slide data structure so the emitter can include it.

### 5.3 Async upload endpoint

```python
# backend/app.py

import asyncio
from collections import defaultdict

# In-memory event buffers keyed by job_id
_event_buffers: dict[str, list[ProcessingEvent]] = defaultdict(list)
_event_conditions: dict[str, asyncio.Event] = defaultdict(asyncio.Event)

@app.post("/api/process/upload")
async def upload_and_process(file: UploadFile):
    job_id = generate_job_id()
    destination = save_upload(file)

    # Kick off background task
    asyncio.create_task(_run_processing(job_id, destination))

    return {"job_id": job_id}


async def _run_processing(job_id: str, file_path: Path):
    emitter = BufferedEmitter(job_id, _event_buffers, _event_conditions)
    try:
        processed = await processor.process(file_path, emitter=emitter)
        # Write .events.jsonl alongside the deck JSON
        write_event_log(processed.id, _event_buffers[job_id])
        if ai_search:
            ai_search.index_deck(processed)
    finally:
        emitter.emit("__stream_end__", {})


@app.get("/api/process/{job_id}/events")
async def stream_events(job_id: str):
    """SSE endpoint — streams events as they arrive."""
    async def event_generator():
        idx = 0
        while True:
            buf = _event_buffers.get(job_id, [])
            while idx < len(buf):
                evt = buf[idx]
                yield f"event: {evt.event}\ndata: {evt.model_dump_json()}\n\n"
                if evt.event == "__stream_end__":
                    return
                idx += 1
            _event_conditions[job_id].clear()
            await _event_conditions[job_id].wait()

    return StreamingResponse(event_generator(), media_type="text/event-stream")
```

### 5.4 Replay endpoint for past uploads

```python
@app.get("/api/process/{deck_id}/events/replay")
async def replay_events(deck_id: str):
    """Return the saved .events.jsonl for a previously processed deck."""
    log_path = settings.processed_dir / f"{deck_id}.events.jsonl"
    if not log_path.exists():
        raise HTTPException(404, "No event log for this deck")
    events = [
        ProcessingEvent.model_validate_json(line)
        for line in log_path.read_text().splitlines()
        if line.strip()
    ]
    return events
```

---

## 6 · Frontend changes

### 6.1 New component tree

```
App.tsx
 ├── ControlPane (existing)
 ├── ResultsPane (existing)
 └── DebugPane (NEW — conditionally rendered)
      ├── DebugPaneToggle          (button in header)
      ├── PipelineProgress         (stage bars + overall %)
      ├── SlideCardStrip           (horizontal scrollable row)
      │    └── SlideCard × N       (compact card per slide)
      └── SlideDetailPanel         (expanded view for selected card)
           ├── ClassificationInfo  (flags, reasons, path badge)
           ├── SlidePreview        (image thumbnail or text excerpt)
           ├── LLMOutput           (summary, visual_analysis, tokens)
           └── ExtractionDetails   (technologies, milestones, risks)
```

### 6.2 State management

```typescript
// types/processing.ts

type ProcessingPath = 'A' | 'B' | 'C'
type SlideStatus = 'pending' | 'classified' | 'rendering' | 'analyzing' | 'done' | 'error'

interface SlideDebugState {
  slideNumber: number
  title: string
  status: SlideStatus
  path: ProcessingPath | null
  visualHeavy: boolean
  needsLlm: boolean
  reasons: string[]
  extractedTextPreview: string
  assetPath: string | null          // rendered PNG
  renderTimeMs: number | null
  summary: string | null
  visualAnalysis: string | null
  technologies: string[]
  milestonesCount: number
  risksCount: number
  promptTokens: number | null
  completionTokens: number | null
  totalTokens: number | null
  latencyMs: number | null
}

interface DebugPaneState {
  jobId: string | null
  fileName: string
  slideCount: number
  currentStage: string | null
  stageTimings: Record<string, number>    // stage → duration_ms
  slides: SlideDebugState[]
  selectedSlide: number | null            // for detail panel
  completed: boolean
  error: string | null
}
```

### 6.3 SSE hook

```typescript
// hooks/useProcessingEvents.ts

function useProcessingEvents(jobId: string | null) {
  const [state, dispatch] = useReducer(debugReducer, initialDebugState)

  useEffect(() => {
    if (!jobId) return
    const es = new EventSource(`/api/process/${jobId}/events`)

    es.addEventListener('slide_classified', (e) => {
      dispatch({ type: 'SLIDE_CLASSIFIED', payload: JSON.parse(e.data) })
    })
    es.addEventListener('slide_rendered', (e) => {
      dispatch({ type: 'SLIDE_RENDERED', payload: JSON.parse(e.data) })
    })
    es.addEventListener('slide_analysis_complete', (e) => {
      dispatch({ type: 'SLIDE_ANALYZED', payload: JSON.parse(e.data) })
    })
    es.addEventListener('stage_start', (e) => {
      dispatch({ type: 'STAGE_START', payload: JSON.parse(e.data) })
    })
    es.addEventListener('stage_complete', (e) => {
      dispatch({ type: 'STAGE_COMPLETE', payload: JSON.parse(e.data) })
    })
    es.addEventListener('deck_complete', (e) => {
      dispatch({ type: 'DECK_COMPLETE', payload: JSON.parse(e.data) })
      es.close()
    })

    return () => es.close()
  }, [jobId])

  return state
}
```

### 6.4 Replay mode

For previously processed decks, load events from the REST endpoint and replay
them into the same reducer with a fast timer:

```typescript
async function replayEvents(deckId: string, dispatch: Dispatch) {
  const events = await fetch(`/api/process/${deckId}/events/replay`).then(r => r.json())
  for (const evt of events) {
    dispatch({ type: eventToAction(evt.event), payload: evt.data })
    await sleep(80)  // 80 ms between frames for visual effect
  }
}
```

---

## 7 · Slide preview strategy

| Slide type | Preview in card | Preview in detail panel |
|------------|-----------------|------------------------|
| `visual_heavy=true` (has rendered PNG) | 120 px thumbnail of the PNG | Full-width PNG + raw extracted text below |
| `needs_llm=true, visual_heavy=false` | First ~80 chars of extracted text, mono font | Full extracted text + LLM summary side by side |
| `local only` | First ~80 chars of extracted text, grey tone | Full extracted text |

**PowerPoint preview option** (nice-to-have): For any slide, offer a "View
original" link that opens the PPTX at that slide number using the
[Office Online embed URL](https://view.officeapps.live.com/op/embed.aspx) or a
local viewer — this only works if the file is accessible via a public/SAS URL.
For local dev, skip this and use the rendered PNG as the "original" preview.

---

## 8 · Implementation phases

### Phase 1 — Event infrastructure + local file log (backend + processor)

| # | Task | Files | Effort |
|---|------|-------|--------|
| 1 | Add `ProcessingEvent` model and `EventEmitter` protocol | `processor/models.py` | S |
| 2 | Thread `EventEmitter` through `ProcessingPipeline`, `PptxExtractor`, `SlideRenderer`, `LLMEnricher` | `processor/pipeline.py`, `processor/pptx_extractor.py`, `processor/slide_renderer.py`, `processor/llm_enricher.py` | M |
| 3 | Capture classification reasons in extractor (currently only logged) | `processor/pptx_extractor.py` | S |
| 4 | Write `.events.jsonl` to `data/processed/` after pipeline completes | `processor/pipeline.py` | S |
| 5 | Expose `POST /process` callback interface from processor to backend | `processor/app.py`, `backend/processor_client.py` | S |

### Phase 2 — SSE streaming (backend)

| # | Task | Files | Effort |
|---|------|-------|--------|
| 6 | Make upload endpoint async — return `job_id`, process in background | `backend/app.py` | M |
| 7 | In-memory event buffer + `GET /api/process/{job_id}/events` SSE endpoint | `backend/app.py` | M |
| 8 | Replay endpoint `GET /api/process/{deck_id}/events/replay` | `backend/app.py` | S |
| 9 | Forward events from processor → backend (HTTP callback or shared queue) | `backend/processor_client.py`, `processor/app.py` | M |

### Phase 3 — Debug pane UI (frontend)

| # | Task | Files | Effort |
|---|------|-------|--------|
| 10 | Debug pane toggle button in header | `frontend/src/App.tsx` | S |
| 11 | `DebugPane` container with slide-out animation | `frontend/src/components/DebugPane.tsx`, `frontend/src/styles.css` | S |
| 12 | `PipelineProgress` bar component | `frontend/src/components/PipelineProgress.tsx` | S |
| 13 | `SlideCard` component with badge, preview, status | `frontend/src/components/SlideCard.tsx` | M |
| 14 | `SlideCardStrip` horizontal scroll container | `frontend/src/components/SlideCardStrip.tsx` | S |
| 15 | `SlideDetailPanel` expanded view | `frontend/src/components/SlideDetailPanel.tsx` | M |
| 16 | `useProcessingEvents` SSE hook + reducer | `frontend/src/hooks/useProcessingEvents.ts` | M |
| 17 | Wire upload flow → job_id → SSE → debug pane | `frontend/src/App.tsx` | M |
| 18 | Replay mode for past decks (load from REST) | `frontend/src/hooks/useProcessingEvents.ts` | S |

### Phase 4 — Azure Web PubSub (optional, production)

| # | Task | Files | Effort |
|---|------|-------|--------|
| 19 | Provision Web PubSub in Bicep | `infra/main.bicep` | S |
| 20 | Backend: generate client tokens, publish events to Web PubSub | `backend/app.py`, new `backend/pubsub.py` | M |
| 21 | Processor: publish events directly to Web PubSub REST API | `processor/pipeline.py` | S |
| 22 | Frontend: auto-detect transport (WebSocket vs SSE fallback) | `frontend/src/hooks/useProcessingEvents.ts` | S |

---

## 9 · Architecture after implementation

```
                                      ┌────────────────────────┐
                                      │   Azure Web PubSub     │
                                      │   (production only)    │
                                      └───────▲───────┬────────┘
                                              │       │
                                         publish   WebSocket
                                              │       │
┌────────────┐   POST /upload   ┌─────────────┴───┐   │   ┌──────────────────┐
│  Frontend   │ ──────────────▶ │    Backend      │   │   │   Frontend       │
│  (React)    │                 │    (FastAPI)     │   └──▶│   Debug Pane     │
│             │ ◀── SSE ─────  │                  │       │   (live events)  │
│             │   (local dev)  │  ┌────────────┐  │       └──────────────────┘
│             │                │  │ Event buf  │  │
└────────────┘                 │  └─────┬──────┘  │
                               │        │         │
                               │   POST /process  │
                               │   + event CB     │
                               └────────┬─────────┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │   Processor      │
                               │   (pipeline.py)  │
                               │                  │
                               │  emit() ─────────┼──▶ .events.jsonl
                               │                  │     (data/processed/)
                               └─────────────────┘
```

### Event forwarding: Processor → Backend

Since the processor is a separate container, events need a transport:

**Option A — HTTP callback** (simplest):
- Backend passes a `callback_url` when calling `POST /process`.
- Processor POSTs each event to that URL.
- Backend buffers and fans out to SSE/PubSub clients.

**Option B — Shared event file** (works for single-machine / docker compose):
- Processor writes `.events.jsonl` in real-time (append mode).
- Backend tails the file and streams to clients.
- Zero network overhead; works with shared volume mount.

**Option C — Redis pub/sub or message queue**:
- Overkill for the current architecture; save for later.

**Recommendation**: Use **Option A (HTTP callback)** — it works across both
local Docker compose and Azure Container Apps without shared volumes.

---

## 10 · Keeping the existing UI simple

The debug pane is **completely opt-in**:

- Hidden by default — toggled via a button in the header.
- Does **not** interfere with the existing search/upload flow.
- The upload endpoint remains backward-compatible: if the frontend doesn't
  connect to SSE, the processing still runs and the deck JSON is saved.
- Replay mode means the pane works even for decks processed before this feature
  existed (though those won't have `.events.jsonl` files — the pane falls back
  to rendering the final `ProcessedDeck` JSON as a static view).

### Static fallback for old decks

If no `.events.jsonl` exists, the debug pane reconstructs a **static view**
from the existing `ProcessedDeck`:

```typescript
function buildStaticDebugState(deck: ProcessedDeck): DebugPaneState {
  return {
    jobId: null,
    fileName: deck.file_name,
    slideCount: deck.slide_summaries.length,
    currentStage: null,
    stageTimings: {},
    slides: deck.slide_summaries.map(s => ({
      slideNumber: s.slide_number,
      title: s.title,
      status: 'done',
      path: s.visual_heavy ? 'A' : s.needs_llm ? 'B' : 'C',
      visualHeavy: s.visual_heavy,
      needsLlm: s.needs_llm,
      reasons: [],              // not available without event log
      extractedTextPreview: s.summary.slice(0, 200),
      assetPath: s.assets[0]?.relative_path ?? null,
      renderTimeMs: null,
      summary: s.summary,
      visualAnalysis: s.visual_analysis,
      technologies: [],
      milestonesCount: 0,
      risksCount: 0,
      promptTokens: null,
      completionTokens: null,
      totalTokens: null,
      latencyMs: null,
    })),
    selectedSlide: null,
    completed: true,
    error: null,
  }
}
```

---

## 11 · Summary of key design decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Real-time transport (local) | SSE | Zero infra; native browser support; FastAPI `StreamingResponse` |
| Real-time transport (Azure) | Azure Web PubSub | Managed WebSocket; scales to many viewers |
| Event persistence | `.events.jsonl` files | Matches existing file-based storage; no DB needed |
| Event forwarding (processor → backend) | HTTP callback | Works across containers, local and cloud |
| Debug pane placement | Slide-out bottom panel | Separate from main UI; doesn't complicate existing layout |
| Preview strategy | PNG thumbnail for visual, text excerpt for others | Uses existing rendered assets |
| Backward compat for old decks | Static view from `ProcessedDeck` | Graceful degradation |
| State management | `useReducer` | Fits event-driven pattern; no extra library needed |
