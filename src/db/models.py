"""
SQLAlchemy ORM Models for Multi-User Accounts, Trips, Windows, Maneuvers,
Safety Score History, and Rider Notifications.
"""

from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class UserModel(Base):
    """Registered 2-wheeler rider account."""
    __tablename__ = "users"

    user_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    vehicle_id = Column(String(64), default="HEV-ACTIVA-0401")
    scooter_model = Column(String(80), default="Honda Activa 6G Hybrid EV")
    preferred_theme = Column(String(24), default="cyber")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    trips = relationship("TripModel", back_populates="user")
    notifications = relationship("NotificationModel", back_populates="user", cascade="all, delete-orphan")


class TripModel(Base):
    """Driving trip session record."""
    __tablename__ = "trips"

    trip_id = Column(String(64), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True)
    vehicle_id = Column(String(64), nullable=False, index=True)
    start_time = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(32), default="ACTIVE")
    total_distance_km = Column(Float, default=0.0)
    duration_seconds = Column(Float, default=0.0)
    initial_score = Column(Float, default=100.0)
    final_score = Column(Float, default=100.0)
    safety_grade = Column(String(4), default="A+")
    powertrain_stress_index = Column(Float, default=1.0)
    roll_risk_events = Column(Integer, default=0)
    proximity_warnings = Column(Integer, default=0)
    pothole_shocks_rejected = Column(Integer, default=0)
    max_lean_angle_deg = Column(Float, default=0.0)

    user = relationship("UserModel", back_populates="trips")
    windows = relationship("TelemetryWindowModel", back_populates="trip", cascade="all, delete-orphan")
    events = relationship("ManeuverEventModel", back_populates="trip", cascade="all, delete-orphan")
    score_history = relationship("SafetyScoreHistoryModel", back_populates="trip", cascade="all, delete-orphan")


class TelemetryWindowModel(Base):
    """Aggregated features of a temporal sliding window."""
    __tablename__ = "telemetry_windows"

    window_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String(64), ForeignKey("trips.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(String(64), nullable=False)
    window_start = Column(DateTime(timezone=True), nullable=False)
    window_end = Column(DateTime(timezone=True), nullable=False, index=True)
    sample_count = Column(Integer, default=15)
    mean_speed_kmh = Column(Float, nullable=False)
    max_longitudinal_accel = Column(Float, nullable=False)
    min_longitudinal_accel = Column(Float, nullable=False)
    peak_lateral_accel = Column(Float, nullable=False)
    peak_longitudinal_jerk = Column(Float, nullable=False)
    brake_active_ratio = Column(Float, default=0.0)
    peak_roll_deg = Column(Float, default=0.0)
    peak_pitch_deg = Column(Float, default=0.0)
    min_proximity_mm = Column(Integer, default=2000)

    trip = relationship("TripModel", back_populates="windows")


class ManeuverEventModel(Base):
    """Detected and classified unsafe maneuver events."""
    __tablename__ = "maneuver_events"

    event_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String(64), ForeignKey("trips.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(String(64), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    maneuver_type = Column(String(32), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    severity_index = Column(Float, default=1.0)
    speed_at_event_kmh = Column(Float, nullable=False)
    peak_accel = Column(Float, nullable=False)
    peak_jerk = Column(Float, nullable=False)
    penalty_points = Column(Float, default=0.0)

    trip = relationship("TripModel", back_populates="events")


class SafetyScoreHistoryModel(Base):
    """Timestamped dynamic safety score progression."""
    __tablename__ = "safety_score_history"

    record_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String(64), ForeignKey("trips.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(String(64), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    current_score = Column(Float, nullable=False)
    delta_penalty = Column(Float, default=0.0)
    delta_recovery = Column(Float, default=0.0)
    risk_level = Column(String(16), nullable=False)

    trip = relationship("TripModel", back_populates="score_history")


class NotificationModel(Base):
    """User-facing real-time safety alert and trip summary notifications."""
    __tablename__ = "notifications"

    notification_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True, index=True)
    trip_id = Column(String(64), nullable=True, index=True)
    severity = Column(String(16), default="INFO")  # INFO, SUCCESS, WARNING, DANGER
    category = Column(String(32), default="MANEUVER")
    title = Column(String(120), nullable=False)
    message = Column(String(512), nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    user = relationship("UserModel", back_populates="notifications")
