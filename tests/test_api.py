"""Integration tests for FastAPI REST endpoints."""

import os
from datetime import datetime, timezone
import pytest
from httpx import AsyncClient, ASGITransport

from src.api.main import app
from src.contracts.telemetry_schema import RawTelemetryPacket


@pytest.mark.asyncio
async def test_health_and_root():
    """Verify health check and root endpoints return 200 OK."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        res_health = await ac.get("/health")
        assert res_health.status_code == 200
        assert res_health.json()["status"] == "HEALTHY"

        res_root = await ac.get("/")
        assert res_root.status_code == 200
        assert "CSE-AI-04" in res_root.json()["message"]


@pytest.mark.asyncio
async def test_telemetry_packet_ingestion():
    """Verify single telemetry packet ingestion via API."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        packet = RawTelemetryPacket(
            timestamp=datetime.now(timezone.utc),
            vehicle_id="HEV-API-01",
            trip_id="TRIP-API-TEST",
            accel_x=0.5,
            accel_y=0.1,
            accel_z=9.81,
            speed_kmh=42.0,
            brake_active=False,
            throttle_pct=25.0,
        )
        res = await ac.post("/api/v1/telemetry/packet", json=packet.model_dump(mode="json"))
        assert res.status_code == 200
        assert res.json()["status"] in ["BUFFERED", "WINDOW_EVALUATED"]


@pytest.mark.asyncio
async def test_trip_summary_and_pdf_download():
    """Verify trip summary query and PDF report generation via API."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Query summary
        res_sum = await ac.get("/api/v1/trips/TRIP-API-TEST/summary")
        assert res_sum.status_code == 200
        summary_data = res_sum.json()
        assert "final_safety_score" in summary_data
        assert "safety_grade" in summary_data

        # Download PDF report
        res_pdf = await ac.get("/api/v1/trips/TRIP-API-TEST/report.pdf")
        assert res_pdf.status_code == 200
        assert res_pdf.headers["content-type"] == "application/pdf"
        assert len(res_pdf.content) > 1000
