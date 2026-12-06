"""
High-Fidelity 2-Wheeler Scooter Kinematic & Powertrain Simulator (Elespa ERI Schema v2).

Calibrated for a connected hybrid-electric scooter (Honda Activa 6G ECU + Votol EM-30S +
JBD 16S LiFePO4 BMS + MPU6050 IMU + KY-003 Hall sensor + NEO-6M GPS + BMP280 + VL53L0X):
- Realistic scooter speed envelope: 0 to ~84 km/h (PDF typical 0-80 km/h)
- Power-limited scooter launch acceleration: 2.2 to 3.6 m/s^2
- Realistic scooter braking deceleration: -3.9 to -6.0 m/s^2
- Coordinated 2-wheeler lean angle (rollDeg up to +/-32 deg, rollRisk > 26 deg)
- CVT engine RPM curve (1480 idle, 3600-6900 riding)
- KY-003 hall-pulse quantized wheel speed & noisy jerk derivative
- Supports realistic normal variations (brisk stops/starts, gentle turns, hills) and
  partial/unestablished motor link frames (kFlagPartial, StatBlock.absent()).
"""

from collections import deque
from datetime import datetime, timedelta, timezone
import math
from typing import Dict, List, Optional, Tuple
import numpy as np

from src.contracts.elespa_schema import (
    BatteryFields,
    BatteryTelemetry,
    DynamicsFields,
    DynamicsTelemetry,
    EngineFields,
    EngineTelemetry,
    EventFlags,
    FixQuality,
    FuelSystemStatus,
    FusedElespaFrame,
    HeaderFlags,
    IdentityTelemetry,
    MotorFields,
    MotorLink,
    MotorState,
    MotorTelemetry,
    NavigationFields,
    NavigationTelemetry,
    StatBlock,
    StatusEventFields,
    StatusEventTelemetry,
)
from src.contracts.telemetry_schema import ManeuverType
from src.simulation.welford import WelfordStatAccumulator


class TwoWheelerElespaSimulator:
    """Physics-based scooter telemetry generator producing Elespa ERI v2 packets."""

    WHEEL_CIRCUM_M = 1.256  # 10-inch scooter wheel (Section 3.4)
    PULSES_PER_REV = 8  # 8-magnet hall ring (~0.157 m per pulse)
    MAX_SCOOTER_SPEED_MPS = 23.3  # ~84 km/h physical top speed
    ROLL_RISK_THRESHOLD_DEG = 26.0
    PROXIMITY_THRESHOLD_MM = 1200
    GRAVITY_MSS = 9.80665

    def __init__(
        self,
        vehicle_id: str = "HEV-ACTIVA-0401",
        trip_id: Optional[str] = None,
        random_seed: int = 42,
        start_time: Optional[datetime] = None,
        motor_link_active: bool = True,
    ) -> None:
        self.vehicle_id = vehicle_id
        self.start_time = start_time or datetime.now(timezone.utc)
        self.trip_id = trip_id or f"TRIP-2W-{self.start_time.strftime('%Y%m%d-%H%M%S')}"
        self.rng = np.random.RandomState(random_seed)
        self.motor_link_active = motor_link_active

        # Timebases
        self.current_time = self.start_time
        self.uptime_ms = 0
        self.substep_hz = 100
        self.sub_dt = 1.0 / self.substep_hz

        # Scooter Kinematic State
        self.speed_mps = float(self.rng.uniform(7.5, 11.5))  # 27 - 41 km/h initial cruise
        self.long_accel_mss = 0.0
        self.prev_hall_accel_mss = 0.0
        self.hall_accel_mss = 0.0
        self.jerk_msss = 0.0
        self.roll_deg = 0.0
        self.pitch_deg = 0.0
        self.heading_deg = float(self.rng.uniform(0.0, 360.0))
        self.odometer_m = 0.0

        # KY-003 Hall pulse quantization buffer (rolling 100 ms pulse count)
        self._pulse_dist_m = self.WHEEL_CIRCUM_M / self.PULSES_PER_REV
        self._dist_accum_m = 0.0
        self._pulse_ring: deque = deque([0] * 10, maxlen=10)
        self._prev_hall_speed_mps = self.speed_mps

        # Environment & Route (Pune nominal from PDF Section 3.5)
        self.lat_deg = 18.52043
        self.lon_deg = 73.856743
        self.altitude_m = 560.0
        self.incline_pct = 0.0
        self.ambient_temp_c = float(self.rng.uniform(24.0, 34.0))
        self.proximity_mm = 2000
        self.presence_detected = 0

        # Powertrain & Energy State
        self.throttle_pct = 24.0
        self.engine_rpm = 3800.0
        self.motor_state = int(MotorState.kRun)
        self.motor_temp_decic = 420
        self.ctrl_temp_decic = 365
        self.oil_temp_decic = 610
        self.remaining_ah = float(self.rng.uniform(60.0, 92.0))
        self.full_ah = 100.0
        self.pack_volts = 53.4

        # Previous edge-detection state
        self._prev_roll_risk = 0
        self._prev_presence = 0
        self._prev_motor_state = int(MotorState.kRun)

        # Latest 1 Hz subsystem accumulators
        self._engine_acc = {k: WelfordStatAccumulator() for k in ("rpm", "thr", "map", "tim", "load")}
        self._motor_acc = {k: WelfordStatAccumulator() for k in ("rpm", "cur", "trq", "thr")}
        self._nav_acc = {k: WelfordStatAccumulator() for k in ("gps_spd", "ecu_spd")}
        self._bat_cur_acc = WelfordStatAccumulator()
        self._last_1hz_ms = -1000
        self._latest_engine: Optional[EngineTelemetry] = None
        self._latest_motor: Optional[MotorTelemetry] = None
        self._latest_nav: Optional[NavigationTelemetry] = None
        self._latest_bat: Optional[BatteryTelemetry] = None
        self._latest_status: Optional[StatusEventTelemetry] = None

        self.sequences: Dict[str, int] = {"ecu": 0, "bat": 0, "mot": 0, "grp1": 0, "fusion": 0}

    def get_identity_packet(self) -> IdentityTelemetry:
        return IdentityTelemetry(
            vin="ME4KC407NP8000401",
            ecuName="ECM -EngineControl",
            calibrationId="0105411002",
            motorModel="EM-30S",
            batteryCellCount=16,
            motorLinkKind=int(MotorLink.kCan if self.motor_link_active else MotorLink.kUnknown),
            motorBitrate=500000 if self.motor_link_active else 0,
            sensorBoardPresent=1,
        )

    def step_window(
        self,
        target_maneuver: ManeuverType = ManeuverType.NORMAL,
        window_ms: int = 200,
        inject_pothole: bool = False,
        incline_pct: Optional[float] = None,
        proximity_mm: Optional[int] = None,
        normal_cruise_kph: float = 36.0,
        normal_bias_accel: float = 0.0,
        normal_bias_roll: float = 0.0,
    ) -> FusedElespaFrame:
        """
        Advance 2-wheeler scooter physics for `window_ms` (default 200 ms = 20 substeps @ 100 Hz)
        and return a FusedElespaFrame with realistic scooter bounds.
        """
        if incline_pct is not None:
            self.incline_pct = float(np.clip(incline_pct, -15.0, 15.0))
        if proximity_mm is not None:
            self.proximity_mm = int(np.clip(proximity_mm, 30, 2000))
        else:
            self.proximity_mm = int(np.clip(2000 - self.rng.exponential(140.0), 850, 2000))

        self.presence_detected = 1 if self.proximity_mm < self.PROXIMITY_THRESHOLD_MM else 0

        dyn_acc = {
            k: WelfordStatAccumulator()
            for k in ("ax", "ay", "az", "pitch", "roll", "tilt", "wspd", "lacc", "jerk")
        }

        n_substeps = max(2, int(round((window_ms / 1000.0) * self.substep_hz)))
        target_roll_sign = float(self.rng.choice([-1.0, 1.0]))
        target_roll_mag = (
            float(self.rng.uniform(20.0, 32.0))
            if target_maneuver == ManeuverType.SHARP_TURN
            else 0.0
        )

        for step_i in range(n_substeps):
            self.uptime_ms += int(round(self.sub_dt * 1000))
            self.current_time += timedelta(seconds=self.sub_dt)
            self.prev_hall_accel_mss = self.hall_accel_mss

            if target_maneuver == ManeuverType.HARSH_BRAKE:
                # Scooter emergency / harsh braking (-4.0 to -6.0 m/s^2)
                target_acc = float(self.rng.uniform(-6.0, -4.0))
                self.throttle_pct = 10.2  # Closed-throttle rest (PDF Section 3.2)
                self.motor_state = int(MotorState.kBrake)
                # Realistic slight instability wobble or trail-brake lean
                target_roll = float(normal_bias_roll * 0.4 + self.rng.normal(0.0, 2.0))

            elif target_maneuver == ManeuverType.AGGRESSIVE_ACCEL:
                # Power-limited scooter launch: 3.6 m/s^2 at low speed, tapering above 45 km/h
                max_scooter_launch = max(2.2, 3.7 - 0.095 * self.speed_mps)
                target_acc = float(self.rng.uniform(2.5, max_scooter_launch))
                self.throttle_pct = float(self.rng.uniform(80.0, 100.0))
                self.motor_state = int(MotorState.kRun)
                target_roll = float(self.rng.normal(0.0, 2.2))

            elif target_maneuver == ManeuverType.SHARP_TURN:
                # Sharp scooter lean / swerve (20-32 deg) with mild scrub deceleration
                target_acc = float(self.rng.uniform(-1.3, 0.4))
                self.throttle_pct = float(self.rng.uniform(22.0, 46.0))
                self.motor_state = int(MotorState.kRun if target_acc > -0.8 else MotorState.kBrake)
                phase = math.sin(math.pi * (step_i + 1) / n_substeps)
                target_roll = target_roll_sign * target_roll_mag * (0.45 + 0.55 * phase)

            elif target_maneuver == ManeuverType.OVERSPEED:
                # Urban/highway scooter overspeed (64 - 82 km/h)
                target_spd_mps = float(self.rng.uniform(17.8, 22.8))
                target_acc = float(np.clip((target_spd_mps - self.speed_mps) * 1.1, -0.7, 1.5))
                self.throttle_pct = float(self.rng.uniform(65.0, 88.0))
                self.motor_state = int(MotorState.kRun)
                target_roll = float(normal_bias_roll + self.rng.normal(0.0, 2.5))

            else:
                # NORMAL riding: includes brisk starts (+1.0..+2.0), smooth stops (-1.0..-2.8),
                # mild corner leans (5..14 deg), and cruising (15..55 km/h)
                cruise_mps = float(np.clip(normal_cruise_kph / 3.6, 3.0, 15.2))
                if abs(normal_bias_accel) > 0.1:
                    target_acc = float(np.clip(normal_bias_accel + self.rng.normal(0.0, 0.18), -3.0, 2.0))
                else:
                    target_acc = float(np.clip((cruise_mps - self.speed_mps) * 0.55 + self.rng.normal(0.0, 0.22), -1.8, 1.5))

                if target_acc < -0.7:
                    self.throttle_pct = 10.2
                    self.motor_state = int(MotorState.kBrake)
                else:
                    self.throttle_pct = float(np.clip(18.0 + target_acc * 14.0 + (self.speed_mps * 1.1) + self.rng.normal(0.0, 1.5), 10.2, 58.0))
                    self.motor_state = int(MotorState.kRun if self.speed_mps > 0.4 else MotorState.kIdle)
                target_roll = float(np.clip(normal_bias_roll + self.rng.normal(0.0, 2.6), -15.0, 15.0))

            # Integrate scooter longitudinal velocity within physical top speed (~84 km/h)
            self.long_accel_mss = 0.72 * self.long_accel_mss + 0.28 * target_acc
            self.speed_mps = float(np.clip(self.speed_mps + self.long_accel_mss * self.sub_dt, 0.0, self.MAX_SCOOTER_SPEED_MPS))
            if self.speed_mps <= 0.01 and self.long_accel_mss < 0:
                self.long_accel_mss = 0.0

            # KY-003 Hall sensor pulse quantization over rolling 100 ms window
            ds_m = self.speed_mps * self.sub_dt
            self.odometer_m += ds_m
            self._dist_accum_m += ds_m
            pulses_now = int(self._dist_accum_m // self._pulse_dist_m)
            self._dist_accum_m -= pulses_now * self._pulse_dist_m
            self._pulse_ring.append(pulses_now)

            # Rolling 100 ms hall speed & derived noisy acceleration / jerk
            hall_speed_mps = (sum(self._pulse_ring) * self._pulse_dist_m) / 0.10
            raw_hall_acc = (hall_speed_mps - self._prev_hall_speed_mps) / self.sub_dt
            self._prev_hall_speed_mps = hall_speed_mps
            # Light firmware EMA on hall accel + realistic quantization jitter
            self.hall_accel_mss = 0.88 * self.hall_accel_mss + 0.12 * raw_hall_acc
            self.jerk_msss = float((self.hall_accel_mss - self.prev_hall_accel_mss) / self.sub_dt + self.rng.normal(0.0, 0.35))

            # 2-Wheeler Roll (lean) and Pitch (brake dive / accel squat + hill slope)
            self.roll_deg = 0.72 * self.roll_deg + 0.28 * target_roll
            slope_rad = math.atan(self.incline_pct / 100.0)
            target_pitch_deg = math.degrees(slope_rad) + float(np.clip(self.long_accel_mss * 1.35, -9.5, 7.5))
            self.pitch_deg = 0.72 * self.pitch_deg + 0.28 * target_pitch_deg

            # Coordinated turn yaw rate
            roll_rad = math.radians(self.roll_deg)
            yaw_rate_rad_s = (self.GRAVITY_MSS * math.tan(roll_rad)) / max(self.speed_mps, 3.0)
            self.heading_deg = (self.heading_deg + math.degrees(yaw_rate_rad_s) * self.sub_dt) % 360.0

            # MPU6050 Body-frame Accelerations (in g, PDF Section 3.4)
            pitch_rad = math.radians(self.pitch_deg)
            ax_g = (self.long_accel_mss / self.GRAVITY_MSS) - math.sin(pitch_rad) * 0.5 + float(self.rng.normal(0.0, 0.018))
            ay_g = 0.35 * math.sin(roll_rad) + float(self.rng.normal(0.0, 0.018))
            az_g = math.cos(roll_rad) * math.cos(pitch_rad) + float(self.rng.normal(0.0, 0.020))

            if inject_pothole and (n_substeps // 4) <= step_i <= (n_substeps // 2):
                az_g += float(self.rng.uniform(1.05, 1.80) * (1.0 if step_i % 2 == 0 else -0.65))

            a_mag = max(1e-4, math.sqrt(ax_g**2 + ay_g**2 + az_g**2))
            tilt_deg = math.degrees(math.acos(float(np.clip(az_g / a_mag, -1.0, 1.0))))
            wheel_kph = self.speed_mps * 3.6

            # GPS & Baro altitude update
            self.altitude_m += ds_m * (self.incline_pct / 100.0)
            hdg_rad = math.radians(self.heading_deg)
            self.lat_deg += (ds_m * math.cos(hdg_rad)) / 111320.0
            self.lon_deg += (ds_m * math.sin(hdg_rad)) / (111320.0 * math.cos(math.radians(self.lat_deg)))

            dyn_acc["ax"].update(ax_g, self.uptime_ms)
            dyn_acc["ay"].update(ay_g, self.uptime_ms)
            dyn_acc["az"].update(az_g, self.uptime_ms)
            dyn_acc["pitch"].update(self.pitch_deg, self.uptime_ms)
            dyn_acc["roll"].update(self.roll_deg, self.uptime_ms)
            dyn_acc["tilt"].update(tilt_deg, self.uptime_ms)
            dyn_acc["wspd"].update(wheel_kph, self.uptime_ms)
            dyn_acc["lacc"].update(self.long_accel_mss, self.uptime_ms)
            dyn_acc["jerk"].update(self.jerk_msss, self.uptime_ms)

            # Activa 6G CVT RPM curve (1480 idle, ~3600-6900 under CVT riding)
            if self.speed_mps < 0.3:
                target_rpm = 1480.0 + float(self.rng.normal(0.0, 25.0))
            else:
                cvt_base = 3000.0 + min(2600.0, wheel_kph * 36.0)
                load_flare = (self.throttle_pct - 10.2) * 20.0
                target_rpm = float(np.clip(cvt_base + load_flare, 2600.0, 7200.0))
            self.engine_rpm = 0.85 * self.engine_rpm + 0.15 * target_rpm

            map_kpa = float(np.clip(51.0 + self.throttle_pct * 0.41 + self.rng.normal(0.0, 0.8), 51.0, 93.0))
            eng_load = float(np.clip(33.0 + self.throttle_pct * 0.56, 33.0, 96.0))
            self._engine_acc["rpm"].update(self.engine_rpm, self.uptime_ms)
            self._engine_acc["thr"].update(self.throttle_pct, self.uptime_ms)
            self._engine_acc["map"].update(map_kpa, self.uptime_ms)
            self._engine_acc["tim"].update(8.5 + (self.engine_rpm / 7500.0) * 6.0, self.uptime_ms)
            self._engine_acc["load"].update(eng_load, self.uptime_ms)

            # Electric Motor & Battery (0-4000 shaftRpm, +/-100A pack rating)
            motor_rpm = (self.speed_mps / self.WHEEL_CIRCUM_M) * 60.0 * 3.2
            if self.motor_state == int(MotorState.kBrake):
                mot_cur = float(np.clip(abs(self.long_accel_mss) * 4.2, 4.0, 26.0))
                bat_cur = mot_cur * 0.85
                torque = -mot_cur * 0.45
            else:
                mot_cur = float(np.clip((self.throttle_pct / 100.0) * 62.0 + max(0.0, self.incline_pct) * 1.4, 2.0, 88.0))
                bat_cur = -mot_cur * 0.90
                torque = mot_cur * 0.65

            self.remaining_ah = float(np.clip(self.remaining_ah + (bat_cur * self.sub_dt / 3600.0), 0.0, self.full_ah))
            if self.motor_link_active:
                self._motor_acc["rpm"].update(motor_rpm, self.uptime_ms)
                self._motor_acc["cur"].update(mot_cur, self.uptime_ms)
                self._motor_acc["trq"].update(torque, self.uptime_ms)
                self._motor_acc["thr"].update(self.throttle_pct, self.uptime_ms)
            self._bat_cur_acc.update(bat_cur, self.uptime_ms)

            gps_kph = max(0.0, wheel_kph + float(self.rng.normal(0.0, 0.45)))
            ecu_kph = max(0.0, wheel_kph + float(self.rng.normal(0.0, 0.30)))
            self._nav_acc["gps_spd"].update(gps_kph, self.uptime_ms)
            self._nav_acc["ecu_spd"].update(ecu_kph, self.uptime_ms)

        roll_sb = dyn_acc["roll"].finalize(window_ms)
        roll_risk_flag = 1 if max(abs(roll_sb.min), abs(roll_sb.max)) > self.ROLL_RISK_THRESHOLD_DEG else 0
        wheel_rpm = float((self.speed_mps / self.WHEEL_CIRCUM_M) * 60.0)

        dynamics = DynamicsTelemetry(
            accelX=dyn_acc["ax"].finalize(window_ms),
            accelY=dyn_acc["ay"].finalize(window_ms),
            accelZ=dyn_acc["az"].finalize(window_ms),
            pitchDeg=dyn_acc["pitch"].finalize(window_ms),
            rollDeg=roll_sb,
            tiltDeg=dyn_acc["tilt"].finalize(window_ms),
            wheelSpeedKph=dyn_acc["wspd"].finalize(window_ms),
            longAccelMss=dyn_acc["lacc"].finalize(window_ms),
            jerkMsss=dyn_acc["jerk"].finalize(window_ms),
            wheelRpm=wheel_rpm,
            odometerM=float(self.odometer_m),
            wheelCircumM=self.WHEEL_CIRCUM_M,
            windowMs=window_ms,
            fields=int(DynamicsFields.ALL),
            rollRisk=roll_risk_flag,
        )

        if self._latest_engine is None or (self.uptime_ms - self._last_1hz_ms) >= 1000:
            self._last_1hz_ms = self.uptime_ms
            self._latest_engine = EngineTelemetry(
                rpm=self._engine_acc["rpm"].finalize(1000),
                throttlePercent=self._engine_acc["thr"].finalize(1000),
                mapKpa=self._engine_acc["map"].finalize(1000),
                timingAdvanceDeg=self._engine_acc["tim"].finalize(1000),
                loadPercent=self._engine_acc["load"].finalize(1000),
                oilTempDeciC=int(min(920, self.oil_temp_decic + self.uptime_ms // 5000)),
                fuelSystemStatus=[int(FuelSystemStatus.CLOSED_LOOP), 0],
                fields=int(EngineFields.ALL),
            )
            if self.motor_link_active:
                self._latest_motor = MotorTelemetry(
                    shaftRpm=self._motor_acc["rpm"].finalize(1000),
                    currentAmps=self._motor_acc["cur"].finalize(1000),
                    torqueNm=self._motor_acc["trq"].finalize(1000),
                    throttlePercent=self._motor_acc["thr"].finalize(1000),
                    busVolts=float(round(self.pack_volts, 2)),
                    controllerTempDeciC=self.ctrl_temp_decic,
                    motorTempDeciC=self.motor_temp_decic,
                    state=self.motor_state,
                    linkKind=int(MotorLink.kCan),
                    fields=int(MotorFields.ALL),
                )
            else:
                # PDF Section 3.3: transmitted with all validity bits clear when unestablished
                self._latest_motor = MotorTelemetry(
                    shaftRpm=StatBlock.absent(1000),
                    currentAmps=StatBlock.absent(1000),
                    torqueNm=StatBlock.absent(1000),
                    throttlePercent=StatBlock.absent(1000),
                    busVolts=0.0,
                    fields=0,
                    state=int(MotorState.kIdle),
                    linkKind=int(MotorLink.kUnknown),
                )

            pressure_hpa = float(1013.25 * ((1.0 - self.altitude_m / 44330.0) ** (1.0 / 0.1903)))
            self._latest_nav = NavigationTelemetry(
                gpsSpeedKph=self._nav_acc["gps_spd"].finalize(1000),
                ecuSpeedKph=self._nav_acc["ecu_spd"].finalize(1000),
                latitudeE7=int(round(self.lat_deg * 1e7)),
                longitudeE7=int(round(self.lon_deg * 1e7)),
                gpsAltitudeM=float(round(self.altitude_m, 2)),
                baroAltitudeM=float(round(self.altitude_m + self.rng.normal(0.0, 0.3), 2)),
                pressureHpa=float(round(pressure_hpa, 2)),
                ambientTempC=self.ambient_temp_c,
                headingDeg=float(round(self.heading_deg, 2)),
                verticalInclinePct=float(round(self.incline_pct, 2)),
                gpsTotalDistanceKm=float(round(self.odometer_m / 1000.0, 4)),
                utcSeconds=int(self.current_time.timestamp()),
                satelliteCount=11,
                fixQuality=int(FixQuality.GPS_FIX),
                fields=int(NavigationFields.ALL),
            )
            soc = int(np.clip(round((self.remaining_ah / self.full_ah) * 100), 0, 100))
            base_mv = int(3250 + soc * 1.1)
            cells = [int(base_mv + self.rng.randint(-7, 8)) for _ in range(16)]
            cmin, cmax = min(cells), max(cells)
            self.pack_volts = sum(cells) / 1000.0
            self._latest_bat = BatteryTelemetry(
                currentAmps=self._bat_cur_acc.finalize(1000),
                packVolts=float(round(self.pack_volts, 2)),
                remainingAh=float(round(self.remaining_ah, 2)),
                fullAh=self.full_ah,
                cellMilliVolts=cells,
                cellMinMv=cmin,
                cellMaxMv=cmax,
                cellSpreadMv=cmax - cmin,
                cellMinIndex=cells.index(cmin),
                cellMaxIndex=cells.index(cmax),
                socPercent=soc,
                fields=int(BatteryFields.ALL),
            )
            for acc in self._engine_acc.values():
                acc.reset()
            for acc in self._motor_acc.values():
                acc.reset()
            for acc in self._nav_acc.values():
                acc.reset()
            self._bat_cur_acc.reset()

        ev_mask = 0
        if roll_risk_flag and not self._prev_roll_risk:
            ev_mask |= int(EventFlags.kEvRollRiskRaised)
        if self.presence_detected != self._prev_presence:
            ev_mask |= int(EventFlags.kEvPresenceChanged)
        if self.motor_state != self._prev_motor_state:
            ev_mask |= int(EventFlags.kEvMotorStateChange)
        self._prev_roll_risk = roll_risk_flag
        self._prev_presence = self.presence_detected
        self._prev_motor_state = self.motor_state

        self._latest_status = StatusEventTelemetry(
            proximityMm=self.proximity_mm,
            eventMask=ev_mask,
            motorState=self.motor_state if self.motor_link_active else 0,
            presenceDetected=self.presence_detected,
            rollRisk=roll_risk_flag,
            fields=int(StatusEventFields.ALL),
        )

        frame_flags = int(HeaderFlags.kFlagSimulated)
        if not self.motor_link_active:
            frame_flags |= int(HeaderFlags.kFlagPartial)

        gt = ManeuverType.NORMAL.value if inject_pothole else target_maneuver.value

        return FusedElespaFrame(
            timestamp=self.current_time,
            vehicle_id=self.vehicle_id,
            trip_id=self.trip_id,
            uptime_ms=self.uptime_ms,
            flags=frame_flags,
            dynamics=dynamics,
            engine=self._latest_engine,
            motor=self._latest_motor,
            navigation=self._latest_nav,
            battery=self._latest_bat,
            status_event=self._latest_status,
            ground_truth_label=gt,
        )

    def generate_trip_frames(
        self,
        duration_seconds: float = 120.0,
        window_ms: int = 200,
        profile: str = "mixed",
    ) -> List[Tuple[FusedElespaFrame, bool]]:
        """
        Generate a realistic labeled scooter trip including brisk normal starts/stops,
        gentle corner leans, steep hill grades, potholes, and maneuver episodes.
        """
        total_steps = int((duration_seconds * 1000.0) / window_ms)
        step_sec = window_ms / 1000.0

        episodes: List[Tuple[float, float, str]] = []
        t = float(self.rng.uniform(2.5, 6.0))
        if profile == "calm":
            choices = [ManeuverType.NORMAL.value, "POTHOLE", "NORMAL_STOP", "NORMAL_TURN"]
            probs = [0.55, 0.15, 0.15, 0.15]
        elif profile == "aggressive":
            choices = [
                ManeuverType.HARSH_BRAKE.value,
                ManeuverType.AGGRESSIVE_ACCEL.value,
                ManeuverType.SHARP_TURN.value,
                ManeuverType.OVERSPEED.value,
                "POTHOLE",
            ]
            probs = [0.24, 0.24, 0.24, 0.18, 0.10]
        elif profile == "pothole_city":
            choices = [
                "POTHOLE",
                ManeuverType.HARSH_BRAKE.value,
                ManeuverType.SHARP_TURN.value,
                ManeuverType.AGGRESSIVE_ACCEL.value,
                "NORMAL_STOP",
            ]
            probs = [0.34, 0.18, 0.18, 0.15, 0.15]
        else:  # 'urban', 'mixed', 'ghat_hills'
            choices = [
                ManeuverType.HARSH_BRAKE.value,
                ManeuverType.AGGRESSIVE_ACCEL.value,
                ManeuverType.SHARP_TURN.value,
                ManeuverType.OVERSPEED.value,
                "POTHOLE",
                "NORMAL_STOP",
                "NORMAL_TURN",
            ]
            probs = [0.18, 0.18, 0.18, 0.14, 0.12, 0.10, 0.10]

        while t < duration_seconds - 5.0:
            ev = str(self.rng.choice(choices, p=probs))
            if ev == "POTHOLE":
                dur = float(self.rng.uniform(0.25, 0.45))
            elif ev == ManeuverType.OVERSPEED.value:
                dur = float(self.rng.uniform(4.5, 8.5))
            else:
                dur = float(self.rng.uniform(2.4, 4.0))
            episodes.append((t, t + dur, ev))
            gap = float(self.rng.uniform(2.5, 6.5)) if profile != "calm" else float(self.rng.uniform(5.0, 10.0))
            t += dur + gap

        incline_base = float(self.rng.uniform(-8.0, 9.0)) if profile == "ghat_hills" else float(self.rng.uniform(-4.0, 5.0))
        base_cruise_kph = float(self.rng.uniform(26.0, 48.0))

        frames: List[Tuple[FusedElespaFrame, bool]] = []
        for idx in range(total_steps):
            cur_sec = idx * step_sec
            maneuver = ManeuverType.NORMAL
            pothole = False
            bias_acc = 0.0
            bias_roll = 0.0

            for st, en, label in episodes:
                if st <= cur_sec <= en:
                    if label == "POTHOLE":
                        pothole = True
                    elif label == "NORMAL_STOP":
                        # Brisk but safe scooter deceleration (-1.5 to -2.6 m/s^2) -> NORMAL
                        bias_acc = -2.0
                    elif label == "NORMAL_TURN":
                        # Moderate scooter corner lean (8-14 deg) -> NORMAL
                        bias_roll = 11.5 if int(st) % 2 == 0 else -11.5
                    else:
                        maneuver = ManeuverType(label)
                    break

            incline = incline_base + 4.5 * math.sin(cur_sec / 22.0)
            prox = None
            if int(cur_sec) % 37 in (12, 13, 14):
                prox = int(self.rng.randint(550, 1100))

            frame = self.step_window(
                target_maneuver=maneuver,
                window_ms=window_ms,
                inject_pothole=pothole,
                incline_pct=incline,
                proximity_mm=prox,
                normal_cruise_kph=base_cruise_kph,
                normal_bias_accel=bias_acc,
                normal_bias_roll=bias_roll,
            )
            frames.append((frame, pothole))

        return frames
