"""
Deep Learning Sequence Classifier (PyTorch): Conv1D + Bidirectional LSTM + Attention.

Processes multi-channel 2-wheeler Elespa v2 StatBlock windows [Batch, 15 steps, 24 channels].
Automatically loads trained checkpoint and RobustScaler if available on disk.
"""

import os
from typing import List, Optional, Tuple
import joblib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from src.config import settings
from src.contracts.telemetry_schema import ManeuverType
from src.models.baseline_classifier import BaselineWindowClassifier

DEFAULT_BILSTM_PATH = "./models/deep_learning/bilstm_2w.pt"
DEFAULT_SCALER_PATH = "./models/scaler/robust_scaler.joblib"


class Conv1DBiLSTMAttention(nn.Module):
    """Hybrid 1D-CNN + 2-layer Bidirectional LSTM + Temporal Attention Network."""

    def __init__(
        self,
        input_dim: int = settings.ELESPA_FEATURE_DIM,
        conv_channels: int = 64,
        hidden_dim: int = 64,
        num_layers: int = 2,
        num_classes: int = len(settings.MANEUVER_CLASSES),
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        self.conv1 = nn.Conv1d(input_dim, conv_channels, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm1d(conv_channels)
        self.drop_conv = nn.Dropout(dropout * 0.75)

        self.lstm = nn.LSTM(
            input_size=conv_channels,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        lstm_out_dim = hidden_dim * 2
        self.attn_proj = nn.Linear(lstm_out_dim, lstm_out_dim // 2)
        self.attn_score = nn.Linear(lstm_out_dim // 2, 1)

        self.classifier = nn.Sequential(
            nn.Linear(lstm_out_dim, 64),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(64, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: [Batch, SeqLen, InputDim]
        Returns:
            logits: [Batch, NumClasses]
        """
        # Conv1D expects [Batch, Channels, SeqLen]
        z = x.transpose(1, 2)
        z = F.gelu(self.bn1(self.conv1(z)))
        z = self.drop_conv(z)
        z = z.transpose(1, 2)  # [Batch, SeqLen, conv_channels]

        lstm_out, _ = self.lstm(z)  # [Batch, SeqLen, 2*hidden_dim]

        # Additive temporal attention pooling
        attn_weights = F.softmax(
            self.attn_score(torch.tanh(self.attn_proj(lstm_out))),
            dim=1,
        )  # [Batch, SeqLen, 1]
        context = torch.sum(attn_weights * lstm_out, dim=1)  # [Batch, 2*hidden_dim]
        return self.classifier(context)


class BiLSTMSequenceClassifier:
    """
    Inference and training wrapper around Conv1DBiLSTMAttention.
    Supports trained PyTorch inference for Elespa v2 tensors [T, 24] and
    gracefully falls back to BaselineWindowClassifier for legacy [T, 10] tensors.
    """

    def __init__(
        self,
        input_dim: int = settings.ELESPA_FEATURE_DIM,
        hidden_dim: int = 64,
        num_classes: int = len(settings.MANEUVER_CLASSES),
        model_path: Optional[str] = DEFAULT_BILSTM_PATH,
        scaler_path: Optional[str] = DEFAULT_SCALER_PATH,
    ):
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes
        self.classes = settings.MANEUVER_CLASSES
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.idx_to_class = {idx: name for idx, name in enumerate(self.classes)}

        self.device = torch.device("cpu")
        self.net: Optional[Conv1DBiLSTMAttention] = None
        self.scaler = None
        self.is_trained = False

        # Fallback for legacy 10-channel unit tests or untrained initialization
        self.fallback = BaselineWindowClassifier(model_path=None)

        if model_path and scaler_path and os.path.exists(model_path) and os.path.exists(scaler_path):
            self.load(model_path, scaler_path)

    def load(
        self,
        model_path: str = DEFAULT_BILSTM_PATH,
        scaler_path: str = DEFAULT_SCALER_PATH,
    ) -> None:
        """Load trained PyTorch weights and RobustScaler."""
        ckpt = torch.load(model_path, map_location=self.device, weights_only=True)
        in_dim = int(ckpt.get("input_dim", self.input_dim))
        hid_dim = int(ckpt.get("hidden_dim", self.hidden_dim))
        n_cls = int(ckpt.get("num_classes", self.num_classes))

        self.input_dim = in_dim
        self.hidden_dim = hid_dim
        self.num_classes = n_cls

        self.net = Conv1DBiLSTMAttention(
            input_dim=in_dim,
            hidden_dim=hid_dim,
            num_classes=n_cls,
        ).to(self.device)
        self.net.load_state_dict(ckpt["state_dict"])
        self.net.eval()

        self.scaler = joblib.load(scaler_path)
        self.is_trained = True

    def _scale_tensor(self, tensor: np.ndarray) -> np.ndarray:
        """Apply RobustScaler channel-wise to [T, C] or [B, T, C]."""
        if self.scaler is None:
            return tensor.astype(np.float32)
        if tensor.ndim == 2:
            t, c = tensor.shape
            return self.scaler.transform(tensor.reshape(-1, c)).reshape(t, c).astype(np.float32)
        b, t, c = tensor.shape
        return self.scaler.transform(tensor.reshape(-1, c)).reshape(b, t, c).astype(np.float32)

    @torch.inference_mode()
    def predict(self, window_tensor: np.ndarray) -> Tuple[ManeuverType, float, np.ndarray]:
        """
        Inference on a single window tensor [T, C].
        Returns (predicted_maneuver, confidence, class_probabilities).
        """
        if not self.is_trained or self.net is None or window_tensor.shape[1] != self.input_dim:
            return self.fallback.predict_window(window_tensor)

        scaled = self._scale_tensor(window_tensor)
        x = torch.from_numpy(scaled).unsqueeze(0).to(self.device)
        logits = self.net(x)
        probs = F.softmax(logits, dim=-1).squeeze(0).cpu().numpy().astype(np.float32)

        pred_idx = int(np.argmax(probs))
        confidence = float(probs[pred_idx])
        pred_label = self.idx_to_class.get(pred_idx, "NORMAL")
        return ManeuverType(pred_label), confidence, probs

    @torch.inference_mode()
    def predict_batch(self, tensors: List[np.ndarray] | np.ndarray) -> List[Tuple[ManeuverType, float]]:
        """Batch inference across multiple temporal window tensors."""
        if not self.is_trained or self.net is None:
            return [self.predict(t)[:2] for t in tensors]

        arr = np.stack(tensors, axis=0) if isinstance(tensors, list) else tensors
        if arr.shape[2] != self.input_dim:
            return [self.predict(t)[:2] for t in arr]

        scaled = self._scale_tensor(arr)
        x = torch.from_numpy(scaled).to(self.device)
        logits = self.net(x)
        probs = F.softmax(logits, dim=-1).cpu().numpy()

        results: List[Tuple[ManeuverType, float]] = []
        for row in probs:
            idx = int(np.argmax(row))
            results.append((ManeuverType(self.idx_to_class[idx]), float(row[idx])))
        return results
