"""Unit tests for the kinematic telemetry simulation engine."""

import pytest
import numpy as np
from src.contracts.telemetry_schema import ManeuverType
from src.simulation.generator import KinematicTelemetrySimulator


def test_simulation_step_normal():
    """Verify single step of normal driving produces physically sound values."""
    sim = KinematicTelemetrySimulator(random_seed=42)
    packet = sim.step(target_maneuver=ManeuverType.NORMAL)

    assert packet.speed_kmh >= 0.0
    assert abs(packet.accel_z - 9.81) < 2.0
    assert packet.brake_active is False


def test_simulation_step_harsh_braking():
    """Verify harsh braking step produces negative acceleration and active brake."""
    sim = KinematicTelemetrySimulator(random_seed=42)
    # Step through harsh braking
    packet = sim.step(target_maneuver=ManeuverType.HARSH_BRAKE)

    assert packet.brake_active is True
    assert packet.accel_x < -2.5  # Significant negative deceleration


def test_simulation_step_pothole():
    """Verify pothole shock produces high vertical acceleration with normal longitudinal dynamics."""
    sim = KinematicTelemetrySimulator(random_seed=42)
    packet = sim.step(target_maneuver=ManeuverType.NORMAL, inject_pothole=True)

    # Significant vertical shock
    assert abs(packet.accel_z - 9.81) > 5.0


def test_simulation_generate_trip():
    """Verify complete trip generation yields expected DataFrame structure."""
    sim = KinematicTelemetrySimulator(random_seed=42, sampling_rate_hz=20)
    df = sim.generate_trip(duration_seconds=10.0)

    assert len(df) == 200  # 10s * 20Hz
    assert "accel_x" in df.columns
    assert "speed_kmh" in df.columns
    assert "ground_truth_label" in df.columns
