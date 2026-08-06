import { useEffect, useState } from 'react'
import { fetchHotTrails, type HotTrail } from '../api'

interface Props {
  onSelect: (trail: HotTrail) => void
}

export default function HotTrails({ onSelect }: Props) {
  const [trails, setTrails] = useState<HotTrail[]>([])

  useEffect(() => {
    let cancelled = false
    fetchHotTrails()
      .then((data) => {
        if (!cancelled) setTrails(data)
      })
      .catch(() => {
        // Suggestions are a convenience, not required - the map still works without them.
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (trails.length === 0) return null

  return (
    <div className="hot-trails">
      <p className="hot-trails-label">Or try one of these:</p>
      <div className="hot-trails-list">
        {trails.map((trail) => (
          <button
            key={trail.id}
            type="button"
            className="hot-trail-chip"
            onClick={() => onSelect(trail)}
          >
            {trail.label}
            <span className="hot-trail-city">{trail.city}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
