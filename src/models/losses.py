"""
Focal Loss implementation (NumPy & PyTorch) for handling severe class imbalance
in 2-wheeler telematics maneuver recognition.
"""

from typing import List, Optional
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class FocalLoss:
    """
    Multi-class Focal Loss (NumPy):
    FL(p_t) = -alpha_t * (1 - p_t)^gamma * log(p_t)
    """

    def __init__(
        self,
        gamma: float = 2.0,
        alpha: Optional[List[float]] = None,
    ):
        self.gamma = gamma
        self.alpha = np.array(alpha, dtype=np.float32) if alpha else None

    def compute_loss_numpy(
        self,
        y_true_indices: np.ndarray,
        y_pred_probs: np.ndarray,
        epsilon: float = 1e-7,
    ) -> float:
        """
        Compute focal loss on numpy arrays.
        y_true_indices: 1D array of ground truth class indices [N]
        y_pred_probs: 2D array of softmax probabilities [N, K]
        """
        n_samples = len(y_true_indices)
        if n_samples == 0:
            return 0.0

        probs_clipped = np.clip(y_pred_probs, epsilon, 1.0 - epsilon)
        rows = np.arange(n_samples)
        p_t = probs_clipped[rows, y_true_indices]
        modulating_factor = (1.0 - p_t) ** self.gamma
        focal_loss = -modulating_factor * np.log(p_t)

        if self.alpha is not None:
            alpha_factors = self.alpha[y_true_indices]
            focal_loss *= alpha_factors

        return float(np.mean(focal_loss))


class TorchFocalLoss(nn.Module):
    """Differentiable PyTorch Multi-Class Focal Loss over raw logits."""

    def __init__(
        self,
        gamma: float = 2.0,
        alpha: Optional[List[float]] = None,
    ) -> None:
        super().__init__()
        self.gamma = gamma
        if alpha is not None:
            self.register_buffer("alpha", torch.tensor(alpha, dtype=torch.float32))
        else:
            self.alpha = None

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        ce_loss = F.cross_entropy(logits, targets, reduction="none")
        p_t = torch.exp(-ce_loss)
        focal = ((1.0 - p_t) ** self.gamma) * ce_loss
        if self.alpha is not None:
            alpha_t = self.alpha[targets]
            focal = focal * alpha_t
        return focal.mean()
