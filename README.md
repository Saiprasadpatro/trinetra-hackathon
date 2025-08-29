# Trinetra - Smart Perimeter Defence System

**A real-time geospatial security system for perimeter monitoring and threat detection.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Docker](https://img.shields.io/badge/Docker-Compose-blue.svg)](https://docs.docker.com/compose/)
[![Python](https://img.shields.io/badge/Python-3.11+-green.svg)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-18+-61DAFB.svg)](https://reactjs.org/)

## 🎯 Project Overview

Trinetra is a comprehensive proof-of-concept system designed for hackathons that demonstrates advanced geospatial security monitoring capabilities. The system simulates real-world perimeter defence scenarios with intelligent threat detection, tiered geofencing, and real-time alerting.

### 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Simulator     │───▶│   MQTT Broker   │◀───│    Backend      │
│  (Track Gen)    │    │   (Mosquitto)   │    │   (FastAPI)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
┌─────────────────┐    ┌─────────────────┐           │
│   Frontend      │◀───│   WebSocket     │◀──────────┘
│  (React+Leaflet)│    │   (Real-time)   │
└─────────────────┘    └─────────────────┘
                                │
                       ┌─────────────────┐
                       │   Database      │
                       │ (PostgreSQL+    │
                       │    PostGIS)     │
                       └─────────────────┘
```

## ✨ Key Features

### 🛡️ Smart Detection Systems
- **Tiered Geofencing**: 3-level security zones (Warning/Alert/Critical)
- **Suspicious Behavior Detection**:
  - Loitering detection (asset staying in 50m radius > 60s)
  - Patrol pattern recognition (3+ direction reversals in 2 minutes)
  - Speed anomaly detection (3x median speed threshold)

### 🗺️ Real-time Visualization
- **Interactive Map**: Leaflet-powered with OpenStreetMap tiles
- **Live Asset Tracking**: Real-time position updates via WebSocket
- **Dynamic Alerts**: Color-coded severity indicators
- **Geofence Visualization**: Concentric security zones

### 📊 Comprehensive Monitoring
- **Asset Management**: Multi-asset tracking with callsign identification
- **Alert Dashboard**: Real-time notification sidebar
- **Historical Data**: PostgreSQL + PostGIS for geospatial queries
- **REST API**: Full backend API with FastAPI documentation

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+ (for local development)
- Node.js 18+ (for local development)

### 1. Clone and Start
```bash
git clone <repository-url>
cd trinetra-hackathon

# Start all services
make up

# Or manually:
docker-compose -f infra/docker-compose.yml up -d
```

### 2. Access the System
- **Frontend Dashboard**: http://localhost:3000
- **Backend API**: http://localhost:8000/docs
- **Database**: localhost:5432 (trinetra/hackathon2024)
- **MQTT Broker**: localhost:1883

### 3. Run Simulation
```bash
# Start track simulation (default 10 minutes)
make simulate

# Custom duration
make simulate DURATION=30

# Or manually:
cd sim && python tracks_sim.py --duration 10
```

## 🛠️ Development Commands

```bash
# Full system management
make up              # Start all services
make down            # Stop all services
make restart         # Restart all services
make logs            # View all logs

# Individual services
make backend         # Start only backend services
make frontend        # Start only frontend (local dev)
make database        # Start only database

# Development
make simulate        # Run track simulator
make test-api        # Test backend API endpoints
make clean           # Clean up Docker volumes
make status          # Check service status

# Database management
make db-shell        # PostgreSQL shell access
make db-reset        # Reset database with fresh schema
```

## 📁 Project Structure

```
trinetra-hackathon/
├── README.md                    # This documentation
├── Makefile                     # Build and deployment commands
├── 
├── infra/                       # Infrastructure configuration
│   ├── docker-compose.yml       # Service orchestration
│   ├── mosquitto.conf          # MQTT broker config
│   └── init-postgres.sql       # Database schema & functions
│
├── backend/                     # Python FastAPI backend
│   ├── Dockerfile              # Backend container image  
│   ├── requirements.txt        # Python dependencies
│   ├── app.py                  # Main FastAPI application
│   ├── mqtt_worker.py          # MQTT subscriber & processor
│   └── utils.py                # Database & geospatial utilities
│
├── sim/                        # Track simulation system
│   ├── requirements.txt        # Simulator dependencies
│   └── tracks_sim.py           # Multi-pattern track generator
│
└── web/                        # React frontend dashboard
    ├── Dockerfile              # Frontend container image
    ├── package.json            # Node.js dependencies
    ├── vite.config.js          # Vite build configuration
    ├── index.html              # Main HTML template
    └── src/                    # React source code
        ├── main.jsx            # Application entry point
        ├── App.jsx             # Main application component
        ├── MapView.jsx         # Leaflet map component
        └── styles.css          # CSS styling
```

## 🎮 Demo Scenarios

The simulator generates three distinct asset patterns to trigger various detection systems:

### 1. INTRUDER-01 (Circular Loiter)
- **Pattern**: Circular movement near geofence center
- **Triggers**: Geofence breaches, loitering alerts
- **Location**: Near IISc campus perimeter

### 2. PATROL-02 (Back-and-forth)
- **Pattern**: Linear patrol between two points
- **Triggers**: Patrolling behavior detection
- **Location**: Across geofence boundaries

### 3. VEHICLE-03 (Speed Anomaly)
- **Pattern**: Route following with periodic speed bursts
- **Triggers**: Speed anomaly alerts (3x normal speed)
- **Location**: Along predefined route

## 🔧 API Endpoints

### Core Endpoints
- `GET /` - System status and information
- `GET /docs` - Interactive API documentation
- `GET /health` - Health check endpoint

### Data Access
- `GET /map/state` - Current map state (positions, alerts, geofences)
- `GET /api/assets` - List all tracked assets
- `GET /api/alerts` - Recent alerts with filtering
- `GET /api/geofences` - Configured geofences

### Real-time
- `WS /ws/events` - WebSocket for live updates

## 🗃️ Database Schema

### Core Tables
- **assets**: Tracked entities with callsigns and metadata
- **positions**: GPS coordinates with PostGIS geometry
- **alerts**: Security alerts with severity levels
- **geofences**: Configurable security perimeters

### Key Functions
- `calculate_distance()`: Accurate geospatial distance calculation
- `get_geofence_zone()`: Zone-level breach detection

## 🎯 Detection Algorithms

### Geofence System
```sql
-- 3-tier concentric zones around security perimeter
Zone 1: 1000m radius (Warning)  - Yellow
Zone 2: 500m radius (Alert)     - Orange  
Zone 3: 200m radius (Critical)  - Red
```

### Behavioral Analysis
1. **Loitering Detection**: 80% of positions within 50m radius for >60s
2. **Patrol Pattern**: 3+ heading reversals (>90°) within 2 minutes
3. **Speed Anomaly**: Current speed >3x median speed in last minute

## 🔐 Security Considerations

- MQTT broker allows anonymous connections (demo only)
- Database uses default credentials (change for production)
- No authentication on API endpoints (demo environment)
- WebSocket connections are unencrypted (use WSS in production)

## 🚨 Troubleshooting

### Common Issues

**Services won't start:**
```bash
# Check Docker status
docker-compose -f infra/docker-compose.yml ps
make logs

# Reset everything
make clean
make up
```

**Database connection errors:**
```bash
# Wait for database to be ready
docker-compose -f infra/docker-compose.yml logs postgres
make db-shell  # Test connection
```

**Frontend not updating:**
```bash
# Check WebSocket connection in browser console
# Verify backend is running: curl http://localhost:8000/health
```

**MQTT connection issues:**
```bash
# Test MQTT broker
docker-compose -f infra/docker-compose.yml logs mosquitto
# Check if port 1883 is available
```

### Performance Optimization

- Database includes spatial indexes for fast geoqueries
- WebSocket broadcasts limited to 1Hz to prevent overload
- Alert detection runs asynchronously via MQTT worker
- Frontend uses React.StrictMode for development debugging

## 🎓 Educational Use

Perfect for:
- **Hackathons**: Complete working system in <2 hours setup
- **GIS Learning**: PostGIS spatial functions and geofencing
- **IoT Projects**: MQTT pub/sub architecture patterns  
- **Real-time Systems**: WebSocket implementation patterns
- **Security Systems**: Behavioral analysis algorithms

## 📄 License

MIT License - see LICENSE file for details.

## 🤝 Contributing

This is a hackathon proof-of-concept. For production use:
1. Implement proper authentication/authorization
2. Use encrypted connections (HTTPS/WSS)
3. Add input validation and rate limiting
4. Implement proper error handling and monitoring
5. Add comprehensive test coverage

## 🏆 Hackathon Tips

1. **Quick Demo**: Run `make up && make simulate` for instant demo
2. **Show Real-time**: Open browser dev tools to show WebSocket data
3. **Explain Algorithms**: Point to detection logic in `backend/utils.py`
4. **Highlight Tech Stack**: PostGIS, MQTT, React, FastAPI integration
5. **Scale Story**: Explain how to extend with more detection algorithms

---

**Built for hackathons, designed for learning, ready for production adaptation.**