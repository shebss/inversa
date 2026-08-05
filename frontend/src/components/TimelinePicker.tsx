import { useRef, useState } from 'react'
import type { DateWindow } from '../api'

interface Props {
  onChange: (window: DateWindow | null) => void
}

const WINDOW_DAYS = 30
const MAX_MONTHS_BACK = 120 // 10 years
const DEBOUNCE_MS = 400

// Keeps every historical window the same width as the "now" view (30 days)
// so species-mix comparisons across time are apples-to-apples, rather than
// an artifact of one window being wider than another.
function monthsBackToWindow(monthsBack: number): DateWindow | null {
  if (monthsBack === 0) return null
  const today = new Date()
  const start = new Date(
    Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - monthsBack, 1),
  )
  const end = new Date(start)
  end.setUTCDate(end.getUTCDate() + (WINDOW_DAYS - 1))
  const fmt = (d: Date) => d.toISOString().slice(0, 10)
  return { d1: fmt(start), d2: fmt(end) }
}

function formatLabel(monthsBack: number): string {
  if (monthsBack === 0) return 'Now'
  if (monthsBack < 12) return `${monthsBack} month${monthsBack === 1 ? '' : 's'} ago`
  const years = Math.floor(monthsBack / 12)
  const remainder = monthsBack % 12
  const yearsPart = `${years} year${years === 1 ? '' : 's'}`
  return remainder === 0 ? `${yearsPart} ago` : `${yearsPart} ${remainder}mo ago`
}

export default function TimelinePicker({ onChange }: Props) {
  const [monthsBack, setMonthsBack] = useState(0)
  const debounceRef = useRef<number | undefined>(undefined)

  const handleChange = (value: number) => {
    setMonthsBack(value)
    // Fires continuously while dragging - debounce so we only actually
    // fetch once the user settles on a value, not on every tick.
    if (debounceRef.current !== undefined) window.clearTimeout(debounceRef.current)
    debounceRef.current = window.setTimeout(() => {
      onChange(monthsBackToWindow(value))
    }, DEBOUNCE_MS)
  }

  return (
    <div className="timeline-picker">
      <span className="timeline-label">{formatLabel(monthsBack)}</span>
      <input
        type="range"
        min={0}
        max={MAX_MONTHS_BACK}
        step={1}
        value={monthsBack}
        list="timeline-ticks"
        onChange={(e) => handleChange(Number(e.target.value))}
        className="timeline-slider"
      />
      <datalist id="timeline-ticks">
        <option value="0" label="Now" />
        <option value="24" label="2y" />
        <option value="48" label="4y" />
        <option value="72" label="6y" />
        <option value="96" label="8y" />
        <option value="120" label="10y" />
      </datalist>
      <span className="timeline-range-label">10y ago</span>
    </div>
  )
}
