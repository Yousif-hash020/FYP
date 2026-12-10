"""Export utilities for Invigilator Reports (CSV and structured formats)."""

from __future__ import annotations

import csv
import io
from neuroproctor.modules.report_intelligence.contracts import FullInvigilatorReport


class ReportExporter:
    """Exports examination reports into CSV and structured formats."""

    @staticmethod
    def export_csv(report: FullInvigilatorReport) -> str:
        """Export full 15-point report metrics and chronological events into standard CSV."""
        output = io.StringIO()
        writer = csv.writer(output)

        # Header metadata
        writer.writerow(["REPORT_CODE", report.report_code])
        writer.writerow(["SESSION_CODE", report.session_code])
        writer.writerow(["STUDENT_NAME", report.student_info.full_name])
        writer.writerow(["STUDENT_NUMBER", report.student_info.student_number])
        writer.writerow(["COURSE", report.exam_info.course_code])
        writer.writerow(["EXAM_TITLE", report.exam_info.exam_title])
        writer.writerow(["INVIGILATOR", report.exam_info.invigilator_name])
        writer.writerow(["COMPLIANCE_SCORE", f"{(report.overall_compliance_score or 0.0)*100:.1f}%"])
        writer.writerow(["HUMAN_REVIEW_STATUS", report.human_review_status])
        writer.writerow([])

        # Section metrics
        writer.writerow(["SECTION", "METRIC", "VALUE"])
        writer.writerow(["Identity Verification", "Status", report.identity_verification.status])
        writer.writerow(["Identity Verification", "Mean Cosine Similarity", report.identity_verification.mean_cosine_similarity])
        writer.writerow(["Face Presence", "Tracking Rate", f"{report.face_presence.tracking_rate_percent}%"])
        writer.writerow(["Face Presence", "Absence Incidents", report.face_presence.face_absent_incidents_count])
        writer.writerow(["Multiple Persons", "Detected", report.multiple_person_detection.detected])
        writer.writerow(["Multiple Persons", "Incident Count", report.multiple_person_detection.incident_count])
        writer.writerow(["Phone Detection", "Detected", report.phone_detection.detected])
        writer.writerow(["Phone Detection", "Incident Count", report.phone_detection.incident_count])
        writer.writerow(["Phone Detection", "Max Confidence", report.phone_detection.max_confidence])
        writer.writerow(["Head Pose", "Deviations Count", report.head_pose_analysis.deviations_count])
        writer.writerow(["Gaze Monitoring", "Screen Focus", f"{report.gaze_monitoring.screen_focus_percent}%"])
        writer.writerow(["Gaze Monitoring", "Diversions Count", report.gaze_monitoring.diversions_count])
        writer.writerow(["Anti-Spoofing", "Status", report.anti_spoofing_results.status])
        writer.writerow(["Anti-Spoofing", "Liveness Score", report.anti_spoofing_results.mean_liveness_score])
        writer.writerow([])

        # Chronological timeline
        writer.writerow(["TIMECODE", "EVENT_CODE", "CATEGORY", "SEVERITY", "CONFIDENCE", "DESCRIPTION"])
        for entry in report.chronological_timeline:
            writer.writerow([
                entry.timecode,
                entry.event_code,
                entry.category,
                entry.severity,
                entry.confidence,
                entry.description,
            ])

        return output.getvalue()
