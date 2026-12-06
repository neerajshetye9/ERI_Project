"""
Pydantic Data Contracts for Digital Twin (CSE-AI-06) and Fleet Portal (CSE-IOT-06).
"""

from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from src.contracts.telemetry_schema import ManeuverType, RiskLevel


class DigitalTwinStateVector(BaseModel):
    """Payload emitted to Digital Twin / 3D 2-Wheeler Dashboard every evaluation step."""
    vehicle_id: str = Field(..., description="Target vehicle ID")
    trip_id: str = Field(..., description="Current trip ID")
    timestamp: datetime = Field(..., description="State vector timestamp (window end)")
    current_safety_score: float = Field(..., ge=0.0, le=100.0, description="Score 0-100")
    risk_level: RiskLevel = Field(..., description="Risk tier: CALM, CAUTION, AGGRESSIVE, CRITICAL")
    classified_maneuver: ManeuverType = Field(..., description="Active classified maneuver")
    maneuver_confidence: float = Field(..., ge=0.0, le=1.0, description="Softmax confidence")
    peak_longitudinal_jerk: float = Field(..., description="Max jerk in m/s^3")
    speed_kmh: float = Field(..., ge=0.0, description="Instantaneous speed")
    penalty_deduction: float = Field(default=0.0, ge=0.0, description="Score points deducted")
    # 2-Wheeler & Elespa v2 State Extensions
    roll_deg: float = 0.0
    pitch_deg: float = 0.0
    tilt_deg: float = 0.0
    roll_risk: bool = False
    proximity_mm: int = 2000
    presence_detected: bool = False
    pothole_rejected: bool = False
    battery_soc_pct: int = 85
    motor_state: int = 3
    vertical_incline_pct: float = 0.0


class TripSummaryPayload(BaseModel):
    """Payload emitted upon trip completion."""
    vehicle_id: str
    trip_id: str
    trip_start_time: datetime
    trip_end_time: datetime
    total_distance_km: float = Field(default=0.0, ge=0.0)
    duration_minutes: float = Field(default=0.0, ge=0.0)
    final_safety_score: float = Field(..., ge=0.0, le=100.0)
    safety_grade: str = Field(..., max_length=4)
    total_maneuvers: Dict[str, int] = Field(default_factory=dict)
    powertrain_stress_index: float = Field(default=1.0, ge=1.0, le=10.0)
    coaching_advisories: List[str] = Field(default_factory=list)
    roll_risk_events: int = 0
    proximity_warnings: int = 0
    pothole_shocks_rejected: int = 0
    max_lean_angle_deg: float = 0.0
