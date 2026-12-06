"""
Digital Signal Processing (DSP) & Kinematic Preprocessor for Telemetry Time-Series.
Implements Butterworth low-pass filtering, road shock isolation, and jerk derivation.
"""

from typing import Tuple
import numpy as np
from scipy.signal import butter, filtfilt

from src.config import settings


class KinematicPreprocessor:
    """Preprocesses raw 6-DOF IMU and vehicle telemetry signals."""

    def __init__(
        self,
        sampling_rate_hz: int = settings.SAMPLING_RATE_HZ,
        cutoff_hz: float = settings.BUTTER_CUTOFF_FREQ_HZ,
        filter_order: int = settings.BUTTER_FILTER_ORDER,
    ):
        self.sampling_rate_hz = sampling_rate_hz
        self.dt = 1.0 / sampling_rate_hz
        
        # Design 4th-order Butterworth low-pass filter
        nyquist = 0.5 * sampling_rate_hz
        normal_cutoff = min(cutoff_hz / nyquist, 0.99)
        self.b, self.a = butter(filter_order, normal_cutoff, btype="low", analog=False)

    def apply_lowpass_filter(self, signal: np.ndarray) -> np.ndarray:
        """Apply zero-phase forward-backward Butterworth low-pass filter."""
        if len(signal) < 15:
            # Not enough samples for zero-phase filtfilt padding
            return signal
        return filtfilt(self.b, self.a, signal, axis=0)

    def compute_jerk(self, accel_series: np.ndarray) -> np.ndarray:
        """
        Compute kinematic jerk (da/dt in m/s^3) using forward difference with zero padding.
        """
        diff = np.diff(accel_series, axis=0) / self.dt
        # Prepend first value to maintain identical array length
        if diff.ndim == 1:
            return np.insert(diff, 0, diff[0] if len(diff) > 0 else 0.0)
        else:
            first_row = diff[0:1, :] if len(diff) > 0 else np.zeros((1, diff.shape[1]))
            return np.vstack([first_row, diff])

    def detect_road_pothole_shock(
        self,
        accel_x: np.ndarray,
        accel_y: np.ndarray,
        accel_z: np.ndarray,
    ) -> bool:
        """
        Disambiguate road infrastructure shocks (potholes/bumps) from driver maneuvers.
        Potholes produce severe transient vertical shocks (|az - 9.81| > 10.0 m/s^2)
        while planar horizontal acceleration (sqrt(ax^2 + ay^2)) remains minimal.
        """
        vertical_deviation = np.max(np.abs(accel_z - 9.81))
        planar_accel_max = np.max(np.sqrt(accel_x**2 + accel_y**2))

        # True if vertical shock is high but planar vehicle acceleration is calm
        if vertical_deviation > 8.0 and planar_accel_max < 3.0:
            return True
        return False

    def transform_window(
        self,
        raw_tensor: np.ndarray,
    ) -> Tuple[np.ndarray, dict]:
        """
        Condition a raw window tensor (Shape: [W, C]).
        Channels: [accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z, speed_kmh, brake_active, throttle_pct]
        Returns:
            conditioned_tensor: Shape [W, C_features] (including filtered signals & jerks)
            kinematic_meta: Dictionary of window peak metrics
        """
        accel_x = raw_tensor[:, 0]
        accel_y = raw_tensor[:, 1]
        accel_z = raw_tensor[:, 2]
        gyro_x = raw_tensor[:, 3]
        gyro_y = raw_tensor[:, 4]
        gyro_z = raw_tensor[:, 5]
        speed_kmh = raw_tensor[:, 6]
        brake_active = raw_tensor[:, 7]
        throttle_pct = raw_tensor[:, 8]

        # Check for pothole shock
        is_pothole = self.detect_road_pothole_shock(accel_x, accel_y, accel_z)

        # Apply low-pass filtering to planar kinematics
        filtered_ax = self.apply_lowpass_filter(accel_x)
        filtered_ay = self.apply_lowpass_filter(accel_y)

        # Compute derivative jerks
        jerk_x = self.compute_jerk(filtered_ax)
        jerk_y = self.compute_jerk(filtered_ay)

        # Horizontal acceleration magnitude
        a_horiz = np.sqrt(filtered_ax**2 + filtered_ay**2)

        # Build feature tensor [W x 10]:
        # [filtered_ax, filtered_ay, accel_z, gyro_x, gyro_y, gyro_z, speed_kmh, brake_active, throttle_pct, jerk_x]
        conditioned_tensor = np.column_stack([
            filtered_ax,
            filtered_ay,
            accel_z,
            gyro_x,
            gyro_y,
            gyro_z,
            speed_kmh,
            brake_active,
            throttle_pct,
            jerk_x,
        ])

        meta = {
            "mean_speed_kmh": float(np.mean(speed_kmh)),
            "max_ax": float(np.max(filtered_ax)),
            "min_ax": float(np.min(filtered_ax)),
            "peak_ay": float(np.max(np.abs(filtered_ay))),
            "peak_jerk_x": float(np.max(np.abs(jerk_x))),
            "brake_ratio": float(np.mean(brake_active)),
            "mean_throttle": float(np.mean(throttle_pct)),
            "is_pothole": is_pothole,
        }

        return conditioned_tensor, meta


def extract_elespa_frame_vector(frame: "FusedElespaFrame") -> np.ndarray:
    """
    Convert one FusedElespaFrame (200 ms Dynamics + 1 Hz Engine/Motor/Nav/Battery)
    into a clean 24-element float32 feature vector, respecting StatBlock validity.
    """
    from src.contracts.elespa_schema import DynamicsFields, EngineFields, MotorFields, MotorState, NavigationFields

    d = frame.dynamics
    df = d.fields

    def _sb_val(sb, mask_bit: int, attr: str, default: float = 0.0) -> float:
        if (df & mask_bit) and sb.samples > 0:
            v = getattr(sb, attr)
            if v == v:  # not NaN
                return float(v)
        return default

    ax_mean = _sb_val(d.accelX, int(DynamicsFields.kDynAccel), "mean", 0.0)
    ax_min = _sb_val(d.accelX, int(DynamicsFields.kDynAccel), "min", 0.0)
    ay_mean = _sb_val(d.accelY, int(DynamicsFields.kDynAccel), "mean", 0.0)
    ay_max = _sb_val(d.accelY, int(DynamicsFields.kDynAccel), "max", 0.0)
    az_mean = _sb_val(d.accelZ, int(DynamicsFields.kDynAccel), "mean", 1.0)
    az_std = _sb_val(d.accelZ, int(DynamicsFields.kDynAccel), "stddev", 0.0)

    pitch_mean = _sb_val(d.pitchDeg, int(DynamicsFields.kDynAttitude), "mean", 0.0)
    pitch_slope = _sb_val(d.pitchDeg, int(DynamicsFields.kDynAttitude), "slopePerSec", 0.0)
    roll_mean = _sb_val(d.rollDeg, int(DynamicsFields.kDynAttitude), "mean", 0.0)
    roll_min = _sb_val(d.rollDeg, int(DynamicsFields.kDynAttitude), "min", 0.0)
    roll_max = _sb_val(d.rollDeg, int(DynamicsFields.kDynAttitude), "max", 0.0)
    roll_abs_peak = max(abs(roll_min), abs(roll_max))
    roll_slope = _sb_val(d.rollDeg, int(DynamicsFields.kDynAttitude), "slopePerSec", 0.0)
    tilt_mean = _sb_val(d.tiltDeg, int(DynamicsFields.kDynAttitude), "mean", 0.0)

    wspd_mean = _sb_val(d.wheelSpeedKph, int(DynamicsFields.kDynWheel), "mean", 0.0)
    lacc_mean = _sb_val(d.longAccelMss, int(DynamicsFields.kDynLongAccel), "mean", 0.0)
    lacc_min = _sb_val(d.longAccelMss, int(DynamicsFields.kDynLongAccel), "min", 0.0)
    lacc_max = _sb_val(d.longAccelMss, int(DynamicsFields.kDynLongAccel), "max", 0.0)
    jerk_mean = _sb_val(d.jerkMsss, int(DynamicsFields.kDynJerk), "mean", 0.0)
    jerk_std = _sb_val(d.jerkMsss, int(DynamicsFields.kDynJerk), "stddev", 0.0)

    thr_mean = 10.2
    eng_rpm = 1500.0
    if frame.engine is not None:
        ef = frame.engine.fields
        if (ef & int(EngineFields.kEngThrottle)) and frame.engine.throttlePercent.samples > 0:
            thr_mean = float(frame.engine.throttlePercent.last)
        if (ef & int(EngineFields.kEngRpm)) and frame.engine.rpm.samples > 0:
            eng_rpm = float(frame.engine.rpm.last)

    mot_cur = 0.0
    is_kbrake = 0.0
    if frame.motor is not None:
        mf = frame.motor.fields
        if (mf & int(MotorFields.kMotCurrent)) and frame.motor.currentAmps.samples > 0:
            mot_cur = float(frame.motor.currentAmps.mean)
        is_kbrake = 1.0 if frame.motor.state == int(MotorState.kBrake) else 0.0

    incline = 0.0
    if frame.navigation is not None and (frame.navigation.fields & int(NavigationFields.kNavIncline)):
        incline = float(frame.navigation.verticalInclinePct)

    roll_risk = float(d.rollRisk) if (df & int(DynamicsFields.kDynRollRisk)) else 0.0

    return np.array(
        [
            ax_mean, ax_min, ay_mean, ay_max, az_mean, az_std,
            pitch_mean, pitch_slope, roll_mean, roll_abs_peak, roll_slope, tilt_mean,
            wspd_mean, lacc_mean, lacc_min, lacc_max, jerk_mean, jerk_std,
            thr_mean, eng_rpm, mot_cur, is_kbrake, incline, roll_risk,
        ],
        dtype=np.float32,
    )
