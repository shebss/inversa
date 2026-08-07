import { useEffect, useState } from 'react'
import { fetchHotTrails, type HotTrail } from '../api'

interface Props {
  onSelect: (trail: HotTrail) => void
}

export default function TrailSearch({ onSelect }: Props) {
  const [trails, setTrails] = useState<HotTrail[]>([])
  const [query, setQuery] = useState('')
  const [focused, setFocused] = useState(false)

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

  const q = query.trim().toLowerCase()
  const matches = q
    ? trails.filter(
        (t) => t.label.toLowerCase().includes(q) || t.city.toLowerCase().includes(q),
      )
    : trails

  const handlePick = (trail: HotTrail) => {
    onSelect(trail)
    setQuery('')
    setFocused(false)
  }

  return (
    <div className="trail-search">
      <span className="trail-search-icon">&#8981;</span>
      <input
        type="text"
        placeholder="Common trails"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={() => window.setTimeout(() => setFocused(false), 150)}
      />
      {focused && matches.length > 0 && (
        <ul className="trail-search-results">
          {matches.map((trail) => (
            <li key={trail.id}>
              <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => handlePick(trail)}>
                <span className="trail-search-result-label">{trail.label}</span>
                <span className="trail-search-result-city">{trail.city}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
