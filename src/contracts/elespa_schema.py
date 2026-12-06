"""
Pydantic Data Contracts & Enumerations for Elespa ERI Telemetry Packet Schema (Version 2).

Implements all seven telemetry packet types, 16-byte PacketHeader, 32-byte StatBlock,
enumerations, validity masks, and fused 2-wheeler telemetry snapshots.
"""

from datetime import datetime
from enum import IntEnum, IntFlag
import math
from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


ELESPA_MAGIC = 0xE15A
ELESPA_SCHEMA_VERSION = 2


class PacketType(IntEnum):
    IDENTITY = 0x01
    ENGINE = 0x10
    MOTOR = 0x11
    DYNAMICS = 0x12
    NAVIGATION = 0x13
    BATTERY = 0x20
    STATUS_EVENT = 0x30


class SourceId(IntEnum):
    kUnknown = 0
    kEcu = 1
    kBatteryA = 2
    kBatteryB = 3
    kMotorDriver = 4
    kSensorGroup1 = 5
    kFusion = 6


class HeaderFlags(IntFlag):
    NONE = 0x00
    kFlagPartial = 0x01
    kFlagDegraded = 0x02
    kFlagSimulated = 0x04


class BatteryVendor(IntEnum):
    kUnknown = 0
    kJbd = 1
    kDaly = 2


class CellChemistry(IntEnum):
    kUnknown = 0
    kLiFePO4 = 1
    kNmc = 2
    kLto = 3


class MotorState(IntEnum):
    kIdle = 0
    kInit = 1
    kStart = 2
    kRun = 3
    kStop = 4
    kBrake = 5
    kWait = 6
    kFault = 7


class MotorLink(IntEnum):
    kUnknown = 0
    kUart = 1
    kCan = 2


class FuelSystemStatus(IntEnum):
    ENGINE_OFF = 0
    OPEN_LOOP_TEMP = 1
    CLOSED_LOOP = 2
    OPEN_LOOP_LOAD_OR_DECEL = 4
    OPEN_LOOP_FAULT = 8
    CLOSED_LOOP_O2_FAULT = 16


class FixQuality(IntEnum):
    NO_FIX = 0
    GPS_FIX = 1
    DGPS_FIX = 2


# Validity Masks (Sections 5.2 - 5.7, 5.11)
class IdentityFields(IntFlag):
    kIdVehicle = 0x0001
    kIdEcu = 0x0002
    kIdBattery = 0x0004
    kIdMotor = 0x0008
    kIdSensors = 0x0010
    ALL = 0x001F


class EngineFields(IntFlag):
    kEngRpm = 0x0001
    kEngThrottle = 0x0002
    kEngMap = 0x0004
    kEngTiming = 0x0008
    kEngLoad = 0x0010
    kEngIntakeTemp = 0x0020
    kEngOilTemp = 0x0040
    kEngFuelTrim = 0x0080
    kEngFuelSystem = 0x0100
    ALL = 0x01FF


class MotorFields(IntFlag):
    kMotRpm = 0x0001
    kMotCurrent = 0x0002
    kMotTorque = 0x0004
    kMotBusVolts = 0x0008
    kMotCtrlTemp = 0x0010
    kMotMotorTemp = 0x0020
    kMotThrottle = 0x0040
    ALL = 0x007F


class DynamicsFields(IntFlag):
    kDynAccel = 0x0001
    kDynAttitude = 0x0002
    kDynWheel = 0x0004
    kDynLongAccel = 0x0008
    kDynJerk = 0x0010
    kDynRollRisk = 0x0020
    ALL = 0x003F


class NavigationFields(IntFlag):
    kNavFix = 0x0001
    kNavPosition = 0x0002
    kNavGpsSpeed = 0x0004
    kNavEcuSpeed = 0x0008
    kNavHeading = 0x0010
    kNavGpsAlt = 0x0020
    kNavBaro = 0x0040
    kNavIncline = 0x0080
    kNavOdometry = 0x0100
    kNavUtc = 0x0200
    ALL = 0x03FF


class BatteryFields(IntFlag):
    kBatPack = 0x0001
    kBatCurrent = 0x0002
    kBatCapacity = 0x0004
    kBatCells = 0x0008
    kBatTemps = 0x0010
    kBatProtection = 0x0020
    kBatMosfet = 0x0040
    kBatBalance = 0x0080
    ALL = 0x00FF


class StatusEventFields(IntFlag):
    kStEcuDtc = 0x0001
    kStEcuMonitors = 0x0002
    kStBattery = 0x0004
    kStMotor = 0x0008
    kStRfid = 0x0010
    kStProximity = 0x0020
    kStRollRisk = 0x0040
    ALL = 0x007F


class BatteryProtectionFlags(IntFlag):
    kProtCellOv = 0x0001
    kProtCellUv = 0x0002
    kProtPackOv = 0x0004
    kProtPackUv = 0x0008
    kProtChgOt = 0x0010
    kProtChgUt = 0x0020
    kProtDsgOt = 0x0040
    kProtDsgUt = 0x0080
    kProtChgOc = 0x0100
    kProtDsgOc = 0x0200
    kProtShort = 0x0400
    kProtAfeError = 0x0800
    kProtMosLock = 0x1000


class MosfetState(IntFlag):
    NONE = 0x00
    kMosCharge = 0x01
    kMosDischarge = 0x02


class EventFlags(IntFlag):
    NONE = 0x0000
    kEvDtcAppeared = 0x0001
    kEvDtcCleared = 0x0002
    kEvMilChanged = 0x0004
    kEvBatteryFault = 0x0008
    kEvMosfetChanged = 0x0010
    kEvMotorFault = 0x0020
    kEvMotorStateChange = 0x0040
    kEvRfidPresented = 0x0080
    kEvRfidRejected = 0x0100
    kEvPresenceChanged = 0x0200
    kEvRollRiskRaised = 0x0400


class StatBlock(BaseModel):
    """32-byte Welford online summary block for high-rate telemetry channels."""

    min: float = float("nan")
    max: float = float("nan")
    mean: float = float("nan")
    stddev: float = 0.0
    last: float = float("nan")
    slopePerSec: float = float("nan")
    windowMs: int = Field(default=0, ge=0)
    samples: int = Field(default=0, ge=0, le=65535)
    reserved: int = Field(default=0, ge=0, le=65535)

    @classmethod
    def absent(cls, window_ms: int = 0) -> "StatBlock":
        """Create an absent StatBlock conforming to Section 1 & 2.4 absence rules."""
        return cls(
            min=float("nan"),
            max=float("nan"),
            mean=float("nan"),
            stddev=0.0,
            last=float("nan"),
            slopePerSec=float("nan"),
            windowMs=window_ms,
            samples=0,
            reserved=0,
        )

    @property
    def is_valid(self) -> bool:
        return self.samples > 0 and not math.isnan(self.mean)

    @model_validator(mode="after")
    def _enforce_absence_invariant(self) -> "StatBlock":
        if self.samples == 0:
            self.stddev = 0.0
        return self


class PacketHeader(BaseModel):
    """16-byte Elespa ERI v2 packet header."""

    magic: int = Field(default=ELESPA_MAGIC)
    schemaVersion: int = Field(default=ELESPA_SCHEMA_VERSION)
    type: PacketType
    payloadBytes: int = Field(..., ge=64, le=308)
    sequence: int = Field(default=0, ge=0, le=65535)
    uptimeMs: int = Field(default=0, ge=0, le=4294967295)
    source: SourceId = SourceId.kFusion
    flags: int = Field(default=int(HeaderFlags.kFlagSimulated), ge=0, le=255)
    crc: int = Field(default=0, ge=0, le=65535)


class IdentityTelemetry(BaseModel):
    """Type 0x01, 112-byte static vehicle identity packet."""

    vin: str = "ME4KC407NP8000401"
    ecuName: str = "ECM -EngineControl"
    calibrationId: str = "0105411002"
    motorModel: str = "EM-30S"
    cvn: int = 0x1A2B3C4D
    ecuBitrate: int = 500000
    batteryBitrate: int = 500000
    motorBitrate: int = 500000
    fields: int = int(IdentityFields.ALL)
    ecuExtendedAddressing: int = 1
    obdStandardRaw: int = 0x25
    batteryVendor: int = int(BatteryVendor.kJbd)
    batteryCellCount: int = 16
    motorLinkKind: int = int(MotorLink.kCan)
    sensorBoardPresent: int = 1


class EngineTelemetry(BaseModel):
    """Type 0x10, 184-byte Honda Activa 6G ECU packet."""

    rpm: StatBlock
    throttlePercent: StatBlock
    mapKpa: StatBlock
    timingAdvanceDeg: StatBlock
    loadPercent: StatBlock
    shortFuelTrimPercent: float = 0.0
    windowMs: int = 1000
    intakeAirDeciC: int = 340
    oilTempDeciC: int = 620
    requests: int = 20
    replies: int = 20
    fields: int = int(EngineFields.ALL)
    fuelSystemStatus: List[int] = Field(default_factory=lambda: [int(FuelSystemStatus.CLOSED_LOOP), 0], min_length=2, max_length=2)
    crcErrors: int = 0


class MotorTelemetry(BaseModel):
    """Type 0x11, 152-byte Votol EM-30S electric powertrain packet."""

    shaftRpm: StatBlock
    currentAmps: StatBlock
    torqueNm: StatBlock
    throttlePercent: StatBlock
    busVolts: float = 54.0
    windowMs: int = 1000
    faultFlags: int = 0
    controllerTempDeciC: int = 380
    motorTempDeciC: int = 440
    fields: int = int(MotorFields.ALL)
    state: int = int(MotorState.kRun)
    linkKind: int = int(MotorLink.kCan)


class DynamicsTelemetry(BaseModel):
    """Type 0x12, 308-byte MPU6050 IMU + KY-003 Hall sensor motion packet."""

    accelX: StatBlock
    accelY: StatBlock
    accelZ: StatBlock
    pitchDeg: StatBlock
    rollDeg: StatBlock
    tiltDeg: StatBlock
    wheelSpeedKph: StatBlock
    longAccelMss: StatBlock
    jerkMsss: StatBlock
    wheelRpm: float = 0.0
    odometerM: float = 0.0
    wheelCircumM: float = 1.256
    windowMs: int = 200
    fields: int = int(DynamicsFields.ALL)
    rollRisk: int = Field(default=0, ge=0, le=1)


class NavigationTelemetry(BaseModel):
    """Type 0x13, 128-byte NEO-6M GPS + BMP280 barometer + ECU odometry packet."""

    gpsSpeedKph: StatBlock
    ecuSpeedKph: StatBlock
    latitudeE7: int = 185204300
    longitudeE7: int = 738567430
    gpsAltitudeM: float = 560.0
    baroAltitudeM: float = 560.0
    pressureHpa: float = 948.5
    ambientTempC: float = 29.5
    headingDeg: float = 0.0
    verticalInclinePct: float = 0.0
    gpsTotalDistanceKm: float = 0.0
    utcSeconds: int = 0
    ecuRunTimeSec: int = 0
    ecuDistanceWithMilKm: int = 0
    ecuDistanceSinceClearKm: int = 0
    fields: int = int(NavigationFields.ALL)
    satelliteCount: int = 10
    fixQuality: int = int(FixQuality.GPS_FIX)


class BatteryTelemetry(BaseModel):
    """Type 0x20, 128-byte JBD/Daly BMS pack state packet."""

    currentAmps: StatBlock
    packVolts: float = 53.4
    remainingAh: float = 82.0
    fullAh: float = 100.0
    cellPresentMask: int = 0xFFFF
    balancingMask: int = 0
    cellMilliVolts: List[int] = Field(default_factory=lambda: [3338] * 16, min_length=16, max_length=16)
    tempDeciC: List[int] = Field(default_factory=lambda: [280, 282, 281, 279, 280, 0, 0, 0], min_length=8, max_length=8)
    cellMinMv: int = 3330
    cellMaxMv: int = 3345
    cellSpreadMv: int = 15
    tempMinDeciC: int = 279
    tempMaxDeciC: int = 282
    cycleCount: int = 42
    protectionFlags: int = 0
    fields: int = int(BatteryFields.ALL)
    vendor: int = int(BatteryVendor.kJbd)
    chemistry: int = int(CellChemistry.kLiFePO4)
    cellCount: int = 16
    liveCellCount: int = 16
    tempCount: int = 5
    tempPresentMask: int = 0x1F
    cellMinIndex: int = 0
    cellMaxIndex: int = 1
    socPercent: int = 82
    sohPercent: int = 0
    mosfetState: int = int(MosfetState.kMosCharge | MosfetState.kMosDischarge)


class StatusEventTelemetry(BaseModel):
    """Type 0x30, 64-byte discrete fault/proximity/RFID/rollRisk edge packet."""

    ecuMonitorStatus: int = 0x00042000
    ecuMonitorThisCycle: int = 0x00042020
    motorFaultFlags: int = 0
    dtc: List[int] = Field(default_factory=lambda: [0] * 8, min_length=8, max_length=8)
    batteryProtectionFlags: int = 0
    proximityMm: int = 2000
    eventMask: int = 0
    fields: int = int(StatusEventFields.ALL)
    rfidUid: List[int] = Field(default_factory=lambda: [0x04, 0xA1, 0xB2, 0xC3] + [0] * 6, min_length=10, max_length=10)
    rfidUidLength: int = 4
    rfidAuthorised: int = 1
    dtcListed: int = 0
    storedDtcCount: int = 0
    pendingDtcCount: int = 0
    milOn: int = 0
    obdStandardRaw: int = 0x25
    batteryMosfetState: int = int(MosfetState.kMosCharge | MosfetState.kMosDischarge)
    motorState: int = int(MotorState.kRun)
    presenceDetected: int = 0
    rollRisk: int = 0


class FusedElespaFrame(BaseModel):
    """
    Synchronized multi-subsystem 2-wheeler telemetry frame at a simulation/ingestion tick.
    Used for ML training, sliding-window inference, and WebSocket digital-twin rendering.
    """

    timestamp: datetime
    vehicle_id: str = "HEV-ACTIVA-0401"
    trip_id: str
    uptime_ms: int = Field(default=0, ge=0)
    flags: int = Field(default=int(HeaderFlags.kFlagSimulated))
    dynamics: DynamicsTelemetry
    engine: Optional[EngineTelemetry] = None
    motor: Optional[MotorTelemetry] = None
    navigation: Optional[NavigationTelemetry] = None
    battery: Optional[BatteryTelemetry] = None
    status_event: Optional[StatusEventTelemetry] = None
    ground_truth_label: Optional[str] = None
