"""
Rider Trips, Deep Analytics, Manual Ride Session Control, and Notifications Routes.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.routes_auth import get_current_user
from src.api.routes_scoring import get_trip_summary
from src.api.routes_telemetry import (
    _elespa_slicers,
    _scoring_engines,
    _trip_user_map,
    get_elespa_slicer,
    get_trip_scoring_engine,
)
from src.db.database import get_db
from src.db.models import (
    ManeuverEventModel,
    NotificationModel,
    SafetyScoreHistoryModel,
    TelemetryWindowModel,
    TripModel,
    UserModel,
)

router = APIRouter(prefix="/api/v1", tags=["Rides, Analytics & Notifications"])


@router.post("/rides/start", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def start_manual_ride(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create and bind a new manual 2-wheeler riding trip to the authenticated user."""
    now = datetime.now(timezone.utc)
    trip_id = f"RIDE-{now.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"

    _trip_user_map[trip_id] = user.user_id
    get_elespa_slicer(trip_id)
    get_trip_scoring_engine(trip_id, user.vehicle_id)

    trip = TripModel(
        trip_id=trip_id,
        user_id=user.user_id,
        vehicle_id=user.vehicle_id,
        start_time=now,
        status="ACTIVE",
        initial_score=100.0,
        final_score=100.0,
        safety_grade="A+",
    )
    db.add(trip)
    db.add(
        NotificationModel(
            user_id=user.user_id,
            trip_id=trip_id,
            severity="INFO",
            category="RIDE",
            title="Ride Session Started",
            message=f"Manual ride {trip_id} started on {user.vehicle_id}. Ride using W / A / S / D / P keys.",
        )
    )
    await db.commit()

    return {
        "trip_id": trip_id,
        "vehicle_id": user.vehicle_id,
        "start_time": now.isoformat(),
        "status": "ACTIVE",
    }


@router.post("/rides/{trip_id}/end", response_model=Dict[str, Any])
async def end_manual_ride(
    trip_id: str,
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Finalize a ride session, persist final metrics, and emit a summary notification."""
    res = await db.execute(select(TripModel).where(TripModel.trip_id == trip_id))
    trip = res.scalar_one_or_none()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    if trip.user_id and trip.user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your trip.")

    summary = await get_trip_summary(trip_id, db=db)

    trip.status = "COMPLETED"
    trip.end_time = datetime.now(timezone.utc)
    trip.final_score = summary.final_safety_score
    trip.safety_grade = summary.safety_grade
    trip.total_distance_km = summary.total_distance_km
    trip.duration_seconds = summary.duration_minutes * 60.0
    trip.powertrain_stress_index = summary.powertrain_stress_index
    trip.roll_risk_events = summary.roll_risk_events
    trip.proximity_warnings = summary.proximity_warnings
    trip.pothole_shocks_rejected = summary.pothole_shocks_rejected
    trip.max_lean_angle_deg = summary.max_lean_angle_deg
    db.add(trip)

    sev = "SUCCESS" if summary.final_safety_score >= 85 else ("WARNING" if summary.final_safety_score >= 70 else "DANGER")
    db.add(
        NotificationModel(
            user_id=user.user_id,
            trip_id=trip_id,
            severity=sev,
            category="REPORT",
            title=f"Ride Completed — Grade {summary.safety_grade} ({summary.final_safety_score:.1f}/100)",
            message=(
                f"Covered {summary.total_distance_km:.2f} km in {summary.duration_minutes:.1f} min. "
                f"Max lean {summary.max_lean_angle_deg:.1f} deg. Report & PDF ready."
            ),
        )
    )
    await db.commit()

    # Clean active slicer buffer while preserving DB record
    _elespa_slicers.pop(trip_id, None)
    _scoring_engines.pop(trip_id, None)

    return {"status": "COMPLETED", "summary": summary.model_dump(mode="json")}


@router.get("/rides/my-trips", response_model=List[Dict[str, Any]])
async def list_my_trips(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all rides owned by the signed-in rider, newest first."""
    res = await db.execute(
        select(TripModel)
        .where(TripModel.user_id == user.user_id)
        .order_by(desc(TripModel.start_time))
        .limit(50)
    )
    trips = res.scalars().all()
    return [
        {
            "trip_id": t.trip_id,
            "vehicle_id": t.vehicle_id,
            "start_time": t.start_time.isoformat() if t.start_time else None,
            "end_time": t.end_time.isoformat() if t.end_time else None,
            "status": t.status,
            "total_distance_km": round(float(t.total_distance_km or 0.0), 2),
            "duration_minutes": round(float(t.duration_seconds or 0.0) / 60.0, 2),
            "final_score": round(float(t.final_score or 100.0), 1),
            "safety_grade": t.safety_grade or "A+",
            "powertrain_stress_index": round(float(t.powertrain_stress_index or 1.0), 1),
            "roll_risk_events": int(t.roll_risk_events or 0),
            "proximity_warnings": int(t.proximity_warnings or 0),
            "pothole_shocks_rejected": int(t.pothole_shocks_rejected or 0),
            "max_lean_angle_deg": round(float(t.max_lean_angle_deg or 0.0), 1),
        }
        for t in trips
    ]


@router.get("/rides/{trip_id}/analytics", response_model=Dict[str, Any])
async def get_trip_analytics(
    trip_id: str,
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch complete time-series windows, score timeline, events, and summary for a ride."""
    res_trip = await db.execute(select(TripModel).where(TripModel.trip_id == trip_id))
    trip = res_trip.scalar_one_or_none()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")
    if trip.user_id and trip.user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this trip.")

    summary = await get_trip_summary(trip_id, db=db)

    win_res = await db.execute(
        select(TelemetryWindowModel)
        .where(TelemetryWindowModel.trip_id == trip_id)
        .order_by(TelemetryWindowModel.window_end)
    )
    windows = win_res.scalars().all()

    score_res = await db.execute(
        select(SafetyScoreHistoryModel)
        .where(SafetyScoreHistoryModel.trip_id == trip_id)
        .order_by(SafetyScoreHistoryModel.timestamp)
    )
    scores = score_res.scalars().all()

    ev_res = await db.execute(
        select(ManeuverEventModel)
        .where(ManeuverEventModel.trip_id == trip_id)
        .order_by(ManeuverEventModel.timestamp)
    )
    events = ev_res.scalars().all()

    return {
        "summary": summary.model_dump(mode="json"),
        "score_timeline": [
            {
                "timestamp": s.timestamp.isoformat(),
                "score": round(float(s.current_score), 2),
                "penalty": round(float(s.delta_penalty), 2),
                "recovery": round(float(s.delta_recovery), 2),
                "risk_level": s.risk_level,
            }
            for s in scores
        ],
        "kinematic_series": [
            {
                "timestamp": w.window_end.isoformat(),
                "speed_kmh": round(float(w.mean_speed_kmh), 2),
                "max_accel": round(float(w.max_longitudinal_accel), 2),
                "min_accel": round(float(w.min_longitudinal_accel), 2),
                "peak_jerk": round(float(w.peak_longitudinal_jerk), 2),
                "peak_roll_deg": round(float(w.peak_roll_deg or 0.0), 2),
                "peak_pitch_deg": round(float(w.peak_pitch_deg or 0.0), 2),
                "min_proximity_mm": int(w.min_proximity_mm or 2000),
            }
            for w in windows
        ],
        "events": [
            {
                "timestamp": e.timestamp.isoformat(),
                "maneuver_type": e.maneuver_type,
                "confidence": round(float(e.confidence), 3),
                "speed_kmh": round(float(e.speed_at_event_kmh), 1),
                "peak_accel": round(float(e.peak_accel), 2),
                "peak_jerk": round(float(e.peak_jerk), 2),
                "penalty_points": round(float(e.penalty_points), 2),
            }
            for e in events
        ],
    }


@router.get("/notifications", response_model=Dict[str, Any])
async def list_notifications(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch safety alerts and ride notifications for the logged-in rider."""
    res = await db.execute(
        select(NotificationModel)
        .where(NotificationModel.user_id == user.user_id)
        .order_by(desc(NotificationModel.created_at))
        .limit(80)
    )
    items = res.scalars().all()
    unread = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread,
        "notifications": [
            {
                "notification_id": n.notification_id,
                "trip_id": n.trip_id,
                "severity": n.severity,
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "is_read": bool(n.is_read),
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@router.post("/notifications/read-all", response_model=Dict[str, str])
async def mark_all_notifications_read(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(NotificationModel)
        .where(NotificationModel.user_id == user.user_id, NotificationModel.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    await db.commit()
    return {"status": "ALL_READ"}
