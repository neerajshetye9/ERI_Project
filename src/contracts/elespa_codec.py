"""
Byte-Exact Binary Encoder/Decoder for Elespa ERI Telemetry Packet Schema (Version 2).

Implements:
- CRC-16/MODBUS (polynomial 0xA001 reflected, initial value 0xFFFF)
- Consistent Overhead Byte Stuffing (COBS) framing with 0x00 delimiter
- USB-HEX ("T <hex>\\n") framing
- Little-endian naturally aligned pack/unpack for Header, StatBlock, and all 7 payloads
"""

import math
import struct
from typing import Dict, List, Tuple, Union

from src.contracts.elespa_schema import (
    BatteryTelemetry,
    DynamicsTelemetry,
    ELESPA_MAGIC,
    ELESPA_SCHEMA_VERSION,
    EngineTelemetry,
    IdentityTelemetry,
    MotorTelemetry,
    NavigationTelemetry,
    PacketHeader,
    PacketType,
    SourceId,
    StatBlock,
    StatusEventTelemetry,
)

HEADER_STRUCT = struct.Struct("<HBBHHIBBH")  # 16 bytes
STATBLOCK_STRUCT = struct.Struct("<ffffffIHH")  # 32 bytes

# Tail structs after leading StatBlocks for each payload
IDENTITY_STRUCT = struct.Struct("<20s24s20s16sIIIIHBBBBBB8s")  # 112 bytes
ENGINE_TAIL_STRUCT = struct.Struct("<fIhhHHH2BB3s")  # 24 bytes -> 5*32 + 24 = 184
MOTOR_TAIL_STRUCT = struct.Struct("<fIIhhHBB4s")  # 24 bytes -> 4*32 + 24 = 152
DYNAMICS_TAIL_STRUCT = struct.Struct("<fffIHBB")  # 20 bytes -> 9*32 + 20 = 308
NAVIGATION_TAIL_STRUCT = struct.Struct("<iifffffffIIHHHBB12s")  # 64 bytes -> 2*32 + 64 = 128
BATTERY_TAIL_STRUCT = struct.Struct("<fffII16H8hHHHhhHHHBBBBBBBBBBBB")  # 96 bytes -> 1*32 + 96 = 128
STATUS_EVENT_STRUCT = struct.Struct("<III8H4H10B11B7s")  # 64 bytes

PAYLOAD_SIZES: Dict[PacketType, int] = {
    PacketType.IDENTITY: 112,
    PacketType.ENGINE: 184,
    PacketType.MOTOR: 152,
    PacketType.DYNAMICS: 308,
    PacketType.NAVIGATION: 128,
    PacketType.BATTERY: 128,
    PacketType.STATUS_EVENT: 64,
}

AnyPayload = Union[
    IdentityTelemetry,
    EngineTelemetry,
    MotorTelemetry,
    DynamicsTelemetry,
    NavigationTelemetry,
    BatteryTelemetry,
    StatusEventTelemetry,
]


def crc16_modbus(data: bytes) -> int:
    """Compute CRC-16/MODBUS (poly 0xA001 reflected, init 0xFFFF, xorout 0x0000)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def cobs_encode(data: bytes) -> bytes:
    """Encode bytes using Consistent Overhead Byte Stuffing (without trailing 0x00 delimiter)."""
    out = bytearray()
    code_idx = 0
    out.append(0)
    code = 1
    for byte in data:
        if byte == 0:
            out[code_idx] = code
            code_idx = len(out)
            out.append(0)
            code = 1
        else:
            out.append(byte)
            code += 1
            if code == 0xFF:
                out[code_idx] = code
                code_idx = len(out)
                out.append(0)
                code = 1
    out[code_idx] = code
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    """Decode COBS-encoded bytes (expects delimiter 0x00 already stripped)."""
    if not data:
        raise ValueError("Empty COBS frame")
    out = bytearray()
    idx = 0
    n = len(data)
    while idx < n:
        code = data[idx]
        if code == 0:
            raise ValueError("Unexpected zero byte in COBS payload")
        idx += 1
        end = idx + code - 1
        if end > n:
            raise ValueError("Truncated COBS block")
        for j in range(idx, end):
            if data[j] == 0:
                raise ValueError("Unexpected zero byte inside COBS block")
        out.extend(data[idx:end])
        idx = end
        if code < 0xFF and idx < n:
            out.append(0)
    return bytes(out)


def _pack_fixed_ascii(text: str, size: int) -> bytes:
    raw = text.encode("ascii", errors="ignore")[: size - 1]
    return raw.ljust(size, b"\x00")


def _unpack_fixed_ascii(raw: bytes) -> str:
    nul_idx = raw.find(b"\x00")
    if nul_idx != -1:
        raw = raw[:nul_idx]
    return raw.decode("ascii", errors="replace")


def pack_stat_block(sb: StatBlock) -> bytes:
    return STATBLOCK_STRUCT.pack(
        sb.min,
        sb.max,
        sb.mean,
        0.0 if sb.samples == 0 else sb.stddev,
        sb.last,
        sb.slopePerSec,
        sb.windowMs,
        sb.samples,
        sb.reserved,
    )


def unpack_stat_block(buf: bytes, offset: int = 0) -> StatBlock:
    vals = STATBLOCK_STRUCT.unpack_from(buf, offset)
    return StatBlock(
        min=vals[0],
        max=vals[1],
        mean=vals[2],
        stddev=vals[3],
        last=vals[4],
        slopePerSec=vals[5],
        windowMs=vals[6],
        samples=vals[7],
        reserved=vals[8],
    )


def pack_payload(payload: AnyPayload) -> Tuple[PacketType, bytes]:
    """Serialize any of the 7 Elespa v2 payloads to little-endian bytes."""
    if isinstance(payload, IdentityTelemetry):
        data = IDENTITY_STRUCT.pack(
            _pack_fixed_ascii(payload.vin, 20),
            _pack_fixed_ascii(payload.ecuName, 24),
            _pack_fixed_ascii(payload.calibrationId, 20),
            _pack_fixed_ascii(payload.motorModel, 16),
            payload.cvn,
            payload.ecuBitrate,
            payload.batteryBitrate,
            payload.motorBitrate,
            payload.fields,
            payload.ecuExtendedAddressing,
            payload.obdStandardRaw,
            payload.batteryVendor,
            payload.batteryCellCount,
            payload.motorLinkKind,
            payload.sensorBoardPresent,
            b"\x00" * 8,
        )
        return PacketType.IDENTITY, data

    if isinstance(payload, EngineTelemetry):
        blocks = b"".join(
            pack_stat_block(sb)
            for sb in (
                payload.rpm,
                payload.throttlePercent,
                payload.mapKpa,
                payload.timingAdvanceDeg,
                payload.loadPercent,
            )
        )
        tail = ENGINE_TAIL_STRUCT.pack(
            payload.shortFuelTrimPercent,
            payload.windowMs,
            payload.intakeAirDeciC,
            payload.oilTempDeciC,
            payload.requests,
            payload.replies,
            payload.fields,
            payload.fuelSystemStatus[0],
            payload.fuelSystemStatus[1],
            payload.crcErrors,
            b"\x00" * 3,
        )
        return PacketType.ENGINE, blocks + tail

    if isinstance(payload, MotorTelemetry):
        blocks = b"".join(
            pack_stat_block(sb)
            for sb in (
                payload.shaftRpm,
                payload.currentAmps,
                payload.torqueNm,
                payload.throttlePercent,
            )
        )
        tail = MOTOR_TAIL_STRUCT.pack(
            payload.busVolts,
            payload.windowMs,
            payload.faultFlags,
            payload.controllerTempDeciC,
            payload.motorTempDeciC,
            payload.fields,
            payload.state,
            payload.linkKind,
            b"\x00" * 4,
        )
        return PacketType.MOTOR, blocks + tail

    if isinstance(payload, DynamicsTelemetry):
        blocks = b"".join(
            pack_stat_block(sb)
            for sb in (
                payload.accelX,
                payload.accelY,
                payload.accelZ,
                payload.pitchDeg,
                payload.rollDeg,
                payload.tiltDeg,
                payload.wheelSpeedKph,
                payload.longAccelMss,
                payload.jerkMsss,
            )
        )
        tail = DYNAMICS_TAIL_STRUCT.pack(
            payload.wheelRpm,
            payload.odometerM,
            payload.wheelCircumM,
            payload.windowMs,
            payload.fields,
            payload.rollRisk,
            0,
        )
        return PacketType.DYNAMICS, blocks + tail

    if isinstance(payload, NavigationTelemetry):
        blocks = pack_stat_block(payload.gpsSpeedKph) + pack_stat_block(payload.ecuSpeedKph)
        tail = NAVIGATION_TAIL_STRUCT.pack(
            payload.latitudeE7,
            payload.longitudeE7,
            payload.gpsAltitudeM,
            payload.baroAltitudeM,
            payload.pressureHpa,
            payload.ambientTempC,
            payload.headingDeg,
            payload.verticalInclinePct,
            payload.gpsTotalDistanceKm,
            payload.utcSeconds,
            payload.ecuRunTimeSec,
            payload.ecuDistanceWithMilKm,
            payload.ecuDistanceSinceClearKm,
            payload.fields,
            payload.satelliteCount,
            payload.fixQuality,
            b"\x00" * 12,
        )
        return PacketType.NAVIGATION, blocks + tail

    if isinstance(payload, BatteryTelemetry):
        block = pack_stat_block(payload.currentAmps)
        tail = BATTERY_TAIL_STRUCT.pack(
            payload.packVolts,
            payload.remainingAh,
            payload.fullAh,
            payload.cellPresentMask,
            payload.balancingMask,
            *payload.cellMilliVolts,
            *payload.tempDeciC,
            payload.cellMinMv,
            payload.cellMaxMv,
            payload.cellSpreadMv,
            payload.tempMinDeciC,
            payload.tempMaxDeciC,
            payload.cycleCount,
            payload.protectionFlags,
            payload.fields,
            payload.vendor,
            payload.chemistry,
            payload.cellCount,
            payload.liveCellCount,
            payload.tempCount,
            payload.tempPresentMask,
            payload.cellMinIndex,
            payload.cellMaxIndex,
            payload.socPercent,
            payload.sohPercent,
            payload.mosfetState,
            0,
        )
        return PacketType.BATTERY, block + tail

    if isinstance(payload, StatusEventTelemetry):
        data = STATUS_EVENT_STRUCT.pack(
            payload.ecuMonitorStatus,
            payload.ecuMonitorThisCycle,
            payload.motorFaultFlags,
            *payload.dtc,
            payload.batteryProtectionFlags,
            payload.proximityMm,
            payload.eventMask,
            payload.fields,
            *payload.rfidUid,
            payload.rfidUidLength,
            payload.rfidAuthorised,
            payload.dtcListed,
            payload.storedDtcCount,
            payload.pendingDtcCount,
            payload.milOn,
            payload.obdStandardRaw,
            payload.batteryMosfetState,
            payload.motorState,
            payload.presenceDetected,
            payload.rollRisk,
            b"\x00" * 7,
        )
        return PacketType.STATUS_EVENT, data

    raise TypeError(f"Unsupported payload type: {type(payload)}")


def unpack_payload(packet_type: PacketType, data: bytes) -> AnyPayload:
    """Deserialize raw payload bytes into the matching Elespa v2 Pydantic model."""
    expected = PAYLOAD_SIZES[packet_type]
    if len(data) != expected:
        raise ValueError(f"Expected {expected} bytes for {packet_type.name}, got {len(data)}")

    if packet_type == PacketType.IDENTITY:
        u = IDENTITY_STRUCT.unpack(data)
        return IdentityTelemetry(
            vin=_unpack_fixed_ascii(u[0]),
            ecuName=_unpack_fixed_ascii(u[1]),
            calibrationId=_unpack_fixed_ascii(u[2]),
            motorModel=_unpack_fixed_ascii(u[3]),
            cvn=u[4],
            ecuBitrate=u[5],
            batteryBitrate=u[6],
            motorBitrate=u[7],
            fields=u[8],
            ecuExtendedAddressing=u[9],
            obdStandardRaw=u[10],
            batteryVendor=u[11],
            batteryCellCount=u[12],
            motorLinkKind=u[13],
            sensorBoardPresent=u[14],
        )

    if packet_type == PacketType.ENGINE:
        sbs = [unpack_stat_block(data, i * 32) for i in range(5)]
        t = ENGINE_TAIL_STRUCT.unpack_from(data, 160)
        return EngineTelemetry(
            rpm=sbs[0],
            throttlePercent=sbs[1],
            mapKpa=sbs[2],
            timingAdvanceDeg=sbs[3],
            loadPercent=sbs[4],
            shortFuelTrimPercent=t[0],
            windowMs=t[1],
            intakeAirDeciC=t[2],
            oilTempDeciC=t[3],
            requests=t[4],
            replies=t[5],
            fields=t[6],
            fuelSystemStatus=[t[7], t[8]],
            crcErrors=t[9],
        )

    if packet_type == PacketType.MOTOR:
        sbs = [unpack_stat_block(data, i * 32) for i in range(4)]
        t = MOTOR_TAIL_STRUCT.unpack_from(data, 128)
        return MotorTelemetry(
            shaftRpm=sbs[0],
            currentAmps=sbs[1],
            torqueNm=sbs[2],
            throttlePercent=sbs[3],
            busVolts=t[0],
            windowMs=t[1],
            faultFlags=t[2],
            controllerTempDeciC=t[3],
            motorTempDeciC=t[4],
            fields=t[5],
            state=t[6],
            linkKind=t[7],
        )

    if packet_type == PacketType.DYNAMICS:
        sbs = [unpack_stat_block(data, i * 32) for i in range(9)]
        t = DYNAMICS_TAIL_STRUCT.unpack_from(data, 288)
        return DynamicsTelemetry(
            accelX=sbs[0],
            accelY=sbs[1],
            accelZ=sbs[2],
            pitchDeg=sbs[3],
            rollDeg=sbs[4],
            tiltDeg=sbs[5],
            wheelSpeedKph=sbs[6],
            longAccelMss=sbs[7],
            jerkMsss=sbs[8],
            wheelRpm=t[0],
            odometerM=t[1],
            wheelCircumM=t[2],
            windowMs=t[3],
            fields=t[4],
            rollRisk=t[5],
        )

    if packet_type == PacketType.NAVIGATION:
        sbs = [unpack_stat_block(data, i * 32) for i in range(2)]
        t = NAVIGATION_TAIL_STRUCT.unpack_from(data, 64)
        return NavigationTelemetry(
            gpsSpeedKph=sbs[0],
            ecuSpeedKph=sbs[1],
            latitudeE7=t[0],
            longitudeE7=t[1],
            gpsAltitudeM=t[2],
            baroAltitudeM=t[3],
            pressureHpa=t[4],
            ambientTempC=t[5],
            headingDeg=t[6],
            verticalInclinePct=t[7],
            gpsTotalDistanceKm=t[8],
            utcSeconds=t[9],
            ecuRunTimeSec=t[10],
            ecuDistanceWithMilKm=t[11],
            ecuDistanceSinceClearKm=t[12],
            fields=t[13],
            satelliteCount=t[14],
            fixQuality=t[15],
        )

    if packet_type == PacketType.BATTERY:
        sb = unpack_stat_block(data, 0)
        t = BATTERY_TAIL_STRUCT.unpack_from(data, 32)
        return BatteryTelemetry(
            currentAmps=sb,
            packVolts=t[0],
            remainingAh=t[1],
            fullAh=t[2],
            cellPresentMask=t[3],
            balancingMask=t[4],
            cellMilliVolts=list(t[5:21]),
            tempDeciC=list(t[21:29]),
            cellMinMv=t[29],
            cellMaxMv=t[30],
            cellSpreadMv=t[31],
            tempMinDeciC=t[32],
            tempMaxDeciC=t[33],
            cycleCount=t[34],
            protectionFlags=t[35],
            fields=t[36],
            vendor=t[37],
            chemistry=t[38],
            cellCount=t[39],
            liveCellCount=t[40],
            tempCount=t[41],
            tempPresentMask=t[42],
            cellMinIndex=t[43],
            cellMaxIndex=t[44],
            socPercent=t[45],
            sohPercent=t[46],
            mosfetState=t[47],
        )

    if packet_type == PacketType.STATUS_EVENT:
        u = STATUS_EVENT_STRUCT.unpack(data)
        return StatusEventTelemetry(
            ecuMonitorStatus=u[0],
            ecuMonitorThisCycle=u[1],
            motorFaultFlags=u[2],
            dtc=list(u[3:11]),
            batteryProtectionFlags=u[11],
            proximityMm=u[12],
            eventMask=u[13],
            fields=u[14],
            rfidUid=list(u[15:25]),
            rfidUidLength=u[25],
            rfidAuthorised=u[26],
            dtcListed=u[27],
            storedDtcCount=u[28],
            pendingDtcCount=u[29],
            milOn=u[30],
            obdStandardRaw=u[31],
            batteryMosfetState=u[32],
            motorState=u[33],
            presenceDetected=u[34],
            rollRisk=u[35],
        )

    raise ValueError(f"Unsupported packet type: {packet_type}")


def encode_packet(
    payload: AnyPayload,
    sequence: int = 0,
    uptime_ms: int = 0,
    source: SourceId = SourceId.kFusion,
    flags: int = 0x04,
) -> bytes:
    """Pack header + payload with CRC-16/MODBUS (unframed raw packet bytes)."""
    pkt_type, payload_bytes = pack_payload(payload)
    header_zero_crc = HEADER_STRUCT.pack(
        ELESPA_MAGIC,
        ELESPA_SCHEMA_VERSION,
        int(pkt_type),
        len(payload_bytes),
        sequence & 0xFFFF,
        uptime_ms & 0xFFFFFFFF,
        int(source),
        flags & 0xFF,
        0,
    )
    crc = crc16_modbus(header_zero_crc + payload_bytes)
    header = HEADER_STRUCT.pack(
        ELESPA_MAGIC,
        ELESPA_SCHEMA_VERSION,
        int(pkt_type),
        len(payload_bytes),
        sequence & 0xFFFF,
        uptime_ms & 0xFFFFFFFF,
        int(source),
        flags & 0xFF,
        crc,
    )
    return header + payload_bytes


def decode_packet(raw_packet: bytes) -> Tuple[PacketHeader, AnyPayload]:
    """Validate header magic, schemaVersion, length, and CRC-16/MODBUS, then unpack."""
    if len(raw_packet) < 16:
        raise ValueError(f"Packet too short: {len(raw_packet)} bytes")

    magic, version, pkt_type_raw, payload_len, seq, uptime, src, flags, crc = HEADER_STRUCT.unpack_from(raw_packet, 0)
    if magic != ELESPA_MAGIC:
        raise ValueError(f"Invalid magic: 0x{magic:04X}")
    if version != ELESPA_SCHEMA_VERSION:
        raise ValueError(f"Unsupported schemaVersion: {version}")
    if payload_len + 16 != len(raw_packet):
        raise ValueError(f"Length mismatch: header payloadBytes={payload_len}, actual={len(raw_packet) - 16}")

    header_zero_crc = HEADER_STRUCT.pack(magic, version, pkt_type_raw, payload_len, seq, uptime, src, flags, 0)
    payload_bytes = raw_packet[16:]
    expected_crc = crc16_modbus(header_zero_crc + payload_bytes)
    if crc != expected_crc:
        raise ValueError(f"CRC mismatch: got 0x{crc:04X}, expected 0x{expected_crc:04X}")

    pkt_type = PacketType(pkt_type_raw)
    header = PacketHeader(
        magic=magic,
        schemaVersion=version,
        type=pkt_type,
        payloadBytes=payload_len,
        sequence=seq,
        uptimeMs=uptime,
        source=SourceId(src),
        flags=flags,
        crc=crc,
    )
    return header, unpack_payload(pkt_type, payload_bytes)


def encode_cobs_frame(
    payload: AnyPayload,
    sequence: int = 0,
    uptime_ms: int = 0,
    source: SourceId = SourceId.kFusion,
    flags: int = 0x04,
) -> bytes:
    """Encode an Elespa v2 packet into COBS + 0x00 frame delimiter."""
    raw = encode_packet(payload, sequence=sequence, uptime_ms=uptime_ms, source=source, flags=flags)
    return cobs_encode(raw) + b"\x00"


def decode_cobs_frame(frame: bytes) -> Tuple[PacketHeader, AnyPayload]:
    """Decode a COBS-framed Elespa v2 packet (strips optional trailing 0x00 delimiter)."""
    stripped = frame[:-1] if frame.endswith(b"\x00") else frame
    raw = cobs_decode(stripped)
    return decode_packet(raw)


def encode_usb_hex(
    payload: AnyPayload,
    sequence: int = 0,
    uptime_ms: int = 0,
    source: SourceId = SourceId.kFusion,
    flags: int = 0x04,
) -> str:
    """Encode an Elespa v2 packet into USB-HEX line format: 'T <hex>\\n'."""
    raw = encode_packet(payload, sequence=sequence, uptime_ms=uptime_ms, source=source, flags=flags)
    return f"T {raw.hex()}\n"


def decode_usb_hex(line: str) -> Tuple[PacketHeader, AnyPayload]:
    """Decode a USB-HEX line ('T <hex>') into header and payload."""
    clean = line.strip()
    if not clean.startswith("T "):
        raise ValueError("USB-HEX line must start with 'T '")
    raw = bytes.fromhex(clean[2:].strip())
    return decode_packet(raw)
