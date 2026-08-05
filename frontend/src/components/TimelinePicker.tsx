import { useRef, useState } from 'react'
import type { DateWindow } from '../api'

interface Props {
  onChange: (window: DateWindow | null) => void
}

const WINDOW_DAYS = 30
const DEBOUNCE_MS = 400

// 2020 empirically has enough data density; 2015 was too sparse (checked against live sources).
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

// Keeps every historical window the same width as "now" (30 days) for apples-to-apples comparisons.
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
  // Slider value mirrors monthsBack so left = oldest, right = Now, matching normal timeline reading.
  const [monthsBack, setMonthsBack] = useState(0)
  const debounceRef = useRef<number | undefined>(undefined)
  const sliderValue = MAX_MONTHS_BACK - monthsBack

  const handleChange = (position: number) => {
    const value = MAX_MONTHS_BACK - position
    setMonthsBack(value)
    // Debounce so we fetch once the user settles, not on every drag tick.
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
