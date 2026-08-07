import { useEffect } from 'react'
import {
  AttributionControl,
  MapContainer,
  Marker,
  Polyline,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet'
import L from 'leaflet'
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png'
import markerIcon from 'leaflet/dist/images/marker-icon.png'
import markerShadow from 'leaflet/dist/images/marker-shadow.png'
import type { LatLng } from '../api'

// Passed explicitly to each Marker - patching the prototype globally caused missing icons intermittently.
const markerIcon2xInstance = L.icon({
  iconUrl: markerIcon,
  iconRetinaUrl: markerIcon2x,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
})

const EVERGLADES_CENTER: [number, number] = [25.2866, -80.8987]

// Roughly CONUS + Alaska + Canada, where citizen-science coverage is densest.
const US_CANADA_BOUNDS: [[number, number], [number, number]] = [
  [24, -170],
  [72, -50],
]

interface Props {
  start: LatLng | null
  end: LatLng | null
  routeCoordinates: [number, number][] | null
  onMapClick: (point: LatLng) => void
}

function ClickHandler({ onMapClick }: { onMapClick: (point: LatLng) => void }) {
  useMapEvents({
    click(e) {
      // Normalizes lng back into -180..180 for clicks on a repeated world copy (ORS rejects otherwise).
      const wrapped = e.latlng.wrap()
      onMapClick({ lat: wrapped.lat, lng: wrapped.lng })
    },
  })
  return null
}

// MapContainer's center/zoom only apply on first mount - react-leaflet doesn't treat them
// as reactive. That's invisible when points come from clicking the visible map, but a point
// set programmatically (e.g. a hot-trail pick) can be anywhere, so the view has to be told
// to follow explicitly.
function FollowSelection({
  start,
  end,
  routeCoordinates,
}: {
  start: LatLng | null
  end: LatLng | null
  routeCoordinates: [number, number][] | null
}) {
  const map = useMap()

  useEffect(() => {
    if (routeCoordinates && routeCoordinates.length > 0) {
      map.fitBounds(routeCoordinates, { padding: [40, 40] })
    } else if (start && end) {
      map.fitBounds(
        [
          [start.lat, start.lng],
          [end.lat, end.lng],
        ],
        { padding: [40, 40] },
      )
    } else if (start) {
      map.setView([start.lat, start.lng], 13)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [start, end, routeCoordinates])

  return null
}

export default function MapView({ start, end, routeCoordinates, onMapClick }: Props) {
  return (
    <MapContainer
      center={EVERGLADES_CENTER}
      zoom={13}
      minZoom={3}
      maxBounds={US_CANADA_BOUNDS}
      maxBoundsViscosity={1.0}
      className="map-view"
      zoomControl={false}
      attributionControl={false}
    >
      <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <AttributionControl position="bottomleft" prefix={false} />
      <ClickHandler onMapClick={onMapClick} />
      <FollowSelection start={start} end={end} routeCoordinates={routeCoordinates} />
      {start && <Marker position={[start.lat, start.lng]} icon={markerIcon2xInstance} />}
      {end && <Marker position={[end.lat, end.lng]} icon={markerIcon2xInstance} />}
      {routeCoordinates && <Polyline positions={routeCoordinates} color="#2563eb" weight={4} />}
    </MapContainer>
  )
}
