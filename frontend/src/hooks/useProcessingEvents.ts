import { useEffect, useReducer, useCallback } from 'react'
import type { DebugAction, DebugPaneState, SlideDebugState } from '../types/processing'

const initialSlide = (): SlideDebugState => ({
  slideNumber: 0,
  title: '',
  status: 'pending',
  path: null,
  visualHeavy: false,
  needsLlm: false,
  reasons: [],
  extractedTextPreview: '',
  assetPath: null,
  renderTimeMs: null,
  summary: null,
  visualAnalysis: null,
  technologies: [],
  milestonesCount: 0,
  risksCount: 0,
  promptTokens: null,
  completionTokens: null,
  totalTokens: null,
  latencyMs: null,
  slideJson: null,
})

export const initialDebugState: DebugPaneState = {
  jobId: null,
  fileName: '',
  slideCount: 0,
  currentStage: null,
  stageTimings: {},
  stageJsonData: {},
  slides: [],
  selectedSlide: null,
  completed: false,
  error: null,
  deckId: null,
  aiSearchDocuments: null,
}

function findOrCreateSlide(slides: SlideDebugState[], slideNumber: number): [SlideDebugState[], number] {
  const idx = slides.findIndex(s => s.slideNumber === slideNumber)
  if (idx >= 0) return [slides, idx]
  const newSlides = [...slides, { ...initialSlide(), slideNumber }]
  return [newSlides, newSlides.length - 1]
}

function updateSlide(slides: SlideDebugState[], slideNumber: number, updates: Partial<SlideDebugState>): SlideDebugState[] {
  const [arr, idx] = findOrCreateSlide(slides, slideNumber)
  const updated = [...arr]
  updated[idx] = { ...updated[idx], ...updates }
  return updated
}

export function debugReducer(state: DebugPaneState, action: DebugAction): DebugPaneState {
  switch (action.type) {
    case 'JOB_CREATED':
      return { ...initialDebugState, jobId: action.payload.job_id, fileName: action.payload.file_name }

    case 'STAGE_START':
      return { ...state, currentStage: action.payload.stage }

    case 'STAGE_COMPLETE':
      return {
        ...state,
        currentStage: null,
        stageTimings: { ...state.stageTimings, [action.payload.stage]: action.payload.duration_ms },
      }

    case 'SLIDE_CLASSIFIED': {
      const { slide_number, title, visual_heavy, needs_llm, reasons, path, extracted_text_preview } = action.payload
      return {
        ...state,
        slideCount: Math.max(state.slideCount, slide_number),
        slides: updateSlide(state.slides, slide_number, {
          title,
          status: 'classified',
          path,
          visualHeavy: visual_heavy,
          needsLlm: needs_llm,
          reasons,
          extractedTextPreview: extracted_text_preview,
        }),
      }
    }

    case 'SLIDE_RENDERED': {
      const { slide_number, asset_path, render_time_ms } = action.payload
      return {
        ...state,
        slides: updateSlide(state.slides, slide_number, {
          assetPath: asset_path,
          renderTimeMs: render_time_ms,
          status: 'rendering',
        }),
      }
    }

    case 'SLIDE_ANALYSIS_START': {
      return {
        ...state,
        slides: updateSlide(state.slides, action.payload.slide_number, {
          status: 'analyzing',
        }),
      }
    }

    case 'SLIDE_ANALYZED': {
      const { slide_number, summary, technologies, milestones_count, risks_count, latency_ms } = action.payload
      return {
        ...state,
        slides: updateSlide(state.slides, slide_number, {
          status: 'done',
          summary,
          technologies,
          milestonesCount: milestones_count,
          risksCount: risks_count,
          latencyMs: latency_ms,
        }),
      }
    }

    case 'SLIDE_ANALYSIS_ERROR': {
      return {
        ...state,
        slides: updateSlide(state.slides, action.payload.slide_number, {
          status: 'error',
        }),
      }
    }

    case 'DECK_METADATA_COMPLETE':
      return state

    case 'STAGE_JSON': {
      const { stage, json_data } = action.payload
      return {
        ...state,
        stageJsonData: { ...state.stageJsonData, [stage]: json_data },
      }
    }

    case 'SLIDE_JSON': {
      const { slide_number, json_data } = action.payload
      return {
        ...state,
        slides: updateSlide(state.slides, slide_number, {
          slideJson: json_data,
        }),
      }
    }

    case 'AI_SEARCH_INDEXED': {
      return {
        ...state,
        aiSearchDocuments: action.payload.documents,
      }
    }

    case 'DECK_COMPLETE': {
      // Mark all classified-but-not-analyzed slides (local only) as done
      const finalSlides = state.slides.map(s =>
        s.status === 'classified' ? { ...s, status: 'done' as const } : s
      )
      return {
        ...state,
        slides: finalSlides,
        completed: true,
        deckId: action.payload.deck_id,
      }
    }

    case 'DECK_ERROR':
      return { ...state, error: action.payload.error, completed: true }

    case 'SELECT_SLIDE':
      return { ...state, selectedSlide: action.payload.slideNumber }

    case 'RESET':
      return initialDebugState

    default:
      return state
  }
}

const EVENT_TO_ACTION: Record<string, string> = {
  job_created: 'JOB_CREATED',
  stage_start: 'STAGE_START',
  stage_complete: 'STAGE_COMPLETE',
  slide_classified: 'SLIDE_CLASSIFIED',
  slide_rendered: 'SLIDE_RENDERED',
  slide_analysis_start: 'SLIDE_ANALYSIS_START',
  slide_analysis_complete: 'SLIDE_ANALYZED',
  slide_analysis_error: 'SLIDE_ANALYSIS_ERROR',
  deck_metadata_complete: 'DECK_METADATA_COMPLETE',
  deck_complete: 'DECK_COMPLETE',
  deck_error: 'DECK_ERROR',
  stage_json: 'STAGE_JSON',
  slide_json: 'SLIDE_JSON',
  ai_search_indexed: 'AI_SEARCH_INDEXED',
}

export function useProcessingEvents(jobId: string | null) {
  const [state, dispatch] = useReducer(debugReducer, initialDebugState)

  useEffect(() => {
    if (!jobId) return
    const apiBase = import.meta.env.VITE_API_BASE_URL || ''
    const es = new EventSource(`${apiBase}/api/process/${jobId}/events`)

    const eventTypes = [
      'job_created', 'stage_start', 'stage_complete',
      'slide_classified', 'slide_rendered', 'slide_analysis_start',
      'slide_analysis_complete', 'slide_analysis_error',
      'deck_metadata_complete', 'deck_complete', 'deck_error',
      'stage_json', 'slide_json', 'ai_search_indexed',
      'processing_result',
    ]

    for (const eventType of eventTypes) {
      es.addEventListener(eventType, (e: MessageEvent) => {
        const actionType = EVENT_TO_ACTION[eventType]
        if (!actionType) return
        try {
          const payload = JSON.parse(e.data)
          dispatch({ type: actionType, payload: payload.data ?? payload } as DebugAction)
        } catch {
          // ignore parse errors
        }
      })
    }

    es.onerror = () => {
      es.close()
    }

    return () => es.close()
  }, [jobId])

  const selectSlide = useCallback((slideNumber: number | null) => {
    dispatch({ type: 'SELECT_SLIDE', payload: { slideNumber } })
  }, [])

  const reset = useCallback(() => {
    dispatch({ type: 'RESET' })
  }, [])

  return { state, selectSlide, reset, dispatch }
}

export async function replayEvents(
  deckId: string,
  dispatch: React.Dispatch<DebugAction>,
) {
  const apiBase = import.meta.env.VITE_API_BASE_URL || ''
  const response = await fetch(`${apiBase}/api/process/${deckId}/events/replay`)
  if (!response.ok) return false
  const events: Array<{ event: string; data: Record<string, unknown> }> = await response.json()

  dispatch({ type: 'RESET' })

  for (const evt of events) {
    const actionType = EVENT_TO_ACTION[evt.event]
    if (!actionType) continue
    dispatch({ type: actionType, payload: evt.data } as DebugAction)
    await new Promise(r => setTimeout(r, 60))
  }
  return true
}
