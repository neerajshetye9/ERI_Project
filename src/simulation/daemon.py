"""
Simulation Daemon Service for CSE-AI-04.
Streams realistic vehicle telemetry into the FastAPI backend service.
"""

import asyncio
import os
import time
from typing import Optional
import httpx

from src.contracts.telemetry_schema import ManeuverType
from src.simulation.generator import KinematicTelemetrySimulator

BACKEND_API_URL = os.environ.get("BACKEND_API_URL", "http://localhost:8000")


async def run_simulation_daemon(
    duration_minutes: float = 60.0,
    vehicle_id: str = "HEV-SIM-0401",
    trip_id: str = "TRIP-LIVE-DEMO",
):
    """Continuously stream simulated driving packets to backend ingestion endpoint."""
    print(f"[SIM DAEMON] Starting telemetry stream to {BACKEND_API_URL}...")
    sim = KinematicTelemetrySimulator(vehicle_id=vehicle_id, trip_id=trip_id)
    
    # Maneuver schedule cycle (seconds)
    maneuvers = [
        (10, 14, ManeuverType.AGGRESSIVE_ACCEL),
        (25, 29, ManeuverType.SHARP_TURN),
        (45, 49, ManeuverType.HARSH_BRAKE),
        (65, 75, ManeuverType.OVERSPEED),
    ]

    async with httpx.AsyncClient(timeout=5.0) as client:
        start_time = time.time()
        elapsed = 0.0

        while elapsed < (duration_minutes * 60):
            loop_sec = elapsed % 90  # Repeat a 90-second driving scenario
            active_m = ManeuverType.NORMAL

            for m_start, m_end, m_type in maneuvers:
                if m_start <= loop_sec <= m_end:
                    active_m = m_type
                    break

            packet = sim.step(target_maneuver=active_m)
            
            try:
                # Transmit packet to backend API
                await client.post(
                    f"{BACKEND_API_URL}/api/v1/telemetry/packet",
                    json=packet.model_dump(mode="json"),
                )
            except Exception as e:
                # Backend might still be starting up
                pass

            # Sleep dt (20 Hz = 50ms)
            await asyncio.sleep(sim.dt)
            elapsed = time.time() - start_time


if __name__ == "__main__":
    asyncio.run(run_simulation_daemon())
