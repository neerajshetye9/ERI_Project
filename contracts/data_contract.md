# DATA CONTRACT SPECIFICATION
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Ecosystem Interface Agreement:** CSE-IOT-05 | CSE-AI-01 | CSE-AI-04 | CSE-AI-06 | CSE-IOT-06

---

## 1. Upstream Ingestion Contract (AI-01 / IOT-05 $\rightarrow$ AI-04)

This schema defines the mandatory multi-channel time-series record expected by **CSE-AI-04**. Telemetry is delivered either via streaming API / WebSocket (via IOT-05) or as parquet feature batches (via AI-01).

### Schema Definition

| Field Name | Type | Unit / Format | Constraint / Range | Description |
| :--- | :--- | :--- | :--- | :--- |
| `timestamp` | `string` | ISO 8601 UTC | Non-null, strictly monotonic | Timestamp of sensor acquisition |
| `vehicle_id` | `string` | UUID / String | Unique alphanumeric ID | Identifier of the vehicle unit |
| `trip_id` | `string` | UUID / String | Session unique ID | Continuous driving trip identifier |
| `accel_x` | `float` | $\text{m/s}^2$ | $[-25.0, 25.0]$ | Longitudinal vehicle acceleration ($+x$ = forward) |
| `accel_y` | `float` | $\text{m/s}^2$ | $[-25.0, 25.0]$ | Lateral vehicle acceleration ($+y$ = left turn lean) |
| `accel_z` | `float` | $\text{m/s}^2$ | $[-25.0, 25.0]$ | Vertical acceleration ($+z$ = upward, nominal $9.81$) |
| `gyro_x` | `float` | $\text{rad/s}$ | $[-10.0, 10.0]$ | Angular roll rate around longitudinal axis |
| `gyro_y` | `float` | $\text{rad/s}$ | $[-10.0, 10.0]$ | Angular pitch rate around lateral axis |
| `gyro_z` | `float` | $\text{rad/s}$ | $[-10.0, 10.0]$ | Angular yaw rate around vertical axis |
| `speed_kmh` | `float` | $\text{km/h}$ | $[0.0, 160.0]$ | Vehicle linear speed from wheel / CAN sensors |
| `brake_active`| `boolean`| Bool / Int (0/1) | $\{0, 1\}$ | Brake switch / hydraulic pressure active flag |
| `throttle_pct`| `float` | Percentage | $[0.0, 100.0]$ | Accelerator throttle pedal/grip position |

### Sample JSON Ingestion Packet
```json
{
  "timestamp": "2026-09-23T14:32:01.050Z",
  "vehicle_id": "HEV-MH12-8804",
  "trip_id": "TRIP-20260923-0091",
  "accel_x": -5.12,
  "accel_y": 0.35,
  "accel_z": 9.78,
  "gyro_x": 0.02,
  "gyro_y": -0.11,
  "gyro_z": 0.04,
  "speed_kmh": 46.5,
  "brake_active": true,
  "throttle_pct": 0.0
}
```

---

## 2. Downstream Egress Contract (AI-04 $\rightarrow$ CSE-AI-06 Digital Twin)

Every sliding window ($1.5\text{ s} - 3.0\text{ s}$ step), **CSE-AI-04** emits a real-time behavioral state vector directly into **CSE-AI-06 (Intelligent Digital Twin)**.

### State Vector Schema

| Field Name | Type | Value Range | Description |
| :--- | :--- | :--- | :--- |
| `vehicle_id` | `string` | Alphanumeric | Target vehicle identifier |
| `trip_id` | `string` | Alphanumeric | Current active trip identifier |
| `window_end_timestamp` | `string` | ISO 8601 UTC | Timestamp marking end of evaluated window |
| `current_safety_score` | `float` | $[0.0, 100.0]$ | Instantaneous cumulative trip safety score |
| `risk_level` | `string` | `CALM` \| `CAUTION` \| `AGGRESSIVE` \| `CRITICAL` | Categorical risk grade |
| `classified_maneuver` | `string` | `NORMAL` \| `HARSH_BRAKE` \| `AGGRESSIVE_ACCEL` \| `SHARP_TURN` \| `OVERSPEED` | Primary maneuver identified |
| `maneuver_confidence` | `float` | $[0.0, 1.0]$ | Model softmax confidence for predicted maneuver |
| `peak_longitudinal_jerk`| `float` | $\text{m/s}^3$ | Maximum rate of acceleration change in window |
| `speed_kmh` | `float` | $\text{km/h}$ | Instantaneous vehicle speed at window end |
| `penalty_deduction` | `float` | $\ge 0.0$ | Score points deducted in this window |

### Sample JSON Digital Twin Egress Payload
```json
{
  "vehicle_id": "HEV-MH12-8804",
  "trip_id": "TRIP-20260923-0091",
  "window_end_timestamp": "2026-09-23T14:32:03.000Z",
  "current_safety_score": 86.4,
  "risk_level": "CAUTION",
  "classified_maneuver": "HARSH_BRAKE",
  "maneuver_confidence": 0.942,
  "peak_longitudinal_jerk": -5.68,
  "speed_kmh": 32.1,
  "penalty_deduction": 3.6
}
```

---

## 3. End-of-Trip Safety Summary Contract (AI-04 $\rightarrow$ CSE-IOT-06 Fleet Portal)

When a trip terminates (vehicle ignition off or key-off signal), **CSE-AI-04** publishes a final trip audit summary used by **CSE-IOT-06** to render fleet diagnostics and management dashboards.

### Sample Summary JSON Schema
```json
{
  "vehicle_id": "HEV-MH12-8804",
  "trip_id": "TRIP-20260923-0091",
  "trip_start_time": "2026-09-23T14:05:00.000Z",
  "trip_end_time": "2026-09-23T14:48:30.000Z",
  "total_distance_km": 28.4,
  "duration_minutes": 43.5,
  "final_safety_score": 88.5,
  "safety_grade": "B+",
  "total_maneuvers": {
    "harsh_braking_count": 2,
    "aggressive_acceleration_count": 1,
    "sharp_turn_swerves": 1,
    "overspeed_duration_seconds": 45.0
  },
  "powertrain_stress_index": 2.8,
  "coaching_advisories": [
    "Moderate throttle ramp-up when leaving traffic signals to prolong battery cell balance.",
    "Early anticipation of braking points on arterial roads reduces friction rotor wear."
  ]
}
```
