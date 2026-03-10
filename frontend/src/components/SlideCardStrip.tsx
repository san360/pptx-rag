import type { SlideDebugState } from '../types/processing'
import { SlideCard } from './SlideCard'

interface SlideCardStripProps {
  slides: SlideDebugState[]
  selectedSlide: number | null
  onSelect: (slideNumber: number | null) => void
}

export function SlideCardStrip({ slides, selectedSlide, onSelect }: SlideCardStripProps) {
  if (slides.length === 0) return null

  return (
    <div className="slide-card-strip">
      <div className="slide-card-strip__scroll">
        {slides.map(slide => (
          <SlideCard
            key={slide.slideNumber}
            slide={slide}
            selected={slide.slideNumber === selectedSlide}
            onClick={() =>
              onSelect(slide.slideNumber === selectedSlide ? null : slide.slideNumber)
            }
          />
        ))}
      </div>
    </div>
  )
}
