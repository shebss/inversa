import { useEffect, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import './App.css'
import MapView from './components/MapView'
import SpeciesList from './components/SpeciesList'
import PreviouslySeen from './components/PreviouslySeen'
import SearchBar from './components/SearchBar'
import TimelinePicker from './components/TimelinePicker'
import {
  ApiError,
  fetchRouteSpecies,
  queryRouteSpecies,
  type DateWindow,
  type LatLng,
  type RouteSpeciesResponse,
  type Species,
  type TravelMode,
} from './api'

function App() {
  const [start, setStart] = useState<LatLng | null>(null)
  const [end, setEnd] = useState<LatLng | null>(null)
  const [mode, setMode] = useState<TravelMode>('walking')
  const [dateWindow, setDateWindow] = useState<DateWindow | null>(null)

  const [routeData, setRouteData] = useState<RouteSpeciesResponse | null>(null)
  const [queriedSpecies, setQueriedSpecies] = useState<Species[] | null>(null)
  const [activeQuery, setActiveQuery] = useState<string | null>(null)

  const [loadingRoute, setLoadingRoute] = useState(false)
  const [loadingQuery, setLoadingQuery] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [routeLoadSeconds, setRouteLoadSeconds] = useState<number | null>(null)
  const [queryLoadSeconds, setQueryLoadSeconds] = useState<number | null>(null)
  const [showPreviouslySeen, setShowPreviouslySeen] = useState(true)

  const handleMapClick = (point: LatLng) => {
    if (start && end) {
      // A third click after both points are set starts a fresh selection.
      setStart(point)
      setEnd(null)
      setRouteData(null)
      setQueriedSpecies(null)
      setActiveQuery(null)
      setError(null)
      return
    }
    if (!start) {
      setStart(point)
    } else {
      setEnd(point)
    }
  }

  useEffect(() => {
    if (!start || !end) return

    let cancelled = false
    setLoadingRoute(true)
    setError(null)
    setQueriedSpecies(null)
    setActiveQuery(null)
    setRouteLoadSeconds(null)
    const startedAt = performance.now()

    fetchRouteSpecies(start, end, mode, dateWindow)
      .then((data) => {
        if (!cancelled) {
          setRouteData(data)
          setRouteLoadSeconds((performance.now() - startedAt) / 1000)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setRouteData(null)
          setError(err instanceof ApiError ? err.message : 'Failed to fetch route.')
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingRoute(false)
      })

    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [start, end, mode, dateWindow])

  const handleSearch = (query: string) => {
    if (!start || !end) return
    setLoadingQuery(true)
    setError(null)
    setQueryLoadSeconds(null)
    const startedAt = performance.now()

    queryRouteSpecies(start, end, mode, query, dateWindow)
      .then((data) => {
        setQueriedSpecies(data.species)
        setActiveQuery(query)
        setQueryLoadSeconds((performance.now() - startedAt) / 1000)
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Query failed.')
      })
      .finally(() => setLoadingQuery(false))
  }

  const handleClearSearch = () => {
    setQueriedSpecies(null)
    setActiveQuery(null)
  }

  const displayedSpecies = queriedSpecies ?? routeData?.species ?? []

  return (
    <div className="app">
      <header className="app-header">
        <h1>Wildlife Trail Explorer</h1>
        <p className="app-subtitle">
          Click two points on the map to pick a start and end — species observed along that route
          will show up on the right.
        </p>
      </header>

      <div className="app-body">
        <div className="map-panel">
          <div className="mode-toggle">
            <label>
              <input
                type="radio"
                checked={mode === 'walking'}
                onChange={() => setMode('walking')}
              />
              Walking
            </label>
            <label>
              <input
                type="radio"
                checked={mode === 'cycling'}
                onChange={() => setMode('cycling')}
              />
              Cycling
            </label>
          </div>
          <TimelinePicker onChange={setDateWindow} />
          <MapView
            start={start}
            end={end}
            routeCoordinates={routeData?.route.coordinates ?? null}
            onMapClick={handleMapClick}
          />
          {routeData && (
            <p className="route-stats">
              {(routeData.route.distance_m / 1000).toFixed(1)} km &middot;{' '}
              {Math.round(routeData.route.duration_s / 60)} min &middot; data from{' '}
              {routeData.date_window.d1} to {routeData.date_window.d2}
              {routeLoadSeconds !== null && <> &middot; loaded in {routeLoadSeconds.toFixed(1)}s</>}
            </p>
          )}
        </div>

        <div className="species-panel">
          <SearchBar
            disabled={!routeData || loadingRoute}
            onSearch={handleSearch}
            onClear={handleClearSearch}
            active={activeQuery !== null}
          />
          {activeQuery && (
            <p className="active-query">
              Showing results for "{activeQuery}"
              {queryLoadSeconds !== null && ` (answered in ${queryLoadSeconds.toFixed(1)}s)`}
            </p>
          )}
          {error && <p className="error-banner">{error}</p>}
          {!start && !end && <p className="species-list-status">Pick a start point on the map.</p>}
          {start && !end && <p className="species-list-status">Now pick an end point.</p>}
          {routeData && routeData.previously_seen.length > 0 && (
            <label className="previously-seen-toggle">
              <input
                type="checkbox"
                checked={showPreviouslySeen}
                onChange={(e) => setShowPreviouslySeen(e.target.checked)}
              />
              Show "Keep an eye out" suggestions
            </label>
          )}
          {routeData && showPreviouslySeen && !activeQuery && (
            <PreviouslySeen species={routeData.previously_seen} />
          )}
          {(start && end) && (
            <SpeciesList species={displayedSpecies} loading={loadingRoute || loadingQuery} />
          )}
        </div>
      </div>
    </div>
  )
}

export default App
