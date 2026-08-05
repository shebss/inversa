import type { Species, SpeciesCategory } from '../api'
import SpeciesCard from './SpeciesCard'

interface Props {
  species: Species[]
  loading: boolean
}

// Order sections appear in, and only show a section if it has entries -
// e.g. a route with no fungi observed just skips that heading.
const CATEGORY_ORDER: { key: SpeciesCategory; label: string }[] = [
  { key: 'animal', label: 'Animals' },
  { key: 'plant', label: 'Plants' },
  { key: 'fungus', label: 'Fungi' },
  { key: 'other', label: 'Other' },
]

export default function SpeciesList({ species, loading }: Props) {
  if (loading) {
    return <p className="species-list-status">Loading species...</p>
  }

  if (species.length === 0) {
    return <p className="species-list-status">No species found for this route yet.</p>
  }

  return (
    <div className="species-groups">
      {CATEGORY_ORDER.map(({ key, label }) => {
        // .filter() preserves the incoming (already score-sorted) order.
        // The extra .sort() is stable, so it only reorders across the
        // has-photo/no-photo split - within each side, score order holds.
        const group = species
          .filter((s) => s.category === key)
          .sort((a, b) => (a.photo_url ? 0 : 1) - (b.photo_url ? 0 : 1))
        if (group.length === 0) return null
        return (
          <section key={key} className="species-group">
            <h2 className="species-group-heading">
              {label} <span className="species-group-count">({group.length})</span>
            </h2>
            <ul className="species-list">
              {group.map((s) => (
                <SpeciesCard key={s.scientific_name} s={s} />
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
