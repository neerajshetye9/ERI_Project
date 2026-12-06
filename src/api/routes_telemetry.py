"""
FastAPI Routes for Ingesting Elespa ERI v2 2-Wheeler Telemetry & Legacy Packets.
Runs trained PyTorch Bi-LSTM inference, persists to SQLAlchemy DB, emits user
safety notifications, and broadcasts live updates over WebSockets.
"""

import json
import os
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.routes_auth import decode_access_token
from src.api.websocket_stream import manager
from src.config import settings
from src.contracts.digital_twin_schema import DigitalTwinStateVector
from src.contracts.elespa_codec import decode_cobs_frame, decode_usb_hex
from src.contracts.elespa_schema import FusedElespaFrame, HeaderFlags
from src.contracts.telemetry_schema import ManeuverType, RawTelemetryPacket, WindowFeatures
from src.data.window_slicer import ElespaSequenceSlicer, SlidingWindowSlicer
from src.db.database import get_db
from src.db.models import (
    ManeuverEventModel,
    NotificationModel,
    SafetyScoreHistoryModel,
    TelemetryWindowModel,
    TripModel,
)
from src.models.bilstm_classifier import BiLSTMSequenceClassifier
from src.scoring.scoring_engine import BehaviourScoringEngine

router = APIRouter(prefix="/api/v1", tags=["Telemetry Ingestion"])

# In-memory session trackers (per trip_id)
_elespa_slicers: Dict[str, ElespaSequenceSlicer] = {}
_legacy_slicers: Dict[str, SlidingWindowSlicer] = {}
_scoring_engines: Dict[str, BehaviourScoringEngine] = {}
_latest_eval_cache: Dict[str, Dict[str, Any]] = {}
_trip_user_map: Dict[str, str] = {}
_last_alert_window: Dict[str, Dict[str, int]] = {}
_classifier = BiLSTMSequenceClassifier()


def reload_classifier() -> None:
    """Reload trained PyTorch Bi-LSTM weights from disk after training."""
    global _classifier
    _classifier = BiLSTMSequenceClassifier()


def get_elespa_slicer(trip_id: str) -> ElespaSequenceSlicer:
    if trip_id not in _elespa_slicers:
        _elespa_slicers[trip_id] = ElespaSequenceSlicer()
    return _elespa_slicers[trip_id]


def get_legacy_slicer(trip_id: str) -> SlidingWindowSlicer:
    if trip_id not in _legacy_slicers:
        _legacy_slicers[trip_id] = SlidingWindowSlicer()
    return _legacy_slicers[trip_id]


def get_trip_scoring_engine(trip_id: str, vehicle_id: str) -> BehaviourScoringEngine:
    if trip_id not in _scoring_engines:
        _scoring_engines[trip_id] = BehaviourScoringEngine(trip_id=trip_id, vehicle_id=vehicle_id)
    return _scoring_engines[trip_id]


def _build_alerts_for_window(
    trip_id: str,
    wf: WindowFeatures,
    maneuver: ManeuverType,
    confidence: float,
    score_update: Dict[str, Any],
    engine: BehaviourScoringEngine,
) -> List[Dict[str, str]]:
    """Build deduplicated user-facing alerts for significant riding events."""
    alerts: List[Dict[str, str]] = []
    cooldowns = _last_alert_window.setdefault(trip_id, {})
    eval_idx = engine.total_evaluations

    def _can_emit(key: str, gap: int = 3) -> bool:
        prev = cooldowns.get(key, -99)
        if eval_idx - prev >= gap:
            cooldowns[key] = eval_idx
            return True
        return False

    if maneuver == ManeuverType.HARSH_BRAKE and _can_emit("HARSH_BRAKE", 2):
        alerts.append({
            "severity": "DANGER",
            "category": "MANEUVER",
            "title": "Harsh Braking Detected",
            "message": f"Decelerated at {wf.min_longitudinal_accel:.1f} m/s^2 ({confidence*100:.0f}% conf). -{score_update['delta_penalty']:.1f} pts.",
        })
    elif maneuver == ManeuverType.AGGRESSIVE_ACCEL and _can_emit("AGGRESSIVE_ACCEL", 2):
        alerts.append({
            "severity": "WARNING",
            "category": "MANEUVER",
            "title": "Aggressive Throttle Launch",
            "message": f"Rapid acceleration ({wf.max_longitudinal_accel:.1f} m/s^2) stresses battery & motor. -{score_update['delta_penalty']:.1f} pts.",
        })
    elif maneuver == ManeuverType.SHARP_TURN and _can_emit("SHARP_TURN", 2):
        alerts.append({
            "severity": "WARNING",
            "category": "MANEUVER",
            "title": f"Sharp Scooter Lean ({wf.peak_roll_deg:.1f} deg)",
            "message": f"High corner lean angle at {wf.mean_speed_kmh:.0f} km/h. -{score_update['delta_penalty']:.1f} pts.",
        })
    elif maneuver == ManeuverType.OVERSPEED and _can_emit("OVERSPEED", 4):
        alerts.append({
            "severity": "WARNING",
            "category": "SPEED",
            "title": f"Overspeeding ({wf.mean_speed_kmh:.0f} km/h)",
            "message": f"Exceeded {settings.OVERSPEED_SPEED_KMH_THRESHOLD:.0f} km/h urban scooter threshold. -{score_update['delta_penalty']:.1f} pts.",
        })

    if wf.roll_risk_triggered and _can_emit("ROLL_RISK", 2):
        alerts.append({
            "severity": "DANGER",
            "category": "STABILITY",
            "title": f"Roll Risk Threshold Exceeded ({wf.peak_roll_deg:.1f} deg)",
            "message": "Excessive lean angle risks center-stand scrape or low-side slip.",
        })

    if wf.min_proximity_mm < settings.PROXIMITY_WARNING_MM and wf.mean_speed_kmh > 25.0 and _can_emit("PROX", 3):
        alerts.append({
            "severity": "WARNING",
            "category": "PROXIMITY",
            "title": f"VL53L0X Proximity Alert ({wf.min_proximity_mm} mm)",
            "message": "Obstacle detected inside safe following distance at cruising speed.",
        })

    if wf.is_pothole_shock and maneuver == ManeuverType.NORMAL and _can_emit("POTHOLE", 2):
        alerts.append({
            "severity": "INFO",
            "category": "FILTER",
            "title": "Road Pothole Shock Isolated",
            "message": "Vertical IMU shock filtered cleanly — no false safety score penalty applied.",
        })

    return alerts


async def _persist_window_result(
    db: AsyncSession,
    trip_id: str,
    vehicle_id: str,
    wf: WindowFeatures,
    maneuver: ManeuverType,
    confidence: float,
    score_update: Dict[str, Any],
    engine: BehaviourScoringEngine,
    user_id: Optional[str] = None,
    alerts: Optional[List[Dict[str, str]]] = None,
) -> None:
    """Persist trip, window features, maneuver events, safety score history, and notifications."""
    try:
        res = await db.execute(select(TripModel).where(TripModel.trip_id == trip_id))
        trip = res.scalar_one_or_none()
        if trip is None:
            trip = TripModel(
                trip_id=trip_id,
                user_id=user_id,
                vehicle_id=vehicle_id,
                start_time=wf.window_start,
                status="ACTIVE",
                initial_score=settings.INITIAL_SAFETY_SCORE,
            )
            db.add(trip)
        elif user_id and trip.user_id is None:
            trip.user_id = user_id

        owner_uid = trip.user_id or user_id
        trip.end_time = wf.window_end
        trip.total_distance_km = float(round(engine.total_distance_km, 4))
        trip.duration_seconds = float(round(engine.total_duration_sec, 2))
        trip.final_score = float(round(engine.current_score, 2))
        trip.safety_grade = engine.get_safety_grade()
        trip.powertrain_stress_index = engine.compute_powertrain_stress_index()
        trip.roll_risk_events = engine.roll_risk_events
        trip.proximity_warnings = engine.proximity_warnings
        trip.pothole_shocks_rejected = engine.pothole_shocks_rejected
        trip.max_lean_angle_deg = float(round(engine.max_lean_angle_deg, 1))

        db.add(
            TelemetryWindowModel(
                trip_id=trip_id,
                vehicle_id=vehicle_id,
                window_start=wf.window_start,
                window_end=wf.window_end,
                sample_count=wf.sample_count,
                mean_speed_kmh=wf.mean_speed_kmh,
                max_longitudinal_accel=wf.max_longitudinal_accel,
                min_longitudinal_accel=wf.min_longitudinal_accel,
                peak_lateral_accel=wf.peak_lateral_accel,
                peak_longitudinal_jerk=wf.peak_longitudinal_jerk,
                brake_active_ratio=wf.brake_active_ratio,
                peak_roll_deg=wf.peak_roll_deg,
                peak_pitch_deg=wf.peak_pitch_deg,
                min_proximity_mm=wf.min_proximity_mm,
            )
        )

        if maneuver != ManeuverType.NORMAL or wf.roll_risk_triggered:
            db.add(
                ManeuverEventModel(
                    trip_id=trip_id,
                    vehicle_id=vehicle_id,
                    timestamp=wf.window_end,
                    maneuver_type=maneuver.value,
                    confidence=confidence,
                    severity_index=min(10.0, 1.0 + score_update["delta_penalty"]),
                    speed_at_event_kmh=wf.mean_speed_kmh,
                    peak_accel=max(abs(wf.max_longitudinal_accel), abs(wf.min_longitudinal_accel)),
                    peak_jerk=wf.peak_longitudinal_jerk,
                    penalty_points=score_update["delta_penalty"],
                )
            )

        db.add(
            SafetyScoreHistoryModel(
                trip_id=trip_id,
                vehicle_id=vehicle_id,
                timestamp=wf.window_end,
                current_score=score_update["current_score"],
                delta_penalty=score_update["delta_penalty"],
                delta_recovery=score_update["delta_recovery"],
                risk_level=score_update["risk_level"],
            )
        )

        if owner_uid and alerts:
            for al in alerts:
                db.add(
                    NotificationModel(
                        user_id=owner_uid,
                        trip_id=trip_id,
                        severity=al["severity"],
                        category=al["category"],
                        title=al["title"],
                        message=al["message"],
                    )
                )

        await db.flush()
    except Exception:
        pass


def _build_live_frame_snapshot(frame: FusedElespaFrame) -> Dict[str, Any]:
    d = frame.dynamics
    return {
        "timestamp": frame.timestamp.isoformat(),
        "uptime_ms": frame.uptime_ms,
        "flags": frame.flags,
        "is_simulated": bool(frame.flags & int(HeaderFlags.kFlagSimulated)),
        "speed_kmh": round(float(d.wheelSpeedKph.last if d.wheelSpeedKph.samples > 0 else 0.0), 2),
        "gps_speed_kmh": round(
            float(frame.navigation.gpsSpeedKph.last if frame.navigation and frame.navigation.gpsSpeedKph.samples > 0 else 0.0),
            2,
        ),
        "ecu_speed_kmh": round(
            float(frame.navigation.ecuSpeedKph.last if frame.navigation and frame.navigation.ecuSpeedKph.samples > 0 else 0.0),
            2,
        ),
        "accel_x_g": round(float(d.accelX.last if d.accelX.samples > 0 else 0.0), 3),
        "accel_y_g": round(float(d.accelY.last if d.accelY.samples > 0 else 0.0), 3),
        "accel_z_g": round(float(d.accelZ.last if d.accelZ.samples > 0 else 1.0), 3),
        "pitch_deg": round(float(d.pitchDeg.last if d.pitchDeg.samples > 0 else 0.0), 2),
        "roll_deg": round(float(d.rollDeg.last if d.rollDeg.samples > 0 else 0.0), 2),
        "tilt_deg": round(float(d.tiltDeg.last if d.tiltDeg.samples > 0 else 0.0), 2),
        "roll_risk": bool(d.rollRisk),
        "long_accel_mss": round(float(d.longAccelMss.last if d.longAccelMss.samples > 0 else 0.0), 2),
        "jerk_msss": round(float(d.jerkMsss.last if d.jerkMsss.samples > 0 else 0.0), 2),
        "odometer_m": round(float(d.odometerM), 1),
        "throttle_pct": round(
            float(frame.engine.throttlePercent.last if frame.engine and frame.engine.throttlePercent.samples > 0 else 10.2),
            1,
        ),
        "engine_rpm": round(float(frame.engine.rpm.last if frame.engine and frame.engine.rpm.samples > 0 else 1500.0), 0),
        "motor_amps": round(
            float(frame.motor.currentAmps.last if frame.motor and frame.motor.currentAmps.samples > 0 else 0.0),
            1,
        ),
        "motor_state": int(frame.motor.state) if frame.motor else 0,
        "battery_soc": int(frame.battery.socPercent) if frame.battery else 85,
        "battery_volts": round(float(frame.battery.packVolts) if frame.battery else 53.4, 2),
        "battery_spread_mv": int(frame.battery.cellSpreadMv) if frame.battery else 15,
        "incline_pct": round(float(frame.navigation.verticalInclinePct) if frame.navigation else 0.0, 2),
        "heading_deg": round(float(frame.navigation.headingDeg) if frame.navigation else 0.0, 1),
        "proximity_mm": int(frame.status_event.proximityMm) if frame.status_event else 2000,
        "presence_detected": bool(frame.status_event.presenceDetected) if frame.status_event else False,
    }


@router.post("/elespa/frame", response_model=Dict[str, Any], status_code=status.HTTP_200_OK)
async def ingest_elespa_frame(
    frame: FusedElespaFrame,
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Ingest one synchronized Elespa ERI v2 2-wheeler telemetry frame."""
    user_id = _trip_user_map.get(frame.trip_id)
    if user_id is None and authorization and authorization.startswith("Bearer "):
        tok_payload = decode_access_token(authorization.split(" ", 1)[1].strip())
        if tok_payload and "uid" in tok_payload:
            user_id = tok_payload["uid"]
            _trip_user_map[frame.trip_id] = user_id

    slicer = get_elespa_slicer(frame.trip_id)
    scoring_engine = get_trip_scoring_engine(frame.trip_id, frame.vehicle_id)

    window_result = slicer.add_frame(frame)
    frame_snap = _build_live_frame_snapshot(frame)
    eval_payload: Optional[Dict[str, Any]] = _latest_eval_cache.get(frame.trip_id)
    alerts: List[Dict[str, str]] = []

    if window_result is not None:
        seq_tensor, wf = window_result
        maneuver, confidence, probs = _classifier.predict(seq_tensor)
        score_update = scoring_engine.update(
            maneuver_type=maneuver,
            confidence=confidence,
            window_features=wf,
        )
        alerts = _build_alerts_for_window(frame.trip_id, wf, maneuver, confidence, score_update, scoring_engine)

        await _persist_window_result(
            db,
            frame.trip_id,
            frame.vehicle_id,
            wf,
            maneuver,
            confidence,
            score_update,
            scoring_engine,
            user_id=user_id,
            alerts=alerts,
        )

        state_vector = DigitalTwinStateVector(
            vehicle_id=frame.vehicle_id,
            trip_id=frame.trip_id,
            timestamp=wf.window_end,
            current_safety_score=score_update["current_score"],
            risk_level=scoring_engine.get_risk_level(),
            classified_maneuver=maneuver,
            maneuver_confidence=confidence,
            peak_longitudinal_jerk=wf.peak_longitudinal_jerk,
            speed_kmh=frame_snap["speed_kmh"],
            penalty_deduction=score_update["delta_penalty"],
            roll_deg=frame_snap["roll_deg"],
            pitch_deg=frame_snap["pitch_deg"],
            tilt_deg=frame_snap["tilt_deg"],
            roll_risk=wf.roll_risk_triggered,
            proximity_mm=wf.min_proximity_mm,
            presence_detected=frame_snap["presence_detected"],
            pothole_rejected=wf.is_pothole_shock,
            battery_soc_pct=wf.battery_soc_pct,
            motor_state=frame_snap["motor_state"],
            vertical_incline_pct=wf.vertical_incline_pct,
        )

        eval_payload = {
            "state_vector": state_vector.model_dump(mode="json"),
            "safety_grade": scoring_engine.get_safety_grade(),
            "powertrain_stress_index": scoring_engine.compute_powertrain_stress_index(),
            "total_penalties": round(scoring_engine.total_penalties_incurred, 2),
            "total_distance_km": round(scoring_engine.total_distance_km, 3),
            "duration_minutes": round(scoring_engine.total_duration_sec / 60.0, 2),
            "maneuver_counts": scoring_engine.maneuver_counts,
            "roll_risk_events": scoring_engine.roll_risk_events,
            "proximity_warnings": scoring_engine.proximity_warnings,
            "pothole_shocks_rejected": scoring_engine.pothole_shocks_rejected,
            "max_lean_angle_deg": round(scoring_engine.max_lean_angle_deg, 1),
            "probabilities": {
                cls: round(float(probs[i]), 4)
                for i, cls in enumerate(settings.MANEUVER_CLASSES)
            },
            "alerts": alerts,
            "model_type": "PyTorch Conv1D-BiLSTM-Attention" if _classifier.is_trained else "Heuristic Fallback",
        }
        _latest_eval_cache[frame.trip_id] = eval_payload

    await manager.broadcast_trip(
        frame.trip_id,
        {
            "type": "TELEMETRY_UPDATE",
            "trip_id": frame.trip_id,
            "vehicle_id": frame.vehicle_id,
            "frame": frame_snap,
            "evaluation": eval_payload,
            "alerts": alerts,
            "window_evaluated": window_result is not None,
        },
    )

    if window_result is not None and eval_payload is not None:
        return {"status": "WINDOW_EVALUATED", **eval_payload}
    return {"status": "BUFFERED", "trip_id": frame.trip_id, "frame": frame_snap}


@router.post("/elespa/batch", response_model=Dict[str, Any], status_code=status.HTTP_200_OK)
async def ingest_elespa_batch(
    frames: List[FusedElespaFrame],
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Ingest a batch of Elespa ERI v2 2-wheeler telemetry frames."""
    evaluated = 0
    for fr in frames:
        res = await ingest_elespa_frame(fr, authorization=authorization, db=db)
        if res.get("status") == "WINDOW_EVALUATED":
            evaluated += 1
    return {
        "status": "BATCH_PROCESSED",
        "total_frames": len(frames),
        "windows_evaluated": evaluated,
    }


class EncodedFrameRequest(BaseModel):
    wire_format: str = "usb_hex"
    data: str


@router.post("/elespa/decode-wire", response_model=Dict[str, Any], status_code=status.HTTP_200_OK)
async def decode_elespa_wire_frame(req: EncodedFrameRequest):
    """Decode and CRC-verify an Elespa v2 binary COBS or USB-HEX frame."""
    try:
        if req.wire_format == "usb_hex":
            hdr, payload = decode_usb_hex(req.data)
        elif req.wire_format == "cobs_hex":
            hdr, payload = decode_cobs_frame(bytes.fromhex(req.data.strip()))
        else:
            raise ValueError("wire_format must be 'usb_hex' or 'cobs_hex'")
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {
        "header": hdr.model_dump(mode="json"),
        "payload": payload.model_dump(mode="json"),
    }


@router.get("/elespa/model-info", response_model=Dict[str, Any], status_code=status.HTTP_200_OK)
async def get_model_info():
    """Return active AI model status and evaluation metrics."""
    eval_path = "./reports/model_evaluation.json"
    metrics = None
    if os.path.exists(eval_path):
        with open(eval_path, "r", encoding="utf-8") as f:
            metrics = json.load(f)
    return {
        "bilstm_loaded": _classifier.is_trained,
        "input_dim": _classifier.input_dim,
        "classes": _classifier.classes,
        "evaluation_metrics": metrics,
    }


@router.post("/telemetry/packet", response_model=Dict[str, object], status_code=status.HTTP_200_OK)
async def ingest_telemetry_packet(
    packet: RawTelemetryPacket,
    db: AsyncSession = Depends(get_db),
):
    """Ingest a legacy 20 Hz raw telemetry packet."""
    slicer = get_legacy_slicer(packet.trip_id)
    scoring_engine = get_trip_scoring_engine(packet.trip_id, packet.vehicle_id)
    window_result = slicer.add_packet(packet)

    if window_result is not None:
        conditioned_tensor, window_features = window_result
        maneuver, confidence, probs = _classifier.predict(conditioned_tensor)
        score_update = scoring_engine.update(
            maneuver_type=maneuver,
            confidence=confidence,
            window_features=window_features,
        )
        await _persist_window_result(
            db, packet.trip_id, packet.vehicle_id, window_features, maneuver, confidence, score_update, scoring_engine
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
        return {"status": "WINDOW_EVALUATED", "state_vector": state_vector.model_dump()}

    return {"status": "BUFFERED", "trip_id": packet.trip_id}


@router.post("/telemetry/batch", response_model=Dict[str, object], status_code=status.HTTP_200_OK)
async def ingest_telemetry_batch(
    packets: List[RawTelemetryPacket],
    db: AsyncSession = Depends(get_db),
):
    """Ingest a batch of legacy telemetry packets."""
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
