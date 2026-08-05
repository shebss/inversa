import type { Species } from '../api'
import SpeciesCard from './SpeciesCard'

interface Props {
  species: Species[]
}

export default function PreviouslySeen({ species }: Props) {
  if (species.length === 0) return null

  return (
    <section className="previously-seen">
      <h2 className="previously-seen-heading">Keep an eye out</h2>
      <p className="previously-seen-subtitle">
        Seen along this route around this time last year, but not yet this year:
      </p>
      <ul className="species-list">
        {species.map((s) => (
          <SpeciesCard key={s.scientific_name} s={s} />
        ))}
      </ul>
    </section>
  )
}
