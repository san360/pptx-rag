import type { DebugPaneState } from '../types/processing'
import { PipelineProgress } from './PipelineProgress'
import { SlideCardStrip } from './SlideCardStrip'
import { SlideDetailPanel } from './SlideDetailPanel'

interface DebugPaneProps {
  state: DebugPaneState
  open: boolean
  onToggle: () => void
  onSelectSlide: (slideNumber: number | null) => void
}

export function DebugPane({ state, open, onToggle, onSelectSlide }: DebugPaneProps) {
  if (!open) return null

  const hasData = state.jobId || state.slides.length > 0

  return (
    <div className="debug-pane">
      <div className="debug-pane__header">
        <h3>
          Debug Pane
          {state.fileName ? ` — ${state.fileName}` : ''}
        </h3>
        <button className="debug-pane__close" onClick={onToggle} type="button">✕</button>
      </div>

      {!hasData ? (
        <p className="debug-pane__empty">Upload a PPTX file to see the processing flow here.</p>
      ) : (
        <>
          <PipelineProgress state={state} />
          <SlideCardStrip
            slides={state.slides}
            selectedSlide={state.selectedSlide}
            onSelect={onSelectSlide}
          />
          {state.selectedSlide != null && (
            <SlideDetailPanel
              slide={state.slides.find(s => s.slideNumber === state.selectedSlide) ?? null}
            />
          )}
          {state.aiSearchDocuments && (
            <details className="stage-json-panel ai-search-json-panel">
              <summary>
                AI Search Documents ({state.aiSearchDocuments.length} docs indexed)
              </summary>
              <pre>{JSON.stringify(state.aiSearchDocuments, null, 2)}</pre>
            </details>
          )}
          {state.error && (
            <div className="debug-pane__error">Error: {state.error}</div>
          )}
        </>
      )}
    </div>
  )
}
