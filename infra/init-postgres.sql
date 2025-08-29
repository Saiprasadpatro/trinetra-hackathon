-- Initialize PostGIS extension and create Trinetra database schema
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Assets table - stores tracked entities
CREATE TABLE IF NOT EXISTS assets (
    id SERIAL PRIMARY KEY,
    callsign VARCHAR(50) UNIQUE NOT NULL,
    asset_type VARCHAR(50) DEFAULT 'unknown',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_seen TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    status VARCHAR(20) DEFAULT 'active'
);

-- Positions table - stores GPS track data with PostGIS geometry
CREATE TABLE IF NOT EXISTS positions (
    id SERIAL PRIMARY KEY,
    callsign VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    location GEOMETRY(POINT, 4326) NOT NULL,
    speed FLOAT DEFAULT 0,
    heading FLOAT DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    FOREIGN KEY (callsign) REFERENCES assets(callsign) ON DELETE CASCADE
);

-- Alerts table - stores security alerts and suspicious behavior detections
CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    callsign VARCHAR(50) NOT NULL,
    alert_type VARCHAR(50) NOT NULL,  -- geofence, loitering, patrolling, speed_anomaly
    severity VARCHAR(20) NOT NULL,    -- warning, alert, critical
    message TEXT,
    location GEOMETRY(POINT, 4326),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    resolved_at TIMESTAMP WITH TIME ZONE NULL,
    status VARCHAR(20) DEFAULT 'active',  -- active, resolved, dismissed
    FOREIGN KEY (callsign) REFERENCES assets(callsign) ON DELETE CASCADE
);

-- Geofences table - configurable security perimeters
CREATE TABLE IF NOT EXISTS geofences (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    center_location GEOMETRY(POINT, 4326) NOT NULL,
    zone1_radius FLOAT NOT NULL, -- warning zone (meters)
    zone2_radius FLOAT NOT NULL, -- alert zone (meters)  
    zone3_radius FLOAT NOT NULL, -- critical zone (meters)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    active BOOLEAN DEFAULT true
);

-- Create spatial indexes for performance
CREATE INDEX IF NOT EXISTS idx_positions_location ON positions USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_positions_callsign_timestamp ON positions(callsign, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_location ON alerts USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_alerts_callsign_created ON alerts(callsign, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_geofences_center ON geofences USING GIST(center_location);

-- Insert demo geofence (Indian Institute of Science, Bangalore coordinates)
INSERT INTO geofences (name, center_location, zone1_radius, zone2_radius, zone3_radius) 
VALUES (
    'IISc Campus Perimeter',
    ST_GeomFromText('POINT(77.5701 13.0217)', 4326),
    1000,  -- Zone 1: 1km warning radius
    500,   -- Zone 2: 500m alert radius  
    200    -- Zone 3: 200m critical radius
) ON CONFLICT DO NOTHING;

-- Function to calculate distance between two points in meters
CREATE OR REPLACE FUNCTION calculate_distance(lat1 FLOAT, lon1 FLOAT, lat2 FLOAT, lon2 FLOAT)
RETURNS FLOAT AS $$
BEGIN
    RETURN ST_Distance(
        ST_Transform(ST_GeomFromText('POINT(' || lon1 || ' ' || lat1 || ')', 4326), 3857),
        ST_Transform(ST_GeomFromText('POINT(' || lon2 || ' ' || lat2 || ')', 4326), 3857)
    );
END;
$$ LANGUAGE plpgsql;

-- Function to get geofence zone for a position
CREATE OR REPLACE FUNCTION get_geofence_zone(check_lat FLOAT, check_lon FLOAT)
RETURNS TABLE(geofence_name VARCHAR, zone_level INTEGER, distance_m FLOAT) AS $$
DECLARE
    gf RECORD;
    dist FLOAT;
BEGIN
    FOR gf IN SELECT * FROM geofences WHERE active = true LOOP
        dist := calculate_distance(
            check_lat, check_lon,
            ST_Y(gf.center_location), ST_X(gf.center_location)
        );
        
        IF dist <= gf.zone3_radius THEN
            RETURN QUERY SELECT gf.name, 3, dist;
        ELSIF dist <= gf.zone2_radius THEN
            RETURN QUERY SELECT gf.name, 2, dist;
        ELSIF dist <= gf.zone1_radius THEN
            RETURN QUERY SELECT gf.name, 1, dist;
        END IF;
    END LOOP;
    RETURN;
END;
$$ LANGUAGE plpgsql;