import React, { useEffect, useRef, useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Circle, useMap } from 'react-leaflet';
import L from 'leaflet';

// Fix for default markers in react-leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Custom marker icons
const createCustomIcon = (color, type) => {
  let iconHtml;
  
  switch (type) {
    case 'intruder':
      iconHtml = `<i class="fas fa-user-secret" style="color: white; font-size: 14px;"></i>`;
      break;
    case 'patrol':
      iconHtml = `<i class="fas fa-walking" style="color: white; font-size: 14px;"></i>`;
      break;
    case 'vehicle':
      iconHtml = `<i class="fas fa-car" style="color: white; font-size: 14px;"></i>`;
      break;
    default:
      iconHtml = `<i class="fas fa-circle" style="color: white; font-size: 10px;"></i>`;
  }

  return L.divIcon({
    html: `
      <div style="
        background-color: ${color};
        width: 30px;
        height: 30px;
        border-radius: 50%;
        border: 2px solid white;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
      ">
        ${iconHtml}
      </div>
    `,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
    popupAnchor: [0, -15]
  });
};

// Component to fit bounds to show all assets
function MapBoundsController({ positions, geofences }) {
  const map = useMap();
  
  useEffect(() => {
    if (positions.length > 0 || geofences.length > 0) {
      const allPoints = [];
      
      // Add asset positions
      positions.forEach(pos => {
        allPoints.push([pos.lat, pos.lon]);
      });
      
      // Add geofence centers with radius buffer
      geofences.forEach(gf => {
        const center = [gf.center.lat, gf.center.lon];
        allPoints.push(center);
        
        // Add points around the largest zone for better bounds
        const radius = gf.zones.zone1_radius;
        const offsetLat = radius / 111000; // Rough conversion to degrees
        const offsetLon = radius / (111000 * Math.cos(gf.center.lat * Math.PI / 180));
        
        allPoints.push([gf.center.lat + offsetLat, gf.center.lon]);
        allPoints.push([gf.center.lat - offsetLat, gf.center.lon]);
        allPoints.push([gf.center.lat, gf.center.lon + offsetLon]);
        allPoints.push([gf.center.lat, gf.center.lon - offsetLon]);
      });
      
      if (allPoints.length > 0) {
        const bounds = L.latLngBounds(allPoints);
        map.fitBounds(bounds, { padding: [20, 20] });
      }
    }
  }, [map, positions, geofences]);
  
  return null;
}

const MapView = ({ positions, alerts, geofences }) => {
  const mapRef = useRef();
  const [mapCenter, setMapCenter] = useState([13.0217, 77.5701]); // IISc Bangalore
  const [mapZoom, setMapZoom] = useState(15);

  // Determine marker color based on callsign and alerts
  const getMarkerColor = (callsign) => {
    const hasAlert = alerts.some(alert => alert.callsign === callsign);
    
    if (hasAlert) {
      const alertSeverity = alerts
        .filter(alert => alert.callsign === callsign)
        .reduce((max, alert) => {
          if (alert.severity === 'critical') return 'critical';
          if (alert.severity === 'alert' && max !== 'critical') return 'alert';
          if (alert.severity === 'warning' && max !== 'critical' && max !== 'alert') return 'warning';
          return max;
        }, 'warning');
      
      switch (alertSeverity) {
        case 'critical': return '#dc2626';
        case 'alert': return '#f59e0b';
        case 'warning': return '#eab308';
        default: return '#10b981';
      }
    }
    
    // Color by asset type if no alerts
    if (callsign.includes('INTRUDER')) return '#dc2626';
    if (callsign.includes('PATROL')) return '#f59e0b';
    if (callsign.includes('VEHICLE')) return '#10b981';
    return '#6b7280';
  };

  const getMarkerType = (callsign) => {
    if (callsign.includes('INTRUDER')) return 'intruder';
    if (callsign.includes('PATROL')) return 'patrol';
    if (callsign.includes('VEHICLE')) return 'vehicle';
    return 'unknown';
  };

  const formatTimestamp = (timestamp) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString();
  };

  const getAssetAlerts = (callsign) => {
    return alerts.filter(alert => alert.callsign === callsign);
  };

  return (
    <div style={{ height: '100%', width: '100%', position: 'relative' }}>
      <MapContainer
        ref={mapRef}
        center={mapCenter}
        zoom={mapZoom}
        style={{ height: '100%', width: '100%' }}
        zoomControl={true}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        
        {/* Auto-fit bounds to show all data */}
        <MapBoundsController positions={positions} geofences={geofences} />
        
        {/* Render geofences as concentric circles */}
        {geofences.map((geofence, index) => (
          <React.Fragment key={index}>
            {/* Zone 1 - Warning (outermost) */}
            <Circle
              center={[geofence.center.lat, geofence.center.lon]}
              radius={geofence.zones.zone1_radius}
              pathOptions={{
                color: '#eab308',
                fillColor: '#eab308',
                fillOpacity: 0.1,
                weight: 2
              }}
            />
            
            {/* Zone 2 - Alert (middle) */}
            <Circle
              center={[geofence.center.lat, geofence.center.lon]}
              radius={geofence.zones.zone2_radius}
              pathOptions={{
                color: '#f59e0b',
                fillColor: '#f59e0b',
                fillOpacity: 0.15,
                weight: 2
              }}
            />
            
            {/* Zone 3 - Critical (innermost) */}
            <Circle
              center={[geofence.center.lat, geofence.center.lon]}
              radius={geofence.zones.zone3_radius}
              pathOptions={{
                color: '#dc2626',
                fillColor: '#dc2626',
                fillOpacity: 0.2,
                weight: 3
              }}
            />
            
            {/* Geofence center marker */}
            <Marker
              position={[geofence.center.lat, geofence.center.lon]}
              icon={createCustomIcon('#1f2937', 'center')}
            >
              <Popup>
                <div style={{ color: '#1f2937' }}>
                  <h4>{geofence.name}</h4>
                  <p><strong>Zone 1 (Warning):</strong> {geofence.zones.zone1_radius}m</p>
                  <p><strong>Zone 2 (Alert):</strong> {geofence.zones.zone2_radius}m</p>
                  <p><strong>Zone 3 (Critical):</strong> {geofence.zones.zone3_radius}m</p>
                </div>
              </Popup>
            </Marker>
          </React.Fragment>
        ))}
        
        {/* Render asset positions */}
        {positions.map((position, index) => {
          const assetAlerts = getAssetAlerts(position.callsign);
          const markerColor = getMarkerColor(position.callsign);
          const markerType = getMarkerType(position.callsign);
          
          return (
            <Marker
              key={`${position.callsign}-${index}`}
              position={[position.lat, position.lon]}
              icon={createCustomIcon(markerColor, markerType)}
            >
              <Popup>
                <div style={{ color: '#1f2937', minWidth: '200px' }}>
                  <h4 style={{ margin: '0 0 8px 0', color: markerColor }}>
                    {position.callsign}
                  </h4>
                  
                  <div style={{ marginBottom: '8px' }}>
                    <strong>Position:</strong><br />
                    {position.lat.toFixed(6)}, {position.lon.toFixed(6)}
                  </div>
                  
                  <div style={{ marginBottom: '8px' }}>
                    <strong>Speed:</strong> {position.speed.toFixed(1)} km/h<br />
                    <strong>Heading:</strong> {position.heading.toFixed(0)}°
                  </div>
                  
                  <div style={{ marginBottom: '8px' }}>
                    <strong>Last Seen:</strong> {formatTimestamp(position.timestamp)}
                  </div>
                  
                  {assetAlerts.length > 0 && (
                    <div>
                      <strong style={{ color: '#dc2626' }}>
                        Active Alerts ({assetAlerts.length}):
                      </strong>
                      <div style={{ marginTop: '4px' }}>
                        {assetAlerts.slice(0, 3).map((alert, alertIndex) => (
                          <div 
                            key={alertIndex} 
                            style={{ 
                              fontSize: '0.9em', 
                              padding: '2px 0',
                              color: alert.severity === 'critical' ? '#dc2626' : 
                                     alert.severity === 'alert' ? '#f59e0b' : '#eab308'
                            }}
                          >
                            • {alert.type}: {alert.severity}
                          </div>
                        ))}
                        {assetAlerts.length > 3 && (
                          <div style={{ fontSize: '0.9em', fontStyle: 'italic' }}>
                            ... and {assetAlerts.length - 3} more
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </Popup>
            </Marker>
          );
        })}
      </MapContainer>
      
      {/* Asset Status Panel */}
      <div className="asset-status">
        <h4>
          <i className="fas fa-users"></i>
          Tracked Assets ({positions.length})
        </h4>
        <div className="asset-list">
          {positions.slice(0, 5).map((position, index) => (
            <div key={index} className="asset-item">
              <span className="asset-callsign">{position.callsign}</span>
              <span className="asset-last-seen">{formatTimestamp(position.timestamp)}</span>
            </div>
          ))}
          {positions.length > 5 && (
            <div className="asset-item">
              <span style={{ fontStyle: 'italic' }}>... and {positions.length - 5} more</span>
            </div>
          )}
        </div>
      </div>
      
      {/* Map Controls */}
      <div className="map-controls">
        <button 
          className="control-button"
          onClick={() => {
            // Center on geofence
            if (geofences.length > 0) {
              setMapCenter([geofences[0].center.lat, geofences[0].center.lon]);
              setMapZoom(15);
            }
          }}
          title="Center on Geofence"
        >
          <i className="fas fa-crosshairs"></i>
        </button>
        
        <button 
          className="control-button"
          onClick={() => {
            // Refresh map bounds
            if (mapRef.current) {
              const map = mapRef.current;
              map.invalidateSize();
            }
          }}
          title="Refresh Map"
        >
          <i className="fas fa-sync-alt"></i>
        </button>
      </div>
    </div>
  );
};

export default MapView;