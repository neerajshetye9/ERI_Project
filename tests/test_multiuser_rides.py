"""
Integration tests for multi-user authentication, manual ride lifecycle,
real-time PyTorch classification alerts, trip analytics, and PDF reports.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.main import app
from src.api.routes_auth import seed_demo_users
from src.contracts.telemetry_schema import ManeuverType
from src.db.database import init_db
from src.simulation.two_wheeler_simulator import TwoWheelerElespaSimulator


@pytest.mark.asyncio
async def test_multiuser_auth_manual_ride_notifications_and_analytics():
    await init_db()
    await seed_demo_users()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Demo users list
        res_demo = await ac.get("/api/v1/auth/demo-users")
        assert res_demo.status_code == 200
        assert len(res_demo.json()) >= 2

        # 2. Register a fresh rider
        reg_email = "testrider@elespa.ai"
        res_reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "name": "Test Rider",
                "email": reg_email,
                "password": "StrongPass123",
                "vehicle_id": "HEV-2W-TEST",
                "scooter_model": "Activa 6G HEV",
                "preferred_theme": "sunset",
            },
        )
        # Support re-run if DB persisted across runs
        if res_reg.status_code == 409:
            res_login = await ac.post(
                "/api/v1/auth/login",
                json={"email": reg_email, "password": "StrongPass123"},
            )
            assert res_login.status_code == 200
            token = res_login.json()["access_token"]
        else:
            assert res_reg.status_code == 201
            token = res_reg.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}

        # 3. Theme preference update
        res_pref = await ac.patch("/api/v1/auth/preferences", json={"preferred_theme": "emerald"}, headers=headers)
        assert res_pref.status_code == 200
        assert res_pref.json()["user"]["preferred_theme"] == "emerald"

        # 4. Start a manual ride session
        res_start = await ac.post("/api/v1/rides/start", headers=headers)
        assert res_start.status_code == 201
        trip_id = res_start.json()["trip_id"]

        # 5. Stream 16 manual frames (normal + harsh brake) -> PyTorch Bi-LSTM evaluates window & emits alert
        sim = TwoWheelerElespaSimulator(vehicle_id="HEV-2W-TEST", trip_id=trip_id, random_seed=31)
        eval_resp = None
        for i in range(16):
            m = ManeuverType.HARSH_BRAKE if i >= 5 else ManeuverType.NORMAL
            fr = sim.step_window(target_maneuver=m)
            r = await ac.post("/api/v1/elespa/frame", json=fr.model_dump(mode="json"), headers=headers)
            assert r.status_code == 200
            if r.json().get("status") == "WINDOW_EVALUATED":
                eval_resp = r.json()

        assert eval_resp is not None
        assert len(eval_resp.get("alerts", [])) >= 1

        # 6. End ride & verify summary + analytics + notifications + PDF report
        res_end = await ac.post(f"/api/v1/rides/{trip_id}/end", headers=headers)
        assert res_end.status_code == 200
        assert res_end.json()["status"] == "COMPLETED"

        res_trips = await ac.get("/api/v1/rides/my-trips", headers=headers)
        assert res_trips.status_code == 200
        assert any(t["trip_id"] == trip_id for t in res_trips.json())

        res_ana = await ac.get(f"/api/v1/rides/{trip_id}/analytics", headers=headers)
        assert res_ana.status_code == 200
        assert len(res_ana.json()["score_timeline"]) >= 1
        assert len(res_ana.json()["kinematic_series"]) >= 1

        res_notifs = await ac.get("/api/v1/notifications", headers=headers)
        assert res_notifs.status_code == 200
        assert res_notifs.json()["unread_count"] >= 1

        res_pdf = await ac.get(f"/api/v1/trips/{trip_id}/report.pdf")
        assert res_pdf.status_code == 200
        assert res_pdf.headers["content-type"] == "application/pdf"
