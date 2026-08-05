import type { Species } from '../api'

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

export default function SpeciesList({ species, loading }: Props) {
  if (loading) {
    return <p className="species-list-status">Loading species...</p>
  }

  if (species.length === 0) {
    return <p className="species-list-status">No species found for this route yet.</p>
  }

  return (
    <ul className="species-list">
      {species.map((s) => (
        <li key={s.scientific_name} className="species-card">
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
      ))}
    </ul>
  )
}
