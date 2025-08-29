"""
MQTT Worker for Trinetra System
Subscribes to position updates and processes them for alerts
"""
import json
import logging
import asyncio
import os
from datetime import datetime
from typing import Dict, Any
import paho.mqtt.client as mqtt
from utils import (
    insert_position, 
    insert_alert, 
    check_geofence_breach,
    SuspiciousBehaviorDetector,
    SessionLocal
)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TrinetraMQTTWorker:
    def __init__(self):
        self.broker_host = os.getenv('MQTT_BROKER', 'localhost')
        self.broker_port = int(os.getenv('MQTT_PORT', '1883'))
        self.client = mqtt.Client()
        self.setup_mqtt_client()
        
    def setup_mqtt_client(self):
        """Configure MQTT client callbacks"""
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        
    def on_connect(self, client, userdata, flags, rc):
        """Callback when MQTT client connects"""
        if rc == 0:
            logger.info(f"Connected to MQTT broker at {self.broker_host}:{self.broker_port}")
            client.subscribe("trinetra/tracks")
            logger.info("Subscribed to topic: trinetra/tracks")
        else:
            logger.error(f"Failed to connect to MQTT broker. Return code: {rc}")
            
    def on_disconnect(self, client, userdata, rc):
        """Callback when MQTT client disconnects"""
        logger.warning(f"Disconnected from MQTT broker. Return code: {rc}")
        
    def on_message(self, client, userdata, msg):
        """Process incoming MQTT messages"""
        try:
            # Parse JSON message
            message_data = json.loads(msg.payload.decode())
            logger.info(f"Received track data: {message_data}")
            
            # Validate required fields
            required_fields = ['callsign', 'ts', 'lat', 'lon', 'speed', 'heading']
            if not all(field in message_data for field in required_fields):
                logger.error(f"Missing required fields in message: {message_data}")
                return
                
            # Parse and validate data
            callsign = message_data['callsign']
            timestamp = datetime.fromisoformat(message_data['ts'].replace('Z', '+00:00'))
            lat = float(message_data['lat'])
            lon = float(message_data['lon']) 
            speed = float(message_data['speed'])
            heading = float(message_data['heading'])
            
            # Insert position data
            insert_position(callsign, timestamp, lat, lon, speed, heading)
            
            # Check for geofence breaches
            geofence_alerts = check_geofence_breach(lat, lon)
            for alert in geofence_alerts:
                insert_alert(
                    callsign=callsign,
                    alert_type=alert['type'],
                    severity=alert['severity'],
                    message=alert['message'],
                    lat=lat,
                    lon=lon,
                    metadata={
                        'geofence_name': alert.get('geofence_name'),
                        'zone': alert.get('zone'),
                        'distance_m': alert.get('distance_m')
                    }
                )
            
            # Check for suspicious behavior
            self.check_suspicious_behavior(callsign, lat, lon, speed)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON message: {e}")
        except ValueError as e:
            logger.error(f"Invalid data in message: {e}")
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            
    def check_suspicious_behavior(self, callsign: str, lat: float, lon: float, speed: float):
        """Check for suspicious behavior patterns"""
        try:
            db = SessionLocal()
            detector = SuspiciousBehaviorDetector(db)
            
            # Check for loitering
            loitering_alert = detector.detect_loitering(callsign, lat, lon)
            if loitering_alert:
                insert_alert(
                    callsign=callsign,
                    alert_type=loitering_alert['type'],
                    severity=loitering_alert['severity'],
                    message=loitering_alert['message'],
                    lat=lat,
                    lon=lon,
                    metadata=loitering_alert['metadata']
                )
            
            # Check for patrolling pattern
            patrolling_alert = detector.detect_patrolling_pattern(callsign)
            if patrolling_alert:
                insert_alert(
                    callsign=callsign,
                    alert_type=patrolling_alert['type'],
                    severity=patrolling_alert['severity'], 
                    message=patrolling_alert['message'],
                    lat=lat,
                    lon=lon,
                    metadata=patrolling_alert['metadata']
                )
            
            # Check for speed anomaly
            speed_alert = detector.detect_speed_anomaly(callsign, speed)
            if speed_alert:
                insert_alert(
                    callsign=callsign,
                    alert_type=speed_alert['type'],
                    severity=speed_alert['severity'],
                    message=speed_alert['message'],
                    lat=lat,
                    lon=lon,
                    metadata=speed_alert['metadata']
                )
                
        except Exception as e:
            logger.error(f"Error checking suspicious behavior: {e}")
        finally:
            db.close()
    
    def start(self):
        """Start the MQTT worker"""
        try:
            logger.info("Starting Trinetra MQTT Worker...")
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_forever()
        except Exception as e:
            logger.error(f"Failed to start MQTT worker: {e}")
            raise

def main():
    """Main entry point"""
    worker = TrinetraMQTTWorker()
    
    try:
        worker.start()
    except KeyboardInterrupt:
        logger.info("Shutting down MQTT worker...")
        worker.client.disconnect()
    except Exception as e:
        logger.error(f"MQTT worker error: {e}")
        raise

if __name__ == "__main__":
    main()