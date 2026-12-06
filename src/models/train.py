"""
End-to-End Training & Evaluation Pipeline for 2-Wheeler Rider Behaviour AI Models.

Trains:
1. RobustScaler on synthetic Elespa v2 training windows (zero trip leakage)
2. Random Forest baseline classifier (models/baseline/rf_model.joblib)
3. PyTorch Conv1D + Bi-LSTM + Attention sequence model with Focal Loss (models/deep_learning/bilstm_2w.pt)

Evaluates Macro F1, per-class F1, pothole false-alarm rate, and CPU latency.
"""

import json
import os
import time
from typing import Dict
import joblib
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.preprocessing import RobustScaler
import torch
from torch.utils.data import DataLoader, TensorDataset

from src.config import settings
from src.models.baseline_classifier import BaselineWindowClassifier, DEFAULT_RF_PATH
from src.models.bilstm_classifier import (
    BiLSTMSequenceClassifier,
    Conv1DBiLSTMAttention,
    DEFAULT_BILSTM_PATH,
    DEFAULT_SCALER_PATH,
)
from src.models.losses import TorchFocalLoss
from src.simulation.dataset_generator import generate_synthetic_datasets


def _seed_everything(seed: int) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)


def _compute_alpha_weights(y_indices: np.ndarray, num_classes: int) -> list:
    counts = np.bincount(y_indices, minlength=num_classes).astype(np.float32)
    counts = np.maximum(counts, 1.0)
    inv = 1.0 / np.sqrt(counts)
    normed = inv / np.sum(inv)
    return normed.tolist()


def train_and_evaluate(
    data_dir: str = "./data/synthetic",
    epochs: int = 25,
    batch_size: int = 128,
    lr: float = 2e-3,
) -> Dict[str, object]:
    _seed_everything(settings.RANDOM_SEED)

    train_npz = os.path.join(data_dir, "elespa_2w_train.npz")
    val_npz = os.path.join(data_dir, "elespa_2w_val.npz")
    test_npz = os.path.join(data_dir, "elespa_2w_test.npz")

    if not (os.path.exists(train_npz) and os.path.exists(val_npz) and os.path.exists(test_npz)):
        generate_synthetic_datasets(output_dir=data_dir)

    d_train = np.load(train_npz)
    d_val = np.load(val_npz)
    d_test = np.load(test_npz)

    X_train, y_train_str = d_train["X"], d_train["y"]
    X_val, y_val_str = d_val["X"], d_val["y"]
    X_test, y_test_str = d_test["X"], d_test["y"]
    pothole_test = d_test["is_pothole"]

    # Verify zero trip_id leakage
    assert set(d_train["trip_ids"]).isdisjoint(set(d_val["trip_ids"]))
    assert set(d_train["trip_ids"]).isdisjoint(set(d_test["trip_ids"]))
    assert set(d_val["trip_ids"]).isdisjoint(set(d_test["trip_ids"]))

    classes = settings.MANEUVER_CLASSES
    cls_to_idx = {name: i for i, name in enumerate(classes)}
    y_train = np.array([cls_to_idx[str(l)] for l in y_train_str], dtype=np.int64)
    y_val = np.array([cls_to_idx[str(l)] for l in y_val_str], dtype=np.int64)
    y_test = np.array([cls_to_idx[str(l)] for l in y_test_str], dtype=np.int64)

    # 1. Fit & save RobustScaler on training windows
    n_tr, t_len, c_dim = X_train.shape
    scaler = RobustScaler()
    X_train_scaled = scaler.fit_transform(X_train.reshape(-1, c_dim)).reshape(n_tr, t_len, c_dim).astype(np.float32)
    X_val_scaled = scaler.transform(X_val.reshape(-1, c_dim)).reshape(X_val.shape).astype(np.float32)
    X_test_scaled = scaler.transform(X_test.reshape(-1, c_dim)).reshape(X_test.shape).astype(np.float32)

    os.makedirs(os.path.dirname(DEFAULT_SCALER_PATH), exist_ok=True)
    joblib.dump(scaler, DEFAULT_SCALER_PATH)

    # 2. Train & evaluate Random Forest baseline
    rf = BaselineWindowClassifier(model_path=None)
    rf_train_stats = rf.fit(X_train, y_train_str)
    rf.save(DEFAULT_RF_PATH)

    rf_preds = [cls_to_idx[rf.predict_window(w)[0].value] for w in X_test]
    rf_macro_f1 = float(f1_score(y_test, rf_preds, average="macro", zero_division=0))

    # 3. Train PyTorch Conv1D + Bi-LSTM + Attention with Focal Loss
    train_ds = TensorDataset(torch.from_numpy(X_train_scaled), torch.from_numpy(y_train))
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)

    model = Conv1DBiLSTMAttention(
        input_dim=c_dim,
        hidden_dim=64,
        num_layers=2,
        num_classes=len(classes),
        dropout=0.2,
    )
    alpha = _compute_alpha_weights(y_train, len(classes))
    criterion = TorchFocalLoss(gamma=settings.FOCAL_LOSS_GAMMA, alpha=alpha)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_val_f1 = -1.0
    best_state = None

    X_val_t = torch.from_numpy(X_val_scaled)
    for epoch in range(1, epochs + 1):
        model.train()
        epoch_loss = 0.0
        for bx, by in train_loader:
            optimizer.zero_grad()
            logits = model(bx)
            loss = criterion(logits, by)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            epoch_loss += float(loss.item()) * len(bx)
        scheduler.step()

        model.eval()
        with torch.inference_mode():
            val_logits = model(X_val_t)
            val_preds = torch.argmax(val_logits, dim=-1).numpy()
            val_f1 = float(f1_score(y_val, val_preds, average="macro", zero_division=0))

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    os.makedirs(os.path.dirname(DEFAULT_BILSTM_PATH), exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "input_dim": c_dim,
            "hidden_dim": 64,
            "num_classes": len(classes),
            "classes": classes,
        },
        DEFAULT_BILSTM_PATH,
    )

    # 4. Evaluate saved Bi-LSTM wrapper end-to-end on held-out test trips
    clf = BiLSTMSequenceClassifier(
        input_dim=c_dim,
        model_path=DEFAULT_BILSTM_PATH,
        scaler_path=DEFAULT_SCALER_PATH,
    )

    latencies_ms = []
    dl_preds = []
    for w in X_test:
        t0 = time.perf_counter()
        m_type, _, probs = clf.predict(w)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        dl_preds.append(cls_to_idx[m_type.value])

    dl_preds_arr = np.array(dl_preds)
    dl_macro_f1 = float(f1_score(y_test, dl_preds_arr, average="macro", zero_division=0))

    # Pothole false alarm rate (pothole windows labeled NORMAL that were falsely flagged)
    pothole_mask = pothole_test & (y_test == cls_to_idx["NORMAL"])
    if np.any(pothole_mask):
        pothole_fa_rate = float(np.mean(dl_preds_arr[pothole_mask] != cls_to_idx["NORMAL"]))
    else:
        pothole_fa_rate = 0.0

    # Normal driving false alarm rate
    normal_mask = y_test == cls_to_idx["NORMAL"]
    normal_fa_rate = float(np.mean(dl_preds_arr[normal_mask] != cls_to_idx["NORMAL"])) if np.any(normal_mask) else 0.0

    cls_report = classification_report(
        y_test,
        dl_preds_arr,
        target_names=classes,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_test, dl_preds_arr).tolist()

    report = {
        "dataset": {
            "train_windows": int(len(X_train)),
            "val_windows": int(len(X_val)),
            "test_windows": int(len(X_test)),
            "sequence_shape": [t_len, c_dim],
            "zero_trip_leakage": True,
        },
        "random_forest_baseline": {
            **rf_train_stats,
            "test_macro_f1": round(rf_macro_f1, 4),
            "artifact": DEFAULT_RF_PATH,
        },
        "pytorch_bilstm": {
            "best_val_macro_f1": round(best_val_f1, 4),
            "test_macro_f1": round(dl_macro_f1, 4),
            "pothole_false_alarm_rate": round(pothole_fa_rate, 4),
            "normal_false_alarm_rate": round(normal_fa_rate, 4),
            "mean_inference_ms": round(float(np.mean(latencies_ms)), 3),
            "p95_inference_ms": round(float(np.percentile(latencies_ms, 95)), 3),
            "artifact": DEFAULT_BILSTM_PATH,
            "classification_report": cls_report,
            "confusion_matrix": cm,
        },
    }

    os.makedirs("./reports", exist_ok=True)
    with open("./reports/model_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    summary = train_and_evaluate()
    print(json.dumps(summary, indent=2))
