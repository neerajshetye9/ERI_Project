"""
JSON Egress and Trip Summary Exporter.
Serializes trip results for REST API responses, WebSocket messages, and database records.
"""

import json
from datetime import datetime
from typing import Any, Dict
from src.contracts.digital_twin_schema import TripSummaryPayload, DigitalTwinStateVector


class JSONReportExporter:
    """Serializes telematics and scoring results into standardized JSON payloads."""

    @staticmethod
    def serialize_digital_twin_vector(vector: DigitalTwinStateVector) -> str:
        """Serialize state vector for CSE-AI-06 Digital Twin transmission."""
        return vector.model_dump_json()

    @staticmethod
    def serialize_trip_summary(summary: TripSummaryPayload) -> str:
        """Serialize trip summary for CSE-IOT-06 Fleet Portal transmission."""
        return summary.model_dump_json(indent=2)
