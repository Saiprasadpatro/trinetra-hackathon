"""
FastAPI application for Trinetra Smart Perimeter Defence System
Provides REST API and WebSocket endpoints for real-time tracking and alerts
"""
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from utils import get_map_state

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Trinetra Smart Perimeter Defence System",
    description="Real-time geospatial tracking and alert system for perimeter security",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual frontend URLs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket client connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket client disconnected. Total connections: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Broadcast message to all connected clients"""
        if not self.active_connections:
            return
            
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error sending message to WebSocket client: {e}")
                disconnected.append(connection)
        
        # Remove disconnected clients
        for conn in disconnected:
            self.disconnect(conn)

manager = ConnectionManager()

# Background task for broadcasting map state
async def broadcast_map_state():
    """Continuously broadcast map state to WebSocket clients"""
    while True:
        try:
            if manager.active_connections:
                map_state = get_map_state()
                await manager.broadcast({
                    "type": "map_state",
                    "data": map_state
                })
            await asyncio.sleep(1)  # Broadcast every second
        except Exception as e:
            logger.error(f"Error in broadcast task: {e}")
            await asyncio.sleep(5)

# Start background task
@app.on_event("startup")
async def startup_event():
    """Start background tasks when app starts"""
    asyncio.create_task(broadcast_map_state())
    logger.info("Trinetra API server started")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup when app shuts down"""
    logger.info("Trinetra API server shutting down")

# REST API Endpoints
@app.get("/", response_class=JSONResponse)
async def root():
    """Root endpoint with system information"""
    return {
        "system": "Trinetra Smart Perimeter Defence System",
        "version": "1.0.0", 
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "docs": "/docs",
            "map_state": "/map/state",
            "websocket": "/ws/events"
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "websocket_connections": len(manager.active_connections)
    }

@app.get("/map/state")
async def get_current_map_state():
    """Get current map state with positions, alerts, and geofences"""
    try:
        map_state = get_map_state()
        return JSONResponse(content=map_state)
    except Exception as e:
        logger.error(f"Error getting map state: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/assets")
async def get_assets():
    """Get list of all tracked assets"""
    try:
        from utils import SessionLocal
        from sqlalchemy import text
        
        db = SessionLocal()
        try:
            query = text("""
                SELECT callsign, asset_type, created_at, last_seen, status
                FROM assets 
                ORDER BY last_seen DESC
            """)
            
            assets = []
            for row in db.execute(query).fetchall():
                assets.append({
                    "callsign": row.callsign,
                    "type": row.asset_type,
                    "created_at": row.created_at.isoformat(),
                    "last_seen": row.last_seen.isoformat(), 
                    "status": row.status
                })
            
            return {"assets": assets}
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Error getting assets: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/alerts")
async def get_alerts(limit: int = 50):
    """Get recent alerts"""
    try:
        from utils import SessionLocal
        from sqlalchemy import text
        import json
        
        db = SessionLocal()
        try:
            query = text("""
                SELECT 
                    id, callsign, alert_type, severity, message,
                    ST_Y(location) as lat, ST_X(location) as lon,
                    created_at, status, metadata
                FROM alerts 
                ORDER BY created_at DESC
                LIMIT :limit
            """)
            
            alerts = []
            for row in db.execute(query, {"limit": limit}).fetchall():
                alerts.append({
                    "id": row.id,
                    "callsign": row.callsign,
                    "type": row.alert_type,
                    "severity": row.severity,
                    "message": row.message,
                    "lat": float(row.lat),
                    "lon": float(row.lon),
                    "timestamp": row.created_at.isoformat(),
                    "status": row.status,
                    "metadata": json.loads(row.metadata) if row.metadata else {}
                })
            
            return {"alerts": alerts}
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Error getting alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/geofences")
async def get_geofences():
    """Get all configured geofences"""
    try:
        from utils import SessionLocal
        from sqlalchemy import text
        
        db = SessionLocal()
        try:
            query = text("""
                SELECT 
                    id, name,
                    ST_Y(center_location) as lat, ST_X(center_location) as lon,
                    zone1_radius, zone2_radius, zone3_radius,
                    created_at, active
                FROM geofences 
                ORDER BY created_at DESC
            """)
            
            geofences = []
            for row in db.execute(query).fetchall():
                geofences.append({
                    "id": row.id,
                    "name": row.name,
                    "center": {
                        "lat": float(row.lat),
                        "lon": float(row.lon)
                    },
                    "zones": {
                        "zone1_radius": float(row.zone1_radius),
                        "zone2_radius": float(row.zone2_radius), 
                        "zone3_radius": float(row.zone3_radius)
                    },
                    "created_at": row.created_at.isoformat(),
                    "active": row.active
                })
            
            return {"geofences": geofences}
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Error getting geofences: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# WebSocket endpoint
@app.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time events"""
    await manager.connect(websocket)
    
    try:
        # Send initial map state
        initial_state = get_map_state()
        await websocket.send_text(json.dumps({
            "type": "map_state",
            "data": initial_state
        }))
        
        # Keep connection alive
        while True:
            # Wait for client messages (ping/pong)
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                # Echo back pings
                if data == "ping":
                    await websocket.send_text("pong")
            except asyncio.TimeoutError:
                # Send keep-alive ping
                await websocket.send_text(json.dumps({"type": "ping"}))
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )