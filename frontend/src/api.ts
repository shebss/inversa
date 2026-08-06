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
  // previously_seen entries only: years cleared the observation threshold, out of years checked.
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
  // Species regularly seen in this same calendar window in prior years, but absent now.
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

export interface HotTrail {
  id: string
  label: string
  city: string
  start_lat: number
  start_lng: number
  end_lat: number
  end_lng: number
  mode: TravelMode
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

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new ApiError(data?.detail ?? `Request failed (${res.status})`)
  }
  return res.json()
}

export function fetchHotTrails(): Promise<HotTrail[]> {
  return getJson('/api/hot-trails')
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
