import React, { useState, useEffect, useCallback } from 'react';
import MapView from './MapView';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

function App() {
  const [mapData, setMapData] = useState({
    positions: [],
    alerts: [],
    geofences: []
  });
  const [connectionStatus, setConnectionStatus] = useState('connecting');
  const [lastUpdate, setLastUpdate] = useState(null);
  const [wsConnection, setWsConnection] = useState(null);

  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    const ws = new WebSocket(`${WS_URL}/ws/events`);
    
    ws.onopen = () => {
      console.log('WebSocket connected');
      setConnectionStatus('connected');
    };
    
    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);
        
        if (message.type === 'map_state') {
          setMapData(message.data);
          setLastUpdate(new Date());
        } else if (message.type === 'ping') {
          // Respond to keep-alive ping
          ws.send('pong');
        }
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    ws.onclose = () => {
      console.log('WebSocket disconnected, attempting to reconnect...');
      setConnectionStatus('disconnected');
      // Attempt to reconnect after 3 seconds
      setTimeout(() => {
        if (wsConnection?.readyState === WebSocket.CLOSED) {
          connectWebSocket();
        }
      }, 3000);
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      setConnectionStatus('error');
    };
    
    setWsConnection(ws);
    
    return ws;
  }, [WS_URL, wsConnection]);

  // Initialize WebSocket connection
  useEffect(() => {
    const ws = connectWebSocket();
    
    return () => {
      if (ws) {
        ws.close();
      }
    };
  }, []);

  // Fallback: Fetch initial data via REST API if WebSocket fails
  useEffect(() => {
    const fetchInitialData = async () => {
      try {
        const response = await fetch(`${BACKEND_URL}/map/state`);
        if (response.ok) {
          const data = await response.json();
          setMapData(data);
          setLastUpdate(new Date());
        }
      } catch (error) {
        console.error('Error fetching initial data:', error);
      }
    };

    // Fetch initial data after a delay if WebSocket hasn't connected
    const timer = setTimeout(() => {
      if (connectionStatus === 'connecting') {
        fetchInitialData();
      }
    }, 5000);

    return () => clearTimeout(timer);
  }, [connectionStatus, BACKEND_URL]);

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    return date.toLocaleTimeString();
  };

  const getConnectionStatusColor = () => {
    switch (connectionStatus) {
      case 'connected': return '#10b981';
      case 'connecting': return '#f59e0b';
      case 'disconnected':
      case 'error':
      default: return '#ef4444';
    }
  };

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <h1>
          <i className="fas fa-shield-alt"></i>
          Trinetra - Smart Perimeter Defence System
        </h1>
        <div className="status">
          <div className="status-indicator">
            <div 
              className={`status-dot ${connectionStatus === 'connected' ? '' : 'disconnected'}`}
              style={{ backgroundColor: getConnectionStatusColor() }}
            ></div>
            <span>
              {connectionStatus === 'connected' ? 'Live' : 
               connectionStatus === 'connecting' ? 'Connecting...' : 
               'Disconnected'}
            </span>
          </div>
          <div className="status-indicator">
            <i className="fas fa-clock"></i>
            <span>Last Update: {formatTimestamp(lastUpdate)}</span>
          </div>
          <div className="status-indicator">
            <i className="fas fa-broadcast-tower"></i>
            <span>{mapData.positions?.length || 0} Assets</span>
          </div>
          <div className="status-indicator">
            <i className="fas fa-exclamation-triangle"></i>
            <span>{mapData.alerts?.length || 0} Active Alerts</span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="main-content">
        <div className="map-container">
          <MapView 
            positions={mapData.positions || []}
            alerts={mapData.alerts || []}
            geofences={mapData.geofences || []}
          />
        </div>
        
        {/* Alerts Sidebar */}
        <div className="sidebar">
          <div className="sidebar-header">
            <h3>
              <i className="fas fa-exclamation-triangle"></i>
              Active Alerts
              <span className="alert-count">{mapData.alerts?.length || 0}</span>
            </h3>
          </div>
          
          <div className="alerts-container">
            {mapData.alerts?.length === 0 ? (
              <div style={{ 
                textAlign: 'center', 
                padding: '2rem', 
                color: '#9ca3af' 
              }}>
                <i className="fas fa-check-circle" style={{ fontSize: '2rem', marginBottom: '1rem' }}></i>
                <p>All Clear - No Active Alerts</p>
              </div>
            ) : (
              mapData.alerts?.map((alert, index) => (
                <div key={index} className={`alert-card ${alert.severity}`}>
                  <div className="alert-header">
                    <span className={`alert-severity ${alert.severity}`}>
                      {alert.severity}
                    </span>
                    <span className="alert-callsign">{alert.callsign}</span>
                  </div>
                  
                  <div className="alert-message">{alert.message}</div>
                  
                  <div className="alert-timestamp">
                    <i className="fas fa-clock"></i>
                    {formatTimestamp(alert.timestamp)}
                  </div>
                  
                  <div className="alert-coordinates">
                    <i className="fas fa-map-marker-alt"></i>
                    {` ${alert.lat.toFixed(6)}, ${alert.lon.toFixed(6)}`}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;