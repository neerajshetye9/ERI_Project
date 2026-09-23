"""Unit tests for the sliding window segmentation and kinematic preprocessor."""

import pytest
import numpy as np
from src.contracts.telemetry_schema import ManeuverType
from src.simulation.generator import KinematicTelemetrySimulator
from src.data.window_slicer import SlidingWindowSlicer
from src.data.preprocessor import KinematicPreprocessor


def test_preprocessor_butterworth_filter():
    """Verify Butterworth filter smooths high-frequency jitter."""
    preprocessor = KinematicPreprocessor(sampling_rate_hz=20, cutoff_hz=4.0)
    t = np.linspace(0, 1, 20)
    # 1 Hz signal + 8 Hz high-frequency noise
    noisy_signal = np.sin(2 * np.pi * 1 * t) + 0.5 * np.sin(2 * np.pi * 8 * t)
    filtered = preprocessor.apply_lowpass_filter(noisy_signal)

    assert len(filtered) == len(noisy_signal)
    # Variance of filtered signal should be lower than noisy signal
    assert np.var(filtered) < np.var(noisy_signal)


def test_preprocessor_pothole_disambiguation():
    """Verify pothole detector correctly flags vertical shock without planar acceleration."""
    preprocessor = KinematicPreprocessor()
    # High vertical shock (az=22.0), calm planar (ax=0.5, ay=0.2)
    ax = np.array([0.5, 0.4, 0.5])
    ay = np.array([0.2, 0.1, 0.2])
    az = np.array([9.8, 22.5, 9.8])

    is_pothole = preprocessor.detect_road_pothole_shock(ax, ay, az)
    assert is_pothole is True


def test_sliding_window_slicer_dataframe():
    """Verify sliding window generator yields correct tensor dimensions and stride."""
    sim = KinematicTelemetrySimulator(sampling_rate_hz=20)
    df = sim.generate_trip(duration_seconds=15.0)  # 300 samples

    slicer = SlidingWindowSlicer(window_size_samples=60, stride_samples=30)
    windows = list(slicer.slice_dataframe(df))

    # With 300 samples, window=60, stride=30:
    # starts at 0, 30, 60, 90, 120, 150, 180, 210, 240 -> 9 windows
    assert len(windows) == 9

    tensor, features, gt = windows[0]
    assert tensor.shape == (60, 10)  # 60 timesteps x 10 channels
    assert features.sample_count == 60
    assert features.mean_speed_kmh > 0.0
