#!/usr/bin/env python3
"""
Trinetra Track Simulator
Generates realistic GPS tracks for testing geofence and suspicious behavior detection
"""
import json
import time
import math
import logging
import argparse
from datetime import datetime, timezone
from typing import List, Tuple, Dict, Any
import paho.mqtt.client as mqtt
import numpy as np
from geopy.distance import geodesic

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TrackSimulator:
    """Simulates GPS tracks with various movement patterns"""
    
    def __init__(self, mqtt_host: str = "localhost", mqtt_port: int = 1883):
        self.mqtt_host = mqtt_host
        self.mqtt_port = mqtt_port
        self.client = mqtt.Client()
        self.setup_mqtt()
        
        # Demo geofence center (IISc Bangalore)
        self.geofence_center = (13.0217, 77.5701)
        
        # Track simulators for different assets
        self.simulators = {
            "INTRUDER-01": CircularLoiterSimulator(
                center=(13.0230, 77.5710),  # Near geofence
                radius=150,
                speed_kmh=5,
                callsign="INTRUDER-01"
            ),
            "PATROL-02": PatrolSimulator(
                start=(13.0200, 77.5680), 
                end=(13.0240, 77.5720),
                speed_kmh=15,
                callsign="PATROL-02"
            ),
            "VEHICLE-03": SpeedAnomalySimulator(
                route=[(13.0190, 77.5650), (13.0250, 77.5750)],
                normal_speed_kmh=25,
                callsign="VEHICLE-03"
            )
        }
        
    def setup_mqtt(self):
        """Setup MQTT client"""
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info(f"Connected to MQTT broker at {self.mqtt_host}:{self.mqtt_port}")
        else:
            logger.error(f"Failed to connect to MQTT broker. Return code: {rc}")
            
    def on_disconnect(self, client, userdata, rc):
        logger.warning(f"Disconnected from MQTT broker. Return code: {rc}")
        
    def publish_track(self, callsign: str, lat: float, lon: float, speed: float, heading: float):
        """Publish track data to MQTT"""
        message = {
            "callsign": callsign,
            "ts": datetime.now(timezone.utc).isoformat(),
            "lat": lat,
            "lon": lon,
            "speed": speed,
            "heading": heading
        }
        
        self.client.publish("trinetra/tracks", json.dumps(message))
        logger.info(f"Published: {callsign} @ ({lat:.6f}, {lon:.6f}) - {speed:.1f} km/h, {heading:.0f}°")
        
    def run(self, duration_minutes: int = 10):
        """Run simulation for specified duration"""
        try:
            self.client.connect(self.mqtt_host, self.mqtt_port, 60)
            self.client.loop_start()
            
            logger.info(f"Starting track simulation for {duration_minutes} minutes...")
            logger.info(f"Geofence center: {self.geofence_center}")
            logger.info(f"Simulating {len(self.simulators)} assets")
            
            start_time = time.time()
            end_time = start_time + (duration_minutes * 60)
            
            while time.time() < end_time:
                # Update each simulator
                for callsign, simulator in self.simulators.items():
                    lat, lon, speed, heading = simulator.update()
                    self.publish_track(callsign, lat, lon, speed, heading)
                
                time.sleep(1)  # Publish every second
                
            logger.info("Simulation completed")
            
        except KeyboardInterrupt:
            logger.info("Simulation interrupted by user")
        except Exception as e:
            logger.error(f"Simulation error: {e}")
        finally:
            self.client.loop_stop()
            self.client.disconnect()

class CircularLoiterSimulator:
    """Simulates circular loitering pattern that triggers geofence and loitering alerts"""
    
    def __init__(self, center: Tuple[float, float], radius: int, speed_kmh: float, callsign: str):
        self.center = center
        self.radius = radius  # meters
        self.speed_kmh = speed_kmh
        self.callsign = callsign
        self.angle = 0
        self.time_step = 0
        
        # Calculate angular velocity (radians per second)
        circumference = 2 * math.pi * radius
        speed_ms = speed_kmh * 1000 / 3600  # Convert km/h to m/s
        self.angular_velocity = speed_ms / radius  # rad/s
        
    def update(self) -> Tuple[float, float, float, float]:
        """Update position and return lat, lon, speed, heading"""
        self.time_step += 1
        
        # Add some randomness to make it more realistic
        noise_factor = 0.1 * math.sin(self.time_step * 0.1)
        current_radius = self.radius * (1 + noise_factor)
        
        # Calculate position on circle
        self.angle += self.angular_velocity
        if self.angle >= 2 * math.pi:
            self.angle -= 2 * math.pi
            
        # Convert to lat/lon using geopy
        bearing = math.degrees(self.angle)
        point = geodesic(meters=current_radius).destination(self.center, bearing)
        
        lat, lon = point.latitude, point.longitude
        
        # Calculate heading (tangent to circle)
        heading = (bearing + 90) % 360
        
        return lat, lon, self.speed_kmh, heading

class PatrolSimulator:
    """Simulates back-and-forth patrol pattern that triggers patrolling alerts"""
    
    def __init__(self, start: Tuple[float, float], end: Tuple[float, float], speed_kmh: float, callsign: str):
        self.start = start
        self.end = end
        self.speed_kmh = speed_kmh
        self.callsign = callsign
        self.progress = 0  # 0 to 1
        self.direction = 1  # 1 for forward, -1 for backward
        self.time_step = 0
        
        # Calculate distance and time to traverse
        self.total_distance = geodesic(start, end).meters
        speed_ms = speed_kmh * 1000 / 3600
        self.traverse_time = self.total_distance / speed_ms
        
    def update(self) -> Tuple[float, float, float, float]:
        """Update position and return lat, lon, speed, heading"""
        self.time_step += 1
        
        # Move along the line
        progress_per_second = 1.0 / self.traverse_time
        self.progress += self.direction * progress_per_second
        
        # Reverse direction at endpoints
        if self.progress >= 1.0:
            self.progress = 1.0
            self.direction = -1
        elif self.progress <= 0.0:
            self.progress = 0.0
            self.direction = 1
            
        # Interpolate position
        lat = self.start[0] + (self.end[0] - self.start[0]) * self.progress
        lon = self.start[1] + (self.end[1] - self.start[1]) * self.progress
        
        # Calculate heading
        if self.direction > 0:
            heading = geodesic(self.start, self.end).bearing
        else:
            heading = geodesic(self.end, self.start).bearing
            
        return lat, lon, self.speed_kmh, heading

class SpeedAnomalySimulator:
    """Simulates vehicle with periodic speed anomalies"""
    
    def __init__(self, route: List[Tuple[float, float]], normal_speed_kmh: float, callsign: str):
        self.route = route
        self.normal_speed_kmh = normal_speed_kmh
        self.callsign = callsign
        self.current_segment = 0
        self.segment_progress = 0
        self.time_step = 0
        
    def update(self) -> Tuple[float, float, float, float]:
        """Update position and return lat, lon, speed, heading"""
        self.time_step += 1
        
        # Periodic speed anomalies (every 120 seconds)
        if (self.time_step % 120) < 10:  # 10 seconds of high speed
            current_speed = self.normal_speed_kmh * 3.5  # Speed anomaly
        else:
            current_speed = self.normal_speed_kmh
            
        # Move along route
        if self.current_segment >= len(self.route) - 1:
            self.current_segment = 0
            self.segment_progress = 0
            
        start_point = self.route[self.current_segment]
        end_point = self.route[self.current_segment + 1]
        
        # Calculate progress along current segment
        segment_distance = geodesic(start_point, end_point).meters
        speed_ms = current_speed * 1000 / 3600
        progress_per_second = speed_ms / segment_distance
        
        self.segment_progress += progress_per_second
        
        if self.segment_progress >= 1.0:
            self.current_segment += 1
            self.segment_progress = 0
            
        # Interpolate position
        lat = start_point[0] + (end_point[0] - start_point[0]) * self.segment_progress
        lon = start_point[1] + (end_point[1] - start_point[1]) * self.segment_progress
        
        # Calculate heading
        heading = geodesic(start_point, end_point).bearing
        
        return lat, lon, current_speed, heading

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Trinetra Track Simulator")
    parser.add_argument("--mqtt-host", default="localhost", help="MQTT broker host")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--duration", type=int, default=10, help="Simulation duration in minutes")
    
    args = parser.parse_args()
    
    simulator = TrackSimulator(args.mqtt_host, args.mqtt_port)
    simulator.run(args.duration)

if __name__ == "__main__":
    main()