"""
End-to-end tests for the 2-Wheeler Elespa v2 Simulator, Sequence Slicer,
PyTorch Conv1D+Bi-LSTM Model, and FastAPI Elespa Ingestion Endpoints.
"""

import os
import numpy as np
import pytest
from httpx import ASGITransport, AsyncClient

from src.api.main import app
from src.contracts.elespa_codec import encode_usb_hex
from src.contracts.elespa_schema import HeaderFlags, SourceId
from src.contracts.telemetry_schema import ManeuverType
from src.data.window_slicer import ElespaSequenceSlicer
from src.models.bilstm_classifier import BiLSTMSequenceClassifier
from src.simulation.two_wheeler_simulator import TwoWheelerElespaSimulator


def test_two_wheeler_lean_and_braking_physics():
    sim = TwoWheelerElespaSimulator(random_seed=7)

    # Sharp turn must create significant roll lean angle
    turn_frames = [sim.step_window(ManeuverType.SHARP_TURN) for _ in range(6)]
    max_abs_roll = max(abs(f.dynamics.rollDeg.mean) for f in turn_frames)
    assert max_abs_roll > 15.0

    # Harsh braking must create negative longitudinal accel, kBrake motor state, and nose-dive pitch
    brake_frames = [sim.step_window(ManeuverType.HARSH_BRAKE) for _ in range(6)]
    min_lacc = min(f.dynamics.longAccelMss.mean for f in brake_frames)
    assert min_lacc < -3.5
    assert brake_frames[-1].motor.state == 5  # MotorState.kBrake
    assert brake_frames[-1].flags & HeaderFlags.kFlagSimulated


def test_two_wheeler_pothole_isolation():
    sim = TwoWheelerElespaSimulator(random_seed=11)
    slicer = ElespaSequenceSlicer(seq_steps=15, stride_steps=5)
    frames = []
    for i in range(20):
        frames.append(sim.step_window(ManeuverType.NORMAL, inject_pothole=(i == 10)))

    windows = list(slicer.slice_frames(frames))
    assert len(windows) >= 1
    tensor, wf, gt = windows[0]
    assert tensor.shape == (15, 24)
    assert wf.is_pothole_shock is True
    assert gt == "NORMAL"


@pytest.mark.asyncio
async def test_elespa_api_frame_and_wire_decode():
    sim = TwoWheelerElespaSimulator(trip_id="TRIP-2W-API-TEST", random_seed=19)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Test USB-HEX wire decoding endpoint
        fr0 = sim.step_window(ManeuverType.NORMAL)
        hex_line = encode_usb_hex(fr0.dynamics, sequence=1, uptime_ms=fr0.uptime_ms, source=SourceId.kSensorGroup1)
        res_dec = await ac.post("/api/v1/elespa/decode-wire", json={"wire_format": "usb_hex", "data": hex_line})
        assert res_dec.status_code == 200
        assert res_dec.json()["header"]["type"] == 0x12

        # Stream 16 frames to trigger a 15-step window evaluation
        frames = [sim.step_window(ManeuverType.HARSH_BRAKE if i >= 8 else ManeuverType.NORMAL).model_dump(mode="json") for i in range(16)]
        res_batch = await ac.post("/api/v1/elespa/batch", json=frames)
        assert res_batch.status_code == 200
        assert res_batch.json()["windows_evaluated"] >= 1

        res_score = await ac.get("/api/v1/trips/TRIP-2W-API-TEST/score")
        assert res_score.status_code == 200
        assert "max_lean_angle_deg" in res_score.json()
        assert "pothole_shocks_rejected" in res_score.json()

        res_pdf = await ac.get("/api/v1/trips/TRIP-2W-API-TEST/report.pdf")
        assert res_pdf.status_code == 200
        assert res_pdf.headers["content-type"] == "application/pdf"

        res_dash = await ac.get("/dashboard/")
        assert res_dash.status_code == 200
        assert "2-Wheeler" in res_dash.text


def test_trained_pytorch_bilstm_inference():
    """Verify trained PyTorch Conv1D+BiLSTM checkpoint loads and classifies 2W maneuvers."""
    clf = BiLSTMSequenceClassifier()
    assert clf.is_trained is True

    sim = TwoWheelerElespaSimulator(random_seed=99)
    slicer = ElespaSequenceSlicer()
    frames = [sim.step_window(ManeuverType.SHARP_TURN) for _ in range(16)]
    windows = list(slicer.slice_frames(frames))
    tensor, _, _ = windows[0]

    maneuver, conf, probs = clf.predict(tensor)
    assert maneuver == ManeuverType.SHARP_TURN
    assert conf > 0.7
    assert abs(float(np.sum(probs)) - 1.0) < 1e-5
