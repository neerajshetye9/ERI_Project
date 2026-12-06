"""
Automated Moving 2-Wheeler Simulation Daemon (Elespa ERI Schema v2).

Continuously runs a scripted 2-wheeler driving route (cruising, launches,
sharp leans/swerves, harsh braking, potholes, hills, and traffic proximity)
and streams FusedElespaFrame packets at 5 Hz (200 ms Dynamics StatBlocks)
to the FastAPI backend for live PyTorch Bi-LSTM inference & 3D WebGL display.
"""

import asyncio
import math
import os
import time
import httpx

from src.contracts.telemetry_schema import ManeuverType
from src.simulation.two_wheeler_simulator import TwoWheelerElespaSimulator

BACKEND_API_URL = os.environ.get("BACKEND_API_URL", "http://127.0.0.1:8000")


async def run_simulation_daemon(
    duration_minutes: float = 60.0,
    vehicle_id: str = "HEV-ACTIVA-0401",
    trip_id: str = "TRIP-2W-LIVE",
) -> None:
    """Stream live 2-wheeler Elespa v2 telemetry frames to backend."""
    print(f"[2W SIM DAEMON] Streaming Elespa v2 telemetry to {BACKEND_API_URL} (trip={trip_id})...")
    sim = TwoWheelerElespaSimulator(vehicle_id=vehicle_id, trip_id=trip_id, random_seed=101)

    # 60-second repeating urban + highway 2-wheeler test circuit
    maneuvers = [
        (6.0, 9.5, ManeuverType.AGGRESSIVE_ACCEL),
        (14.0, 17.5, ManeuverType.SHARP_TURN),
        (23.0, 23.4, "POTHOLE"),
        (28.0, 31.5, ManeuverType.HARSH_BRAKE),
        (37.0, 40.5, ManeuverType.SHARP_TURN),
        (45.0, 52.0, ManeuverType.OVERSPEED),
        (54.0, 56.5, ManeuverType.HARSH_BRAKE),
    ]

    window_ms = 200
    step_sec = window_ms / 1000.0

    async with httpx.AsyncClient(timeout=5.0) as client:
        start_time = time.time()
        elapsed = 0.0

        while elapsed < (duration_minutes * 60.0):
            loop_sec = elapsed % 60.0
            active_m = ManeuverType.NORMAL
            pothole = False

            for m_start, m_end, m_type in maneuvers:
                if m_start <= loop_sec <= m_end:
                    if m_type == "POTHOLE":
                        pothole = True
                    else:
                        active_m = m_type
                    break

            incline = 4.0 * math.sin(elapsed / 20.0)
            prox = 850 if 18.0 <= loop_sec <= 21.0 else None

            frame = sim.step_window(
                target_maneuver=active_m,
                window_ms=window_ms,
                inject_pothole=pothole,
                incline_pct=incline,
                proximity_mm=prox,
            )

            try:
                await client.post(
                    f"{BACKEND_API_URL}/api/v1/elespa/frame",
                    json=frame.model_dump(mode="json"),
                )
            except Exception:
                pass

            await asyncio.sleep(step_sec)
            elapsed = time.time() - start_time


if __name__ == "__main__":
    asyncio.run(run_simulation_daemon())
