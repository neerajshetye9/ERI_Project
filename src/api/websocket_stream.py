"""
WebSocket Streaming Router for Real-Time Rider Behaviour Telemetry & Alerts.
Enables instant bidirectional communication with the Frontend Dashboard and Digital Twin.
"""

import asyncio
import json
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["WebSocket Stream"])


class ConnectionManager:
    """Manages active WebSocket connections grouped by trip_id."""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, trip_id: str, websocket: WebSocket):
        await websocket.accept()
        if trip_id not in self.active_connections:
            self.active_connections[trip_id] = set()
        self.active_connections[trip_id].add(websocket)

    def disconnect(self, trip_id: str, websocket: WebSocket):
        if trip_id in self.active_connections:
            self.active_connections[trip_id].discard(websocket)
            if not self.active_connections[trip_id]:
                del self.active_connections[trip_id]

    async def broadcast_trip(self, trip_id: str, message: dict):
        """Broadcast JSON message to all subscribers of a trip."""
        if trip_id in self.active_connections:
            payload = json.dumps(message)
            for connection in list(self.active_connections[trip_id]):
                try:
                    await connection.send_text(payload)
                except Exception:
                    self.disconnect(trip_id, connection)


manager = ConnectionManager()


@router.websocket("/ws/live/{trip_id}")
async def websocket_telemetry_endpoint(websocket: WebSocket, trip_id: str):
    """
    WebSocket streaming endpoint.
    Frontend connects to receive live speed, G-G points, score, and maneuver alerts.
    """
    await manager.connect(trip_id, websocket)
    try:
        while True:
            # Keep-alive ping/pong
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(trip_id, websocket)
