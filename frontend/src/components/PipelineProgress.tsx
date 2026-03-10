import type { DebugPaneState } from '../types/processing'

const STAGES = ['triage', 'rendering', 'llm_analysis', 'merge'] as const

function stageLabel(stage: string): string {
  switch (stage) {
    case 'triage': return 'Triage'
    case 'rendering': return 'Rendering'
    case 'llm_analysis': return 'LLM Analysis'
    case 'merge': return 'Merge & Save'
    default: return stage
  }
}

function stageStatus(stage: string, state: DebugPaneState): 'pending' | 'running' | 'complete' {
  if (state.stageTimings[stage] != null) return 'complete'
  if (state.currentStage === stage) return 'running'
  return 'pending'
}

export function PipelineProgress({ state }: { state: DebugPaneState }) {
  const doneCount = state.slides.filter(s => s.status === 'done').length
  const totalSlides = state.slideCount || state.slides.length
  const pct = totalSlides > 0
    ? Math.round((doneCount / totalSlides) * 100)
    : 0

  return (
    <div className="pipeline-progress">
      <div className="pipeline-progress__bar-container">
        <span className="pipeline-progress__label">
          Pipeline Progress {state.completed ? '✅' : `${pct}%`}
          {totalSlides > 0 ? ` (${doneCount} / ${totalSlides} slides)` : ''}
        </span>
        <div className="pipeline-progress__bar">
          <div
            className="pipeline-progress__fill"
            style={{ width: `${state.completed ? 100 : pct}%` }}
          />
        </div>
      </div>
      <div className="pipeline-progress__stages">
        {STAGES.map(stage => {
          const status = stageStatus(stage, state)
          const timing = state.stageTimings[stage]
          const stageJson = state.stageJsonData[stage]
          const icon = status === 'complete' ? '✅' : status === 'running' ? '⏳' : '○'
          return (
            <div key={stage} className={`pipeline-stage pipeline-stage--${status}`}>
              <div className="pipeline-stage__row">
                <span className="pipeline-stage__icon">{icon}</span>
                <span className="pipeline-stage__name">{stageLabel(stage)}</span>
                {timing != null && (
                  <span className="pipeline-stage__time">{(timing / 1000).toFixed(1)}s</span>
                )}
              </div>
              {stageJson != null && (
                <details className="stage-json-panel">
                  <summary>View {stageLabel(stage)} JSON</summary>
                  <pre>{JSON.stringify(stageJson as Record<string, unknown>, null, 2)}</pre>
                </details>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
