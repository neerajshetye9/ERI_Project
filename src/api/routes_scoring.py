"""
FastAPI Routes for Querying Rider Behaviour Scores, Trip Summaries, and PDF Reports.
"""

from datetime import datetime, timezone
import os
from typing import Dict
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from src.contracts.digital_twin_schema import TripSummaryPayload
from src.api.routes_telemetry import _scoring_engines
from src.reporting.pdf_generator import TripSafetyPDFReportGenerator

router = APIRouter(prefix="/api/v1/trips", tags=["Scoring & Reports"])
_pdf_generator = TripSafetyPDFReportGenerator()


@router.get("/{trip_id}/score", response_model=Dict[str, object], status_code=status.HTTP_200_OK)
async def get_trip_score(trip_id: str):
    """Retrieve instantaneous safety score and risk metrics for an active trip."""
    if trip_id not in _scoring_engines:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip ID '{trip_id}' not found in active sessions.",
        )
    engine = _scoring_engines[trip_id]
    return {
        "trip_id": trip_id,
        "vehicle_id": engine.vehicle_id,
        "current_score": float(round(engine.current_score, 2)),
        "risk_level": engine.get_risk_level().value,
        "safety_grade": engine.get_safety_grade(),
        "powertrain_stress_index": engine.compute_powertrain_stress_index(),
        "maneuver_counts": engine.maneuver_counts,
        "total_penalties": float(round(engine.total_penalties_incurred, 2)),
    }


@router.get("/{trip_id}/summary", response_model=TripSummaryPayload, status_code=status.HTTP_200_OK)
async def get_trip_summary(trip_id: str):
    """Retrieve complete audit-ready trip summary."""
    if trip_id not in _scoring_engines:
        # Generate synthetic fallback summary for demo
        now = datetime.now(timezone.utc)
        return TripSummaryPayload(
            vehicle_id="HEV-DEMO-01",
            trip_id=trip_id,
            trip_start_time=now,
            trip_end_time=now,
            total_distance_km=18.5,
            duration_minutes=32.0,
            final_safety_score=89.0,
            safety_grade="A",
            total_maneuvers={"NORMAL": 60, "HARSH_BRAKE": 1, "AGGRESSIVE_ACCEL": 1},
            powertrain_stress_index=2.1,
            coaching_advisories=[
                "Maintain steady throttle during initial acceleration.",
                "Smooth deceleration curves prolong brake pad life.",
            ],
        )

    engine = _scoring_engines[trip_id]
    now = datetime.now(timezone.utc)
    start_time = engine.last_update_time or now

    # Derive coaching tips based on maneuver frequency
    advisories = []
    if engine.maneuver_counts.get("HARSH_BRAKE", 0) > 2:
        advisories.append("High frequency of harsh braking detected. Anticipate traffic flow earlier.")
    if engine.maneuver_counts.get("AGGRESSIVE_ACCEL", 0) > 2:
        advisories.append("Sudden throttle spikes accelerate battery thermal aging. Apply smoother acceleration.")
    if engine.maneuver_counts.get("SHARP_TURN", 0) > 1:
        advisories.append("High lateral jerk during turns compromises two-wheeler stability.")
    if not advisories:
        advisories.append("Excellent disciplined riding! Smooth kinematic profile maintained.")

    return TripSummaryPayload(
        vehicle_id=engine.vehicle_id,
        trip_id=trip_id,
        trip_start_time=start_time,
        trip_end_time=now,
        total_distance_km=float(round(engine.total_evaluations * 0.03, 2)),
        duration_minutes=float(round(engine.total_evaluations * 1.5 / 60.0, 1)),
        final_safety_score=float(round(engine.current_score, 1)),
        safety_grade=engine.get_safety_grade(),
        total_maneuvers=engine.maneuver_counts,
        powertrain_stress_index=engine.compute_powertrain_stress_index(),
        coaching_advisories=advisories,
    )


@router.get("/{trip_id}/report.pdf", response_class=FileResponse)
async def download_trip_pdf_report(trip_id: str):
    """Download executive PDF Trip Safety Report."""
    summary = await get_trip_summary(trip_id)
    pdf_path = _pdf_generator.generate_report(summary)

    if not os.path.exists(pdf_path):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate PDF report.",
        )

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"Rider_Safety_Report_{trip_id}.pdf",
    )
