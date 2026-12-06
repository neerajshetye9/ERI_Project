"""
Automated Trip Safety PDF Report Generator using ReportLab.
Generates audit-ready driving behavior safety documentation.
"""

import os
from datetime import datetime, timezone
from typing import Dict, List, Optional
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from src.contracts.digital_twin_schema import TripSummaryPayload


class TripSafetyPDFReportGenerator:
    """Compiles structured trip analytics into an executive PDF safety report."""

    def __init__(self, output_dir: str = "./reports/sample_reports"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def generate_report(self, summary: TripSummaryPayload) -> str:
        """
        Generate a PDF safety report from TripSummaryPayload.
        Returns the absolute filepath of the generated PDF.
        """
        filename = f"safety_report_{summary.trip_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontSize=22,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=12,
        )
        subtitle_style = ParagraphStyle(
            "ReportSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#64748b"),
            spaceAfter=18,
        )
        h2_style = ParagraphStyle(
            "SectionH2",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=14,
            spaceAfter=8,
        )

        elements = []

        # Header Title
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        elements.append(Paragraph("Connected 2-Wheeler Rider Behaviour & Safety Report", title_style))
        elements.append(Paragraph(
            f"Generated on {now_str} | System: CSE-AI-04 Engine (Elespa ERI Schema v2)",
            subtitle_style,
        ))
        elements.append(Spacer(1, 10))

        # Executive Metrics Card
        exec_data = [
            ["Vehicle ID", summary.vehicle_id, "Safety Grade", summary.safety_grade],
            ["Trip ID", summary.trip_id, "Final Safety Score", f"{summary.final_safety_score:.1f} / 100.0"],
            ["Duration / Dist", f"{summary.duration_minutes:.1f} min / {summary.total_distance_km:.2f} km", "Powertrain Stress", f"{summary.powertrain_stress_index:.1f} / 10.0"],
            ["Max Lean Angle", f"{summary.max_lean_angle_deg:.1f} deg", "Roll Risk Events", str(summary.roll_risk_events)],
            ["Proximity Alerts", str(summary.proximity_warnings), "Potholes Rejected", str(summary.pothole_shocks_rejected)],
        ]
        exec_table = Table(exec_data, colWidths=[120, 150, 130, 140])
        exec_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#334155")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#e2e8f0")),
        ]))
        elements.append(exec_table)
        elements.append(Spacer(1, 16))

        # Maneuver Event Breakdown
        elements.append(Paragraph("Maneuver Classification Audit", h2_style))
        maneuver_data = [["Classified Maneuver", "Count", "Risk Level Impact"]]
        for m_name, count in summary.total_maneuvers.items():
            impact = "Low" if m_name == "NORMAL" else "High"
            maneuver_data.append([m_name.replace("_", " ").title(), str(count), impact])

        maneuver_table = Table(maneuver_data, colWidths=[240, 150, 150])
        maneuver_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
        ]))
        elements.append(maneuver_table)
        elements.append(Spacer(1, 16))

        # Actionable Coaching Recommendations
        elements.append(Paragraph("Constructive Driver Coaching & Powertrain Preservation", h2_style))
        for idx, advisory in enumerate(summary.coaching_advisories, 1):
            elements.append(Paragraph(f"• <b>{idx}.</b> {advisory}", styles["Normal"]))
            elements.append(Spacer(1, 4))

        doc.build(elements)
        return os.path.abspath(filepath)
