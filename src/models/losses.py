"""
Focal Loss implementation for handling severe class imbalance in telematics data.
Focuses gradient updates on hard, rare maneuvers rather than trivial normal cruising.
"""

from typing import List, Optional
import numpy as np


class FocalLoss:
    """
    Multi-class Focal Loss:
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

        # Clip probabilities to prevent log(0)
        probs_clipped = np.clip(y_pred_probs, epsilon, 1.0 - epsilon)
        
        # Gather predicted probability for the ground-truth class
        rows = np.arange(n_samples)
        p_t = probs_clipped[rows, y_true_indices]

        # Modulating factor (1 - p_t)^gamma
        modulating_factor = (1.0 - p_t) ** self.gamma

        # Focal loss per sample
        focal_loss = -modulating_factor * np.log(p_t)

        # Apply class weights (alpha) if provided
        if self.alpha is not None:
            alpha_factors = self.alpha[y_true_indices]
            focal_loss *= alpha_factors

        return float(np.mean(focal_loss))
