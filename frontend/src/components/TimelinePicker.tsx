import type { DateWindow } from '../api'

interface Props {
  dateWindow: DateWindow | null
  onChange: (window: DateWindow | null) => void
}

const WINDOW_DAYS = 30

// Keeps every historical window the same width as the "now" view (30 days)
// so species-mix comparisons across time are apples-to-apples, rather than
// an artifact of one window being wider than another.
function monthToWindow(monthValue: string): DateWindow {
  const [year, month] = monthValue.split('-').map(Number)
  const start = new Date(Date.UTC(year, month - 1, 1))
  const end = new Date(start)
  end.setUTCDate(end.getUTCDate() + (WINDOW_DAYS - 1))
  const fmt = (d: Date) => d.toISOString().slice(0, 10)
  return { d1: fmt(start), d2: fmt(end) }
}

const today = new Date()
const CURRENT_MONTH = today.toISOString().slice(0, 7)
const EARLIEST_MONTH = new Date(
  Date.UTC(today.getUTCFullYear() - 10, today.getUTCMonth(), 1),
)
  .toISOString()
  .slice(0, 7)

export default function TimelinePicker({ dateWindow, onChange }: Props) {
  const isNow = dateWindow === null

  return (
    <div className="timeline-picker">
      <button
        type="button"
        onClick={() => onChange(null)}
        disabled={isNow}
        className={isNow ? 'timeline-now-active' : ''}
      >
        Now
      </button>
      <span className="timeline-label">or look back to</span>
      <input
        type="month"
        max={CURRENT_MONTH}
        min={EARLIEST_MONTH}
        onChange={(e) => {
          if (e.target.value) onChange(monthToWindow(e.target.value))
        }}
      />
    </div>
  )
}
