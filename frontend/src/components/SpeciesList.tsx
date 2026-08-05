import type { Species, SpeciesCategory } from '../api'

interface Props {
  species: Species[]
  loading: boolean
}

function formatSourceBadge(source: string): string {
  if (source === 'inaturalist') return 'iNaturalist'
  if (source === 'gbif') return 'GBIF'
  if (source === 'ebird') return 'eBird'
  return source
}

// Order sections appear in, and only show a section if it has entries -
// e.g. a route with no fungi observed just skips that heading.
const CATEGORY_ORDER: { key: SpeciesCategory; label: string }[] = [
  { key: 'animal', label: 'Animals' },
  { key: 'plant', label: 'Plants' },
  { key: 'fungus', label: 'Fungi' },
  { key: 'other', label: 'Other' },
]

function SpeciesCard({ s }: { s: Species }) {
  return (
    <li className="species-card">
      {s.photo_url && (
        <img src={s.photo_url} alt={s.common_name ?? s.scientific_name} className="species-photo" />
      )}
      <div className="species-info">
        <div className="species-name">
          <span className="species-common">{s.common_name ?? s.scientific_name}</span>
          {s.common_name && <span className="species-scientific">{s.scientific_name}</span>}
        </div>
        {s.reason && <p className="species-reason">{s.reason}</p>}
        <div className="species-meta">
          <span>Last seen {s.most_recent_observed_on ?? 'unknown'}</span>
          <span>{s.observation_count} sighting{s.observation_count === 1 ? '' : 's'}</span>
          {s.sources.map((source) => (
            <span key={source} className="species-badge">
              {formatSourceBadge(source)}
            </span>
          ))}
        </div>
      </div>
    </li>
  )
}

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
