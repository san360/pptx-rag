import type { SlideDebugState } from '../types/processing'
import { assetUrl } from '../api'

interface SlideDetailPanelProps {
  slide: SlideDebugState | null
}

export function SlideDetailPanel({ slide }: SlideDetailPanelProps) {
  if (!slide) return null

  return (
    <div className="slide-detail">
      <h4>Slide {slide.slideNumber} — {slide.title}</h4>
      <div className="slide-detail__grid">
        <div className="slide-detail__classification">
          <strong>Classification</strong>
          <p>
            visual_heavy={String(slide.visualHeavy)}, needs_llm={String(slide.needsLlm)}
          </p>
          {slide.reasons.length > 0 && (
            <p>Reasons: {slide.reasons.join(', ')}</p>
          )}
          <p>Path: {slide.path ?? 'pending'}</p>
        </div>
        <div className="slide-detail__timings">
          <strong>Timings</strong>
          {slide.renderTimeMs != null && <p>Render: {(slide.renderTimeMs / 1000).toFixed(1)}s</p>}
          {slide.latencyMs != null && <p>LLM latency: {(slide.latencyMs / 1000).toFixed(1)}s</p>}
        </div>
      </div>

      {slide.assetPath && (
        <div className="slide-detail__preview">
          <img
            src={assetUrl(slide.assetPath)}
            alt={`Slide ${slide.slideNumber} rendered`}
            className="slide-detail__image"
          />
        </div>
      )}

      {slide.extractedTextPreview && (
        <div className="slide-detail__section">
          <strong>Extracted text (preview)</strong>
          <pre className="slide-detail__text">{slide.extractedTextPreview}</pre>
        </div>
      )}

      {slide.summary && (
        <div className="slide-detail__section">
          <strong>LLM Summary</strong>
          <p>{slide.summary}</p>
        </div>
      )}

      {slide.technologies.length > 0 && (
        <div className="slide-detail__section">
          <strong>Technologies</strong>
          <div className="tag-row">
            {slide.technologies.map(t => (
              <span key={t} className="tag">{t}</span>
            ))}
          </div>
        </div>
      )}

      <div className="slide-detail__meta">
        {slide.milestonesCount > 0 && <span>Milestones: {slide.milestonesCount}</span>}
        {slide.risksCount > 0 && <span>Risks: {slide.risksCount}</span>}
      </div>

      {slide.slideJson && (
        <details className="stage-json-panel">
          <summary>View Slide {slide.slideNumber} JSON</summary>
          <pre>{JSON.stringify(slide.slideJson, null, 2)}</pre>
        </details>
      )}
    </div>
  )
}
