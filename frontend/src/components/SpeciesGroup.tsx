import { useState } from 'react'
import type { Species } from '../api'
import SpeciesCard from './SpeciesCard'

interface Props {
  label: string
  species: Species[]
  defaultOpen?: boolean
}

export default function SpeciesGroup({ label, species, defaultOpen = false }: Props) {
  const [isOpen, setIsOpen] = useState(defaultOpen)

  return (
    <section className="species-group">
      <button
        type="button"
        className="species-group-header"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-expanded={isOpen}
      >
        <span className={`species-group-chevron${isOpen ? ' open' : ''}`}>&#9656;</span>
        <span className="species-group-heading">
          {label} <span className="species-group-count">({species.length})</span>
        </span>
      </button>
      {isOpen && (
        <ul className="species-list">
          {species.map((s) => (
            <SpeciesCard key={s.scientific_name} s={s} />
          ))}
        </ul>
      )}
    </section>
  )
}
