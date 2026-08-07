import { useEffect, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import './App.css'
import HotTrails from './components/HotTrails'
import LoadingDots from './components/LoadingDots'
import MapView from './components/MapView'
import SpeciesList from './components/SpeciesList'
import PreviouslySeen from './components/PreviouslySeen'
import SearchBar from './components/SearchBar'
import TimelinePicker from './components/TimelinePicker'
import TrailSearch from './components/TrailSearch'
import {
  ApiError,
  fetchRouteSpecies,
  queryRouteSpecies,
  type DateWindow,
  type HotTrail,
  type LatLng,
  type RouteSpeciesResponse,
  type Species,
  type TravelMode,
} from './api'

function SpeciesPrompt({ text }: { text: string }) {
  return (
    <div className="species-prompt">
      <svg
        className="species-prompt-icon"
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M12 21s-7-7.58-7-12a7 7 0 0 1 14 0c0 4.42-7 12-7 12Z" />
        <circle cx="12" cy="9" r="2.5" />
      </svg>
      <p className="species-prompt-text">{text}</p>
    </div>
  )
}

function App() {
  const [start, setStart] = useState<LatLng | null>(null)
  const [end, setEnd] = useState<LatLng | null>(null)
  const [mode, setMode] = useState<TravelMode>('walking')
  const [dateWindow, setDateWindow] = useState<DateWindow | null>(null)
  const [panelOpen, setPanelOpen] = useState(true)

  const [routeData, setRouteData] = useState<RouteSpeciesResponse | null>(null)
  const [queriedSpecies, setQueriedSpecies] = useState<Species[] | null>(null)
  const [activeQuery, setActiveQuery] = useState<string | null>(null)

  const [loadingRoute, setLoadingRoute] = useState(false)
  const [loadingQuery, setLoadingQuery] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [routeLoadSeconds, setRouteLoadSeconds] = useState<number | null>(null)
  const [queryLoadSeconds, setQueryLoadSeconds] = useState<number | null>(null)
  const searchRequestId = useRef(0)

  const handleMapClick = (point: LatLng) => {
    if (start && end) {
      // A third click after both points are set starts a fresh selection.
      searchRequestId.current++
      setStart(point)
      setEnd(null)
      setRouteData(null)
      setQueriedSpecies(null)
      setActiveQuery(null)
      setError(null)
      setDateWindow(null)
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
    searchRequestId.current++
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
    const requestId = ++searchRequestId.current
    setLoadingQuery(true)
    setError(null)
    setQueryLoadSeconds(null)
    const startedAt = performance.now()

    queryRouteSpecies(start, end, mode, query, dateWindow)
      .then((data) => {
        // Discard if a newer search has been submitted since this one started -
        // an in-flight query has no `cancelled`-style guard otherwise.
        if (requestId !== searchRequestId.current) return
        setQueriedSpecies(data.species)
        setActiveQuery(query)
        setQueryLoadSeconds((performance.now() - startedAt) / 1000)
      })
      .catch((err) => {
        if (requestId !== searchRequestId.current) return
        setError(err instanceof ApiError ? err.message : 'Query failed.')
      })
      .finally(() => {
        if (requestId === searchRequestId.current) setLoadingQuery(false)
      })
  }

  const handleClearSearch = () => {
    searchRequestId.current++
    setQueriedSpecies(null)
    setActiveQuery(null)
  }

  const handleSelectTrail = (trail: HotTrail) => {
    searchRequestId.current++
    setMode(trail.mode)
    setStart({ lat: trail.start_lat, lng: trail.start_lng })
    setEnd({ lat: trail.end_lat, lng: trail.end_lng })
    setRouteData(null)
    setQueriedSpecies(null)
    setActiveQuery(null)
    setError(null)
    setDateWindow(null)
  }

  const handleReset = () => {
    searchRequestId.current++
    setStart(null)
    setEnd(null)
    setRouteData(null)
    setQueriedSpecies(null)
    setActiveQuery(null)
    setError(null)
    setDateWindow(null)
  }

  const displayedSpecies = queriedSpecies ?? routeData?.species ?? []

  const panelSubtitle = routeData
    ? `${displayedSpecies.length} species along your route`
    : start && end
      ? 'Loading your route…'
      : start
        ? 'Now pick an end point on the map.'
        : 'Pick a start point on the map to begin.'

  return (
    <div className="app">
      <MapView
        start={start}
        end={end}
        routeCoordinates={routeData?.route.coordinates ?? null}
        onMapClick={handleMapClick}
      />

      <div className="top-bar">
        <div className="brand-pill">
          <span className="brand-dot">
            <span />
          </span>
          <span className="brand-name">spoor</span>
        </div>
        <TrailSearch onSelect={handleSelectTrail} />
        <div className="mode-pill">
          <button
            type="button"
            className={mode === 'walking' ? 'active' : ''}
            onClick={() => setMode('walking')}
          >
            Walking
          </button>
          <button
            type="button"
            className={mode === 'cycling' ? 'active' : ''}
            onClick={() => setMode('cycling')}
          >
            Bike
          </button>
        </div>
      </div>

      {routeData && (
        <div className="route-badge">
          <span className="route-badge-stat">
            {(routeData.route.distance_m / 1000).toFixed(1)} km &middot;{' '}
            {Math.round(routeData.route.duration_s / 60)} min
          </span>
          <span className="route-badge-divider" />
          <span className="route-badge-window">
            {routeData.date_window.d1} to {routeData.date_window.d2}
          </span>
        </div>
      )}

      <button
        type="button"
        className={`panel-toggle${panelOpen ? ' panel-open' : ''}`}
        onClick={() => setPanelOpen((v) => !v)}
        aria-label={panelOpen ? 'Close species panel' : 'Open species panel'}
      >
        {panelOpen ? '✕' : '☰'}
      </button>

      {panelOpen && (
        <div className="species-panel">
          <div className="panel-head">
            <h2>What&rsquo;s out here</h2>
            <p className="panel-sub">{panelSubtitle}</p>
            <SearchBar
              disabled={!routeData || loadingRoute || loadingQuery}
              onSearch={handleSearch}
              onClear={handleClearSearch}
              active={activeQuery !== null}
            />
          </div>

          <div className="panel-body">
            {error && <p className="error-banner">{error}</p>}
            {!start && !end && (
              <>
                <SpeciesPrompt text="Pick a start point on the map." />
                <HotTrails onSelect={handleSelectTrail} />
              </>
            )}
            {start && !end && <SpeciesPrompt text="Now pick an end point." />}
            {loadingQuery && (
              <p className="species-list-status search-loading">
                <LoadingDots label="Searching" />
              </p>
            )}
            {!loadingQuery && activeQuery && (
              <p className="active-query">
                Showing results for "{activeQuery}"
                {queryLoadSeconds !== null && ` (answered in ${queryLoadSeconds.toFixed(1)}s)`}
              </p>
            )}
            {routeData && !activeQuery && routeLoadSeconds !== null && (
              <p className="species-load-stat">Species loaded in {routeLoadSeconds.toFixed(1)}s</p>
            )}
            {routeData && !activeQuery && <PreviouslySeen species={routeData.previously_seen} />}
            {start && end && <SpeciesList species={displayedSpecies} loading={loadingRoute} />}
          </div>
        </div>
      )}

      {start && end && (
        <div className="timeline-bar">
          <TimelinePicker
            key={start ? `${start.lat},${start.lng}` : 'initial'}
            onChange={setDateWindow}
          />
          <button type="button" className="reset-fab" onClick={handleReset} title="Start over">
            &#8635;
          </button>
        </div>
      )}
    </div>
  )
}

export default App
