"""
Unit tests for Elespa ERI Telemetry Packet Schema v2 contracts & binary/COBS codec.
"""

import math
import pytest

from src.contracts.elespa_schema import (
    BatteryTelemetry,
    DynamicsTelemetry,
    EngineTelemetry,
    HeaderFlags,
    IdentityTelemetry,
    MotorTelemetry,
    NavigationTelemetry,
    PacketType,
    SourceId,
    StatBlock,
    StatusEventTelemetry,
)
from src.contracts.elespa_codec import (
    PAYLOAD_SIZES,
    cobs_decode,
    cobs_encode,
    crc16_modbus,
    decode_cobs_frame,
    decode_packet,
    decode_usb_hex,
    encode_cobs_frame,
    encode_packet,
    encode_usb_hex,
)
from src.simulation.welford import WelfordStatAccumulator


def test_crc16_modbus_standard_vector():
    """Section 6.2 check value: ASCII '123456789' -> 0x4B37."""
    assert crc16_modbus(b"123456789") == 0x4B37


def test_cobs_roundtrip_with_zeros():
    raw = b"\x00\x11\x00\x00\x22\x33\x00"
    enc = cobs_encode(raw)
    assert 0x00 not in enc
    assert cobs_decode(enc) == raw


def test_welford_stat_block_and_absence():
    acc = WelfordStatAccumulator()
    absent = acc.finalize()
    assert absent.samples == 0
    assert absent.stddev == 0.0
    assert math.isnan(absent.mean)

    for i, val in enumerate([1.0, 2.0, 3.0, 4.0, 5.0]):
        acc.update(val, i * 50)
    sb = acc.finalize()
    assert sb.samples == 5
    assert sb.min == pytest.approx(1.0)
    assert sb.max == pytest.approx(5.0)
    assert sb.mean == pytest.approx(3.0)
    assert sb.last == pytest.approx(5.0)
    assert sb.windowMs == 200
    assert sb.slopePerSec == pytest.approx(20.0)


def _sample_sb(val: float = 1.0) -> StatBlock:
    return StatBlock(
        min=val - 0.1,
        max=val + 0.1,
        mean=val,
        stddev=0.05,
        last=val,
        slopePerSec=0.2,
        windowMs=200,
        samples=20,
    )


def test_all_seven_packet_sizes_and_cobs_roundtrip():
    payloads = [
        (PacketType.IDENTITY, IdentityTelemetry(), SourceId.kEcu),
        (
            PacketType.ENGINE,
            EngineTelemetry(
                rpm=_sample_sb(1500.0),
                throttlePercent=_sample_sb(18.0),
                mapKpa=_sample_sb(65.0),
                timingAdvanceDeg=_sample_sb(8.5),
                loadPercent=_sample_sb(34.0),
            ),
            SourceId.kEcu,
        ),
        (
            PacketType.MOTOR,
            MotorTelemetry(
                shaftRpm=_sample_sb(1200.0),
                currentAmps=_sample_sb(15.0),
                torqueNm=_sample_sb(12.0),
                throttlePercent=_sample_sb(20.0),
            ),
            SourceId.kMotorDriver,
        ),
        (
            PacketType.DYNAMICS,
            DynamicsTelemetry(
                accelX=_sample_sb(0.05),
                accelY=_sample_sb(0.02),
                accelZ=_sample_sb(1.0),
                pitchDeg=_sample_sb(-1.0),
                rollDeg=_sample_sb(5.0),
                tiltDeg=_sample_sb(5.1),
                wheelSpeedKph=_sample_sb(40.0),
                longAccelMss=_sample_sb(0.5),
                jerkMsss=_sample_sb(0.2),
            ),
            SourceId.kSensorGroup1,
        ),
        (
            PacketType.NAVIGATION,
            NavigationTelemetry(
                gpsSpeedKph=_sample_sb(39.8),
                ecuSpeedKph=_sample_sb(40.0),
            ),
            SourceId.kSensorGroup1,
        ),
        (
            PacketType.BATTERY,
            BatteryTelemetry(currentAmps=_sample_sb(-12.5)),
            SourceId.kBatteryA,
        ),
        (PacketType.STATUS_EVENT, StatusEventTelemetry(), SourceId.kFusion),
    ]

    for idx, (ptype, payload, src) in enumerate(payloads):
        raw = encode_packet(payload, sequence=idx, uptime_ms=1000 + idx, source=src, flags=int(HeaderFlags.kFlagSimulated))
        assert len(raw) == PAYLOAD_SIZES[ptype] + 16
        hdr, decoded = decode_packet(raw)
        assert hdr.type == ptype
        assert hdr.flags & HeaderFlags.kFlagSimulated

        cobs = encode_cobs_frame(payload, sequence=idx, uptime_ms=1000 + idx, source=src)
        assert cobs.endswith(b"\x00")
        assert b"\x00" not in cobs[:-1]
        hdr2, _ = decode_cobs_frame(cobs)
        assert hdr2.type == ptype

        hex_line = encode_usb_hex(payload, sequence=idx, uptime_ms=1000 + idx, source=src)
        hdr3, _ = decode_usb_hex(hex_line)
        assert hdr3.crc == hdr.crc
