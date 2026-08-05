const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'

export interface LatLng {
  lat: number
  lng: number
}

export type TravelMode = 'walking' | 'cycling'

export type SpeciesCategory = 'animal' | 'plant' | 'fungus' | 'other'

export interface Species {
  scientific_name: string
  common_name: string | null
  category: SpeciesCategory
  sources: string[]
  observation_count: number
  most_recent_observed_on: string | null
  photo_url: string | null
  source_url: string | null
  recency_score: number
  rarity_score: number
  score: number
  reason?: string
  // Only present on previously_seen entries: how many of the baseline
  // years (back to 2020) this species cleared the observation threshold
  // in, out of how many years were checked in total.
  years_seen?: number
  years_checked?: number
}

export interface RouteSpeciesResponse {
  route: {
    coordinates: [number, number][]
    distance_m: number
    duration_s: number
  }
  sample_points: [number, number][]
  date_window: { d1: string; d2: string }
  observations: Record<string, unknown[]>
  species: Species[]
  // Species seen in this same calendar window one year earlier, but absent
  // now - always a same-season comparison, so a migratory species being out
  // of season never shows up here as a false "missing" flag.
  previously_seen: Species[]
  errors: { source: string; error: string }[]
}

export interface QuerySpeciesResponse {
  species: Species[]
  cached: boolean
}

export interface DateWindow {
  d1: string
  d2: string
}

class ApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new ApiError(data?.detail ?? `Request failed (${res.status})`)
  }
  return res.json()
}

export function fetchRouteSpecies(
  start: LatLng,
  end: LatLng,
  mode: TravelMode,
  dateWindow: DateWindow | null,
): Promise<RouteSpeciesResponse> {
  return postJson('/api/route-species', {
    start_lat: start.lat,
    start_lng: start.lng,
    end_lat: end.lat,
    end_lng: end.lng,
    mode,
    ...(dateWindow ? { d1: dateWindow.d1, d2: dateWindow.d2 } : {}),
  })
}

export function queryRouteSpecies(
  start: LatLng,
  end: LatLng,
  mode: TravelMode,
  query: string,
  dateWindow: DateWindow | null,
): Promise<QuerySpeciesResponse> {
  return postJson('/api/query-species', {
    start_lat: start.lat,
    start_lng: start.lng,
    end_lat: end.lat,
    end_lng: end.lng,
    mode,
    query,
    ...(dateWindow ? { d1: dateWindow.d1, d2: dateWindow.d2 } : {}),
  })
}

export { ApiError }
