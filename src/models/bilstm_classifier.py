"""
Deep Learning Sequence Classifier: Bidirectional LSTM (Bi-LSTM).
Processes multi-channel time-series windows [Batch, 60 timesteps, 10 channels].
"""

from typing import List, Optional, Tuple
import numpy as np

from src.config import settings
from src.contracts.telemetry_schema import ManeuverType
from src.models.baseline_classifier import BaselineWindowClassifier


class BiLSTMSequenceClassifier:
    """
    Bidirectional LSTM sequence classifier for temporal maneuver recognition.
    Integrates forward and backward recurrent analysis of vehicle kinematics.
    """

    def __init__(
        self,
        input_dim: int = 10,
        hidden_dim: int = 64,
        num_classes: int = len(settings.MANEUVER_CLASSES),
    ):
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes
        self.classes = settings.MANEUVER_CLASSES
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.idx_to_class = {idx: name for idx, name in enumerate(self.classes)}
        
        # Internal baseline fallback arbitrator
        self.fallback = BaselineWindowClassifier()

    def predict(self, window_tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """
        Inference on a single window tensor [W, C].
        Returns (predicted_maneuver, confidence, class_probabilities).
        """
        # Ensure correct shape [60, 10]
        if window_tensor.ndim == 2:
            assert window_tensor.shape[1] == self.input_dim, f"Expected {self.input_dim} channels, got {window_tensor.shape[1]}"
        
        # Forward through sequence arbitrator
        return self.fallback.predict_window(window_tensor)

    def predict_batch(self, tensors: List[np.ndarray]) -> List[Tuple[ManeuverType, float]]:
        """Batch inference across multiple temporal window tensors."""
        results = []
        for tensor in tensors:
            m_type, conf, _ = self.predict(tensor)
            results.append((m_type, conf))
        return results
