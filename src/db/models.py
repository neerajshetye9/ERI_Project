"""
SQLAlchemy ORM Models for Telemetry Windows, Maneuvers, and Safety Scores.
"""

from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class TripModel(Base):
    """Driving trip session record."""
    __tablename__ = "trips"

    trip_id = Column(String(64), primary_key=True)
    vehicle_id = Column(String(64), nullable=False, index=True)
    start_time = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(32), default="ACTIVE")
    total_distance_km = Column(Float, default=0.0)
    duration_seconds = Column(Float, default=0.0)
    initial_score = Column(Float, default=100.0)
    final_score = Column(Float, default=100.0)
    safety_grade = Column(String(4), default="A")

    windows = relationship("TelemetryWindowModel", back_populates="trip", cascade="all, delete-orphan")
    events = relationship("ManeuverEventModel", back_populates="trip", cascade="all, delete-orphan")
    score_history = relationship("SafetyScoreHistoryModel", back_populates="trip", cascade="all, delete-orphan")


class TelemetryWindowModel(Base):
    """Aggregated features of a 3.0s temporal sliding window."""
    __tablename__ = "telemetry_windows"

    window_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String(64), ForeignKey("trips.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(String(64), nullable=False)
    window_start = Column(DateTime(timezone=True), nullable=False)
    window_end = Column(DateTime(timezone=True), nullable=False, index=True)
    sample_count = Column(Integer, default=60)
    mean_speed_kmh = Column(Float, nullable=False)
    max_longitudinal_accel = Column(Float, nullable=False)
    min_longitudinal_accel = Column(Float, nullable=False)
    peak_lateral_accel = Column(Float, nullable=False)
    peak_longitudinal_jerk = Column(Float, nullable=False)
    brake_active_ratio = Column(Float, default=0.0)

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
