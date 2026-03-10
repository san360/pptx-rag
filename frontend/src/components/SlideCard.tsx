import type { SlideDebugState } from '../types/processing'
import { assetUrl } from '../api'

interface SlideCardProps {
  slide: SlideDebugState
  selected: boolean
  onClick: () => void
}

function pathBadge(path: string | null) {
  switch (path) {
    case 'A': return { label: 'LLM + VISION', className: 'badge--vision' }
    case 'B': return { label: 'LLM TEXT', className: 'badge--llm' }
    case 'C': return { label: 'LOCAL', className: 'badge--local' }
    default: return { label: '…', className: 'badge--pending' }
  }
}

function statusIcon(status: string) {
  switch (status) {
    case 'done': return '✅'
    case 'analyzing': return '⏳'
    case 'rendering': return '🖼️'
    case 'error': return '❌'
    case 'classified': return '🏷️'
    default: return '○'
  }
}

export function SlideCard({ slide, selected, onClick }: SlideCardProps) {
  const badge = pathBadge(slide.path)

  return (
    <button
      type="button"
      className={`slide-card ${selected ? 'slide-card--selected' : ''}`}
      onClick={onClick}
    >
      <div className="slide-card__header">
        <span className="slide-card__number">Slide {slide.slideNumber}</span>
        <span className={`slide-card__badge ${badge.className}`}>{badge.label}</span>
      </div>
      <div className="slide-card__preview">
        {slide.assetPath ? (
          <img
            src={assetUrl(slide.assetPath)}
            alt={`Slide ${slide.slideNumber}`}
            className="slide-card__thumbnail"
          />
        ) : (
          <span className="slide-card__text-preview">
            {slide.extractedTextPreview?.slice(0, 80) || slide.title}
          </span>
        )}
      </div>
      <div className="slide-card__footer">
        <span className="slide-card__title">{slide.title.slice(0, 24)}</span>
        <span className="slide-card__status">{statusIcon(slide.status)}</span>
      </div>
    </button>
  )
}
