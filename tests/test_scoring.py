"""Unit tests for the behavioural scoring engine and PDF report generation."""

import os
from datetime import datetime, timezone
import pytest

from src.contracts.telemetry_schema import ManeuverType, RiskLevel, WindowFeatures
from src.contracts.digital_twin_schema import TripSummaryPayload
from src.scoring.scoring_engine import BehaviourScoringEngine
from src.reporting.pdf_generator import TripSafetyPDFReportGenerator


def test_scoring_initialization_and_penalty():
    """Verify score begins at 100.0 and decays on harsh maneuver."""
    engine = BehaviourScoringEngine(trip_id="TRIP-TEST", vehicle_id="HEV-01")
    assert engine.current_score == 100.0

    features = WindowFeatures(
        trip_id="TRIP-TEST",
        vehicle_id="HEV-01",
        window_start=datetime.now(timezone.utc),
        window_end=datetime.now(timezone.utc),
        sample_count=60,
        mean_speed_kmh=50.0,
        max_longitudinal_accel=0.0,
        min_longitudinal_accel=-5.2,
        peak_lateral_accel=0.2,
        peak_longitudinal_jerk=6.0,
        peak_lateral_jerk=0.0,
        brake_active_ratio=1.0,
        mean_throttle_pct=0.0,
    )

    update = engine.update(
        maneuver_type=ManeuverType.HARSH_BRAKE,
        confidence=0.95,
        window_features=features,
    )

    assert update["current_score"] < 100.0
    assert update["delta_penalty"] > 0.0
    assert engine.maneuver_counts["HARSH_BRAKE"] == 1


def test_scoring_calm_recovery():
    """Verify steady normal cruising gradually recovers score."""
    engine = BehaviourScoringEngine(trip_id="TRIP-TEST", vehicle_id="HEV-01", initial_score=80.0)
    features = WindowFeatures(
        trip_id="TRIP-TEST",
        vehicle_id="HEV-01",
        window_start=datetime.now(timezone.utc),
        window_end=datetime.now(timezone.utc),
        sample_count=60,
        mean_speed_kmh=35.0,
        max_longitudinal_accel=0.2,
        min_longitudinal_accel=-0.2,
        peak_lateral_accel=0.1,
        peak_longitudinal_jerk=0.5,
        peak_lateral_jerk=0.0,
        brake_active_ratio=0.0,
        mean_throttle_pct=25.0,
    )

    update = engine.update(
        maneuver_type=ManeuverType.NORMAL,
        confidence=0.98,
        window_features=features,
    )

    assert update["current_score"] >= 80.0
    assert update["delta_recovery"] > 0.0


def test_pdf_report_generation(tmp_path):
    """Verify PDF report compiles successfully to a non-empty document."""
    generator = TripSafetyPDFReportGenerator(output_dir=str(tmp_path))
    summary = TripSummaryPayload(
        vehicle_id="HEV-TEST-01",
        trip_id="TRIP-PDF-001",
        trip_start_time=datetime.now(timezone.utc),
        trip_end_time=datetime.now(timezone.utc),
        total_distance_km=15.4,
        duration_minutes=25.0,
        final_safety_score=88.5,
        safety_grade="B+",
        total_maneuvers={"NORMAL": 45, "HARSH_BRAKE": 2, "AGGRESSIVE_ACCEL": 1},
        powertrain_stress_index=2.4,
        coaching_advisories=["Anticipate braking zones earlier."],
    )

    pdf_path = generator.generate_report(summary)
    assert os.path.exists(pdf_path)
    assert os.path.getsize(pdf_path) > 1000  # Non-trivial PDF size
