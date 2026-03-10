export type ProcessingPath = 'A' | 'B' | 'C'
export type SlideStatus = 'pending' | 'classified' | 'rendering' | 'analyzing' | 'done' | 'error'

export interface SlideDebugState {
  slideNumber: number
  title: string
  status: SlideStatus
  path: ProcessingPath | null
  visualHeavy: boolean
  needsLlm: boolean
  reasons: string[]
  extractedTextPreview: string
  assetPath: string | null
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
  slideJson: Record<string, unknown> | null
}

export interface DebugPaneState {
  jobId: string | null
  fileName: string
  slideCount: number
  currentStage: string | null
  stageTimings: Record<string, number>
  stageJsonData: Record<string, unknown>
  slides: SlideDebugState[]
  selectedSlide: number | null
  completed: boolean
  error: string | null
  deckId: string | null
  aiSearchDocuments: Record<string, unknown>[] | null
}

export type DebugAction =
  | { type: 'JOB_CREATED'; payload: { job_id: string; file_name: string } }
  | { type: 'STAGE_START'; payload: { stage: string } }
  | { type: 'STAGE_COMPLETE'; payload: { stage: string; duration_ms: number } }
  | { type: 'SLIDE_CLASSIFIED'; payload: { slide_number: number; title: string; visual_heavy: boolean; needs_llm: boolean; reasons: string[]; path: ProcessingPath; extracted_text_preview: string } }
  | { type: 'SLIDE_RENDERED'; payload: { slide_number: number; asset_path: string; render_time_ms: number } }
  | { type: 'SLIDE_ANALYSIS_START'; payload: { slide_number: number; model: string; is_vision: boolean } }
  | { type: 'SLIDE_ANALYZED'; payload: { slide_number: number; summary: string; technologies: string[]; milestones_count: number; risks_count: number; latency_ms: number } }
  | { type: 'SLIDE_ANALYSIS_ERROR'; payload: { slide_number: number; error: string } }
  | { type: 'DECK_METADATA_COMPLETE'; payload: { project_name: string; project_status: string; technologies_count: number; milestones_count: number; risks_count: number } }
  | { type: 'DECK_COMPLETE'; payload: { deck_id: string; file_name: string; total_duration_ms: number; slides_processed: number } }
  | { type: 'DECK_ERROR'; payload: { error: string } }
  | { type: 'STAGE_JSON'; payload: { stage: string; json_data: unknown } }
  | { type: 'SLIDE_JSON'; payload: { slide_number: number; json_data: Record<string, unknown> } }
  | { type: 'AI_SEARCH_INDEXED'; payload: { documents: Record<string, unknown>[]; succeeded: number; total: number } }
  | { type: 'SELECT_SLIDE'; payload: { slideNumber: number | null } }
  | { type: 'RESET' }
