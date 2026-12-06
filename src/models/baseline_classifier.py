"""
Baseline Machine Learning Classifier (Random Forest)
Trained on statistical features derived from temporal sliding windows (supports
both 24-channel Elespa v2 StatBlock windows and legacy 10-channel windows).
"""

import os
from typing import Dict, List, Optional, Tuple
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.preprocessing import RobustScaler

from src.config import settings
from src.contracts.telemetry_schema import ManeuverType

DEFAULT_RF_PATH = "./models/baseline/rf_model.joblib"


class BaselineWindowClassifier:
    """Random Forest classifier on summary statistical time-series window features."""

    def __init__(
        self,
        random_state: int = settings.RANDOM_SEED,
        model_path: Optional[str] = DEFAULT_RF_PATH,
    ):
        self.classes = settings.MANEUVER_CLASSES
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.idx_to_class = {idx: name for idx, name in enumerate(self.classes)}

        self.scaler = RobustScaler()
        self.model = RandomForestClassifier(
            n_estimators=200,
            max_depth=16,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        )
        self.is_fitted = False
        self.expected_channels: Optional[int] = None

        if model_path and os.path.exists(model_path):
            self.load(model_path)

    @staticmethod
    def extract_features_from_tensor(tensor: np.ndarray) -> np.ndarray:
        """
        Extract summary statistical features from a single [T, C] window tensor.
        Returns 1D feature vector of shape [5*C + 2].
        """
        means = np.mean(tensor, axis=0)
        stds = np.std(tensor, axis=0)
        mins = np.min(tensor, axis=0)
        maxs = np.max(tensor, axis=0)
        ranges = maxs - mins

        if tensor.shape[1] >= 24:
            # Elespa v2 2-wheeler tensor: peak jerk (col 16), peak abs roll (col 9)
            peak_jerk = float(np.max(np.abs(tensor[:, 16])))
            peak_lat_or_roll = float(np.max(tensor[:, 9]))
        else:
            # Legacy 10-channel tensor: jerk_x (col 9), ay (col 1)
            peak_jerk = float(np.max(np.abs(tensor[:, 9])))
            peak_lat_or_roll = float(np.max(np.abs(tensor[:, 1])))

        return np.concatenate([
            means, stds, mins, maxs, ranges,
            np.array([peak_jerk, peak_lat_or_roll], dtype=np.float32),
        ])

    def fit(self, X_tensors: List[np.ndarray] | np.ndarray, y_labels: List[str] | np.ndarray) -> Dict[str, float]:
        """Fit model on window tensors [N, T, C] and string labels."""
        X_feats = np.array([self.extract_features_from_tensor(t) for t in X_tensors])
        y_indices = np.array([self.class_to_idx.get(str(l), 0) for l in y_labels])

        X_scaled = self.scaler.fit_transform(X_feats)
        self.model.fit(X_scaled, y_indices)
        self.is_fitted = True
        self.expected_channels = int(X_tensors[0].shape[1])

        y_pred = self.model.predict(X_scaled)
        macro_f1 = f1_score(y_indices, y_pred, average="macro", zero_division=0)
        return {"train_macro_f1": float(macro_f1)}

    def save(self, model_path: str = DEFAULT_RF_PATH) -> None:
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        joblib.dump(
            {
                "model": self.model,
                "scaler": self.scaler,
                "classes": self.classes,
                "expected_channels": self.expected_channels,
            },
            model_path,
        )

    def load(self, model_path: str = DEFAULT_RF_PATH) -> None:
        payload = joblib.load(model_path)
        self.model = payload["model"]
        self.scaler = payload["scaler"]
        self.classes = payload.get("classes", settings.MANEUVER_CLASSES)
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.idx_to_class = {idx: name for idx, name in enumerate(self.classes)}
        self.expected_channels = payload.get("expected_channels")
        self.is_fitted = True

    def predict_window(self, tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """
        Predict maneuver class, confidence, and full probability vector for a single window.
        """
        if not self.is_fitted or (
            self.expected_channels is not None and tensor.shape[1] != self.expected_channels
        ):
            return self._heuristic_fallback(tensor)

        feats = self.extract_features_from_tensor(tensor).reshape(1, -1)
        feats_scaled = self.scaler.transform(feats)
        raw_probs = self.model.predict_proba(feats_scaled)[0]

        # Align probabilities to full class list in case a class was absent during small fits
        probs = np.zeros(len(self.classes), dtype=np.float32)
        for col_i, cls_idx in enumerate(self.model.classes_):
            probs[int(cls_idx)] = float(raw_probs[col_i])

        pred_idx = int(np.argmax(probs))
        confidence = float(probs[pred_idx])
        pred_label = self.idx_to_class.get(pred_idx, "NORMAL")
        return ManeuverType(pred_label), confidence, probs

    def _heuristic_fallback(self, tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """Physics-based heuristic arbitrator when model is uninitialized or mismatched."""
        probs = np.zeros(len(self.classes), dtype=np.float32)

        if tensor.shape[1] >= 24:
            min_ax = float(np.min(tensor[:, 14]))
            max_ax = float(np.max(tensor[:, 15]))
            max_roll = float(np.max(tensor[:, 9]))
            max_speed = float(np.max(tensor[:, 12]))
            max_jerk = float(np.max(np.abs(tensor[:, 16])))
            brake_ratio = float(np.mean(tensor[:, 21]))

            if min_ax < settings.HARSH_BRAKE_ACCEL_THRESHOLD and (brake_ratio > 0.2 or max_jerk > 4.0):
                probs[self.class_to_idx["HARSH_BRAKE"]] = 0.94
                return ManeuverType.HARSH_BRAKE, 0.94, probs
            elif max_ax > settings.AGGRESSIVE_ACCEL_THRESHOLD:
                probs[self.class_to_idx["AGGRESSIVE_ACCEL"]] = 0.90
                return ManeuverType.AGGRESSIVE_ACCEL, 0.90, probs
            elif max_roll > settings.SHARP_LEAN_ROLL_DEG_THRESHOLD:
                probs[self.class_to_idx["SHARP_TURN"]] = 0.90
                return ManeuverType.SHARP_TURN, 0.90, probs
            elif max_speed > settings.OVERSPEED_SPEED_KMH_THRESHOLD:
                probs[self.class_to_idx["OVERSPEED"]] = 0.92
                return ManeuverType.OVERSPEED, 0.92, probs
            else:
                probs[self.class_to_idx["NORMAL"]] = 0.97
                return ManeuverType.NORMAL, 0.97, probs

        # Legacy 10-channel fallback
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
