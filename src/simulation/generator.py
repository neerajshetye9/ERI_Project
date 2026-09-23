"""
Kinematic 6-DOF Telemetry Simulator for Connected Hybrid Electric Vehicles.
Generates realistic multi-channel time-series data for testing and benchmarking.
"""

from datetime import datetime, timezone, timedelta
import math
from typing import Generator, List, Optional
import numpy as np
import pandas as pd

from src.contracts.telemetry_schema import ManeuverType, RawTelemetryPacket


class KinematicTelemetrySimulator:
    """Physics-based synthetic vehicle telemetry generator."""

    def __init__(
        self,
        vehicle_id: str = "HEV-SIM-0401",
        trip_id: Optional[str] = None,
        sampling_rate_hz: int = 20,
        random_seed: int = 42,
    ):
        self.vehicle_id = vehicle_id
        now_utc = datetime.now(timezone.utc)
        self.trip_id = trip_id or f"TRIP-{now_utc.strftime('%Y%m%d-%H%M%S')}"
        self.sampling_rate_hz = sampling_rate_hz
        self.dt = 1.0 / sampling_rate_hz
        self.rng = np.random.RandomState(random_seed)
        
        # Internal kinematic state
        self.current_time = now_utc
        self.speed_mps = 11.11  # Initial speed ~ 40 km/h (in m/s)
        self.accel_x = 0.0
        self.accel_y = 0.0
        self.accel_z = 9.81
        self.gyro_x = 0.0
        self.gyro_y = 0.0
        self.gyro_z = 0.0
        self.throttle_pct = 25.0
        self.brake_active = False

    def step(
        self,
        target_maneuver: ManeuverType = ManeuverType.NORMAL,
        inject_pothole: bool = False,
    ) -> RawTelemetryPacket:
        """Advance simulation by one time step (dt) generating a single telemetry packet."""
        self.current_time += timedelta(seconds=self.dt)

        # Baseline noise
        sensor_noise_accel = self.rng.normal(0, 0.15, size=3)
        sensor_noise_gyro = self.rng.normal(0, 0.02, size=3)

        if target_maneuver == ManeuverType.HARSH_BRAKE:
            # Harsh braking: severe negative longitudinal acceleration
            self.brake_active = True
            self.throttle_pct = 0.0
            target_accel_x = self.rng.uniform(-7.0, -5.5)  # -5.5 to -7.0 m/s^2
            self.accel_x = 0.3 * self.accel_x + 0.7 * target_accel_x
            self.accel_y = self.rng.normal(0, 0.3)
            # Pitch down during braking
            self.gyro_y = -0.15 + sensor_noise_gyro[1]
            self.gyro_z = sensor_noise_gyro[2]
            self.speed_mps = max(0.0, self.speed_mps + self.accel_x * self.dt)

        elif target_maneuver == ManeuverType.AGGRESSIVE_ACCEL:
            # Aggressive acceleration: sudden throttle smash
            self.brake_active = False
            self.throttle_pct = self.rng.uniform(85.0, 100.0)
            target_accel_x = self.rng.uniform(3.8, 5.2)  # +3.8 to +5.2 m/s^2
            self.accel_x = 0.3 * self.accel_x + 0.7 * target_accel_x
            self.accel_y = self.rng.normal(0, 0.2)
            # Pitch up during takeoff
            self.gyro_y = 0.12 + sensor_noise_gyro[1]
            self.gyro_z = sensor_noise_gyro[2]
            self.speed_mps = min(45.0, self.speed_mps + self.accel_x * self.dt)

        elif target_maneuver == ManeuverType.SHARP_TURN:
            # Sharp swerve / high-speed cornering
            self.brake_active = False
            self.throttle_pct = 35.0
            self.accel_x = self.rng.normal(0, 0.3)
            target_accel_y = self.rng.uniform(4.2, 5.8) * self.rng.choice([-1.0, 1.0])
            self.accel_y = 0.3 * self.accel_y + 0.7 * target_accel_y
            # Roll and yaw during turn
            self.gyro_x = (self.accel_y / 9.81) * 0.4
            self.gyro_z = (self.accel_y / max(self.speed_mps, 1.0)) * 0.8
            self.speed_mps = max(5.0, self.speed_mps + self.accel_x * self.dt)

        elif target_maneuver == ManeuverType.OVERSPEED:
            # Sustained high speed
            self.brake_active = False
            self.throttle_pct = 65.0
            self.accel_x = self.rng.normal(0, 0.15)
            self.accel_y = self.rng.normal(0, 0.2)
            self.gyro_x = sensor_noise_gyro[0]
            self.gyro_y = sensor_noise_gyro[1]
            self.gyro_z = sensor_noise_gyro[2]
            self.speed_mps = self.rng.uniform(22.0, 26.0)  # ~ 80-95 km/h

        else:
            # Normal steady cruising
            self.brake_active = False
            self.throttle_pct = 25.0 + self.rng.uniform(-3.0, 3.0)
            self.accel_x = 0.85 * self.accel_x + 0.15 * self.rng.normal(0, 0.2)
            self.accel_y = 0.85 * self.accel_y + 0.15 * self.rng.normal(0, 0.15)
            self.gyro_x = sensor_noise_gyro[0]
            self.gyro_y = sensor_noise_gyro[1]
            self.gyro_z = sensor_noise_gyro[2]
            # Speed oscillates gently around 40 km/h
            speed_error = 11.11 - self.speed_mps
            self.speed_mps += speed_error * 0.05 * self.dt + self.accel_x * self.dt

        # Vertical axis kinematics: baseline gravity + road texture
        if inject_pothole:
            # Road pothole: transient vertical shock impulse
            self.accel_z = 9.81 + self.rng.uniform(12.0, 18.0) * self.rng.choice([-1.0, 1.0])
        else:
            self.accel_z = 9.81 + sensor_noise_accel[2]

        speed_kmh = self.speed_mps * 3.6

        return RawTelemetryPacket(
            timestamp=self.current_time,
            vehicle_id=self.vehicle_id,
            trip_id=self.trip_id,
            accel_x=float(self.accel_x + sensor_noise_accel[0]),
            accel_y=float(self.accel_y + sensor_noise_accel[1]),
            accel_z=float(self.accel_z),
            gyro_x=float(self.gyro_x + sensor_noise_gyro[0]),
            gyro_y=float(self.gyro_y + sensor_noise_gyro[1]),
            gyro_z=float(self.gyro_z + sensor_noise_gyro[2]),
            speed_kmh=float(round(speed_kmh, 2)),
            brake_active=self.brake_active,
            throttle_pct=float(round(self.throttle_pct, 1)),
        )

    def generate_trip(
        self,
        duration_seconds: float = 60.0,
        maneuver_schedule: Optional[List[tuple]] = None,
    ) -> pd.DataFrame:
        """
        Generate a complete simulated driving trip DataFrame.
        maneuver_schedule: List of (start_sec, end_sec, ManeuverType) tuples.
        """
        total_steps = int(duration_seconds * self.sampling_rate_hz)
        schedule = maneuver_schedule or [
            (5.0, 8.0, ManeuverType.AGGRESSIVE_ACCEL),
            (15.0, 18.0, ManeuverType.SHARP_TURN),
            (25.0, 28.0, ManeuverType.HARSH_BRAKE),
            (35.0, 35.2, "POTHOLE"),
            (42.0, 50.0, ManeuverType.OVERSPEED),
        ]

        packets: List[dict] = []
        for step_idx in range(total_steps):
            current_sec = step_idx * self.dt
            active_maneuver = ManeuverType.NORMAL
            pothole = False

            for start, end, m_type in schedule:
                if start <= current_sec <= end:
                    if m_type == "POTHOLE":
                        pothole = True
                    else:
                        active_maneuver = m_type
                    break

            packet = self.step(target_maneuver=active_maneuver, inject_pothole=pothole)
            packet_dict = packet.model_dump()
            packet_dict["ground_truth_label"] = active_maneuver.value if not pothole else "POTHOLE"
            packets.append(packet_dict)

        df = pd.DataFrame(packets)
        return df
