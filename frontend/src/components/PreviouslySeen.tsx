import { useState } from 'react'
import type { Species } from '../api'
import SpeciesCard from './SpeciesCard'

interface Props {
  species: Species[]
}

export default function PreviouslySeen({ species }: Props) {
  const [isOpen, setIsOpen] = useState(true)

  if (species.length === 0) return null

  return (
    <section className="previously-seen">
      <button
        type="button"
        className="previously-seen-header"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-expanded={isOpen}
      >
        <span className={`previously-seen-chevron${isOpen ? ' open' : ''}`}>&#9656;</span>
        <span className="previously-seen-heading">
          Keep an eye out <span className="previously-seen-count">({species.length})</span>
        </span>
      </button>
      {isOpen && (
        <>
          <p className="previously-seen-subtitle">
            Regularly seen along this route around this time of year, but not yet this year:
          </p>
          <ul className="species-list">
            {species.map((s) => (
              <SpeciesCard key={s.scientific_name} s={s} />
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
