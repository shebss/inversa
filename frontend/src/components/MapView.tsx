import {
  MapContainer,
  Marker,
  Polyline,
  TileLayer,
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

export default function MapView({ start, end, routeCoordinates, onMapClick }: Props) {
  return (
    <MapContainer
      center={EVERGLADES_CENTER}
      zoom={13}
      minZoom={3}
      maxBounds={US_CANADA_BOUNDS}
      maxBoundsViscosity={1.0}
      className="map-view"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClickHandler onMapClick={onMapClick} />
      {start && <Marker position={[start.lat, start.lng]} icon={markerIcon2xInstance} />}
      {end && <Marker position={[end.lat, end.lng]} icon={markerIcon2xInstance} />}
      {routeCoordinates && <Polyline positions={routeCoordinates} color="#2563eb" weight={4} />}
    </MapContainer>
  )
}
