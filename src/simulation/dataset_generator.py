"""
Large-Scale Synthetic 2-Wheeler Telemetry Dataset Generator (Elespa ERI Schema v2).

Generates 270 diverse trips (~31,800+ sequence windows) across multiple scooter rider
profiles, hill gradients, and partial-motor-link conditions with strict trip_id splitting.
Uses ProcessPoolExecutor for fast multi-core generation.
"""

from concurrent.futures import ProcessPoolExecutor
import json
import os
from typing import Dict, List, Tuple
import numpy as np

from src.contracts.elespa_codec import encode_cobs_frame
from src.contracts.elespa_schema import HeaderFlags, SourceId
from src.data.window_slicer import ElespaSequenceSlicer
from src.simulation.two_wheeler_simulator import TwoWheelerElespaSimulator

PROFILES = ["mixed", "urban", "aggressive", "pothole_city", "calm", "ghat_hills"]


def _simulate_single_trip(args: Tuple[str, int, int, float, int]) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, bytes]:
    split_name, idx, base_seed, duration_sec, seed_offset = args
    profile = PROFILES[idx % len(PROFILES)]
    trip_id = f"TRIP-2W-{split_name.upper()}-{idx + 1:04d}"
    # 15% of trips simulate unestablished Votol EM-30S motor link (PDF Section 3.3)
    motor_active = (idx % 7) != 0

    sim = TwoWheelerElespaSimulator(
        vehicle_id=f"HEV-ACTIVA-{(idx % 6) + 1:02d}",
        trip_id=trip_id,
        random_seed=base_seed + seed_offset + idx,
        motor_link_active=motor_active,
    )
    frames_and_pothole = sim.generate_trip_frames(
        duration_seconds=duration_sec,
        window_ms=200,
        profile=profile,
    )
    frames = [f for f, _ in frames_and_pothole]

    cobs_bytes = b""
    if split_name == "test" and idx == 0:
        chunks = [
            encode_cobs_frame(
                sim.get_identity_packet(),
                sequence=0,
                uptime_ms=0,
                source=SourceId.kEcu,
                flags=int(HeaderFlags.kFlagSimulated),
            )
        ]
        for seq, fr in enumerate(frames[:50], start=1):
            chunks.append(
                encode_cobs_frame(
                    fr.dynamics,
                    sequence=seq,
                    uptime_ms=fr.uptime_ms,
                    source=SourceId.kSensorGroup1,
                    flags=fr.flags,
                )
            )
        cobs_bytes = b"".join(chunks)

    slicer = ElespaSequenceSlicer()
    X_list: List[np.ndarray] = []
    y_list: List[str] = []
    pothole_flags: List[bool] = []
    trip_ids: List[str] = []

    for tensor, w_feat, gt in slicer.slice_frames(frames):
        if gt is not None:
            X_list.append(tensor)
            y_list.append(gt)
            pothole_flags.append(w_feat.is_pothole_shock)
            trip_ids.append(trip_id)

    return (
        np.stack(X_list, axis=0).astype(np.float32),
        np.array(y_list),
        np.array(pothole_flags, dtype=bool),
        np.array(trip_ids),
        cobs_bytes,
    )


def generate_synthetic_datasets(
    output_dir: str = "./data/synthetic",
    n_train_trips: int = 200,
    n_val_trips: int = 35,
    n_test_trips: int = 35,
    trip_duration_sec: float = 120.0,
    base_seed: int = 42,
) -> Dict[str, object]:
    """
    Generate large-scale train/val/test window tensor datasets partitioned strictly by trip_id.
    """
    os.makedirs(output_dir, exist_ok=True)
    splits = {
        "train": (n_train_trips, 0),
        "val": (n_val_trips, 10000),
        "test": (n_test_trips, 20000),
    }

    summary: Dict[str, object] = {}
    max_workers = max(1, min(os.cpu_count() or 4, 8))

    for split_name, (n_trips, seed_offset) in splits.items():
        tasks = [
            (split_name, idx, base_seed, trip_duration_sec, seed_offset)
            for idx in range(n_trips)
        ]

        with ProcessPoolExecutor(max_workers=max_workers) as pool:
            results = list(pool.map(_simulate_single_trip, tasks))

        X_arr = np.concatenate([r[0] for r in results], axis=0)
        y_arr = np.concatenate([r[1] for r in results], axis=0)
        pothole_arr = np.concatenate([r[2] for r in results], axis=0)
        trips_arr = np.concatenate([r[3] for r in results], axis=0)

        for r in results:
            if r[4]:
                with open(os.path.join(output_dir, "sample_elespa_2w_capture.bin"), "wb") as bf:
                    bf.write(r[4])

        out_path = os.path.join(output_dir, f"elespa_2w_{split_name}.npz")
        np.savez_compressed(
            out_path,
            X=X_arr,
            y=y_arr,
            is_pothole=pothole_arr,
            trip_ids=trips_arr,
        )

        unique, counts = np.unique(y_arr, return_counts=True)
        summary[split_name] = {
            "path": out_path,
            "num_trips": n_trips,
            "num_windows": int(len(X_arr)),
            "tensor_shape": list(X_arr.shape),
            "pothole_windows": int(np.sum(pothole_arr)),
            "class_distribution": {str(k): int(v) for k, v in zip(unique, counts)},
        }

    meta_path = os.path.join(output_dir, "dataset_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(summary, mf, indent=2)

    return summary


if __name__ == "__main__":
    stats = generate_synthetic_datasets()
    print(json.dumps(stats, indent=2))
