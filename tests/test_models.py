"""Unit tests for machine learning sequence classifiers and focal loss."""

import pytest
import numpy as np

from src.contracts.telemetry_schema import ManeuverType
from src.models.losses import FocalLoss
from src.models.baseline_classifier import BaselineWindowClassifier
from src.models.bilstm_classifier import BiLSTMSequenceClassifier


def test_focal_loss_computation():
    """Verify focal loss computes valid positive scalar and penalizes errors."""
    focal = FocalLoss(gamma=2.0, alpha=[0.1, 0.3, 0.25, 0.25, 0.1])
    y_true = np.array([0, 1])
    # Case 1: High confidence correct predictions
    y_pred_good = np.array([
        [0.9, 0.1, 0.0, 0.0, 0.0],
        [0.05, 0.85, 0.05, 0.05, 0.0],
    ])
    loss_good = focal.compute_loss_numpy(y_true, y_pred_good)

    # Case 2: Inaccurate predictions
    y_pred_bad = np.array([
        [0.2, 0.8, 0.0, 0.0, 0.0],
        [0.7, 0.1, 0.1, 0.1, 0.0],
    ])
    loss_bad = focal.compute_loss_numpy(y_true, y_pred_bad)

    assert loss_good > 0.0
    assert loss_bad > loss_good


def test_baseline_classifier_feature_extraction():
    """Verify feature extractor converts [60, 10] tensor to fixed-size feature vector."""
    tensor = np.random.randn(60, 10).astype(np.float32)
    features = BaselineWindowClassifier.extract_features_from_tensor(tensor)
    assert features.ndim == 1
    assert len(features) > 20


def test_bilstm_inference_forward():
    """Verify Bi-LSTM sequence classifier produces valid categorical prediction and confidence."""
    classifier = BiLSTMSequenceClassifier(input_dim=10)
    # Synthetic harsh braking window (sustained negative ax)
    tensor = np.zeros((60, 10), dtype=np.float32)
    tensor[:, 0] = -5.5  # Harsh brake ax
    tensor[:, 7] = 1.0   # Brake active
    tensor[:, 9] = -6.0  # High negative jerk

    maneuver, confidence, probs = classifier.predict(tensor)
    assert maneuver == ManeuverType.HARSH_BRAKE
    assert confidence > 0.8
    assert len(probs) == 5
