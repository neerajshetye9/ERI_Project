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
