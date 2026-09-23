"""
FastAPI Routes for Ingesting Raw Vehicle Telemetry (from IOT-05 / AI-01).
"""

from typing import Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.contracts.telemetry_schema import (
    ManeuverType,
    RawTelemetryPacket,
    ClassifiedManeuverEvent,
)
from src.contracts.digital_twin_schema import DigitalTwinStateVector
from src.data.window_slicer import SlidingWindowSlicer
from src.models.bilstm_classifier import BiLSTMSequenceClassifier
from src.scoring.scoring_engine import BehaviourScoringEngine
from src.db.database import get_db

router = APIRouter(prefix="/api/v1/telemetry", tags=["Telemetry Ingestion"])

# In-memory session trackers (per trip_id)
_slicers: Dict[str, SlidingWindowSlicer] = {}
_scoring_engines: Dict[str, BehaviourScoringEngine] = {}
_classifier = BiLSTMSequenceClassifier()


def get_trip_slicer(trip_id: str) -> SlidingWindowSlicer:
    """Get or create sliding window slicer for a specific trip session."""
    if trip_id not in _slicers:
        _slicers[trip_id] = SlidingWindowSlicer()
    return _slicers[trip_id]


def get_trip_scoring_engine(trip_id: str, vehicle_id: str) -> BehaviourScoringEngine:
    """Get or create scoring engine for a specific trip session."""
    if trip_id not in _scoring_engines:
        _scoring_engines[trip_id] = BehaviourScoringEngine(trip_id=trip_id, vehicle_id=vehicle_id)
    return _scoring_engines[trip_id]


@router.post("/packet", response_model=Dict[str, object], status_code=status.HTTP_200_OK)
async def ingest_telemetry_packet(
    packet: RawTelemetryPacket,
    db: AsyncSession = Depends(get_db),
):
    """
    Ingest a single telemetry packet from IOT-05 / AI-01.
    If a sliding window boundary is completed, executes classification and updates score.
    """
    slicer = get_trip_slicer(packet.trip_id)
    scoring_engine = get_trip_scoring_engine(packet.trip_id, packet.vehicle_id)

    # Add packet to sliding buffer
    window_result = slicer.add_packet(packet)

    if window_result is not None:
        conditioned_tensor, window_features = window_result

        # Run Bi-LSTM maneuver classification
        maneuver, confidence, probs = _classifier.predict(conditioned_tensor)

        # Update dynamic risk score
        score_update = scoring_engine.update(
            maneuver_type=maneuver,
            confidence=confidence,
            window_features=window_features,
        )

        state_vector = DigitalTwinStateVector(
            vehicle_id=packet.vehicle_id,
            trip_id=packet.trip_id,
            timestamp=window_features.window_end,
            current_safety_score=score_update["current_score"],
            risk_level=scoring_engine.get_risk_level(),
            classified_maneuver=maneuver,
            maneuver_confidence=confidence,
            peak_longitudinal_jerk=window_features.peak_longitudinal_jerk,
            speed_kmh=packet.speed_kmh,
            penalty_deduction=score_update["delta_penalty"],
        )

        return {
            "status": "WINDOW_EVALUATED",
            "state_vector": state_vector.model_dump(),
        }

    return {"status": "BUFFERED", "trip_id": packet.trip_id}


@router.post("/batch", response_model=Dict[str, object], status_code=status.HTTP_200_OK)
async def ingest_telemetry_batch(
    packets: List[RawTelemetryPacket],
    db: AsyncSession = Depends(get_db),
):
    """Ingest a batch of telemetry packets."""
    evaluated_windows = 0
    for p in packets:
        res = await ingest_telemetry_packet(p, db)
        if res.get("status") == "WINDOW_EVALUATED":
            evaluated_windows += 1

    return {
        "status": "BATCH_PROCESSED",
        "total_packets": len(packets),
        "windows_evaluated": evaluated_windows,
    }
