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
