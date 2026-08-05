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

// Vite doesn't resolve Leaflet's default marker asset URLs on its own.
// Passing the icon explicitly to each Marker (rather than patching
// L.Marker.prototype.options.icon globally) avoids relying on module-load
// timing for a global default, which was showing up as markers
// intermittently rendering with no icon.
const markerIcon2xInstance = L.icon({
  iconUrl: markerIcon,
  iconRetinaUrl: markerIcon2x,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
})

const SF_CENTER: [number, number] = [37.7749, -122.4194]

// Roughly CONUS + Alaska + Canada. Citizen-science coverage (iNaturalist/
// GBIF/eBird) is much denser here than most other continents, so keeping
// the map scoped to this region avoids picking a route somewhere sparse
// and getting a near-empty species list.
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
      // Leaflet renders repeated world copies when panned far horizontally;
      // raw e.latlng.lng from a click on one of those isn't normalized back
      // into -180..180 (e.g. -482.4 instead of -122.4), which ORS rejects.
      const wrapped = e.latlng.wrap()
      onMapClick({ lat: wrapped.lat, lng: wrapped.lng })
    },
  })
  return null
}

export default function MapView({ start, end, routeCoordinates, onMapClick }: Props) {
  return (
    <MapContainer
      center={SF_CENTER}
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
