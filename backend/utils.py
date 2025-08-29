"""
Database utilities and geospatial helper functions for Trinetra system
"""
import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from geopy.distance import geodesic
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://trinetra:hackathon2024@localhost:5432/trinetra')
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class SuspiciousBehaviorDetector:
    """Detects suspicious behavior patterns from position data"""
    
    def __init__(self, db_session):
        self.db = db_session
        
    def detect_loitering(self, callsign: str, current_lat: float, current_lon: float) -> Optional[Dict]:
        """Detect if asset is loitering (staying in small area > 60s)"""
        # Get positions from last 90 seconds
        query = text("""
            SELECT timestamp, ST_Y(location) as lat, ST_X(location) as lon
            FROM positions 
            WHERE callsign = :callsign 
            AND timestamp > NOW() - INTERVAL '90 seconds'
            ORDER BY timestamp DESC
        """)
        
        positions = self.db.execute(query, {"callsign": callsign}).fetchall()
        
        if len(positions) < 10:  # Need enough data points
            return None
            
        # Check if all recent positions are within 50m radius
        center_lat, center_lon = current_lat, current_lon
        loiter_radius = 50  # meters
        
        positions_in_radius = []
        for pos in positions:
            distance = geodesic((center_lat, center_lon), (pos.lat, pos.lon)).meters
            if distance <= loiter_radius:
                positions_in_radius.append(pos)
        
        # If 80% of positions in last 60s are within radius, it's loitering
        if len(positions_in_radius) >= len(positions) * 0.8:
            duration = (positions[0].timestamp - positions[-1].timestamp).total_seconds()
            if duration > 60:
                return {
                    "type": "loitering",
                    "severity": "warning",
                    "message": f"Asset {callsign} loitering for {duration:.0f}s in {loiter_radius}m radius",
                    "metadata": {
                        "duration_seconds": duration,
                        "radius_meters": loiter_radius,
                        "positions_count": len(positions_in_radius)
                    }
                }
        return None
    
    def detect_patrolling_pattern(self, callsign: str) -> Optional[Dict]:
        """Detect back-and-forth movement pattern"""
        query = text("""
            SELECT timestamp, ST_Y(location) as lat, ST_X(location) as lon, heading
            FROM positions 
            WHERE callsign = :callsign 
            AND timestamp > NOW() - INTERVAL '2 minutes'
            ORDER BY timestamp DESC
            LIMIT 20
        """)
        
        positions = self.db.execute(query, {"callsign": callsign}).fetchall()
        
        if len(positions) < 10:
            return None
            
        # Count direction changes > 90 degrees
        direction_changes = 0
        for i in range(1, len(positions)):
            if positions[i].heading is not None and positions[i-1].heading is not None:
                heading_diff = abs(positions[i].heading - positions[i-1].heading)
                if heading_diff > 180:
                    heading_diff = 360 - heading_diff
                if heading_diff > 90:
                    direction_changes += 1
        
        if direction_changes >= 3:
            return {
                "type": "patrolling",
                "severity": "alert", 
                "message": f"Asset {callsign} showing patrol pattern - {direction_changes} direction reversals",
                "metadata": {
                    "direction_changes": direction_changes,
                    "time_window_minutes": 2
                }
            }
        return None
    
    def detect_speed_anomaly(self, callsign: str, current_speed: float) -> Optional[Dict]:
        """Detect sudden speed changes"""
        query = text("""
            SELECT speed FROM positions 
            WHERE callsign = :callsign 
            AND timestamp > NOW() - INTERVAL '1 minute'
            AND speed > 0
            ORDER BY timestamp DESC
        """)
        
        speeds = [row.speed for row in self.db.execute(query, {"callsign": callsign}).fetchall()]
        
        if len(speeds) < 5:
            return None
            
        # Calculate median speed
        speeds.sort()
        median_speed = speeds[len(speeds)//2]
        
        # Check if current speed is 3x median
        if median_speed > 0 and current_speed > median_speed * 3:
            return {
                "type": "speed_anomaly",
                "severity": "alert",
                "message": f"Asset {callsign} speed anomaly: {current_speed:.1f} vs median {median_speed:.1f}",
                "metadata": {
                    "current_speed": current_speed,
                    "median_speed": median_speed,
                    "speed_ratio": current_speed / median_speed
                }
            }
        return None

def check_geofence_breach(lat: float, lon: float) -> List[Dict]:
    """Check if coordinates breach any geofence zones"""
    db = SessionLocal()
    try:
        query = text("""
            SELECT 
                g.name,
                g.zone1_radius,
                g.zone2_radius, 
                g.zone3_radius,
                ST_Distance(
                    ST_Transform(ST_GeomFromText('POINT(' || :lon || ' ' || :lat || ')', 4326), 3857),
                    ST_Transform(g.center_location, 3857)
                ) as distance_m
            FROM geofences g
            WHERE g.active = true
        """)
        
        geofences = db.execute(query, {"lat": lat, "lon": lon}).fetchall()
        breaches = []
        
        for gf in geofences:
            if gf.distance_m <= gf.zone3_radius:
                breaches.append({
                    "type": "geofence",
                    "severity": "critical",
                    "message": f"CRITICAL: Entered Zone 3 of {gf.name} ({gf.distance_m:.0f}m from center)",
                    "geofence_name": gf.name,
                    "zone": 3,
                    "distance_m": gf.distance_m
                })
            elif gf.distance_m <= gf.zone2_radius:
                breaches.append({
                    "type": "geofence", 
                    "severity": "alert",
                    "message": f"ALERT: Entered Zone 2 of {gf.name} ({gf.distance_m:.0f}m from center)",
                    "geofence_name": gf.name,
                    "zone": 2,
                    "distance_m": gf.distance_m
                })
            elif gf.distance_m <= gf.zone1_radius:
                breaches.append({
                    "type": "geofence",
                    "severity": "warning", 
                    "message": f"WARNING: Entered Zone 1 of {gf.name} ({gf.distance_m:.0f}m from center)",
                    "geofence_name": gf.name,
                    "zone": 1,
                    "distance_m": gf.distance_m
                })
        
        return breaches
    finally:
        db.close()

def insert_position(callsign: str, timestamp: datetime, lat: float, lon: float, speed: float, heading: float):
    """Insert position data into database"""
    db = SessionLocal()
    try:
        # Insert or update asset
        db.execute(text("""
            INSERT INTO assets (callsign, last_seen) 
            VALUES (:callsign, :timestamp)
            ON CONFLICT (callsign) DO UPDATE SET last_seen = :timestamp
        """), {"callsign": callsign, "timestamp": timestamp})
        
        # Insert position
        db.execute(text("""
            INSERT INTO positions (callsign, timestamp, location, speed, heading)
            VALUES (:callsign, :timestamp, ST_GeomFromText('POINT(' || :lon || ' ' || :lat || ')', 4326), :speed, :heading)
        """), {
            "callsign": callsign,
            "timestamp": timestamp,
            "lat": lat,
            "lon": lon,
            "speed": speed,
            "heading": heading
        })
        
        db.commit()
        logger.info(f"Inserted position for {callsign}: {lat}, {lon}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error inserting position: {e}")
        raise
    finally:
        db.close()

def insert_alert(callsign: str, alert_type: str, severity: str, message: str, lat: float, lon: float, metadata: Dict = None):
    """Insert alert into database"""
    db = SessionLocal()
    try:
        db.execute(text("""
            INSERT INTO alerts (callsign, alert_type, severity, message, location, metadata)
            VALUES (:callsign, :alert_type, :severity, :message, 
                   ST_GeomFromText('POINT(' || :lon || ' ' || :lat || ')', 4326), :metadata)
        """), {
            "callsign": callsign,
            "alert_type": alert_type,
            "severity": severity,
            "message": message,
            "lat": lat,
            "lon": lon,
            "metadata": json.dumps(metadata or {})
        })
        
        db.commit()
        logger.warning(f"ALERT [{severity.upper()}] {callsign}: {message}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error inserting alert: {e}")
        raise
    finally:
        db.close()

def get_map_state() -> Dict[str, Any]:
    """Get current map state with positions and alerts"""
    db = SessionLocal()
    try:
        # Get latest positions for all assets (last 5 minutes)
        positions_query = text("""
            SELECT DISTINCT ON (callsign) 
                callsign,
                timestamp,
                ST_Y(location) as lat,
                ST_X(location) as lon,
                speed,
                heading
            FROM positions 
            WHERE timestamp > NOW() - INTERVAL '5 minutes'
            ORDER BY callsign, timestamp DESC
        """)
        
        positions = []
        for row in db.execute(positions_query).fetchall():
            positions.append({
                "callsign": row.callsign,
                "timestamp": row.timestamp.isoformat(),
                "lat": float(row.lat),
                "lon": float(row.lon),
                "speed": float(row.speed) if row.speed else 0,
                "heading": float(row.heading) if row.heading else 0
            })
        
        # Get active alerts (last 10 minutes)
        alerts_query = text("""
            SELECT 
                callsign,
                alert_type,
                severity,
                message,
                ST_Y(location) as lat,
                ST_X(location) as lon,
                created_at,
                metadata
            FROM alerts 
            WHERE status = 'active' 
            AND created_at > NOW() - INTERVAL '10 minutes'
            ORDER BY created_at DESC
            LIMIT 50
        """)
        
        alerts = []
        for row in db.execute(alerts_query).fetchall():
            alerts.append({
                "callsign": row.callsign,
                "type": row.alert_type,
                "severity": row.severity,
                "message": row.message,
                "lat": float(row.lat),
                "lon": float(row.lon),
                "timestamp": row.created_at.isoformat(),
                "metadata": json.loads(row.metadata) if row.metadata else {}
            })
        
        # Get geofences
        geofences_query = text("""
            SELECT 
                name,
                ST_Y(center_location) as lat,
                ST_X(center_location) as lon,
                zone1_radius,
                zone2_radius,
                zone3_radius
            FROM geofences 
            WHERE active = true
        """)
        
        geofences = []
        for row in db.execute(geofences_query).fetchall():
            geofences.append({
                "name": row.name,
                "center": {
                    "lat": float(row.lat),
                    "lon": float(row.lon)
                },
                "zones": {
                    "zone1_radius": float(row.zone1_radius),
                    "zone2_radius": float(row.zone2_radius),
                    "zone3_radius": float(row.zone3_radius)
                }
            })
        
        return {
            "positions": positions,
            "alerts": alerts,
            "geofences": geofences,
            "timestamp": datetime.now().isoformat()
        }
        
    finally:
        db.close()