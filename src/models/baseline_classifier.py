"""
Baseline Machine Learning Classifier (Random Forest / Gradient Boosting)
Trained on statistical features derived from 3.0-second sliding windows.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, f1_score
from sklearn.preprocessing import StandardScaler

from src.config import settings
from src.contracts.telemetry_schema import ManeuverType


class BaselineWindowClassifier:
    """Random Forest classifier on handcrafted statistical time-series window features."""

    def __init__(self, random_state: int = settings.RANDOM_SEED):
        self.classes = settings.MANEUVER_CLASSES
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.idx_to_class = {idx: name for idx, name in enumerate(self.classes)}
        
        self.scaler = StandardScaler()
        self.model = RandomForestClassifier(
            n_estimators=100,
            max_depth=12,
            class_weight="balanced",
            random_state=random_state,
        )
        self.is_fitted = False

    @staticmethod
    def extract_features_from_tensor(tensor: np.ndarray) -> np.ndarray:
        """
        Extract summary statistical features from a single [W, C] window tensor.
        Channels: [ax, ay, az, gx, gy, gz, speed, brake, throttle, jerk_x]
        Returns 1D feature vector of shape [F].
        """
        # Summary statistics across time dimension (axis=0)
        means = np.mean(tensor, axis=0)
        stds = np.std(tensor, axis=0)
        mins = np.min(tensor, axis=0)
        maxs = np.max(tensor, axis=0)
        ranges = maxs - mins

        # Peak absolute jerk
        peak_jerk = np.max(np.abs(tensor[:, 9]))
        # Peak absolute lateral accel
        peak_ay = np.max(np.abs(tensor[:, 1]))

        # Concatenate into 1D feature vector
        features = np.concatenate([
            means, stds, mins, maxs, ranges,
            np.array([peak_jerk, peak_ay])
        ])
        return features

    def fit(self, X_tensors: List[np.ndarray], y_labels: List[str]) -> Dict[str, float]:
        """Fit model on list of window tensors and string labels."""
        X_feats = np.array([self.extract_features_from_tensor(t) for t in X_tensors])
        y_indices = np.array([self.class_to_idx.get(l, 0) for l in y_labels])

        X_scaled = self.scaler.fit_transform(X_feats)
        self.model.fit(X_scaled, y_indices)
        self.is_fitted = True

        y_pred = self.model.predict(X_scaled)
        macro_f1 = f1_score(y_indices, y_pred, average="macro", zero_division=0)
        return {"train_macro_f1": float(macro_f1)}

    def predict_window(self, tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """
        Predict maneuver class, confidence, and full probability vector for a single window.
        Returns (predicted_maneuver, confidence, probabilities).
        """
        if not self.is_fitted:
            # Fallback to rule-based prior to model training
            return self._heuristic_fallback(tensor)

        feats = self.extract_features_from_tensor(tensor).reshape(1, -1)
        feats_scaled = self.scaler.transform(feats)
        probs = self.model.predict_proba(feats_scaled)[0]

        pred_idx = int(np.argmax(probs))
        confidence = float(probs[pred_idx])
        pred_label = self.idx_to_class.get(pred_idx, "NORMAL")

        return ManeuverType(pred_label), confidence, probs

    def _heuristic_fallback(self, tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """Physics-based heuristic arbitrator when model is uninitialized."""
        ax = tensor[:, 0]
        ay = tensor[:, 1]
        speed = tensor[:, 6]
        brake = tensor[:, 7]
        jerk_x = tensor[:, 9]

        min_ax = np.min(ax)
        max_ax = np.max(ax)
        max_ay = np.max(np.abs(ay))
        max_speed = np.max(speed)
        max_jerk = np.max(np.abs(jerk_x))

        probs = np.zeros(len(self.classes), dtype=np.float32)

        if min_ax < settings.HARSH_BRAKE_ACCEL_THRESHOLD and np.mean(brake) > 0.3:
            probs[self.class_to_idx["HARSH_BRAKE"]] = 0.95
            return ManeuverType.HARSH_BRAKE, 0.95, probs

        elif max_ax > settings.AGGRESSIVE_ACCEL_THRESHOLD and max_jerk > settings.AGGRESSIVE_ACCEL_JERK_THRESHOLD:
            probs[self.class_to_idx["AGGRESSIVE_ACCEL"]] = 0.90
            return ManeuverType.AGGRESSIVE_ACCEL, 0.90, probs

        elif max_ay > settings.SHARP_TURN_LATERAL_ACCEL_THRESHOLD:
            probs[self.class_to_idx["SHARP_TURN"]] = 0.88
            return ManeuverType.SHARP_TURN, 0.88, probs

        elif max_speed > settings.OVERSPEED_SPEED_KMH_THRESHOLD:
            probs[self.class_to_idx["OVERSPEED"]] = 0.92
            return ManeuverType.OVERSPEED, 0.92, probs

        else:
            probs[self.class_to_idx["NORMAL"]] = 0.98
            return ManeuverType.NORMAL, 0.98, probs
