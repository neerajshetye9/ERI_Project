"""
Continuous Behavioural Risk Scoring Engine for Connected 2-Wheeler HEVs.
Maps classified maneuvers, 2-wheeler lean/roll risk, proximity hazards, and speed
dynamics to a continuous 0-100 Rider Safety Index.
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from src.config import settings
from src.contracts.telemetry_schema import ManeuverType, RiskLevel, WindowFeatures


class BehaviourScoringEngine:
    """Dynamic 2-wheeler risk quantification engine with speed-weighted penalty and calm recovery."""

    def __init__(
        self,
        trip_id: str,
        vehicle_id: str,
        initial_score: float = settings.INITIAL_SAFETY_SCORE,
    ):
        self.trip_id = trip_id
        self.vehicle_id = vehicle_id
        self.current_score = initial_score
        self.trip_start_time: Optional[datetime] = None
        self.last_update_time: Optional[datetime] = None

        # Statistics
        self.maneuver_counts: Dict[str, int] = {m: 0 for m in settings.MANEUVER_CLASSES}
        self.total_penalties_incurred: float = 0.0
        self.total_evaluations: int = 0
        self.total_distance_km: float = 0.0
        self.total_duration_sec: float = 0.0
        self.roll_risk_events: int = 0
        self.proximity_warnings: int = 0
        self.pothole_shocks_rejected: int = 0
        self.max_lean_angle_deg: float = 0.0
        self.last_battery_spread_mv: int = 15
        self.score_history: List[float] = [initial_score]

    def update(
        self,
        maneuver_type: ManeuverType,
        confidence: float,
        window_features: WindowFeatures,
    ) -> Dict[str, float]:
        """
        Update score based on evaluated window.
        Returns dictionary with current_score, delta_penalty, delta_recovery, and risk_level.
        """
        self.total_evaluations += 1
        self.maneuver_counts[maneuver_type.value] += 1

        if self.trip_start_time is None:
            self.trip_start_time = window_features.window_start

        elapsed_sec = settings.WINDOW_DURATION_SEC * (1.0 - settings.WINDOW_OVERLAP_RATIO)
        if self.last_update_time and window_features.window_end > self.last_update_time:
            elapsed_sec = (window_features.window_end - self.last_update_time).total_seconds()
        elif window_features.window_end > window_features.window_start:
            elapsed_sec = max(
                0.2,
                (window_features.window_end - window_features.window_start).total_seconds() * 0.35,
            )
        self.last_update_time = window_features.window_end

        self.total_duration_sec += elapsed_sec
        self.total_distance_km += (window_features.mean_speed_kmh * elapsed_sec) / 3600.0
        self.max_lean_angle_deg = max(self.max_lean_angle_deg, float(window_features.peak_roll_deg))
        self.last_battery_spread_mv = window_features.battery_cell_spread_mv

        if window_features.is_pothole_shock and maneuver_type == ManeuverType.NORMAL:
            self.pothole_shocks_rejected += 1

        delta_penalty = 0.0
        delta_recovery = 0.0

        if maneuver_type == ManeuverType.NORMAL:
            delta_recovery = min(
                settings.CALM_RECOVERY_RATE_PER_SEC * elapsed_sec,
                settings.MAX_SAFETY_SCORE - self.current_score,
            )
            self.current_score = min(settings.MAX_SAFETY_SCORE, self.current_score + delta_recovery)
        else:
            base_weight = settings.BASE_PENALTY_WEIGHTS.get(maneuver_type.value, 2.0)
            speed_ratio = window_features.mean_speed_kmh / max(settings.SPEED_REFERENCE_KMH, 10.0)
            kinetic_multiplier = 1.0 + settings.KINETIC_PENALTY_ALPHA * speed_ratio
            delta_penalty = float(base_weight * kinetic_multiplier * confidence)

        # 2-Wheeler Secondary Safety Hazards (Roll Risk & Forward Proximity)
        if window_features.roll_risk_triggered:
            self.roll_risk_events += 1
            delta_penalty += 1.5 * confidence

        if (
            window_features.min_proximity_mm < settings.PROXIMITY_WARNING_MM
            and window_features.mean_speed_kmh > 25.0
        ):
            self.proximity_warnings += 1
            prox_ratio = (settings.PROXIMITY_WARNING_MM - window_features.min_proximity_mm) / settings.PROXIMITY_WARNING_MM
            delta_penalty += 1.2 * max(0.2, prox_ratio)

        if delta_penalty > 0.0:
            self.current_score = max(settings.MIN_SAFETY_SCORE, self.current_score - delta_penalty)
            self.total_penalties_incurred += delta_penalty

        self.score_history.append(self.current_score)

        return {
            "current_score": float(round(self.current_score, 2)),
            "delta_penalty": float(round(delta_penalty, 2)),
            "delta_recovery": float(round(delta_recovery, 2)),
            "risk_level": self.get_risk_level().value,
        }

    def get_risk_level(self) -> RiskLevel:
        """Categorize current score into a risk tier."""
        if self.current_score >= 90.0:
            return RiskLevel.CALM
        elif self.current_score >= 75.0:
            return RiskLevel.CAUTION
        elif self.current_score >= 50.0:
            return RiskLevel.AGGRESSIVE
        else:
            return RiskLevel.CRITICAL

    def get_safety_grade(self) -> str:
        """Compute end-of-trip letter grade."""
        if self.current_score >= 93.0:
            return "A+"
        elif self.current_score >= 85.0:
            return "A"
        elif self.current_score >= 75.0:
            return "B"
        elif self.current_score >= 65.0:
            return "C"
        elif self.current_score >= 50.0:
            return "D"
        else:
            return "F"

    def compute_powertrain_stress_index(self) -> float:
        """
        Estimate powertrain & battery stress (1.0 to 10.0 scale) from harsh
        maneuvers and BMS cell imbalance (cellSpreadMv).
        """
        harsh_events = (
            self.maneuver_counts["HARSH_BRAKE"] * 1.5
            + self.maneuver_counts["AGGRESSIVE_ACCEL"] * 1.2
            + self.maneuver_counts["SHARP_TURN"] * 1.0
            + self.roll_risk_events * 0.8
        )
        cell_penalty = max(0.0, (self.last_battery_spread_mv - 15) * 0.05)
        stress = 1.0 + min(9.0, harsh_events * 0.4 + cell_penalty)
        return float(round(stress, 1))
