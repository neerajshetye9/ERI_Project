"""
Configuration Module for CSE-AI-04 Rider Behaviour Analysis System.

Centralized settings for sampling rate, sliding window durations, maneuver thresholds,
scoring parameters, database connections, and digital twin egress.
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class SystemSettings(BaseSettings):
    """Central system settings with environment variable override capability."""

    model_config = SettingsConfigDict(case_sensitive=True, extra="ignore")

    # Project metadata
    PROJECT_NAME: str = "CSE-AI-04: AI-Based Rider Behaviour Analysis System"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    RANDOM_SEED: int = 42

    # Database Configuration (PostgreSQL with SQLite fallback)
    DATABASE_URL: str = "postgresql+asyncpg://ai04_user:ai04_secret@ai04-db:5432/ai04_telematics"
    SQLITE_FALLBACK_URL: str = "sqlite+aiosqlite:///./data/telematics.db"

    # Telemetry Kinematics & Windowing Parameters
    SAMPLING_RATE_HZ: int = 20  # Legacy raw sample rate
    ELESPA_DYNAMICS_WINDOW_MS: int = 200  # 5 Hz Dynamics StatBlock rate (PDF Section 3.4)
    ELESPA_SEQ_STEPS: int = 15  # 15 x 200ms = 3.0 second sequence window
    ELESPA_SEQ_STRIDE: int = 5  # 5 x 200ms = 1.0 second stride
    ELESPA_FEATURE_DIM: int = 24  # Number of extracted StatBlock/subsystem channels per step
    WINDOW_DURATION_SEC: float = 3.0  # 3.0 second window
    WINDOW_OVERLAP_RATIO: float = 0.5  # 50% overlap (1.5s stride)
    
    @property
    def WINDOW_SAMPLE_COUNT(self) -> int:
        """Total time steps in each window tensor."""
        return int(self.SAMPLING_RATE_HZ * self.WINDOW_DURATION_SEC)

    @property
    def WINDOW_STRIDE_SAMPLES(self) -> int:
        """Sample stride between consecutive overlapping windows."""
        return int(self.WINDOW_SAMPLE_COUNT * (1.0 - self.WINDOW_OVERLAP_RATIO))

    # Signal Processing & Butterworth Low-Pass Filter
    BUTTER_FILTER_ORDER: int = 4
    BUTTER_CUTOFF_FREQ_HZ: float = 4.0  # Cutoff to eliminate potholes and engine noise

    # Maneuver Thresholds (Calibrated for 2-Wheeler Scooter + Elespa v2)
    HARSH_BRAKE_ACCEL_THRESHOLD: float = -3.8  # m/s^2 (~ -0.39g scooter harsh brake)
    HARSH_BRAKE_JERK_THRESHOLD: float = 4.5  # m/s^3
    AGGRESSIVE_ACCEL_THRESHOLD: float = 2.4  # m/s^2 (scooter launch acceleration)
    AGGRESSIVE_ACCEL_JERK_THRESHOLD: float = 3.2  # m/s^3
    SHARP_TURN_LATERAL_ACCEL_THRESHOLD: float = 4.0  # m/s^2 (legacy fallback)
    SHARP_LEAN_ROLL_DEG_THRESHOLD: float = 19.0  # 2-wheeler lean threshold (deg)
    ROLL_RISK_THRESHOLD_DEG: float = 26.0  # Excessive lean risk threshold (deg)
    PROXIMITY_WARNING_MM: int = 1200  # VL53L0X forward proximity alert threshold (mm)
    OVERSPEED_SPEED_KMH_THRESHOLD: float = 60.0  # km/h urban scooter threshold (max ~84 km/h)

    # Maneuver Classes
    MANEUVER_CLASSES: List[str] = [
        "NORMAL",
        "HARSH_BRAKE",
        "AGGRESSIVE_ACCEL",
        "SHARP_TURN",
        "OVERSPEED",
    ]

    # Model & Inference Parameters
    CLASSIFIER_CONFIDENCE_THRESHOLD: float = 0.65
    FOCAL_LOSS_GAMMA: float = 2.0
    FOCAL_LOSS_ALPHA: List[float] = [0.10, 0.30, 0.25, 0.25, 0.10]

    # Risk Scoring Parameters (Continuous Safety Index 0-100)
    INITIAL_SAFETY_SCORE: float = 100.0
    MIN_SAFETY_SCORE: float = 0.0
    MAX_SAFETY_SCORE: float = 100.0
    SPEED_REFERENCE_KMH: float = 40.0  # Normalizing velocity for kinetic penalty
    KINETIC_PENALTY_ALPHA: float = 0.8  # Speed scaling coefficient
    CALM_RECOVERY_RATE_PER_SEC: float = 0.05  # Points recovered per second of calm riding

    # Maneuver Base Penalty Weights
    BASE_PENALTY_WEIGHTS: dict = {
        "NORMAL": 0.0,
        "HARSH_BRAKE": 4.5,
        "AGGRESSIVE_ACCEL": 3.0,
        "SHARP_TURN": 3.5,
        "OVERSPEED": 2.0,
    }

    # Digital Twin (CSE-AI-06) Egress Configuration
    DIGITAL_TWIN_ENDPOINT: str = "http://ai06-digital-twin:8006/api/v1/telemetry/driver-state"
    DIGITAL_TWIN_TIMEOUT_SEC: float = 2.0


# Global settings singleton instance
settings = SystemSettings()
