"""Unit tests for Pydantic data contracts."""

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from src.contracts.telemetry_schema import (
    ManeuverType,
    RawTelemetryPacket,
    ClassifiedManeuverEvent,
)
from src.contracts.digital_twin_schema import DigitalTwinStateVector, RiskLevel


def test_raw_telemetry_valid():
    """Verify valid raw telemetry packet instantiates correctly."""
    packet = RawTelemetryPacket(
        timestamp=datetime.now(timezone.utc),
        vehicle_id="HEV-TEST-001",
        trip_id="TRIP-TEST-123",
        accel_x=1.2,
        accel_y=-0.4,
        accel_z=9.81,
        gyro_x=0.01,
        gyro_y=-0.02,
        gyro_z=0.03,
        speed_kmh=45.0,
        brake_active=False,
        throttle_pct=30.0,
    )
    assert packet.vehicle_id == "HEV-TEST-001"
    assert packet.speed_kmh == 45.0


def test_raw_telemetry_out_of_bounds_accel():
    """Verify extreme unrealistic acceleration triggers validation error."""
    with pytest.raises(ValidationError):
        RawTelemetryPacket(
            timestamp=datetime.now(timezone.utc),
            vehicle_id="HEV-TEST-001",
            trip_id="TRIP-TEST-123",
            accel_x=999.0,  # Physically impossible vehicle acceleration
            accel_y=0.0,
            accel_z=9.81,
            speed_kmh=50.0,
        )


def test_digital_twin_state_vector():
    """Verify Digital Twin egress state vector conforms to schema."""
    vector = DigitalTwinStateVector(
        vehicle_id="HEV-TEST-001",
        trip_id="TRIP-TEST-123",
        timestamp=datetime.now(timezone.utc),
        current_safety_score=92.5,
        risk_level=RiskLevel.CALM,
        classified_maneuver=ManeuverType.NORMAL,
        maneuver_confidence=0.98,
        peak_longitudinal_jerk=1.2,
        speed_kmh=42.0,
        penalty_deduction=0.0,
    )
    assert vector.current_safety_score == 92.5
    assert vector.risk_level == RiskLevel.CALM
