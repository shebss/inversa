import type { Species } from '../api'

export function formatSourceBadge(source: string): string {
  if (source === 'inaturalist') return 'iNaturalist'
  if (source === 'gbif') return 'GBIF'
  if (source === 'ebird') return 'eBird'
  return source
}

export default function SpeciesCard({ s }: { s: Species }) {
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
          {s.years_seen !== undefined && (
            <span>seen in {s.years_seen} of the last {s.years_checked} years</span>
          )}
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
