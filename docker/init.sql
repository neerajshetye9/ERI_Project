-- ==============================================================================
-- CSE-AI-04: PostgreSQL Telemetry & Behaviour Database Initialization
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Active Driving Trips
CREATE TABLE IF NOT EXISTS trips (
    trip_id VARCHAR(64) PRIMARY KEY,
    vehicle_id VARCHAR(64) NOT NULL,
    start_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP WITH TIME ZONE,
    status VARCHAR(32) DEFAULT 'ACTIVE',
    total_distance_km DOUBLE PRECISION DEFAULT 0.0,
    duration_seconds DOUBLE PRECISION DEFAULT 0.0,
    initial_score DOUBLE PRECISION DEFAULT 100.0,
    final_score DOUBLE PRECISION DEFAULT 100.0,
    safety_grade VARCHAR(4) DEFAULT 'A',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_trips_vehicle_id ON trips(vehicle_id);
CREATE INDEX IF NOT EXISTS idx_trips_start_time ON trips(start_time);

-- 2. Sliding Window Telemetry Records
CREATE TABLE IF NOT EXISTS telemetry_windows (
    window_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trip_id VARCHAR(64) REFERENCES trips(trip_id) ON DELETE CASCADE,
    vehicle_id VARCHAR(64) NOT NULL,
    window_start TIMESTAMP WITH TIME ZONE NOT NULL,
    window_end TIMESTAMP WITH TIME ZONE NOT NULL,
    sample_count INTEGER NOT NULL DEFAULT 60,
    mean_speed_kmh DOUBLE PRECISION NOT NULL,
    max_longitudinal_accel DOUBLE PRECISION NOT NULL,
    min_longitudinal_accel DOUBLE PRECISION NOT NULL,
    peak_lateral_accel DOUBLE PRECISION NOT NULL,
    peak_longitudinal_jerk DOUBLE PRECISION NOT NULL,
    brake_active_ratio DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_windows_trip_id ON telemetry_windows(trip_id);
CREATE INDEX IF NOT EXISTS idx_windows_window_end ON telemetry_windows(window_end);

-- 3. Classified Maneuver Events
CREATE TABLE IF NOT EXISTS maneuver_events (
    event_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trip_id VARCHAR(64) REFERENCES trips(trip_id) ON DELETE CASCADE,
    vehicle_id VARCHAR(64) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    maneuver_type VARCHAR(32) NOT NULL, -- 'NORMAL', 'HARSH_BRAKE', 'AGGRESSIVE_ACCEL', 'SHARP_TURN', 'OVERSPEED'
    confidence DOUBLE PRECISION NOT NULL,
    severity_index DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    speed_at_event_kmh DOUBLE PRECISION NOT NULL,
    peak_accel DOUBLE PRECISION NOT NULL,
    peak_jerk DOUBLE PRECISION NOT NULL,
    penalty_points DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_events_trip_id ON maneuver_events(trip_id);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON maneuver_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_type ON maneuver_events(maneuver_type);

-- 4. Continuous Safety Score History
CREATE TABLE IF NOT EXISTS safety_score_history (
    record_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trip_id VARCHAR(64) REFERENCES trips(trip_id) ON DELETE CASCADE,
    vehicle_id VARCHAR(64) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    current_score DOUBLE PRECISION NOT NULL,
    delta_penalty DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    delta_recovery DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    risk_level VARCHAR(16) NOT NULL, -- 'CALM', 'CAUTION', 'AGGRESSIVE', 'CRITICAL'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_score_history_trip ON safety_score_history(trip_id);
CREATE INDEX IF NOT EXISTS idx_score_history_timestamp ON safety_score_history(timestamp);
