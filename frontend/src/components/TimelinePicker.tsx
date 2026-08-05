import { useRef, useState } from 'react'
import type { DateWindow } from '../api'

interface Props {
  onChange: (window: DateWindow | null) => void
}

const WINDOW_DAYS = 30
const DEBOUNCE_MS = 400

// Earliest reachable month. Anchored to a real calendar date (not a fixed
// months-back count) so it stays pinned to January 2020 as time passes,
// rather than drifting forward every year. Checked empirically against
// this app's actual data sources: iNaturalist had ~5 observations for a
// test area in August 2015 vs. ~260 in August 2020, and GBIF showed the
// same gap (315 vs. 3,750) - 2015 is too sparse to be a meaningful anchor.
const EARLIEST_YEAR = 2020
const EARLIEST_MONTH_INDEX = 0 // January

function monthsBetween(from: Date, to: Date): number {
  return (
    (to.getUTCFullYear() - from.getUTCFullYear()) * 12 +
    (to.getUTCMonth() - from.getUTCMonth())
  )
}

const today = new Date()
const MAX_MONTHS_BACK = monthsBetween(
  new Date(Date.UTC(EARLIEST_YEAR, EARLIEST_MONTH_INDEX, 1)),
  today,
)

function targetDate(monthsBack: number): Date {
  return new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - monthsBack, 1))
}

// Keeps every historical window the same width as the "now" view (30 days)
// so species-mix comparisons across time are apples-to-apples, rather than
// an artifact of one window being wider than another.
function monthsBackToWindow(monthsBack: number): DateWindow | null {
  if (monthsBack === 0) return null
  const start = targetDate(monthsBack)
  const end = new Date(start)
  end.setUTCDate(end.getUTCDate() + (WINDOW_DAYS - 1))
  const fmt = (d: Date) => d.toISOString().slice(0, 10)
  return { d1: fmt(start), d2: fmt(end) }
}

function formatLabel(monthsBack: number): string {
  if (monthsBack === 0) return 'Now'
  return targetDate(monthsBack).toLocaleDateString('en-US', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

// Yearly tick marks from "Now" back to the earliest reachable month.
const TICKS = Array.from({ length: Math.floor(MAX_MONTHS_BACK / 12) + 1 }, (_, i) => i * 12).concat(
  MAX_MONTHS_BACK,
)

export default function TimelinePicker({ onChange }: Props) {
  // monthsBack is the single source of truth for date math (0 = Now). The
  // slider's raw value is the mirror of that - left (0) = oldest/EARLIEST_YEAR,
  // right (MAX) = Now - so dragging right moves forward in time, matching
  // how a timeline normally reads.
  const [monthsBack, setMonthsBack] = useState(0)
  const debounceRef = useRef<number | undefined>(undefined)
  const sliderValue = MAX_MONTHS_BACK - monthsBack

  const handleChange = (position: number) => {
    const value = MAX_MONTHS_BACK - position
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
      <span className="timeline-range-label">{EARLIEST_YEAR}</span>
      <input
        type="range"
        min={0}
        max={MAX_MONTHS_BACK}
        step={1}
        value={sliderValue}
        list="timeline-ticks"
        onChange={(e) => handleChange(Number(e.target.value))}
        className="timeline-slider"
      />
      <datalist id="timeline-ticks">
        {TICKS.map((tick) => (
          <option key={tick} value={MAX_MONTHS_BACK - tick} />
        ))}
      </datalist>
      <span className="timeline-range-label">Now</span>
    </div>
  )
}
