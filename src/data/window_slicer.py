"""
Sliding Window Segmentation Engine for Continuous Vehicle Telemetry.
Partitions continuous time-series into fixed-duration overlapping tensors.
"""

from collections import deque
from datetime import datetime
from typing import Generator, List, Optional, Tuple
import numpy as np
import pandas as pd

from src.config import settings
from src.contracts.telemetry_schema import RawTelemetryPacket, WindowFeatures
from src.data.preprocessor import KinematicPreprocessor


class SlidingWindowSlicer:
    """Sliding window segmentation engine supporting streaming and batch modes."""

    def __init__(
        self,
        window_size_samples: int = settings.WINDOW_SAMPLE_COUNT,
        stride_samples: int = settings.WINDOW_STRIDE_SAMPLES,
    ):
        self.window_size = window_size_samples  # e.g., 60 samples (3.0s @ 20Hz)
        self.stride = stride_samples  # e.g., 30 samples (1.5s stride = 50% overlap)
        self.preprocessor = KinematicPreprocessor()
        
        # Streaming buffer
        self._buffer: deque = deque(maxlen=self.window_size * 2)
        self._samples_since_last_window = 0

    def add_packet(self, packet: RawTelemetryPacket) -> Optional[Tuple[np.ndarray, WindowFeatures]]:
        """
        Add a single streaming packet. Returns (conditioned_tensor, window_features)
        whenever a new window boundary is reached.
        """
        self._buffer.append(packet)
        self._samples_since_last_window += 1

        if len(self._buffer) >= self.window_size and self._samples_since_last_window >= self.stride:
            # Extract last window_size packets
            window_packets = list(self._buffer)[-self.window_size:]
            self._samples_since_last_window = 0
            return self._process_window_packets(window_packets)

        return None

    def slice_dataframe(
        self,
        df: pd.DataFrame,
    ) -> Generator[Tuple[np.ndarray, WindowFeatures, Optional[str]], None, None]:
        """
        Slice a complete trip DataFrame into consecutive sliding windows.
        Yields (conditioned_tensor, window_features, ground_truth_label).
        """
        total_rows = len(df)
        feature_cols = [
            "accel_x", "accel_y", "accel_z",
            "gyro_x", "gyro_y", "gyro_z",
            "speed_kmh", "brake_active", "throttle_pct",
        ]

        for start_idx in range(0, total_rows - self.window_size + 1, self.stride):
            end_idx = start_idx + self.window_size
            sub_df = df.iloc[start_idx:end_idx]

            raw_tensor = sub_df[feature_cols].to_numpy(dtype=np.float32)
            conditioned_tensor, meta = self.preprocessor.transform_window(raw_tensor)

            w_features = WindowFeatures(
                trip_id=str(sub_df["trip_id"].iloc[0]),
                vehicle_id=str(sub_df["vehicle_id"].iloc[0]),
                window_start=pd.to_datetime(sub_df["timestamp"].iloc[0]).to_pydatetime(),
                window_end=pd.to_datetime(sub_df["timestamp"].iloc[-1]).to_pydatetime(),
                sample_count=self.window_size,
                mean_speed_kmh=meta["mean_speed_kmh"],
                max_longitudinal_accel=meta["max_ax"],
                min_longitudinal_accel=meta["min_ax"],
                peak_lateral_accel=meta["peak_ay"],
                peak_longitudinal_jerk=meta["peak_jerk_x"],
                peak_lateral_jerk=0.0,
                brake_active_ratio=meta["brake_ratio"],
                mean_throttle_pct=meta["mean_throttle"],
                is_pothole_shock=meta["is_pothole"],
            )

            # Determine dominant ground truth label in this window if present
            gt_label = None
            if "ground_truth_label" in sub_df.columns:
                gt_label = sub_df["ground_truth_label"].mode()[0]

            yield conditioned_tensor, w_features, gt_label

    def _process_window_packets(
        self,
        packets: List[RawTelemetryPacket],
    ) -> Tuple[np.ndarray, WindowFeatures]:
        """Process a list of RawTelemetryPacket objects into a conditioned tensor and metadata."""
        raw_matrix = np.array([
            [
                p.accel_x, p.accel_y, p.accel_z,
                p.gyro_x, p.gyro_y, p.gyro_z,
                p.speed_kmh, float(p.brake_active), p.throttle_pct,
            ]
            for p in packets
        ], dtype=np.float32)

        conditioned_tensor, meta = self.preprocessor.transform_window(raw_matrix)

        w_features = WindowFeatures(
            trip_id=packets[0].trip_id,
            vehicle_id=packets[0].vehicle_id,
            window_start=packets[0].timestamp,
            window_end=packets[-1].timestamp,
            sample_count=len(packets),
            mean_speed_kmh=meta["mean_speed_kmh"],
            max_longitudinal_accel=meta["max_ax"],
            min_longitudinal_accel=meta["min_ax"],
            peak_lateral_accel=meta["peak_ay"],
            peak_longitudinal_jerk=meta["peak_jerk_x"],
            peak_lateral_jerk=0.0,
            brake_active_ratio=meta["brake_ratio"],
            mean_throttle_pct=meta["mean_throttle"],
            is_pothole_shock=meta["is_pothole"],
        )

        return conditioned_tensor, w_features


class ElespaSequenceSlicer:
    """
    Sliding window sequence builder for Elespa ERI v2 FusedElespaFrame streams.
    Produces [T=15, C=24] sequence tensors (3.0 s @ 5 Hz Dynamics StatBlocks)
    along with 2-wheeler WindowFeatures for scoring, persistence, and dashboard display.
    """

    def __init__(
        self,
        seq_steps: int = settings.ELESPA_SEQ_STEPS,
        stride_steps: int = settings.ELESPA_SEQ_STRIDE,
    ) -> None:
        self.seq_steps = seq_steps
        self.stride_steps = stride_steps
        self._buffer: deque = deque(maxlen=seq_steps * 2)
        self._steps_since_last = 0

    def add_frame(
        self, frame: "FusedElespaFrame"
    ) -> Optional[Tuple[np.ndarray, WindowFeatures]]:
        """Buffer a FusedElespaFrame; emit (tensor [T, 24], WindowFeatures) on stride."""
        self._buffer.append(frame)
        self._steps_since_last += 1

        if len(self._buffer) >= self.seq_steps and self._steps_since_last >= self.stride_steps:
            window_frames = list(self._buffer)[-self.seq_steps :]
            self._steps_since_last = 0
            return self._build_window(window_frames)
        return None

    def slice_frames(
        self, frames: List["FusedElespaFrame"]
    ) -> Generator[Tuple[np.ndarray, WindowFeatures, Optional[str]], None, None]:
        """Slice a full trip of FusedElespaFrames into overlapping sequence tensors."""
        from collections import Counter

        for start in range(0, len(frames) - self.seq_steps + 1, self.stride_steps):
            sub = frames[start : start + self.seq_steps]
            tensor, w_features = self._build_window(sub)
            labels = [f.ground_truth_label for f in sub if f.ground_truth_label is not None]
            gt = None
            if labels:
                # Prioritize non-NORMAL episode label if present in >= 3 steps (0.6s)
                non_normal = [l for l in labels if l != "NORMAL"]
                if len(non_normal) >= 3:
                    gt = Counter(non_normal).most_common(1)[0][0]
                else:
                    gt = Counter(labels).most_common(1)[0][0]
            yield tensor, w_features, gt

    def _build_window(
        self, frames: List["FusedElespaFrame"]
    ) -> Tuple[np.ndarray, WindowFeatures]:
        from src.data.preprocessor import extract_elespa_frame_vector

        tensor = np.stack([extract_elespa_frame_vector(f) for f in frames], axis=0)

        speeds = tensor[:, 12]
        lacc_mean = tensor[:, 13]
        lacc_min = tensor[:, 14]
        lacc_max = tensor[:, 15]
        ay_max = np.abs(tensor[:, 3]) * 9.80665
        jerk = np.abs(tensor[:, 16])
        az_max_dev = np.max([
            abs(f.dynamics.accelZ.max - 1.0) if f.dynamics.accelZ.samples > 0 else 0.0
            for f in frames
        ])
        az_min_dev = np.max([
            abs(f.dynamics.accelZ.min - 1.0) if f.dynamics.accelZ.samples > 0 else 0.0
            for f in frames
        ])
        vertical_shock_g = max(az_max_dev, az_min_dev)
        peak_roll = float(np.max(tensor[:, 9]))
        peak_pitch = float(np.max(np.abs(tensor[:, 6])))
        peak_tilt = float(np.max(tensor[:, 11]))
        roll_risk = bool(np.any(tensor[:, 23] > 0.5))
        brake_ratio = float(np.mean(tensor[:, 21]))
        mean_thr = float(np.mean(tensor[:, 18]))
        incline = float(np.mean(tensor[:, 22]))

        is_pothole = bool(
            vertical_shock_g > 0.85
            and np.max(np.abs(lacc_mean)) < 2.2
            and peak_roll < 15.0
        )

        min_prox = min(
            (f.status_event.proximityMm for f in frames if f.status_event is not None),
            default=2000,
        )
        bat_spread = max(
            (f.battery.cellSpreadMv for f in frames if f.battery is not None),
            default=15,
        )
        bat_soc = int(
            np.mean([f.battery.socPercent for f in frames if f.battery is not None] or [85])
        )

        w_features = WindowFeatures(
            trip_id=frames[0].trip_id,
            vehicle_id=frames[0].vehicle_id,
            window_start=frames[0].timestamp,
            window_end=frames[-1].timestamp,
            sample_count=len(frames),
            mean_speed_kmh=float(np.mean(speeds)),
            max_longitudinal_accel=float(np.max(lacc_max)),
            min_longitudinal_accel=float(np.min(lacc_min)),
            peak_lateral_accel=float(np.max(ay_max)),
            peak_longitudinal_jerk=float(np.max(jerk)),
            peak_lateral_jerk=0.0,
            brake_active_ratio=brake_ratio,
            mean_throttle_pct=mean_thr,
            is_pothole_shock=is_pothole,
            peak_roll_deg=peak_roll,
            peak_pitch_deg=peak_pitch,
            peak_tilt_deg=peak_tilt,
            roll_risk_triggered=roll_risk,
            min_proximity_mm=int(min_prox),
            vertical_incline_pct=incline,
            battery_cell_spread_mv=int(bat_spread),
            battery_soc_pct=bat_soc,
        )
        return tensor, w_features
